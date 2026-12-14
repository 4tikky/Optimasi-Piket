from datetime import timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Query
from fastapi.encoders import jsonable_encoder
from psycopg import sql
from psycopg.errors import CheckViolation

from piketopt.rescheduling.models import WIB
from scripts.dataset import COMPLEX_GROUP

from .common import Admin, App, Limit, Offset, Student, User, page
from .context import audit, semester_row
from .commitment_bulk import ADMIN_PLACEMENT, plan_commitments
from .db import document
from .errors import APIError
from .integrity import (
    check_capacity, end_commitment, preserve_historical_rosters, recheck_weeks, require_published_resolution,
)
from .master_integrity import lock_master_data, require_unused
from .membership_bulk import apply_memberships, membership_plan
from .schemas import (
    BulkMembershipInput,
    CatalogEdit,
    ComplexEdit,
    MasterChange,
    SemesterEdit,
    SlotEdit,
    CatalogInput,
    ChooseSlot,
    CommitmentBatch,
    ConfirmCommitmentBatch,
    ComplexInput,
    Group,
    GroupCapacity,
    ManualCommitment,
    MembershipInput,
    MembershipSelection,
    PeriodInput,
    PlacementDecision,
    PlacementInput,
    Review,
    SemesterInput,
    SlotInput,
    SlotSettings,
    StudentInput,
    StudentPatch,
)

router = APIRouter(tags=["Data induk dan komitmen"])


@router.get("/me")
def me(user: User):
    return user


