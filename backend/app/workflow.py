from collections import Counter
from dataclasses import replace
from uuid import UUID, uuid4

from pydantic import TypeAdapter

from piketopt.history import PENDING
from piketopt.rescheduling.models import (
    REGULAR,
    Actor,
    Approval,
    CatalogApproval,
    Leave,
    Preview,
    Revision,
    ScopeApproval,
    Snapshot,
)
from piketopt.rescheduling.service import ScheduleService

from .context import baseline, context, restore_baseline, semester_row
from .db import document
from .errors import APIError

# Phase 5 supports transaction-local services. Only the adapter maps the aggregate's
# transient collections to persisted rows, keeping algorithms independent of SQL.
APPROVAL_FIELDS = {"_cross": Approval, "_scope": ScopeApproval, "_catalog": CatalogApproval}
AUDIT_FIELDS = ("_lock_audit", "_epoch")
SET_FIELDS = ("_locks", "_executing", "_applied_leaves")


def decode(cls, value):
    return TypeAdapter(cls).validate_python(value)


def root(db, schedule_id, *, mutable=False):
    row = db.execute("SELECT * FROM schedules WHERE id=%s", (schedule_id,)).fetchone()
    if row is None:
        raise APIError(404, "SCHEDULE_NOT_FOUND", "Jadwal tidak ditemukan.")
    if mutable:
        semester_row(db, row["semester_id"], write=True, active=True)
        row = db.execute("SELECT * FROM schedules WHERE id=%s FOR UPDATE", (schedule_id,)).fetchone()
    return row


def versions(db, schedule_id):
    return db.execute(
        "SELECT * FROM schedule_versions WHERE schedule_id=%s ORDER BY version", (schedule_id,)
    ).fetchall()


def regular_limit_exceeded(snapshot):
    return snapshot.jenis_piket == REGULAR and any(
        count > 2 for count in Counter(item.key for item in snapshot.assignments).values()
    )


def save_version(db, schedule_id, snapshot, number, revision=None):
    if regular_limit_exceeded(snapshot):
        raise APIError(409, "REGULAR_WORKER_LIMIT", "Jadwal Reguler melebihi dua pekerja per slot.")
    db.execute(
        "INSERT INTO schedule_versions VALUES (%s,%s,%s,%s,%s,%s)",
        (
            snapshot.revision_id,
            schedule_id,
            number,
            snapshot.previous_revision_id,
            document(snapshot),
            document(revision) if revision else None,
        ),
    )
    if snapshot.assignments:
        with db.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO assignments VALUES (%s,%s,%s,%s,%s,%s,%s)",
                [
                    (
                        schedule_id,
                        snapshot.revision_id,
                        item.assignment_id,
                        item.santri_id,
                        snapshot.semester_id,
                        item.tanggal,
                        item.jam,
                    )
                    for item in snapshot.assignments
                ],
            )


