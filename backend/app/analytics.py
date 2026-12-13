import csv
from itertools import islice
from statistics import pvariance

from fastapi import APIRouter

from piketopt.rescheduling.models import PENDING, WIB
from scripts.dataset import WORKED

from .common import Admin, App, Limit, Offset, Student, page
from .context import context, semester_row
from .db import ROOT
from .errors import APIError
from .schemas import WeekNumber
from .weekly import default_prepared_week

router = APIRouter(tags=["Dashboard dan penelitian"])

RESEARCH = {
    "phase4_summary": "results/phase4/standard/phase4_summary.md",
    "phase4_statistics": "results/phase4/standard/statistical_analysis.csv",
    "phase4_configuration": "results/phase4/standard/selected_configurations.json",
    "phase4_baseline": "results/phase4/standard/baseline/baseline_summary.csv",
    "phase4_held_out": "results/phase4/standard/final_evaluation/final_evaluation_summary.csv",
    "phase4_operators": "results/phase4/standard/operators/operator_summary.csv",
    "phase4_tuning": "results/phase4/standard/tuning/tuning_summary.csv",
    "phase4_ablation": "results/phase4/standard/ablation/integration_ablation_summary.csv",
    "phase4_multiweek": "results/phase4/standard/multiweek/multiweek_comparison.csv",
    "phase4_test": "results/phase4/standard/test_report.txt",
    "phase5_summary": "results/phase5/phase5_summary.md",
    "phase5_integration": "results/phase5/integration/integration_results.csv",
    "phase5_changes": "results/phase5/perubahan_jadwal.csv",
    "phase5_regular": "results/phase5/regular/regular_rescheduling_summary.csv",
    "phase5_roan": "results/phase5/roan/roan_rescheduling_summary.csv",
    "phase5_test": "results/phase5/test_report.txt",
}


def personal_history(db, student_id, semester_id, limit, offset):
    response = page(
        db,
        """SELECT payload,historical_import,recorded_at FROM execution_events e
        WHERE (scheduled_student=%s OR actual_student=%s) AND (%s::text IS NULL OR semester_id=%s)
        AND (terminal OR NOT EXISTS(SELECT 1 FROM execution_events t
                    WHERE t.semester_id=e.semester_id AND t.assignment_id=e.assignment_id AND t.terminal))
        ORDER BY recorded_at DESC,event_id""",
        (student_id, student_id, semester_id, semester_id),
        limit,
        offset,
    )
    keys = {
        "assignment_id",
        "semester_id",
        "minggu",
        "tanggal",
        "jenis_piket",
        "slot_id",
        "tugas_id",
        "kategori_pekerjaan",
    }
    for row in response["items"]:
        event = row["payload"]
        row["payload"] = {key: event[key] for key in keys}
        worker = event["santri_pelaksana"] == student_id
        row["payload"].update(
            actual_worker=worker,
            originally_scheduled=event["santri_terjadwal"] == student_id,
            status=event["status_pelaksanaan"],
            credited_workload=event["bobot_beban_aktual"] if worker else 0,
        )
    return response


def my_workload(db, student_id, semester_id):
    return db.execute(
        """SELECT semester_id,coalesce(sum((payload->>'bobot_beban_aktual')::int),0) AS workload,
        count(*) FILTER (WHERE payload->>'jenis_piket'='REGULER') AS regular_frequency
        FROM execution_events WHERE actual_student=%s AND terminal
        AND (%s::text IS NULL OR semester_id=%s) GROUP BY semester_id ORDER BY semester_id""",
        (student_id, semester_id, semester_id),
    ).fetchall()


@router.get("/students/me/history")
def history(
    app: App, user: Student, semester_id: str | None = None, limit: Limit = 50, offset: Offset = 0
):
    with app.db.transaction() as db:
        return personal_history(db, user.student_id, semester_id, limit, offset)


@router.get("/students/me/workload")
def workload(app: App, user: Student, semester_id: str | None = None):
    with app.db.transaction() as db:
        rows = my_workload(db, user.student_id, semester_id)
        return {
            "semesters": rows,
            "workload": sum(r["workload"] for r in rows),
            "regular_frequency": sum(r["regular_frequency"] for r in rows),
        }


@router.get("/students/me/notifications")
def student_notifications(app: App, user: Student, limit: Limit = 30, offset: Offset = 0):
    with app.db.transaction() as db:
        return page(
            db,
            """SELECT id,schedule_id,state,payload->'request'->>'waktu_pengajuan' AS submitted_at,
            payload->'decisions' AS decisions FROM leaves WHERE student_id=%s
            ORDER BY payload->'request'->>'waktu_pengajuan' DESC,id""",
            (user.student_id,),
            limit,
            offset,
        )