@router.get("/students")
def students(
    app: App,
    user: Admin,
    q: str = Query("", max_length=80),
    active: bool | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    with app.db.transaction() as db:
        return page(
            db,
            "SELECT * FROM students WHERE (id ILIKE %s OR display_name ILIKE %s) AND (%s::bool IS NULL OR active=%s) ORDER BY id",
            (f"%{q}%", f"%{q}%", active, active),
            limit,
            offset,
        )


@router.post("/students", status_code=201)
def add_student(body: StudentInput, app: App, user: Admin):
    with app.db.transaction() as db:
        row = db.execute(
            "INSERT INTO students(id,complex_id,active,display_name) VALUES (%s,%s,%s,%s) RETURNING *",
            (body.id, body.complex_id, body.active, body.display_name),
        ).fetchone()
        audit(db, user.subject, app.clock(), body.id, "STUDENT_CREATED", {"reason": "Penambahan data induk."})
        return row


def get_student(db, student_id):
    row = db.execute("SELECT * FROM students WHERE id=%s", (student_id,)).fetchone()
    if row is None:
        raise APIError(404, "STUDENT_NOT_FOUND", "Santri tidak ditemukan.")
    return row


@router.get("/students/{student_id}")
def student_detail(student_id: str, app: App, user: User):
    if user.role != "ADMIN" and student_id != user.student_id:
        raise APIError(404, "STUDENT_NOT_FOUND", "Santri tidak ditemukan.")
    with app.db.transaction() as db:
        return get_student(db, student_id)


@router.patch("/students/{student_id}")
def edit_student(student_id: str, body: StudentPatch, app: App, user: Admin):
    with app.db.transaction() as db:
        now = app.clock()
        today = now.astimezone(WIB).date()
        # Keep the semester set stable against concurrent creation/activation and
        # serialize membership and enrollment rules before changing the student.
        db.execute("SELECT pg_advisory_xact_lock(60510003)")
        db.execute("SELECT id FROM semesters ORDER BY id FOR UPDATE").fetchall()
        original = get_student(db, student_id)
        chosen = body.complex_id or original["complex_id"]
        active = original["active"] if body.active is None else body.active
        semesters = db.execute(
            """SELECT t.id,t.ends,t.archived_at FROM memberships m JOIN semesters t ON t.id=m.semester_id
               WHERE m.student_id=%s AND m.active ORDER BY t.id""", (student_id,),
        ).fetchall()
        affected = [term["id"] for term in semesters if not term["archived_at"] and term["ends"]>=today]
        if chosen != original["complex_id"]:
            groups = {row["id"]: row["duty_group"] for row in db.execute(
                "SELECT id,duty_group FROM complexes WHERE id=ANY(%s)", ([chosen, original["complex_id"]],),
            )}
            if chosen not in groups:
                raise APIError(422, "COMPLEX_NOT_FOUND", "Kompleks tujuan tidak ditemukan.")
            if groups[chosen] != groups[original["complex_id"]]:
                conflicts = db.execute(
                    """SELECT t.id AS semester_id,k.slot_id,lower(k.span) AS effective_from
                       FROM semesters t
                       CROSS JOIN LATERAL commitment_intervals(t.id) k
                       JOIN slots s ON s.id=k.slot_id
                       WHERE t.id=ANY(%s) AND k.student_id=%s AND upper(k.span)>%s
                         AND s.payload->>'kelompok_piket'<>%s
                       ORDER BY t.id,lower(k.span),k.slot_id""",
                    (affected, student_id, today, groups[chosen]),
                ).fetchall()
                if conflicts:
                    first = conflicts[0]
                    raise APIError(
                        409, "COMMITMENT_GROUP_CONFLICT",
                        f"Semester {first['semester_id']} masih memiliki komitmen slot {first['slot_id']}. "
                        "Selesaikan komitmen melalui Komitmen Semester dan tunggu tanggal efektif sebelum memindahkan kompleks.",
                        jsonable_encoder({"commitments": conflicts}),
                    )
                require_published_resolution(db, student_id, affected, today)
        if original["active"] != active and not body.reason:
            raise APIError(422, "STUDENT_STATUS_REASON", "Isi alasan untuk perubahan status aktif santri.")
        if original["active"] and not active:
            require_published_resolution(db, student_id, affected, today)
            for semester_id in affected:
                end_commitment(db, semester_id, student_id, today, user.subject, now, body.reason)
        if chosen != original["complex_id"] or active != original["active"]:
            preserve_historical_rosters(db, [term["id"] for term in semesters], today)
            for semester_id in affected:
                recheck_weeks(db, semester_id, today)
        row = db.execute(
            "UPDATE students SET complex_id=%s,active=%s,display_name=%s WHERE id=%s RETURNING *",
            (chosen, active, body.display_name if "display_name" in body.model_fields_set else original["display_name"], student_id),
        ).fetchone()
        audit(db, user.subject, now, student_id, "STUDENT_EDITED",
              {"old_complex": original["complex_id"], "new_complex": chosen, "active": active,
               "effective_date": today, "reason": body.reason or "Pembaruan profil santri."})
        return row


@router.get("/complexes")
def complexes(app: App, user: User, limit: Limit = 50, offset: Offset = 0):
    with app.db.transaction() as db:
        return page(db, "SELECT * FROM complexes ORDER BY id", (), limit, offset)


@router.post("/complexes", status_code=201)
def add_complex(body: ComplexInput, app: App, user: Admin):
    validate_complex(body)
    with app.db.transaction() as db:
        row = db.execute(
            "INSERT INTO complexes VALUES (%s,%s) RETURNING *", (body.id, body.duty_group)
        ).fetchone()
        audit(db, user.subject, app.clock(), body.id, "COMPLEX_CREATED", {"reason": "Penambahan data induk."})
        return row


def lifecycle(row, now):
    today = now.astimezone(WIB).date()
    if row["archived_at"]:
        return "ARCHIVED"
    if today > row["ends"]:
        return "ENDED"
    if row["active"] and row["starts"] <= today:
        return "ACTIVE"
    return "PREPARATION"


@router.get("/semesters")
def semesters(app: App, user: User, limit: Limit = 50, offset: Offset = 0):
    clause = " WHERE active OR EXISTS(SELECT 1 FROM memberships m WHERE m.semester_id=semesters.id AND m.student_id=%s)"
    with app.db.transaction() as db:
        result = page(
            db,
            "SELECT id,starts,ends,active,commitment_open,synthetic,archived_at,commitment_opens_at,commitment_closes_at FROM semesters"
            + (clause if user.student_id else "")
            + " ORDER BY starts DESC,id",
            (user.student_id,) if user.student_id else (),
            limit,
            offset,
        )
        for row in result["items"]:
            row["status"] = lifecycle(row, app.clock())
        return result


@router.get("/semesters/active")
def active_semester(app: App, user: User):
    with app.db.transaction() as db:
        row = db.execute(
            "SELECT id,starts,ends,active,commitment_open,synthetic,archived_at,commitment_opens_at,commitment_closes_at FROM semesters WHERE active"
        ).fetchone()
        if row is None:
            raise APIError(404, "SEMESTER_NOT_FOUND", "Belum ada semester aktif.")
        return row | {"status": lifecycle(row, app.clock())}


@router.post("/semesters", status_code=201)
def add_semester(body: SemesterInput, app: App, user: Admin):
    validate_semester_dates(body)
    with app.db.transaction() as db:
        db.execute("SELECT pg_advisory_xact_lock(60510003)")
        if body.active:
            if body.ends < app.clock().astimezone(WIB).date():
                raise APIError(409, "SEMESTER_ENDED", "Semester berakhir tidak dapat diaktifkan.")
            db.execute("UPDATE semesters SET active=false,commitment_open=false WHERE active")
        row = db.execute(
            "INSERT INTO semesters(id,starts,ends,active) VALUES (%s,%s,%s,%s) RETURNING *",
            (body.id, body.starts, body.ends, body.active),
        ).fetchone()
        audit(db, user.subject, app.clock(), body.id, "SEMESTER_CREATED", {"reason": "Penambahan data induk."})
        return row


@router.post("/semesters/{semester_id}/activate")
def activate_semester(semester_id: str, app: App, user: Admin):
    with app.db.transaction() as db:
        db.execute("SELECT pg_advisory_xact_lock(60510003)")
        row = semester_row(db, semester_id, write=True)
        ensure_preparable(row, app.clock())
        db.execute(
            "UPDATE semesters SET active=false,commitment_open=false WHERE active AND id<>%s",
            (semester_id,),
        )
        row = db.execute(
            "UPDATE semesters SET active=true WHERE id=%s RETURNING *", (semester_id,)
        ).fetchone()
        audit(db, user.subject, app.clock(), semester_id, "SEMESTER_ACTIVATED")
        return row


@router.get("/semesters/{semester_id}/memberships")
def memberships(semester_id: str, app: App, user: Admin, limit: Limit = 50, offset: Offset = 0):
    with app.db.transaction() as db:
        semester_row(db, semester_id)
        return page(
            db,
            "SELECT * FROM memberships WHERE semester_id=%s ORDER BY student_id",
            (semester_id,),
            limit,
            offset,
        )


@router.put("/semesters/{semester_id}/memberships")
def set_membership(semester_id: str, body: MembershipInput, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id, write=True)
        now = app.clock()
        ensure_preparable(term, now)
        current = db.execute("SELECT * FROM memberships WHERE semester_id=%s AND student_id=%s",
                             (semester_id, body.student_id)).fetchone()
        if current and current["active"] == body.active:
            return current
        if not body.active and current and not body.reason:
            raise APIError(422, "MEMBERSHIP_STATUS_REASON", "Isi alasan untuk menonaktifkan keanggotaan.")
        apply_memberships(db, semester_id, [body.student_id], body.active,
                          [body.student_id] if current else [], user.subject, now, body.reason)
        return {"semester_id": semester_id, "student_id": body.student_id, "active": body.active}


@router.get("/semesters/{semester_id}/memberships/manage")
def manage_memberships(semester_id: str, app: App, user: Admin):
    with app.db.transaction(read_only=True) as db:
        term = db.execute("SELECT * FROM semesters WHERE id=%s", (semester_id,)).fetchone()
        if term is None:
            raise APIError(404, "SEMESTER_NOT_FOUND", "Semester tidak ditemukan.")
        items = db.execute(
            """SELECT s.id, coalesce(s.display_name,s.id) AS name, s.complex_id,
                      s.active AS student_active, m.active AS membership_active
               FROM students s LEFT JOIN memberships m ON m.student_id=s.id AND m.semester_id=%s
               ORDER BY lower(coalesce(s.display_name,s.id)),s.id""",
            (semester_id,),
        ).fetchall()
        sources = db.execute("SELECT id FROM semesters WHERE starts<%s ORDER BY starts DESC,id",
                             (term["starts"],)).fetchall()
        return {"id": semester_id, "status": lifecycle(term, app.clock()), "items": items,
                "sources": [row["id"] for row in sources],
                "active_students": sum(row["student_active"] for row in items),
                "registered": sum(row["membership_active"] is not None for row in items)}


@router.post("/semesters/{semester_id}/memberships/bulk/preview")
def preview_memberships(semester_id: str, body: MembershipSelection, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id)
        ensure_preparable(term, app.clock())
        return membership_plan(db, term, body)[0]


@router.post("/semesters/{semester_id}/memberships/bulk")
def bulk_memberships(semester_id: str, body: BulkMembershipInput, app: App, user: Admin):
    with app.db.transaction() as db:
        if body.source_semester_id:
            db.execute("SELECT id FROM semesters WHERE id=ANY(%s) ORDER BY id FOR UPDATE",
                       ([semester_id, body.source_semester_id],)).fetchall()
        term = semester_row(db, semester_id, write=True)
        now = app.clock()
        ensure_preparable(term, now)
        result, changes = membership_plan(db, term, body, write=True)
        active = body.mode != "deactivate"
        reason = body.reason or {"all": "Pendaftaran massal santri aktif.",
                                 "copy": f"Salin keanggotaan dari {body.source_semester_id}.",
                                 "selected": "Pendaftaran massal santri terpilih."}[body.mode]
        apply_memberships(db, semester_id, changes, active, [] if active else changes,
                          user.subject, now, reason)
        return result


@router.get("/regular-slots")
def slots(app: App, user: User, limit: Limit = 50, offset: Offset = 0):
    with app.db.transaction() as db:
        return page(db, "SELECT * FROM slots ORDER BY id", (), limit, offset)


@router.post("/regular-slots", status_code=201)
def add_slot(body: SlotInput, app: App, user: Admin):
    data = slot_payload(body)
    with app.db.transaction() as db:
        db.execute("SELECT pg_advisory_xact_lock(60510004)")
        require_unique_slot(db, body, data)
        row = db.execute(
            "INSERT INTO slots VALUES (%s,%s) RETURNING *", (body.slot_id, document(data))
        ).fetchone()
        audit(db, user.subject, app.clock(), body.slot_id, "SLOT_CREATED", {"reason": "Penambahan data induk."})
        return row


@router.get("/roan/tasks")
def tasks(app: App, user: User, limit: Limit = 50, offset: Offset = 0):
    with app.db.transaction() as db:
        return page(db, "SELECT * FROM tasks ORDER BY id", (), limit, offset)


@router.post("/roan/tasks", status_code=201)
def add_task(body: CatalogInput, app: App, user: Admin):
    with app.db.transaction() as db:
        row = db.execute(
            "INSERT INTO tasks VALUES (%s,%s) RETURNING *",
            (body.tugas_id, document(body.model_dump(mode="json"))),
        ).fetchone()
        audit(db, user.subject, app.clock(), body.tugas_id, "TASK_CREATED", {"reason": "Penambahan data induk."})
        return row


def validate_complex(body):
    if body.id in COMPLEX_GROUP and COMPLEX_GROUP[body.id] != body.duty_group:
        raise APIError(409, "COMPLEX_GROUP", "Kompleks kanonis harus tetap berada di kelompok AB atau DS sesuai pemetaan Ndalem.")


def validate_semester_dates(body):
    if body.starts.weekday() != 0 or not 7 <= (body.ends - body.starts).days + 1 <= 420:
        raise APIError(422, "SEMESTER_DATES", "Semester mulai Senin dan mencakup 1 hingga 60 minggu.")


def slot_payload(body):
    if (
        (body.kelompok_piket == "AB") != (body.lokasi == "Ndalem Ibu")
        or body.jam.tzinfo
        or (body.shift, body.jam.isoformat()) not in {("Pagi", "07:00:00"), ("Sore", "16:00:00")}
    ):
        raise APIError(422, "SLOT_RULE", "Gunakan Ndalem Ibu untuk AB, Ndalem Umi untuk DS, serta Pagi 07.00 atau Sore 16.00 WIB.")
    return body.model_dump(mode="json", exclude={"reason"}) | {
        "jam": body.jam.isoformat(timespec="minutes"), "kapasitas_komitmen": 5,
    }


def require_unique_slot(db, body, data, exclude=None):
    if db.execute(
        """SELECT 1 FROM slots WHERE (%s::text IS NULL OR id<>%s)
           AND payload->>'hari'=%s AND payload->>'lokasi'=%s
           AND (payload->>'shift'=%s OR left(payload->>'jam',5)=%s) LIMIT 1""",
        (exclude, exclude, body.hari, body.lokasi, body.shift, data["jam"]),
    ).fetchone():
        raise APIError(409, "SLOT_EXISTS", "Kombinasi hari, lokasi, dan shift sudah tersedia.")


def require_preparation(row, now):
    if row["active"] or lifecycle(row, now) != "PREPARATION":
        raise APIError(409, "SEMESTER_READ_ONLY", "Hanya semester persiapan yang belum aktif dan belum digunakan yang dapat diubah atau dihapus.")


def unused_record(db, table, record_id, now):
    if table == "slots":
        db.execute("SELECT pg_advisory_xact_lock(60510004)")
    lock_master_data(db)
    row = db.execute(sql.SQL("SELECT * FROM {} WHERE id=%s").format(sql.Identifier(table)), (record_id,)).fetchone()
    if row is None:
        raise APIError(404, "MASTER_NOT_FOUND", "Data induk tidak ditemukan.")
    if table == "semesters":
        require_preparation(row, now)
    require_unused(db, table, record_id)
    return row


def remove_master(table, kind, record_id, body, app, user):
    with app.db.transaction() as db:
        now = app.clock()
        original = unused_record(db, table, record_id, now)
        db.execute(sql.SQL("DELETE FROM {} WHERE id=%s").format(sql.Identifier(table)), (record_id,))
        audit(db, user.subject, now, record_id, f"{kind}_DELETED", {"reason": body.reason, "before": original})
        return {"id": record_id, "deleted": True}


@router.delete("/students/{student_id}")
def delete_student(student_id: str, body: MasterChange, app: App, user: Admin):
    return remove_master("students", "STUDENT", student_id, body, app, user)


@router.patch("/semesters/{semester_id}")
def edit_semester(semester_id: str, body: SemesterEdit, app: App, user: Admin):
    validate_semester_dates(body)
    with app.db.transaction() as db:
        now = app.clock()
        original = unused_record(db, "semesters", semester_id, now)
        if body.ends < now.astimezone(WIB).date():
            raise APIError(409, "SEMESTER_ENDED", "Semester persiapan tidak dapat diubah menjadi periode yang sudah berakhir.")
        row = db.execute("UPDATE semesters SET id=%s,starts=%s,ends=%s WHERE id=%s RETURNING *",
                         (body.id, body.starts, body.ends, semester_id)).fetchone()
        audit(db, user.subject, now, semester_id, "SEMESTER_EDITED",
              {"reason": body.reason, "before": original, "after": row})
        return row | {"status": lifecycle(row, now)}


@router.delete("/semesters/{semester_id}")
def delete_semester(semester_id: str, body: MasterChange, app: App, user: Admin):
    return remove_master("semesters", "SEMESTER", semester_id, body, app, user)


@router.patch("/complexes/{complex_id}")
def edit_complex(complex_id: str, body: ComplexEdit, app: App, user: Admin):
    validate_complex(body)
    with app.db.transaction() as db:
        now = app.clock()
        original = unused_record(db, "complexes", complex_id, now)
        row = db.execute("UPDATE complexes SET id=%s,duty_group=%s WHERE id=%s RETURNING *",
                         (body.id, body.duty_group, complex_id)).fetchone()
        audit(db, user.subject, now, complex_id, "COMPLEX_EDITED",
              {"reason": body.reason, "before": original, "after": row})
        return row


@router.delete("/complexes/{complex_id}")
def delete_complex(complex_id: str, body: MasterChange, app: App, user: Admin):
    return remove_master("complexes", "COMPLEX", complex_id, body, app, user)


@router.patch("/regular-slots/{slot_id}")
def edit_slot(slot_id: str, body: SlotEdit, app: App, user: Admin):
    data = slot_payload(body)
    with app.db.transaction() as db:
        now = app.clock()
        original = unused_record(db, "slots", slot_id, now)
        require_unique_slot(db, body, data, slot_id)
        payload = original["payload"] | data | {
            "kapasitas_komitmen": original["payload"].get("kapasitas_komitmen", 5),
        }
        row = db.execute("UPDATE slots SET id=%s,payload=%s WHERE id=%s RETURNING *",
                         (body.slot_id, document(payload), slot_id)).fetchone()
        audit(db, user.subject, now, slot_id, "SLOT_EDITED",
              {"reason": body.reason, "before": original, "after": row})
        return row


@router.delete("/regular-slots/{slot_id}")
def delete_slot(slot_id: str, body: MasterChange, app: App, user: Admin):
    return remove_master("slots", "SLOT", slot_id, body, app, user)


@router.patch("/roan/tasks/{task_id}")
def edit_task(task_id: str, body: CatalogEdit, app: App, user: Admin):
    with app.db.transaction() as db:
        now = app.clock()
        original = unused_record(db, "tasks", task_id, now)
        payload = original["payload"] | body.model_dump(mode="json", exclude={"reason"})
        row = db.execute("UPDATE tasks SET id=%s,payload=%s WHERE id=%s RETURNING *",
                         (body.tugas_id, document(payload), task_id)).fetchone()
        audit(db, user.subject, now, task_id, "TASK_EDITED",
              {"reason": body.reason, "before": original, "after": row})
        return row


@router.delete("/roan/tasks/{task_id}")
def delete_task(task_id: str, body: MasterChange, app: App, user: Admin):
    return remove_master("tasks", "TASK", task_id, body, app, user)


def ensure_preparable(semester, now):
    if lifecycle(semester, now) in {"ENDED", "ARCHIVED"}:
        raise APIError(409, "SEMESTER_ARCHIVED", "Semester berakhir atau sudah diarsipkan.")


def effective_date(semester, now):
    ensure_preparable(semester, now)
    today = now.astimezone(WIB).date()
    date = max(semester["starts"], today + timedelta(days=7 - today.weekday()))
    if date + timedelta(days=6) > semester["ends"]:
        raise APIError(409, "SEMESTER_ENDING", "Tidak ada minggu efektif tersisa.")
    return date


def window_open(semester, now):
    try:
        effective_date(semester, now)
    except APIError:
        return False
    return (
        semester["commitment_open"]
        and (semester["commitment_opens_at"] is None or semester["commitment_opens_at"] <= now)
        and (semester["commitment_closes_at"] is None or now < semester["commitment_closes_at"])
    )


@router.post("/semesters/{semester_id}/archive")
def archive_semester(semester_id: str, body: Review, app: App, user: Admin):
    with app.db.transaction() as db:
        now = app.clock()
        term = semester_row(db, semester_id, write=True)
        if lifecycle(term, now) != "ENDED" or not body.approve:
            raise APIError(409, "SEMESTER_NOT_ENDED", "Konfirmasi arsip setelah semester berakhir.")
        row = db.execute(
            """UPDATE semesters SET active=false,commitment_open=false,archived_at=%s
               WHERE id=%s RETURNING *""",
            (now, semester_id),
        ).fetchone()
        audit(db, user.subject, now, semester_id, "SEMESTER_ARCHIVED", {"reason": body.reason})
        return row | {"status": "ARCHIVED"}


@router.put("/semesters/{semester_id}/commitment-period")
def period(semester_id: str, body: PeriodInput, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id, write=True)
        now = app.clock()
        ensure_preparable(term, now)
        if body.open:
            effective_date(term, now)
        if body.opens_at and body.closes_at and body.opens_at >= body.closes_at:
            raise APIError(422, "COMMITMENT_PERIOD_INVALID", "Tanggal buka harus mendahului penutupan.")
        row = db.execute(
            """UPDATE semesters SET commitment_open=%s,commitment_opens_at=%s,commitment_closes_at=%s
               WHERE id=%s RETURNING id,commitment_open,commitment_opens_at,commitment_closes_at""",
            (body.open, body.opens_at, body.closes_at, semester_id),
        ).fetchone()
        audit(db, user.subject, now, semester_id, "COMMITMENT_PERIOD_CHANGED", body.model_dump())
        return row


def membership_group(db, semester_id, student_id):
    row = db.execute(
        """SELECT c.duty_group FROM memberships m JOIN students s ON s.id=m.student_id
           JOIN complexes c ON c.id=s.complex_id
           WHERE m.semester_id=%s AND m.student_id=%s AND m.active AND s.active""",
        (semester_id, student_id),
    ).fetchone()
    if not row:
        raise APIError(403, "MEMBERSHIP_REQUIRED", "Keanggotaan semester aktif diperlukan.")
    return row["duty_group"]


def matrix_slots(db, semester_id, group):
    return db.execute(
        """SELECT t.id,t.payload,coalesce(setting.enrollment_open,true) AS enrollment_open,
                 coalesce(setting.operational_active,true) AS operational_active,setting.capacity AS override_capacity,
                 commitment_capacity(%s,t.id) AS capacity,count(k.id)::int AS occupied,
                 commitment_capacity(%s,t.id)-count(k.id)::int AS remaining,
                 coalesce(jsonb_agg(coalesce(s.display_name,s.id) ORDER BY coalesce(s.display_name,s.id))
                     FILTER (WHERE k.id IS NOT NULL), '[]') AS members
           FROM slots t LEFT JOIN semester_slot_settings setting ON setting.slot_id=t.id AND setting.semester_id=%s
           LEFT JOIN commitments k ON k.slot_id=t.id AND k.semester_id=%s AND k.status='APPROVED'
           LEFT JOIN students s ON s.id=k.student_id
           WHERE t.payload->>'kelompok_piket'=%s
           GROUP BY t.id,setting.capacity,setting.enrollment_open,setting.operational_active ORDER BY t.id""",
        (semester_id, semester_id, semester_id, semester_id, group),
    ).fetchall()


def student_matrix_slots(db, semester_id, group, boundary):
    slots = matrix_slots(db, semester_id, group)
    slot_ids = [slot["id"] for slot in slots]
    peaks = {row["slot_id"]: row["occupied"] for row in db.execute(
        """SELECT slot_id,max(occupied)::int AS occupied FROM commitment_occupancy(%s,%s,%s)
           GROUP BY slot_id""", (semester_id, slot_ids, boundary)
    )}
    members = {row["slot_id"]: row["members"] for row in db.execute(
        """SELECT k.slot_id,array_agg(coalesce(s.display_name,s.id) ORDER BY coalesce(s.display_name,s.id)) AS members
           FROM commitment_intervals(%s) k JOIN students s ON s.id=k.student_id
           WHERE k.slot_id=ANY(%s) AND k.span @> %s::date GROUP BY k.slot_id""",
        (semester_id, slot_ids, boundary),
    )}
    for slot in slots:
        slot["members"] = members.get(slot["id"], [])
        slot["occupied"] = len(slot["members"])
        slot["remaining"] = max(0, slot["capacity"] - peaks.get(slot["id"], 0))
    return slots


@router.get("/semesters/{semester_id}/commitments/eligible")
def eligible_slots(semester_id: str, app: App, user: Student):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id)
        group = membership_group(db, semester_id, user.student_id)
        now = app.clock()
        try:
            date = effective_date(term, now)
        except APIError:
            date = None
        return {"open": bool(date and window_open(term, now)), "effective_from": date, "group": group,
                "status": lifecycle(term, now),
                "items": student_matrix_slots(db, semester_id, group, date or now.astimezone(WIB).date())}