def new_schedule(db, week, snapshot, stamp, run_id=None, *, anchor=False):
    schedule_id = uuid4()
    snapshot = replace(
        snapshot, schedule_id=str(schedule_id), revision_id=f"{schedule_id}:v0", status="DRAF"
    )
    db.execute(
        """INSERT INTO schedules(id,semester_id,week,kind,run_id,input_stamp,workflow,anchor)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            schedule_id,
            week.semester,
            week.number,
            snapshot.jenis_piket,
            run_id,
            document(stamp),
            document({"baseline": baseline(week)}),
            anchor,
        ),
    )
    save_version(db, schedule_id, snapshot, 0)
    return schedule_id


def actor_of(user):
    return Actor(user.student_id or str(user.subject), "PENGURUS" if user.role == "ADMIN" else "SANTRI")


def load_service(db, row):
    if row["workflow"].get("withdrawal"):
        raise APIError(409, "SCHEDULE_WITHDRAWN", "Publikasi jadwal ini sudah ditarik. Gunakan jadwal pengganti.")
    week, ledger, stamp = context(db, row["semester_id"], row["week"], active=False)
    schedule_id = row["id"]
    stored = versions(db, schedule_id)
    original = stored[1] if row["published"] else stored[0]
    data = row["workflow"]
    service = ScheduleService(
        restore_baseline(week, data["baseline"]), decode(Snapshot, original["snapshot"]), ledger
    )
    # The historical snapshot is checked against its original inputs. Repair evaluates
    # current eligibility with the original published slot/task identities.
    if row["published"]:
        service.week = replace(
            week,
            demand=service.week.demand,
            slots=service.week.slots,
            people=service.week.people | week.people,
        )
    else:
        service.week = week
    service._snapshot = decode(Snapshot, stored[-1]["snapshot"])
    service._revisions = [decode(Revision, entry["revision"]) for entry in stored if entry["revision"]]
    for name, cls in APPROVAL_FIELDS.items():
        setattr(service, name, {k: decode(cls, v) for k, v in data.get(name, {}).items()})
    for name in AUDIT_FIELDS:
        if name in data:
            setattr(service, name, data[name])
    for name in SET_FIELDS:
        setattr(service, name, set(data.get(name, [])))
    service._leaves = {
        r["id"].hex: decode(Leave, r["payload"])
        for r in db.execute("SELECT id,payload FROM leaves WHERE schedule_id=%s", (schedule_id,))
    }
    service._previews = {}
    preview_stamps = {}
    for entry in db.execute("SELECT * FROM repair_previews WHERE schedule_id=%s", (schedule_id,)):
        preview = decode(Preview, entry["payload"])
        service._previews[preview.preview_id] = (preview, entry["epoch"], entry["can_apply"])
        preview_stamps[preview.preview_id] = entry["input_stamp"]
    return service, stamp, preview_stamps


def save_workflow(db, row, service, stamp, prior_stamps):
    sid = row["id"]
    data = row["workflow"] | {
        name: getattr(service, name) for name in (*APPROVAL_FIELDS, *AUDIT_FIELDS, *SET_FIELDS)
    }
    db.execute("UPDATE schedules SET workflow=%s WHERE id=%s", (document(data), sid))
    for item in service.leaves:
        db.execute(
            """INSERT INTO leaves VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE
                      SET state=EXCLUDED.state,payload=EXCLUDED.payload""",
            (UUID(item.request.izin_id), sid, item.request.santri_id, item.status_izin, document(item)),
        )
    remaining = [UUID(key) for key in service._previews]
    db.execute(
        "DELETE FROM repair_previews WHERE schedule_id=%s AND NOT (id=ANY(%s::uuid[]))", (sid, remaining)
    )
    for key, (preview, epoch, can_apply) in service._previews.items():
        if key not in prior_stamps:
            db.execute(
                "INSERT INTO repair_previews VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (
                    UUID(key),
                    sid,
                    preview.base_revision,
                    document(stamp),
                    epoch,
                    can_apply,
                    document(preview),
                ),
            )


def execution(db, row, result, now):
    terminal = result["status_pelaksanaan"] != PENDING
    event_id = result["pelaksanaan_id"] + (":terminal" if terminal else ":pending")
    result = result | {"pelaksanaan_id": event_id, "sumber_pelaksanaan": "OPERASIONAL"}
    db.execute(
        """INSERT INTO execution_events VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,false)""",
        (
            event_id,
            row["semester_id"],
            result["assignment_id"],
            row["id"],
            result["revision_id"],
            terminal,
            result["santri_terjadwal"],
            result["santri_pelaksana"] or None,
            now,
            document(result),
        ),
    )
    if terminal:
        db.execute(
            "UPDATE semesters SET history_version=history_version+1 WHERE id=%s", (row["semester_id"],)
        )
    return result


def pending_regular(db, semester_id, week):
    return db.execute(
        """
        WITH published AS (SELECT id FROM schedules WHERE semester_id=%s AND week=%s AND kind='REGULER' AND published),
        latest AS (SELECT id FROM schedule_versions WHERE schedule_id=(SELECT id FROM published)
                    ORDER BY version DESC LIMIT 1)
        SELECT EXISTS(SELECT 1 FROM published) AS published, count(*) FILTER (WHERE e.event_id IS NULL) AS pending
        FROM assignments a LEFT JOIN execution_events e ON e.schedule_id=a.schedule_id AND e.assignment_id=a.id AND e.terminal
        WHERE a.version_id=(SELECT id FROM latest)
    """,
        (semester_id, week),
    ).fetchone()
