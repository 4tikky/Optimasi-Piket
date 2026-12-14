import csv
import io
from dataclasses import replace
from datetime import datetime, time
from uuid import UUID, uuid4

from fastapi import APIRouter, Header
from fastapi.responses import Response

from piketopt.config import GAConfig
from piketopt.rescheduling.models import (
    REGULAR,
    ROAN,
    WIB,
    Approval,
    CandidateInfo,
    CatalogApproval,
    CrossSlotProposal,
    Leave,
    LeaveInput,
    Preview,
    ScopeApproval,
    Snapshot,
    Task,
)

from . import optimizer
from .common import Admin, App, Limit, Offset, Student, User, page
from .context import audit, context, monday_for, semester_row
from .db import document
from .errors import APIError
from .planning import STALE_DRAFT, regular_planning
from .schemas import (
    CatalogApprovalInput,
    CrossInput,
    DecisionInput,
    ExecutionInput,
    Kind,
    LockInput,
    Optimize,
    PreviewInput,
    ScopeInput,
    Target,
    WithdrawalInput,
)
from .schemas import LeaveInput as LeaveBody
from .weekly import templates, validate_catalog
from .withdrawal import WITHDRAWN, withdrawal_blocker
from .workflow import (
    actor_of,
    decode,
    execution,
    load_service,
    new_schedule,
    regular_limit_exceeded,
    root,
    save_version,
    save_workflow,
    versions,
)

router = APIRouter(tags=["Operasi penjadwalan"])
KINDS = {"regular": REGULAR, "roan": ROAN}


def run_detail(db, run_id):
    row = db.execute(
        """SELECT r.*,s.id AS schedule_id FROM optimization_runs r
        LEFT JOIN schedules s ON s.run_id=r.id WHERE r.id=%s""",
        (run_id,),
    ).fetchone()
    if row is None:
        raise APIError(404, "RUN_NOT_FOUND", "Optimasi tidak ditemukan.")
    return row


@router.post("/optimization/{kind}")
def optimize(
    kind: Kind,
    body: Optimize,
    app: App,
    user: Admin,
    idempotency_key: str | None = Header(
        None, min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_.-]+$"
    ),
):
    row = optimizer.run(app, user, KINDS[kind], body, idempotency_key)
    with app.db.transaction() as db:
        return run_detail(db, row["id"])


@router.get("/optimization/runs")
def runs(app: App, user: Admin, semester_id: str | None = None, limit: Limit = 50, offset: Offset = 0):
    with app.db.transaction() as db:
        return page(
            db,
            """SELECT r.id,r.semester_id,r.week,r.kind,r.status,r.runtime_seconds,r.created_at,s.id AS schedule_id
                   FROM optimization_runs r LEFT JOIN schedules s ON s.run_id=r.id
                   WHERE (%s::text IS NULL OR r.semester_id=%s) ORDER BY r.created_at DESC,r.id""",
            (semester_id, semester_id),
            limit,
            offset,
        )


@router.get("/optimization/runs/{run_id}")
def optimization_detail(run_id: UUID, app: App, user: Admin):
    with app.db.transaction() as db:
        return run_detail(db, run_id)


@router.get("/optimization/runs/{run_id}/convergence")
def convergence(run_id: UUID, app: App, user: Admin):
    with app.db.transaction() as db:
        run_detail(db, run_id)
        return [
            r["payload"]
            for r in db.execute(
                "SELECT payload FROM fitness_history WHERE run_id=%s ORDER BY generation", (run_id,)
            )
        ]


@router.get("/optimization/runs/{run_id}/metrics")
def metrics(run_id: UUID, app: App, user: Admin):
    with app.db.transaction() as db:
        row = run_detail(db, run_id)
        return {"status": row["status"], "metrics": row["metrics"], "diagnostics": row["diagnostics"]}