@router.get("/semesters/{semester_id}/commitments/matrix")
def admin_matrix(semester_id: str, group: Group, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id)
        capacity = db.execute(
            "SELECT capacity FROM semester_group_capacity WHERE semester_id=%s AND duty_group=%s",
            (semester_id, group),
        ).fetchone()
        roster = db.execute(
            """SELECT s.id,coalesce(s.display_name,s.id) AS display_name,s.complex_id,k.slot_id
               FROM memberships m JOIN students s ON s.id=m.student_id
               JOIN complexes c ON c.id=s.complex_id LEFT JOIN commitments k
                 ON k.student_id=s.id AND k.semester_id=m.semester_id AND k.status='APPROVED'
               WHERE m.semester_id=%s AND m.active AND s.active AND c.duty_group=%s
               ORDER BY coalesce(s.display_name,s.id),s.id""", (semester_id, group),
        ).fetchall()
        return {"group": group, "default_capacity": capacity["capacity"] if capacity else (5 if group == "AB" else 4),
                "status": lifecycle(term, app.clock()), "open": window_open(term, app.clock()),
                "items": matrix_slots(db, semester_id, group), "roster": roster}


@router.get("/semesters/{semester_id}/commitments/me")
def my_commitments(semester_id: str, app: App, user: Student):
    with app.db.transaction() as db:
        today = app.clock().astimezone(WIB).date()
        return db.execute(
            """SELECT c.id,c.slot_id,c.status,c.reason,c.effective_from,c.effective_until,c.submitted_at,c.reviewed_at,
                      (c.reviewed_by IS NOT NULL AND starts_with(coalesce(c.reason,''),%s)) AS admin_assigned,
                      coalesce(k.span @> %s::date,false) AS is_current,
                      coalesce(c.status='APPROVED' AND lower(k.span)>%s::date,false) AS is_scheduled,
                      CASE WHEN c.status='SUPERSEDED' THEN upper(k.span)-1 END AS current_until,
                      s.payload AS slot
               FROM commitments c JOIN slots s ON s.id=c.slot_id
               LEFT JOIN commitment_intervals(%s) k ON k.commitment_id=c.id AND k.student_id=c.student_id
               WHERE c.semester_id=%s AND c.student_id=%s
               ORDER BY c.submitted_at DESC,c.id DESC""",
            (ADMIN_PLACEMENT, today, today, semester_id, semester_id, user.student_id),
        ).fetchall()