@router.get("/dashboard/student")
def student_dashboard(app: App, user: Student):
    sid = user.student_id
    with app.db.transaction() as db:
        profile = db.execute("SELECT * FROM students WHERE id=%s", (sid,)).fetchone()
        commitment = db.execute(
            """SELECT c.id,c.slot_id,c.status,c.effective_from FROM commitments c
            JOIN semesters s ON s.id=c.semester_id AND s.active WHERE c.student_id=%s AND c.status='APPROVED'""",
            (sid,),
        ).fetchone()
        duties = db.execute(
            """SELECT s.id AS schedule_id,s.kind,a.id AS assignment_id,a.work_date,a.work_time,
            v.version FROM schedules s JOIN LATERAL (SELECT id,version FROM schedule_versions
            WHERE schedule_id=s.id ORDER BY version DESC LIMIT 1) v ON true JOIN assignments a ON a.version_id=v.id
            WHERE s.published AND a.student_id=%s AND (a.work_date+a.work_time)>=%s::timestamp
            ORDER BY a.work_date,a.work_time,a.id LIMIT 30""",
            (sid, app.clock().replace(tzinfo=None)),
        ).fetchall()
        windows = db.execute(
            """SELECT s.id,s.semester_id,s.week FROM schedules s JOIN roan_participants p
            ON p.semester_id=s.semester_id AND p.week=s.week AND p.student_id=%s AND p.status='TERSEDIA'
            JOIN semesters t ON t.id=s.semester_id WHERE s.anchor AND t.active AND
            ((t.starts+((s.week-1)*7+6))+time '07:00')>%s::timestamp ORDER BY s.week LIMIT 20""",
            (sid, app.clock().replace(tzinfo=None)),
        ).fetchall()
        changes = db.execute(
            """SELECT s.id AS schedule_id,v.version,c->>'assignment_id' AS assignment_id
            FROM schedules s JOIN schedule_versions v ON v.schedule_id=s.id,
            LATERAL jsonb_array_elements(v.revision->'changed') c
            WHERE s.published AND (c->>'previous_worker'=%s OR c->>'replacement_worker'=%s)
            ORDER BY v.snapshot->>'published_at' DESC,v.id LIMIT 30""",
            (sid, sid),
        ).fetchall()
        leaves = db.execute(
            "SELECT id,state FROM leaves WHERE student_id=%s ORDER BY payload->'request'->>'waktu_pengajuan' DESC LIMIT 30",
            (sid,),
        ).fetchall()
        return {
            "profile": profile,
            "commitment": commitment,
            "upcoming": duties,
            "roan_leave_windows": windows,
            "leaves": leaves,
            "history": personal_history(db, sid, None, 20, 0)["items"],
            "workload": my_workload(db, sid, None),
            "changes": changes,
        }


def fairness(db, semester_id, week):
    current, ledger, _ = context(db, semester_id, week, active=False)
    load, frequency = ledger.totals(current)
    return {
        "semester_id": semester_id,
        "week": week,
        "roster_size": len(current.people),
        "workload_variance": pvariance(load.values()) if load else None,
        "regular_frequency_variance": pvariance(frequency.values()) if frequency else None,
        "students": [
            {"student_id": p, "workload": load[p], "regular_frequency": frequency[p]} for p in load
        ],
    }


@router.get("/analytics/fairness")
def fairness_route(semester_id: str, week: WeekNumber, app: App, user: Admin):
    with app.db.transaction() as db:
        return fairness(db, semester_id, week)


@router.get("/analytics/optimization")
def optimization_report(
    app: App, user: Admin, semester_id: str | None = None, limit: Limit = 50, offset: Offset = 0
):
    with app.db.transaction() as db:
        return page(
            db,
            """SELECT id,semester_id,week,kind,status,runtime_seconds,metrics,diagnostics FROM optimization_runs
            WHERE (%s::text IS NULL OR semester_id=%s) ORDER BY created_at DESC,id""",
            (semester_id, semester_id),
            limit,
            offset,
        )


@router.get("/analytics/schedule-preservation")
def preservation(
    app: App, user: Admin, semester_id: str | None = None, limit: Limit = 50, offset: Offset = 0
):
    with app.db.transaction() as db:
        return page(
            db,
            """SELECT s.id AS schedule_id,s.semester_id,s.week,s.kind,v.version,
            p.payload->'disruption' AS disruption FROM schedule_versions v JOIN schedules s ON s.id=v.schedule_id
            LEFT JOIN repair_previews p ON p.id=(v.revision->>'preview_id')::uuid
            WHERE v.revision IS NOT NULL AND (%s::text IS NULL OR s.semester_id=%s)
            ORDER BY v.snapshot->>'published_at' DESC,v.id""",
            (semester_id, semester_id),
            limit,
            offset,
        )


