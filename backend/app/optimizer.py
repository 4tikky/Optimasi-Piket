import json
import logging
import multiprocessing
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

from piketopt.config import GAConfig, InfeasibleProblem
from piketopt.experiments.operators import ExperimentalRoan, Operators
from piketopt.ga import run_ga
from piketopt.regular import RegularProblem
from piketopt.rescheduling.models import APPROVED, REGULAR, ROAN, Snapshot
from piketopt.roan import RoanProblem

from .context import audit, context, semester_row
from .db import ROOT, document
from .errors import APIError
from .planning import STALE_DRAFT, regular_planning
from .workflow import load_service, new_schedule, pending_regular

LOGGER = logging.getLogger(__name__)


def selected(kind, seed):
    filename = "selected_regular" if kind == REGULAR else "selected_roan"
    settings = json.loads((ROOT / "configs" / f"{filename}.json").read_text())
    return {
        "source": f"configs/{filename}.json",
        "ga": settings["ga"] | {"random_seed": seed},
        "operators": settings["effective_operators"],
        "operator_config": settings["ops"],
    }


def problem_for(week, state, kind):
    if not week.people or len(week.people) > 250 or len(week.slots) > 120 or len(week.jobs) > 120:
        raise InfeasibleProblem("Roster dan katalog harus berada dalam batas operasional.")
    if kind == REGULAR:
        if any(row["kebutuhan_petugas"] > 2 for row in week.demand.values()):
            raise InfeasibleProblem("Kebutuhan lama di atas dua pekerja memerlukan rekonsiliasi input.")
        if not any(row["kebutuhan_petugas"] for row in week.demand.values()):
            raise InfeasibleProblem("Tidak ada kebutuhan reguler aktif.")
        return RegularProblem(week, state)
    if not week.participants:
        raise InfeasibleProblem("Roster peserta Roan kosong.")
    return RoanProblem(week, state)


def eligible_workers(week, slot):
    return sum(week.regular_eligible(slot, person) for person in week.people)


def reduced_regular_plan(week, reason):
    if not reason:
        return week
    demand = {}
    for slot, row in week.demand.items():
        workers = row["kebutuhan_petugas"]
        effective = min(workers, eligible_workers(week, slot)) if workers <= 2 else workers
        demand[slot] = row | {"kebutuhan_petugas": effective}
    return replace(week, demand=demand)


def diagnostics(week, ledger, kind, *, eligibility_week=None, planning_state=None):
    info = {"roster": len(week.people)}
    if kind == REGULAR:
        info["slots"] = [
            {
                "slot_id": key,
                "required": row.get("desired_workers", row["kebutuhan_petugas"]),
                "effective": row["kebutuhan_petugas"],
                "eligible": eligible_workers(eligibility_week or week, key),
                "unfilled": max(0, row.get("desired_workers", row["kebutuhan_petugas"]) - row["kebutuhan_petugas"]),
            }
            for key, row in week.demand.items()
        ]
    else:
        info.update(
            participants=len(week.participants),
            active_capacity=sum(
                row["kapasitas_aktual"] for row in week.jobs.values() if row["status_tugas"] == "AKTIF"
            ),
        )
    try:
        problem_for(week, planning_state if planning_state is not None else ledger.state(week, kind == ROAN), kind)
    except (InfeasibleProblem, ValueError) as exc:
        return info | {"feasible": False, "reason": str(exc)}
    if kind == REGULAR:
        return info | {"feasible": True, "fully_staffed": not any(row["unfilled"] for row in info["slots"])}
    return info | {"feasible": True}


def solve(sender, week, state, kind, cfg):
    try:
        problem = problem_for(week, state, kind)
        operators = Operators(**cfg["operator_config"]) if kind == ROAN else None
        if operators:
            problem = ExperimentalRoan(problem, operators)
        result = run_ga(
            problem, GAConfig(**cfg["ga"]), mutation_policy=operators.rate if operators else None
        )
        metrics = problem.evaluate(result.best.chromosome, detailed=True) | {
            "evaluations": result.evaluations
        }
        sender.send(("COMPLETED", (result.schedule, result.convergence, result.runtime, metrics)))
    except InfeasibleProblem as exc:
        sender.send(("INFEASIBLE", str(exc)))
    except Exception:
        LOGGER.exception("Optimization worker failed")
        sender.send(("FAILED", "OPTIMIZATION_ERROR"))
    finally:
        sender.close()