@router.get("/semesters/{semester_id}/commitments")
def commitment_list(semester_id: str, app: App, user: Admin, limit: Limit = 50, offset: Offset = 0):
    with app.db.transaction() as db:
        semester_row(db, semester_id)
        result = page(db, """SELECT *, (reviewed_by IS NOT NULL AND starts_with(coalesce(reason,''),%s)) AS admin_assigned
                              FROM commitments WHERE semester_id=%s ORDER BY submitted_at DESC,id""",
                      (ADMIN_PLACEMENT, semester_id), limit, offset)
        result["distribution"] = db.execute(
            """SELECT slot_id,count(*) AS approved FROM commitments
               WHERE semester_id=%s AND status='APPROVED' GROUP BY slot_id ORDER BY slot_id""",
            (semester_id,),
        ).fetchall()
        return result


def change_commitment(db, term, student_id, slot_id, actor, now, reason, *, allow_replace, admin, pending_id=None, recheck=True):
    semester_id = term["id"]
    date = effective_date(term, now)
    group = membership_group(db, semester_id, student_id)
    previous = db.execute(
        "SELECT * FROM commitments WHERE semester_id=%s AND student_id=%s AND status='APPROVED'",
        (semester_id, student_id),
    ).fetchone()
    if pending_id is None and previous and previous["slot_id"] == slot_id:
        return previous
    if previous and not allow_replace:
        raise APIError(409, "CONFIRM_REPLACEMENT", "Konfirmasi perubahan atas komitmen sebelumnya.")
    if not slot_id and not previous:
        raise APIError(404, "COMMITMENT_NOT_FOUND", "Komitmen tidak ditemukan.")
    if slot_id:
        candidate = next((r for r in matrix_slots(db, semester_id, group) if r["id"] == slot_id), None)
        if candidate is None:
            raise APIError(422, "SLOT_NOT_ELIGIBLE", "Slot di luar kelompok piket atau keanggotaan.")
        if not admin and not candidate["enrollment_open"]:
            raise APIError(409, "SLOT_CLOSED", "Pendaftaran slot ditutup.")
    if db.execute(
        """SELECT 1 FROM schedules WHERE semester_id=%s AND kind='REGULER' AND published
           AND week >= %s LIMIT 1""",
        (semester_id, (date - term["starts"]).days // 7 + 1),
    ).fetchone():
        raise APIError(409, "SCHEDULE_PUBLISHED", "Selesaikan benturan jadwal terbit melalui alur revisi.")
    if previous:
        prior_still_effective = previous["effective_from"] < date
        db.execute(
            "UPDATE commitments SET status=%s,effective_until=%s WHERE id=%s",
            ("SUPERSEDED" if prior_still_effective else "REVOKED",
             date - timedelta(days=1) if prior_still_effective else None, previous["id"]),
        )
    try:
        if not slot_id:
            result = db.execute("SELECT * FROM commitments WHERE id=%s", (previous["id"],)).fetchone()
        elif pending_id:
            result = db.execute(
                """UPDATE commitments SET status='APPROVED',reviewed_at=%s,reviewed_by=%s,reason=%s,effective_from=%s
                   WHERE id=%s RETURNING *""", (now, actor, reason, date, pending_id),
            ).fetchone()
        else:
            result = db.execute(
                """INSERT INTO commitments(id,semester_id,student_id,slot_id,status,submitted_at,
                       reviewed_at,reviewed_by,reason,effective_from)
                   VALUES (%s,%s,%s,%s,'APPROVED',%s,%s,%s,%s,%s) RETURNING *""",
                (uuid4().hex, semester_id, student_id, slot_id, now, now, actor if admin else None, reason, date),
            ).fetchone()
    except CheckViolation as exc:
        if exc.diag.constraint_name != "commitment_temporal_capacity":
            raise
        raise APIError(409, "SLOT_FULL",
                       "Kapasitas slot tidak mencukupi pada periode efektif. Periksa perpindahan yang sudah dijadwalkan.") from None
    if recheck:
        recheck_weeks(db, semester_id, date)
    audit(db, actor, now, result["id"], "COMMITMENT_CHANGED",
          {"semester_id": semester_id, "student_id": student_id, "previous_slot": previous["slot_id"] if previous else None,
           "new_slot": slot_id, "effective_from": date, "reason": reason})
    return result


@router.post("/semesters/{semester_id}/commitments", status_code=201)
def submit_commitment(semester_id: str, body: ChooseSlot, app: App, user: Student):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id, write=True)
        now = app.clock()
        effective_date(term, now)
        if not window_open(term, now):
            raise APIError(409, "COMMITMENT_CLOSED", "Periode pemilihan sedang ditutup.")
        return change_commitment(db, term, user.student_id, body.slot_id, user.subject, now,
                                 "Konfirmasi langsung santri", allow_replace=body.replace, admin=False)