@router.post("/schedules/roan/leave-window", status_code=201)
def open_roan_leave(body: Target, app: App, user: Admin):
    with app.db.transaction() as db:
        semester_row(db, body.semester_id, write=True, active=True)
        week, _, stamp = context(db, body.semester_id, body.week)
        if app.clock() >= datetime.combine(week.sunday, time(7), WIB):
            raise APIError(409, "ROAN_STARTED", "Roan sudah dimulai.")
        if db.execute(
            """SELECT 1 FROM schedules WHERE semester_id=%s AND week=%s AND kind='ROAN'
                         AND (anchor OR published)""",
            (body.semester_id, body.week),
        ).fetchone():
            raise APIError(409, "WINDOW_EXISTS", "Jendela izin atau jadwal Roan sudah ada.")
        snapshot = Snapshot.from_rows(week, ROAN, [], app.clock(), draft=True)
        sid = new_schedule(db, week, snapshot, stamp, anchor=True)
        audit(db, user.subject, app.clock(), sid, "ROAN_LEAVE_WINDOW_OPENED")
        return {"id": sid}


def is_visible(db, row, user):
    if user.role == "ADMIN":
        return True
    if not row["published"]:
        return False
    return bool(
        db.execute(
            "SELECT 1 FROM assignments WHERE schedule_id=%s AND student_id=%s LIMIT 1",
            (row["id"], user.student_id),
        ).fetchone()
    )


def visible_root(db, schedule_id, user):
    row = root(db, schedule_id)
    semester_row(db, row["semester_id"])
    row = root(db, schedule_id)
    if not is_visible(db, row, user):
        raise APIError(404, "SCHEDULE_NOT_FOUND", "Jadwal tidak ditemukan.")
    return row


def public_snapshot(value, user):
    response = {k: v for k, v in value.items() if k != "tasks"}
    if user.role == "STUDENT":
        response["assignments"] = [r for r in value["assignments"] if r["santri_id"] == user.student_id]
        keys = {r["key"] for r in response["assignments"]}
        response["tasks"] = [
            {k: v for k, v in task.items() if k in {"tugas_id", "lokasi", "kategori"}}
            for task in value["tasks"]
            if task["tugas_id"] in keys
        ]
    else:
        response["tasks"] = value["tasks"]
    return response