def bounded_solve(timeout, week, state, kind, cfg):
    process_context = multiprocessing.get_context("spawn")
    receiver, sender = process_context.Pipe(duplex=False)
    child = process_context.Process(target=solve, args=(sender, week, state, kind, cfg), daemon=True)
    try:
        child.start()
        sender.close()
        return receiver.recv() if receiver.poll(timeout) else ("FAILED", "OPTIMIZATION_TIMEOUT")
    except (EOFError, OSError, RuntimeError):
        return "FAILED", "OPTIMIZATION_WORKER_EXITED"
    finally:
        receiver.close()
        sender.close()
        if child.pid is not None:
            child.join(0.25)
            if child.is_alive():
                child.terminate()
                child.join(1)
            if child.is_alive():
                child.kill()
                child.join()
            child.close()


def roan_inputs(db, week, settings, now, details):
    pending = pending_regular(db, week.semester, week.number)
    if not pending["published"]:
        raise APIError(409, "REGULAR_REQUIRED", "Publikasikan jadwal reguler sebelum optimasi Roan.")
    details["pending_regular"] = pending["pending"]
    details["provisional"] = bool(pending["pending"])
    if pending["pending"] and not settings.provisional_reason:
        raise APIError(409, "REGULAR_PENDING", "Konfirmasi reguler masih menunggu.", details)
    if settings.provisional_reason:
        details["provisional_reason"] = settings.provisional_reason
    anchor = db.execute(
        """SELECT * FROM schedules WHERE semester_id=%s AND week=%s AND kind='ROAN'
                            AND anchor AND NOT published""",
        (week.semester, week.number),
    ).fetchone()
    if anchor is None:
        if settings.catalog_id:
            raise APIError(422, "CATALOG_UNKNOWN", "Persetujuan katalog tidak ditemukan.")
        return week
    service, _, _ = load_service(db, anchor)
    absent = {entry.request.santri_id for entry in service.leaves if entry.status_izin == APPROVED}
    details.update(
        anchor_id=str(anchor["id"]), anchor_epoch=service._epoch, approved_roan_leaves=len(absent)
    )
    if absent and not settings.catalog_id:
        raise APIError(
            409, "CATALOG_REQUIRED", "Izin sebelum publikasi mengubah kapasitas. Setujui katalog Roan."
        )
    if settings.catalog_id:
        catalog = next(
            (item for item in service.catalog_approvals if item.decision_id == settings.catalog_id), None
        )
        if catalog is None:
            raise APIError(422, "CATALOG_UNKNOWN", "Persetujuan katalog tidak ditemukan.")
        week = replace(week, jobs={item.tugas_id: item.as_row() for item in catalog.tasks})
        details["catalog_id"] = catalog.decision_id
    return replace(week, participants=tuple(p for p in week.participants if p not in absent))