@router.post("/semesters/{semester_id}/commitments/{commitment_id}/cancel")
def cancel_student_commitment(semester_id: str, commitment_id: str, app: App, user: Student):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id, write=True)
        now = app.clock()
        date = effective_date(term, now)
        if not window_open(term, now):
            raise APIError(409, "COMMITMENT_CLOSED", "Periode pemilihan sedang ditutup. Hubungi Pengurus.")
        row = db.execute(
            """SELECT c.status, EXISTS (
                   SELECT 1 FROM commitment_intervals(%s) k
                   WHERE k.commitment_id=c.id AND k.student_id=c.student_id AND upper(k.span)>%s
               ) AS can_cancel
               FROM commitments c WHERE c.id=%s AND c.semester_id=%s AND c.student_id=%s""",
            (semester_id, now.astimezone(WIB).date(), commitment_id, semester_id, user.student_id),
        ).fetchone()
        if row is None:
            raise APIError(404, "COMMITMENT_NOT_FOUND", "Komitmen tidak ditemukan.")
        if row["status"] != "APPROVED" or not row["can_cancel"]:
            raise APIError(409, "COMMITMENT_CHANGED", "Komitmen sudah berubah atau dibatalkan. Muat ulang halaman.")
        try:
            saved = change_commitment(db, term, user.student_id, None, user.subject, now,
                                      "Pembatalan langsung oleh santri", allow_replace=True, admin=False)
        except APIError as exc:
            if exc.code == "SCHEDULE_PUBLISHED":
                raise APIError(409, exc.code,
                               "Komitmen tidak dapat dibatalkan karena jadwal sudah terbit. Hubungi Pengurus untuk penyesuaian.") from None
            raise
        return saved | {"cancellation_effective_from": date}