@router.get("/schedules")
def list_schedules(
    app: App,
    user: User,
    semester_id: str | None = None,
    week: int | None = None,
    kind: Kind | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    query = """SELECT id,semester_id,week,kind,published,anchor,(workflow ? 'withdrawal') AS withdrawn
           FROM schedules s
           WHERE (%s::text IS NULL OR semester_id=%s) AND (%s::integer IS NULL OR week=%s)
           AND (%s::text IS NULL OR kind=%s)"""
    target = KINDS.get(kind)
    args = (semester_id, semester_id, week, week, target, target)
    if user.student_id:
        query += " AND published AND EXISTS(SELECT 1 FROM assignments a WHERE a.schedule_id=s.id AND a.student_id=%s)"
        args += (user.student_id,)
    with app.db.transaction() as db:
        return page(db, query + " ORDER BY semester_id,week DESC,kind,id", args, limit, offset)


@router.get("/schedules/{schedule_id}")
def schedule_detail(schedule_id: UUID, app: App, user: User):
    with app.db.transaction() as db:
        row = visible_root(db, schedule_id, user)
        latest = versions(db, schedule_id)[-1]
        snapshot = public_snapshot(latest["snapshot"], user)
        stored = decode(Snapshot, latest["snapshot"])
        baseline = row["workflow"].get("baseline", {})
        assignments = snapshot["assignments"]
        used_slots = {item["key"] for item in assignments}
        used_students = {item["santri_id"] for item in assignments}
        names = {item["id"]: item["display_name"] for item in db.execute(
            "SELECT id,coalesce(display_name,id) AS display_name FROM students WHERE id=ANY(%s)",
            (list(used_students),),
        )}
        term = semester_row(db, row["semester_id"])
        start = monday_for(term, row["week"])
        deadline = min((item.starts for item in stored.assignments), default=None)
        conflict = regular_limit_exceeded(stored)
        publication = None
        withdrawal = None
        withdrawn = row["workflow"].get("withdrawal")
        if user.role == "ADMIN":
            week = db.execute(
                "SELECT input_version FROM weeks WHERE semester_id=%s AND number=%s",
                (row["semester_id"], row["week"]),
            ).fetchone()
            stamp = [term["roster_version"], week["input_version"], term["history_version"]]
            if row["kind"] == REGULAR and not row["published"] and not withdrawn:
                planning_week, ledger, _ = context(db, row["semester_id"], row["week"], active=False)
                stamp, _, _ = regular_planning(db, planning_week, ledger, stamp, app.clock())
            occupied = db.execute(
                """SELECT 1 FROM schedules WHERE semester_id=%s AND week=%s AND kind=%s AND published AND id<>%s""",
                (row["semester_id"], row["week"], row["kind"], schedule_id),
            ).fetchone()
            reason = None
            if withdrawn:
                reason = WITHDRAWN
            elif conflict:
                reason = "Jadwal melampaui batas dua pekerja Reguler."
            elif not deadline or deadline <= app.clock():
                reason = "Batas penerbitan sudah lewat atau tidak ada tugas. Draf historis hanya untuk simulasi."
            elif not term["active"]:
                reason = "Semester tidak aktif."
            elif stamp != row["input_stamp"]:
                reason = STALE_DRAFT if row["kind"] == REGULAR else "Input berubah setelah optimasi. Buat draf baru."
            elif occupied:
                reason = "Jadwal lain untuk minggu ini sudah diterbitkan."
            publication = {"deadline": deadline, "monday": start,
                           "allowed": bool(not row["published"] and row["run_id"] and not reason), "reason": reason}
            if row["kind"] == REGULAR and row["published"]:
                blocker = withdrawal_blocker(db, row, term, latest, app.clock())
                withdrawal = {"allowed": blocker is None, "reason": blocker.message if blocker else None}
        return {
            "id": schedule_id, "version": latest["version"], "published": row["published"],
            "snapshot": snapshot, "names": names, "publication": publication,
            "withdrawn": bool(withdrawn), "withdrawal": withdrawal,
            "slots": {key: value for key, value in baseline.get("slots", {}).items()
                      if user.role == "ADMIN" or key in used_slots},
            "demand": baseline.get("demand", {}) if user.role == "ADMIN" else {},
            "task_names": {key: value.get("jenis_pekerjaan", key) for key, value in baseline.get("jobs", {}).items()
                           if user.role == "ADMIN" or key in used_slots},
        }


@router.get("/schedules/{schedule_id}/assignments/{assignment_id}")
def assignment_detail(schedule_id: UUID, assignment_id: str, app: App, user: User):
    detail = schedule_detail(schedule_id, app, user)
    match = next(
        (r for r in detail["snapshot"]["assignments"] if r["assignment_id"] == assignment_id), None
    )
    if match is None:
        raise APIError(404, "ASSIGNMENT_NOT_FOUND", "Penugasan tidak ditemukan.")
    return match


@router.get("/schedules/{schedule_id}/versions")
def schedule_versions(schedule_id: UUID, app: App, user: User):
    with app.db.transaction() as db:
        visible_root(db, schedule_id, user)
        return [
            {"version": r["version"], "snapshot": public_snapshot(r["snapshot"], user)}
            for r in versions(db, schedule_id)
            if user.role == "ADMIN" or r["version"] > 0
        ]


@router.get("/schedules/{schedule_id}/changes")
def schedule_changes(schedule_id: UUID, app: App, user: User):
    with app.db.transaction() as db:
        visible_root(db, schedule_id, user)
        result = []
        for r in versions(db, schedule_id):
            rev = r["revision"]
            if not rev:
                continue
            if user.role == "ADMIN":
                result.append(
                    {"version": r["version"], "changes": rev["changed"], "approvals": rev["approvals"]}
                )
            else:
                changes = [
                    {
                        "assignment_id": ch["assignment_id"],
                        "previous_key": ch["previous_key"]
                        if ch["previous_worker"] == user.student_id
                        else None,
                        "replacement_key": ch["replacement_key"]
                        if ch["replacement_worker"] == user.student_id
                        else None,
                    }
                    for ch in rev["changed"]
                    if user.student_id in {ch["previous_worker"], ch["replacement_worker"]}
                ]
                if changes:
                    result.append({"version": r["version"], "changes": changes})
        return result


@router.get("/schedules/{schedule_id}/export")
def export(schedule_id: UUID, app: App, user: User):
    snapshot = schedule_detail(schedule_id, app, user)["snapshot"]
    buffer = io.StringIO()
    fields = ["assignment_id", "key", "posisi", "santri_id", "tanggal", "jam"]
    writer = csv.DictWriter(buffer, fieldnames=fields)
    writer.writeheader()
    for row in snapshot["assignments"]:
        writer.writerow(
            {
                k: (
                    "'" + v
                    if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r", "\n"))
                    else v
                )
                for k, v in row.items()
                if k in fields
            }
        )
    return Response(
        buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="piket-{schedule_id}.csv"'},
    )


@router.post("/schedules/{schedule_id}/publish", response_model=Snapshot)
def publish(schedule_id: UUID, body: DecisionInput, app: App, user: Admin):
    with app.db.transaction() as db:
        row = root(db, schedule_id, mutable=True)
        if row["workflow"].get("withdrawal"):
            raise APIError(409, "SCHEDULE_WITHDRAWN", WITHDRAWN)
        if row["published"] or not row["run_id"]:
            raise APIError(409, "NOT_PUBLISHABLE", "Hanya draf hasil optimasi yang dapat diterbitkan.")
        snapshot = decode(Snapshot, versions(db, schedule_id)[0]["snapshot"])
        if regular_limit_exceeded(snapshot):
            raise APIError(409, "REGULAR_WORKER_LIMIT", "Draf melebihi dua pekerja per slot.")
        week, ledger, stamp = context(db, row["semester_id"], row["week"])
        if row["kind"] == REGULAR:
            stamp, _, _ = regular_planning(db, week, ledger, stamp, app.clock())
        if stamp != row["input_stamp"]:
            raise APIError(409, "STALE_DRAFT", STALE_DRAFT if row["kind"] == REGULAR
                           else "Input berubah setelah optimasi. Buat optimasi baru.")
        if db.execute(
            """SELECT 1 FROM schedules WHERE semester_id=%s AND week=%s AND kind=%s AND published""",
            (row["semester_id"], row["week"], row["kind"]),
        ).fetchone():
            raise APIError(409, "ALREADY_PUBLISHED", "Jadwal konteks ini sudah terbit.")
        now = app.clock()
        if not snapshot.assignments or min(r.starts for r in snapshot.assignments) <= now:
            raise APIError(
                409, "ASSIGNMENT_STARTED", "Draf harus dipublikasikan sebelum tugas pertama dimulai."
            )
        if row["kind"] == ROAN:
            run = run_detail(db, row["run_id"])
            details = run["diagnostics"]
            anchor = db.execute(
                """SELECT id,workflow FROM schedules WHERE semester_id=%s AND week=%s
                   AND kind='ROAN' AND anchor AND NOT published""",
                (row["semester_id"], row["week"]),
            ).fetchone()
            if (str(anchor["id"]) if anchor else None) != details.get("anchor_id") or (
                anchor and anchor["workflow"].get("_epoch", 0) != details.get("anchor_epoch")
            ):
                raise APIError(409, "STALE_DRAFT", "Keputusan izin Roan berubah setelah optimasi.")
            if anchor:
                db.execute(
                    "UPDATE leaves SET schedule_id=%s WHERE schedule_id=%s", (schedule_id, anchor["id"])
                )
                db.execute("UPDATE schedules SET anchor=false WHERE id=%s", (anchor["id"],))
        published = replace(
            snapshot,
            revision_id=f"{schedule_id}:v1",
            previous_revision_id=snapshot.revision_id,
            status="TERBIT",
            published_at=now,
        )
        save_version(db, schedule_id, published, 1)
        db.execute("UPDATE schedules SET published=true WHERE id=%s", (schedule_id,))
        audit(
            db,
            user.subject,
            now,
            schedule_id,
            "SCHEDULE_PUBLISHED",
            {"reason": body.reason, "revision": published.revision_id},
        )
        return published


@router.post("/schedules/{schedule_id}/withdraw")
def withdraw(schedule_id: UUID, body: WithdrawalInput, app: App, user: Admin):
    with app.db.transaction() as db:
        # All publication, leave, lock, execution, repair and optimization writes
        # for this semester take the same semester lock before touching a schedule.
        row = root(db, schedule_id, mutable=True)
        semester = semester_row(db, row["semester_id"])
        latest = versions(db, schedule_id)[-1]
        now = app.clock()
        blocker = withdrawal_blocker(db, row, semester, latest, now)
        if blocker:
            raise blocker
        withdrawal = {"at": now.isoformat(), "revision": latest["id"]}
        db.execute(
            "UPDATE schedules SET published=false,workflow=%s WHERE id=%s",
            (document(row["workflow"] | {"withdrawal": withdrawal}), schedule_id),
        )
        # Invalidate same-week alternatives (including provisional Roan drafts).
        # Later Regular drafts detect the removed source through their planning stamp.
        db.execute(
            "UPDATE weeks SET input_version=input_version+1 WHERE semester_id=%s AND number=%s",
            (row["semester_id"], row["week"]),
        )
        audit(db, user.subject, now, schedule_id, "SCHEDULE_PUBLICATION_WITHDRAWN",
              {"reason": body.reason, "revision": latest["id"]})
        return {"id": schedule_id, "withdrawn": True}


def leave_row(db, leave_id, user):
    row = db.execute("SELECT * FROM leaves WHERE id=%s", (leave_id,)).fetchone()
    if not row or (user.student_id and row["student_id"] != user.student_id):
        raise APIError(404, "LEAVE_NOT_FOUND", "Izin tidak ditemukan.")
    return row


@router.post("/leave-requests", status_code=201, response_model=Leave)
def submit_leave(body: LeaveBody, app: App, user: Student):
    with app.db.transaction() as db:
        row = root(db, body.schedule_id, mutable=True)
        if not row["published"] and not row["anchor"]:
            raise APIError(404, "SCHEDULE_NOT_FOUND", "Jadwal tidak ditemukan.")
        service, stamp, previews = load_service(db, row)
        assignment = service.snapshot.by_id().get(body.assignment_id)
        if body.assignment_id and (not assignment or assignment.santri_id != user.student_id):
            raise APIError(404, "ASSIGNMENT_NOT_FOUND", "Penugasan tidak ditemukan.")
        now = app.clock()
        item = service.submit_leave_request(
            LeaveInput(
                uuid4().hex,
                user.student_id,
                row["semester_id"],
                row["week"],
                body.assignment_id,
                assignment.tanggal if assignment else service.week.sunday,
                row["kind"],
                now,
                body.reason,
            ),
            actor_of(user),
        )
        save_workflow(db, row, service, stamp, previews)
        audit(db, user.subject, now, item.request.izin_id, "LEAVE_SUBMITTED")
        return item


@router.get("/leave-requests")
def leave_requests(
    app: App, user: User, status: str | None = None, limit: Limit = 50, offset: Offset = 0
):
    with app.db.transaction() as db:
        return page(
            db,
            """SELECT id,schedule_id,state,payload FROM leaves WHERE
            (%s::text IS NULL OR student_id=%s) AND (%s::text IS NULL OR state=%s)
            ORDER BY payload->'request'->>'waktu_pengajuan' DESC,id""",
            (user.student_id, user.student_id, status, status),
            limit,
            offset,
        )


@router.get("/leave-requests/{leave_id}")
def leave_detail(leave_id: UUID, app: App, user: User):
    with app.db.transaction() as db:
        row = leave_row(db, leave_id, user)
        return {
            "id": row["id"],
            "schedule_id": row["schedule_id"],
            "state": row["state"],
            "payload": row["payload"],
        }


@router.post("/leave-requests/{leave_id}/decisions/{action}", include_in_schema=False)
@router.post("/leave-requests/{leave_id}/{action}", response_model=Leave)
def decide_leave(leave_id: UUID, action: str, body: DecisionInput, app: App, user: User):
    if action not in {"approve", "reject", "cancel", "authorize-late-handling"}:
        raise APIError(404, "ACTION_NOT_FOUND", "Tindakan tidak ditemukan.")
    if action != "cancel" and user.role != "ADMIN":
        raise APIError(403, "ADMIN_REQUIRED", "Akses pengurus diperlukan.")
    with app.db.transaction() as db:
        item = leave_row(db, leave_id, user)
        row = root(db, item["schedule_id"], mutable=True)
        current = leave_row(db, leave_id, user)
        if current["schedule_id"] != row["id"]:
            row = root(db, current["schedule_id"], mutable=True)
        service, stamp, stored = load_service(db, row)
        transitions = {
            "approve": service.approve_leave_request,
            "reject": service.reject_leave_request,
            "cancel": service.cancel_leave_request,
            "authorize-late-handling": service.authorize_late_handling,
        }
        now = app.clock()
        result = transitions[action](leave_id.hex, actor_of(user), now, body.reason)
        save_workflow(db, row, service, stamp, stored)
        audit(db, user.subject, now, leave_id, f"LEAVE_{action.upper()}")
        return result


@router.get("/rescheduling/{schedule_id}/candidates", response_model=tuple[CandidateInfo, ...])
def candidates(
    schedule_id: UUID, assignment_id: str, app: App, user: Admin, scope_id: str | None = None
):
    with app.db.transaction() as db:
        row = root(db, schedule_id, mutable=True)
        service, _, _ = load_service(db, row)
        return service.find_replacement_candidates(assignment_id, app.clock(), scope_id=scope_id)


@router.get(
    "/rescheduling/{schedule_id}/cross-slot/proposals", response_model=tuple[CrossSlotProposal, ...]
)
def crossing(schedule_id: UUID, leave_id: UUID, app: App, user: Admin):
    with app.db.transaction() as db:
        row = root(db, schedule_id, mutable=True)
        service, _, _ = load_service(db, row)
        return service.propose_cross_slot_approval(leave_id.hex, app.clock())


@router.post("/rescheduling/{schedule_id}/cross-slot/approve", response_model=Approval)
def approve_crossing(schedule_id: UUID, body: CrossInput, app: App, user: Admin):
    with app.db.transaction() as db:
        row = root(db, schedule_id, mutable=True)
        service, stamp, stored = load_service(db, row)
        now = app.clock()
        result = service.approve_cross_slot_replacement(
            uuid4().hex, body.leave_id.hex, body.replacement, actor_of(user), now, body.reason
        )
        save_workflow(db, row, service, stamp, stored)
        audit(
            db,
            user.subject,
            now,
            schedule_id,
            "CROSS_SLOT_APPROVED",
            {"approval_id": result.persetujuan_id},
        )
        return result


@router.post("/rescheduling/{schedule_id}/scope/approve", response_model=ScopeApproval)
def approve_scope(schedule_id: UUID, body: ScopeInput, app: App, user: Admin):
    with app.db.transaction() as db:
        row = root(db, schedule_id, mutable=True)
        service, stamp, stored = load_service(db, row)
        now = app.clock()
        result = service.approve_broader_repair(
            uuid4().hex, body.assignment_ids, actor_of(user), now, body.reason
        )
        save_workflow(db, row, service, stamp, stored)
        audit(db, user.subject, now, schedule_id, "SCOPE_APPROVED", {"approval_id": result.approval_id})
        return result


@router.post("/rescheduling/{schedule_id}/catalog/approve", response_model=CatalogApproval)
def approve_catalog(schedule_id: UUID, body: CatalogApprovalInput, app: App, user: Admin):
    with app.db.transaction() as db:
        row = root(db, schedule_id, mutable=True)
        service, stamp, stored = load_service(db, row)
        catalog = templates(db)
        task_rows, merges = validate_catalog(
            catalog, body.tasks, body.merges, existing=[r.tugas_id for r in service.snapshot.tasks]
        )
        tasks = [
            Task(
                key,
                entry.capacity,
                entry.status,
                catalog[key]["lokasi"],
                catalog[key]["kategori_pekerjaan"],
                entry.weight,
            )
            for key, entry in task_rows.items()
        ]
        now = app.clock()
        result = service.approve_roan_catalog(
            uuid4().hex,
            tasks,
            {k: r.target for k, r in merges.items()},
            actor_of(user),
            now,
            body.reason,
        )
        save_workflow(db, row, service, stamp, stored)
        audit(
            db, user.subject, now, schedule_id, "CATALOG_APPROVED", {"approval_id": result.decision_id}
        )
        return result


@router.post("/rescheduling/{schedule_id}/{kind}/preview", response_model=Preview)
def preview(schedule_id: UUID, kind: Kind, body: PreviewInput, app: App, user: Admin):
    with app.db.transaction() as db:
        row = root(db, schedule_id, mutable=True)
        if row["kind"] != KINDS[kind] or not (row["published"] or row["anchor"]):
            raise APIError(409, "REPAIR_CONTEXT", "Jadwal tidak tersedia untuk strategi reparasi ini.")
        service, stamp, stored = load_service(db, row)
        now = app.clock()
        config = GAConfig(population_size=24, generations=20, tournament_size=3, elite_size=2)
        if kind == "regular":
            result = service.preview_regular_repair(
                now, body.method, config=config, scope_id=body.scope_id, enumeration_limit=20000
            )
        else:
            method = "greedy" if body.method == "local" else body.method
            result = service.preview_roan_repair(
                now, method, config=config, catalog_id=body.catalog_id, scope_id=body.scope_id
            )
        save_workflow(db, row, service, stamp, stored)
        audit(
            db,
            user.subject,
            now,
            schedule_id,
            "REPAIR_PREVIEW_STORED",
            {"preview_id": result.preview_id, "status": result.status},
        )
        return result


@router.post("/rescheduling/previews/{preview_id}/{action}")
def preview_action(preview_id: UUID, action: str, body: DecisionInput, app: App, user: Admin):
    if action not in {"apply", "cancel"}:
        raise APIError(404, "ACTION_NOT_FOUND", "Tindakan tidak ditemukan.")
    with app.db.transaction() as db:
        found = db.execute(
            "SELECT schedule_id FROM repair_previews WHERE id=%s", (preview_id,)
        ).fetchone()
        if found is None:
            raise APIError(404, "PREVIEW_NOT_FOUND", "Pratinjau tidak ditemukan.")
        row = root(db, found["schedule_id"], mutable=True)
        service, stamp, stored = load_service(db, row)
        now = app.clock()
        if action == "cancel":
            if db.execute(
                "SELECT 1 FROM schedule_versions WHERE schedule_id=%s AND revision->>'preview_id'=%s",
                (row["id"], preview_id.hex),
            ).fetchone():
                raise APIError(409, "PREVIEW_APPLIED", "Pratinjau sudah menghasilkan versi terbit.")
            service.cancel_pending_revision(preview_id.hex, actor_of(user))
            output = {"status": "CANCELLED"}
        else:
            if not row["published"]:
                raise APIError(
                    409, "DRAFT_REPAIR_ONLY", "Gunakan optimasi dan publikasi terpisah untuk draf Roan."
                )
            if stored.get(preview_id.hex) != stamp:
                raise APIError(409, "STALE_PREVIEW", "Input sudah berubah. Buat pratinjau baru.")
            output = service.apply_schedule_revision(preview_id.hex, actor_of(user), now, body.reason)
            save_version(
                db,
                row["id"],
                output.snapshot,
                int(output.snapshot.revision_id.rsplit("v", 1)[1]),
                output,
            )
            db.execute(
                "UPDATE weeks SET input_version=input_version+1 WHERE semester_id=%s AND number=%s",
                (row["semester_id"], row["week"]),
            )
        save_workflow(db, row, service, stamp, stored)
        audit(db, user.subject, now, preview_id, f"PREVIEW_{action.upper()}", {"reason": body.reason})
        return output


@router.put("/schedules/{schedule_id}/assignments/{assignment_id}/lock")
def lock(schedule_id: UUID, assignment_id: str, body: LockInput, app: App, user: Admin):
    with app.db.transaction() as db:
        row = root(db, schedule_id, mutable=True)
        if not row["published"]:
            raise APIError(409, "NOT_PUBLISHED", "Hanya posisi terbit yang dapat dikunci.")
        service, stamp, stored = load_service(db, row)
        now = app.clock()
        result = service.set_lock(
            assignment_id, actor_of(user), now, body.reason, locked=body.locked, executing=body.executing
        )
        save_workflow(db, row, service, stamp, stored)
        audit(
            db,
            user.subject,
            now,
            assignment_id,
            "ASSIGNMENT_LOCK_UPDATED",
            {"locked": body.locked, "executing": body.executing},
        )
        return result


@router.get("/executions")
def executions(
    app: App, user: Admin, semester_id: str | None = None, limit: Limit = 50, offset: Offset = 0
):
    with app.db.transaction() as db:
        return page(
            db,
            """SELECT schedule_id,version_id,recorded_at,terminal,historical_import,payload
            FROM execution_events WHERE (%s::text IS NULL OR semester_id=%s)
            ORDER BY recorded_at DESC,event_id""",
            (semester_id, semester_id),
            limit,
            offset,
        )


@router.post("/schedules/{schedule_id}/executions/{assignment_id}/confirm")
def confirm(schedule_id: UUID, assignment_id: str, body: ExecutionInput, app: App, user: Admin):
    with app.db.transaction() as db:
        row = root(db, schedule_id, mutable=True)
        if not row["published"]:
            raise APIError(409, "NOT_PUBLISHED", "Jadwal belum diterbitkan.")
        service, stamp, stored = load_service(db, row)
        prior = db.execute(
            """SELECT payload FROM execution_events WHERE schedule_id=%s AND assignment_id=%s
                            ORDER BY terminal DESC LIMIT 1""",
            (schedule_id, assignment_id),
        ).fetchone()
        if prior and (
            prior["payload"]["status_pelaksanaan"] == body.status
            and prior["payload"]["santri_pelaksana"] == (body.actual_worker or "")
            and prior["payload"].get("ketidakhadiran_asal_tanpa_izin", False) == body.original_missed
        ):
            return prior["payload"]
        now = app.clock()
        result = service.confirm_actual_execution(
            assignment_id,
            body.actual_worker,
            body.status,
            actor_of(user),
            now,
            original_missed=body.original_missed,
        )
        result = execution(db, row, result, now)
        save_workflow(db, row, service, stamp, stored)
        audit(db, user.subject, now, assignment_id, "EXECUTION_RECORDED", {"status": body.status})
        return result