def run(app, user, kind, settings, request_key):
    now = app.clock()
    run_id = uuid4()
    key = settings.semester_id, settings.week, kind
    cfg = selected(kind, settings.seed)
    with app.db.transaction() as db:
        semester_row(db, settings.semester_id, write=True, active=True)
        week, ledger, stamp = context(db, settings.semester_id, settings.week)
        if not db.execute(
            "SELECT attendance_confirmed FROM weeks WHERE semester_id=%s AND number=%s",
            (settings.semester_id, settings.week),
        ).fetchone()["attendance_confirmed"]:
            raise APIError(409, "ATTENDANCE_UNCONFIRMED", "Konfirmasi grid kehadiran sebelum optimasi.")
        planning_state = None
        extra = {}
        if kind == REGULAR:
            stamp, planning_state, extra["planning"] = regular_planning(db, week, ledger, stamp, now)
        db.execute(
            """UPDATE optimization_runs SET status='FAILED',finished_at=%s,diagnostics=%s
                    WHERE semester_id=%s AND week=%s AND kind=%s AND status='RUNNING' AND created_at<%s""",
            (now, document({"reason": "INTERRUPTED_RUN"}), *key, now - timedelta(seconds=180)),
        )
        if request_key:
            prior = db.execute(
                """SELECT * FROM optimization_runs WHERE semester_id=%s AND week=%s
                                  AND kind=%s AND request_key=%s""",
                (*key, request_key),
            ).fetchone()
            if prior:
                if prior["config"]["ga"]["random_seed"] != settings.seed or prior["config"].get(
                    "request"
                ) != settings.model_dump(mode="json", exclude={"shortage_reason"} if settings.shortage_reason is None else None):
                    raise APIError(
                        409, "IDEMPOTENCY_MISMATCH", "Kunci sudah dipakai untuk permintaan berbeda."
                    )
                if prior["input_stamp"] != stamp:
                    raise APIError(409, "STALE_INPUT", STALE_DRAFT if kind == REGULAR
                                   else "Input berubah. Jalankan draf dengan permintaan baru.")
                return prior
        if db.execute(
            "SELECT 1 FROM schedules WHERE semester_id=%s AND week=%s AND kind=%s AND published", key
        ).fetchone():
            raise APIError(409, "ALREADY_PUBLISHED", "Jadwal telah terbit. Gunakan alur reparasi.")
        if db.execute(
            "SELECT 1 FROM optimization_runs WHERE semester_id=%s AND week=%s AND kind=%s AND status='RUNNING'",
            key,
        ).fetchone():
            raise APIError(409, "RUN_IN_PROGRESS", "Optimasi untuk konteks ini sedang berjalan.")
        original_week = week
        if kind == ROAN:
            if settings.shortage_reason:
                raise APIError(422, "INVALID_OPTION", "Opsi kekurangan petugas hanya untuk Reguler.")
            week = roan_inputs(db, week, settings, now, extra)
        elif settings.provisional_reason or settings.catalog_id:
            raise APIError(422, "INVALID_OPTION", "Opsi izin katalog/provisional hanya untuk Roan.")
        elif settings.shortage_reason:
            week = reduced_regular_plan(week, settings.shortage_reason)
            extra["shortage_reason"] = settings.shortage_reason
        cfg["request"] = settings.model_dump(mode="json", exclude={"shortage_reason"} if settings.shortage_reason is None else None)
        info = diagnostics(week, ledger, kind, eligibility_week=original_week if kind == REGULAR else None,
                           planning_state=planning_state) | extra
        status = "RUNNING" if info["feasible"] else "INFEASIBLE"
        record = db.execute(
            """
            INSERT INTO optimization_runs(id,semester_id,week,kind,status,subject,request_key,input_stamp,config,
                                          diagnostics,created_at,finished_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *
        """,
            (
                run_id,
                *key,
                status,
                user.subject,
                request_key,
                document(stamp),
                document(cfg),
                document(info),
                now,
                now if status == "INFEASIBLE" else None,
            ),
        ).fetchone()
        audit(db, user.subject, now, run_id, "OPTIMIZATION_REQUESTED")
    if status == "INFEASIBLE":
        return record
    status, outcome = bounded_solve(
        app.settings.timeout_seconds, week, planning_state if kind == REGULAR else ledger.state(week, True), kind, cfg
    )
    finished = app.clock()
    with app.db.transaction() as db:
        semester_row(db, settings.semester_id, write=True)
        if status == "COMPLETED":
            latest_week, latest_ledger, current_stamp = context(db, settings.semester_id, settings.week, active=False)
            if kind == REGULAR:
                current_stamp, _, _ = regular_planning(db, latest_week, latest_ledger, current_stamp, finished)
            if current_stamp != stamp:
                status, outcome = "FAILED", "STALE_INPUT"
        if status == "COMPLETED":
            rows, convergence, runtime, metrics = outcome
            snapshot = Snapshot.from_rows(week, kind, rows, finished, draft=True)
            new_schedule(db, week, snapshot, stamp, run_id)
            with db.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO fitness_history VALUES (%s,%s,%s)",
                    [(run_id, item["generation"], document(item)) for item in convergence],
                )
        else:
            runtime, metrics = None, None
            info["reason"] = outcome
        record = db.execute(
            """UPDATE optimization_runs SET status=%s,diagnostics=%s,metrics=%s,
                     runtime_seconds=%s,finished_at=%s WHERE id=%s AND status='RUNNING' RETURNING *""",
            (status, document(info), document(metrics), runtime, finished, run_id),
        ).fetchone()
        if record is None:
            raise APIError(409, "RUN_EXPIRED", "Batas waktu reservasi run telah berakhir.")
        audit(db, user.subject, finished, run_id, f"OPTIMIZATION_{status}")
        return record