@router.put("/semesters/{semester_id}/commitments/manual")
def manual_commitment(semester_id: str, body: ManualCommitment, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id, write=True)
        return change_commitment(db, term, body.student_id, body.slot_id, user.subject, app.clock(),
                                 body.reason, allow_replace=True, admin=True)


@router.get("/semesters/{semester_id}/commitments/bulk/options")
def bulk_commitment_options(semester_id: str, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id)
        now = app.clock()
        try:
            date = effective_date(term, now)
        except APIError:
            date = None
        roster = db.execute(
            """SELECT s.id,coalesce(s.display_name,s.id) AS display_name,s.complex_id,c.duty_group,
                      EXISTS (SELECT 1 FROM commitment_intervals(%s) k WHERE k.student_id=s.id
                         AND k.span @> %s::date) AS assigned
               FROM memberships m JOIN students s ON s.id=m.student_id JOIN complexes c ON c.id=s.complex_id
               WHERE m.semester_id=%s AND m.active AND s.active ORDER BY s.id""",
            (semester_id, date or min(term["ends"], now.astimezone(WIB).date()), semester_id),
        ).fetchall()
        return {"status": lifecycle(term, now), "effective_from": date, "roster": roster,
                "slots": db.execute("SELECT id,payload FROM slots ORDER BY id").fetchall(),
                "sources": [row["id"] for row in db.execute(
                    "SELECT id FROM semesters WHERE starts<%s ORDER BY starts DESC,id", (term["starts"],)
                )]}