@router.get("/dashboard/admin")
def admin_dashboard(app: App, user: Admin, week: WeekNumber | None = None, semester_id: str | None = None):
    with app.db.transaction() as db:
        active = db.execute("SELECT id,starts,ends FROM semesters WHERE active").fetchone() if not semester_id else None
        if active is None and not semester_id:
            return {"semester": None, "week": None}
        semester = semester_row(db, semester_id or active["id"])
        active = {key: semester[key] for key in ("id", "starts", "ends")}
        weeks = db.execute(
            "SELECT number FROM weeks WHERE semester_id=%s ORDER BY number", (semester["id"],)
        ).fetchall()
        if not weeks:
            return {"semester": active, "week": None}
        target = week or default_prepared_week(semester, app.clock().astimezone(WIB).date(), {row["number"] for row in weeks})
        current, ledger, _ = context(db, semester["id"], target, active=False)
        args = semester["id"], target
        current_records = [
            r
            for r in ledger.records
            if r["minggu"] == target and r["status_konfirmasi_pengurus"] == "DIKONFIRMASI"
        ]
        published = db.execute(
            """SELECT s.kind,s.id,v.version,jsonb_array_length(v.snapshot->'assignments') AS assignments
            FROM schedules s JOIN LATERAL (SELECT version,snapshot FROM schedule_versions WHERE schedule_id=s.id
            ORDER BY version DESC LIMIT 1) v ON true WHERE s.semester_id=%s AND s.week=%s AND s.published""",
            args,
        ).fetchall()
        total = sum(r["assignments"] for r in published)
        pending_leaves = db.execute(
            """SELECT count(*) AS n FROM leaves l JOIN schedules s ON s.id=l.schedule_id
            WHERE s.semester_id=%s AND s.week=%s AND l.state=%s""",
            (*args, PENDING),
        ).fetchone()["n"]
        latest = db.execute(
            """SELECT id,status,kind,metrics,diagnostics FROM optimization_runs WHERE semester_id=%s AND week=%s
                          ORDER BY created_at DESC,id DESC LIMIT 1""",
            args,
        ).fetchone()
        previews = db.execute(
            """SELECT DISTINCT ON (s.id) p.payload->'unresolved' AS unresolved
            FROM repair_previews p JOIN schedules s ON s.id=p.schedule_id
            WHERE s.semester_id=%s AND s.week=%s AND p.epoch=coalesce((s.workflow->>'_epoch')::int,0)
            ORDER BY s.id,p.payload->>'created_at' DESC,p.id""",
            args,
        ).fetchall()
        return {
            "semester": active,
            "week": target,
            "active_students": len(current.people),
            "commitment_distribution": db.execute(
                """SELECT slot_id,count(*) AS approved FROM commitments
                WHERE semester_id=%s AND status='APPROVED' GROUP BY slot_id ORDER BY slot_id""",
                (current.semester,),
            ).fetchall(),
            "regular_demand": sum(r["kebutuhan_petugas"] for r in current.demand.values()),
            "published": published,
            "published_assignment_count": total,
            "completion_rate": sum(r["status_pelaksanaan"] in WORKED for r in current_records) / total
            if total
            else None,
            "pending_leaves": pending_leaves,
            "unresolved": [entry for item in previews for entry in item["unresolved"]],
            "roan_participants": len(current.participants),
            "fairness": fairness(db, current.semester, target),
            "latest_run": latest,
            "convergence": [
                r["payload"]
                for r in db.execute(
                    "SELECT payload FROM fitness_history WHERE run_id=%s ORDER BY generation",
                    (latest["id"],),
                )
            ]
            if latest
            else [],
            "revision_count": sum(r["version"] - 1 for r in published),
        }


@router.get("/research")
def research(user: Admin):
    return {
        "mode": "ARCHIVED_EXPERIMENTS",
        "synthetic": True,
        "items": [{"id": key, "path": value} for key, value in RESEARCH.items()],
    }


@router.get("/research/{artifact}")
def artifact_detail(artifact: str, user: Admin, limit: Limit = 100, offset: Offset = 0):
    path = RESEARCH.get(artifact)
    if path is None:
        raise APIError(404, "ARTIFACT_NOT_FOUND", "Arsip penelitian tidak tersedia.")
    file = ROOT / path
    phase = "phase4" if artifact.startswith("phase4") else "phase5"
    output = {
        "recorded": True,
        "synthetic": True,
        "phase": phase,
        "source": path,
        "scenario": "Lihat skenario per baris atau metadata eksperimen sumber.",
        "runtime_context": "Pengukuran eksperimen fase terkait, direkam sebelum backend operasional.",
    }
    if file.suffix == ".csv":
        with file.open(encoding="utf-8", newline="") as stream:
            rows = list(islice(csv.DictReader(stream), offset, offset + limit + 1))
        return output | {
            "items": rows[:limit],
            "next_offset": offset + limit if len(rows) > limit else None,
        }
    return output | {"content": file.read_text(encoding="utf-8")}