@router.post("/semesters/{semester_id}/commitments/bulk/preview")
def preview_commitment_batch(semester_id: str, body: CommitmentBatch, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id)
        now = app.clock()
        return plan_commitments(db, term, effective_date(term, now), now.astimezone(WIB).date(), body)


@router.post("/semesters/{semester_id}/commitments/bulk")
def apply_commitment_batch(semester_id: str, body: ConfirmCommitmentBatch, app: App, user: Admin):
    with app.db.transaction() as db:
        if body.source_semester_id:
            db.execute("SELECT id FROM semesters WHERE id=ANY(%s) ORDER BY id FOR UPDATE",
                       ([semester_id, body.source_semester_id],)).fetchall()
        term = semester_row(db, semester_id, write=True)
        now = app.clock()
        date = effective_date(term, now)
        plan = plan_commitments(db, term, date, now.astimezone(WIB).date(), body)
        if plan["conflicts"]:
            raise APIError(409, "COMMITMENT_BATCH_CONFLICT", "Selesaikan konflik sebelum menyimpan penempatan.", plan)
        if plan["preview_token"] != body.preview_token:
            raise APIError(409, "COMMITMENT_PREVIEW_CHANGED", "Data sudah berubah. Buat pratinjau baru.", plan)
        reason = ADMIN_PLACEMENT + body.reason
        if plan["source"]:
            reason += f" (Sumber: {plan['source']})"
        for row in plan["rows"]:
            if row["state"] == "proposed":
                change_commitment(db, term, row["student_id"], row["slot_id"], user.subject, now,
                                  reason, allow_replace=False, admin=True, recheck=False)
        if plan["proposed"]:
            recheck_weeks(db, semester_id, date)
        return plan | {"added": plan["proposed"]}


@router.post("/semesters/{semester_id}/commitments/{commitment_id}/review")
def review_commitment(semester_id: str, commitment_id: str, body: Review, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id, write=True)
        if term["archived_at"]:
            raise APIError(409, "SEMESTER_ARCHIVED", "Semester sudah diarsipkan.")
        row = db.execute("SELECT * FROM commitments WHERE semester_id=%s AND id=%s",
                         (semester_id, commitment_id)).fetchone()
        if row is None:
            raise APIError(404, "COMMITMENT_NOT_FOUND", "Komitmen tidak ditemukan.")
        if row["status"] != "PENDING":
            raise APIError(409, "COMMITMENT_REVIEWED", "Komitmen telah ditinjau.")
        now = app.clock()
        if body.approve:
            return change_commitment(db, term, row["student_id"], row["slot_id"], user.subject, now,
                                     body.reason, allow_replace=True, admin=True, pending_id=commitment_id)
        result = db.execute(
            """UPDATE commitments SET status='REJECTED',reviewed_at=%s,reviewed_by=%s,reason=%s
               WHERE id=%s RETURNING *""", (now, user.subject, body.reason, commitment_id),
        ).fetchone()
        audit(db, user.subject, now, commitment_id, "LEGACY_COMMITMENT_REJECTED", {"reason": body.reason})
        return result


@router.put("/semesters/{semester_id}/commitments/capacity/{group}")
def configure_group(semester_id: str, group: Group, body: GroupCapacity, app: App, user: Admin):
    with app.db.transaction() as db:
        now = app.clock()
        ensure_preparable(semester_row(db, semester_id, write=True), now)
        slots = matrix_slots(db, semester_id, group)
        affected = [slot for slot in slots if slot["override_capacity"] is None]
        check_capacity(db, semester_id, now.astimezone(WIB).date(),
                       {slot["id"]: body.capacity for slot in affected})
        previous = db.execute(
            "SELECT capacity FROM semester_group_capacity WHERE semester_id=%s AND duty_group=%s",
            (semester_id, group),
        ).fetchone()
        db.execute(
            """INSERT INTO semester_group_capacity VALUES (%s,%s,%s)
               ON CONFLICT (semester_id,duty_group) DO UPDATE SET capacity=EXCLUDED.capacity""",
            (semester_id, group, body.capacity),
        )
        audit(db, user.subject, now, semester_id, "GROUP_CAPACITY_CHANGED",
              {"group": group, "previous_capacity": previous["capacity"] if previous else (5 if group == "AB" else 4),
               "capacity": body.capacity, "reason": body.reason})
        return {"group": group, "capacity": body.capacity}


@router.put("/semesters/{semester_id}/commitments/slots/{slot_id}")
def configure_slot(semester_id: str, slot_id: str, body: SlotSettings, app: App, user: Admin):
    with app.db.transaction() as db:
        now = app.clock()
        ensure_preparable(semester_row(db, semester_id, write=True), now)
        slot = db.execute(
            """SELECT t.payload->>'kelompok_piket' AS duty_group,
                   coalesce(d.capacity,CASE t.payload->>'kelompok_piket' WHEN 'AB' THEN 5 ELSE 4 END) AS default_capacity
               FROM slots t LEFT JOIN semester_group_capacity d ON d.semester_id=%s
                   AND d.duty_group=t.payload->>'kelompok_piket' WHERE t.id=%s""",
            (semester_id, slot_id),
        ).fetchone()
        if slot is None:
            raise APIError(404, "SLOT_NOT_FOUND", "Slot tidak ditemukan.")
        previous = next(r for r in matrix_slots(db, semester_id, slot["duty_group"]) if r["id"] == slot_id)
        capacity = body.capacity if body.capacity is not None else slot["default_capacity"]
        check_capacity(db, semester_id, now.astimezone(WIB).date(), {slot_id: capacity})
        row = db.execute(
            """INSERT INTO semester_slot_settings VALUES (%s,%s,%s,%s,%s)
               ON CONFLICT (semester_id,slot_id) DO UPDATE SET capacity=EXCLUDED.capacity,
               enrollment_open=EXCLUDED.enrollment_open,operational_active=EXCLUDED.operational_active
               RETURNING *""",
            (semester_id, slot_id, body.capacity, body.enrollment_open, body.operational_active),
        ).fetchone()
        if body.operational_active != previous["operational_active"]:
            recheck_weeks(db, semester_id, now.astimezone(WIB).date())
        audit(db, user.subject, now, semester_id, "SLOT_SETTINGS_CHANGED",
              {"slot_id": slot_id, "previous_capacity": previous["capacity"], "capacity": capacity,
               "enrollment_open": body.enrollment_open, "operational_active": body.operational_active,
               "reason": body.reason})
        return row


@router.get("/semesters/{semester_id}/placement-requests")
def list_placement(semester_id: str, app: App, user: User, limit: Limit = 30, offset: Offset = 0):
    with app.db.transaction() as db:
        semester_row(db, semester_id)
        if user.student_id:
            membership_group(db, semester_id, user.student_id)
        return page(db, """SELECT p.id,p.semester_id,p.student_id,p.preferred_days,p.preferred_shifts,p.explanation,p.status,p.submitted_at,p.handled_at,p.resolution_note,coalesce(s.display_name,s.id) AS display_name FROM placement_requests p
                           JOIN students s ON s.id=p.student_id WHERE p.semester_id=%s
                           AND (%s::text IS NULL OR p.student_id=%s) ORDER BY p.submitted_at DESC,p.id""",
                    (semester_id, user.student_id, user.student_id), limit, offset)


@router.post("/semesters/{semester_id}/placement-requests", status_code=201)
def request_placement(semester_id: str, body: PlacementInput, app: App, user: Student):
    with app.db.transaction() as db:
        now = app.clock()
        term = semester_row(db, semester_id, write=True)
        effective_date(term, now)
        membership_group(db, semester_id, user.student_id)
        existing = db.execute(
            """SELECT * FROM placement_requests WHERE semester_id=%s AND student_id=%s
               AND status IN ('PENDING','IN_PROGRESS')""", (semester_id, user.student_id),
        ).fetchone()
        if existing:
            raise APIError(409, "PLACEMENT_ALREADY_OPEN", "Pengajuan bantuan sebelumnya masih terbuka.")
        row = db.execute(
            """INSERT INTO placement_requests(id,semester_id,student_id,preferred_days,preferred_shifts,
               explanation,submitted_at) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (uuid4(), semester_id, user.student_id, list(dict.fromkeys(body.preferred_days)),
             list(dict.fromkeys(body.preferred_shifts)), body.explanation, now),
        ).fetchone()
        audit(db, user.subject, now, row["id"], "PLACEMENT_REQUESTED", {"semester_id": semester_id})
        return row


@router.patch("/semesters/{semester_id}/placement-requests/{request_id}")
def handle_placement(semester_id: str, request_id: UUID, body: PlacementDecision, app: App, user: Admin):
    with app.db.transaction() as db:
        now = app.clock()
        term = semester_row(db, semester_id, write=True)
        if term["archived_at"]:
            raise APIError(409, "SEMESTER_ARCHIVED", "Semester sudah diarsipkan.")
        row = db.execute(
            """UPDATE placement_requests SET status=%s,handled_at=%s,handled_by=%s,resolution_note=%s
               WHERE id=%s AND semester_id=%s AND status IN ('PENDING','IN_PROGRESS') RETURNING *""",
            (body.status, now, user.subject, body.reason, request_id, semester_id),
        ).fetchone()
        if not row:
            raise APIError(409, "PLACEMENT_UNAVAILABLE", "Pengajuan bantuan sudah selesai atau tidak ditemukan.")
        audit(db, user.subject, now, request_id, "PLACEMENT_REVIEWED",
              {"semester_id": semester_id, "student_id": row["student_id"], "status": body.status, "reason": body.reason})
        return row
