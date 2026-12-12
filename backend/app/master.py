from datetime import timedelta
from uuid import uuid4

from fastapi import APIRouter, Query

from scripts.dataset import COMPLEX_GROUP

from .common import Admin, App, Limit, Offset, Student, User, page
from .context import audit, semester_row
from .db import document
from .errors import APIError
from .schemas import (
    CatalogInput,
    ChooseSlot,
    ComplexInput,
    MembershipInput,
    PeriodInput,
    Review,
    SemesterInput,
    SlotInput,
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
            "SELECT * FROM students WHERE id ILIKE %s AND (%s::bool IS NULL OR active=%s) ORDER BY id",
            (f"%{q}%", active, active),
            limit,
            offset,
        )


@router.post("/students", status_code=201)
def add_student(body: StudentInput, app: App, user: Admin):
    with app.db.transaction() as db:
        row = db.execute(
            "INSERT INTO students(id,complex_id,active) VALUES (%s,%s,%s) RETURNING *",
            (body.id, body.complex_id, body.active),
        ).fetchone()
        audit(db, user.subject, app.clock(), body.id, "STUDENT_CREATED")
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
        db.execute("SELECT id FROM semesters WHERE active FOR UPDATE").fetchall()
        original = get_student(db, student_id)
        chosen = body.complex_id or original["complex_id"]
        active = original["active"] if body.active is None else body.active
        if (
            chosen != original["complex_id"]
            and db.execute(
                """
            SELECT 1 FROM memberships m JOIN semesters s ON s.id=m.semester_id
            WHERE m.student_id=%s AND s.active AND m.active
        """,
                (student_id,),
            ).fetchone()
        ):
            raise APIError(
                409, "MEMBERSHIP_ACTIVE", "Arsipkan keanggotaan aktif sebelum memindahkan kompleks."
            )
        row = db.execute(
            "UPDATE students SET complex_id=%s,active=%s WHERE id=%s RETURNING *",
            (chosen, active, student_id),
        ).fetchone()
        if not active:
            db.execute(
                """UPDATE commitments SET status='REVOKED' WHERE student_id=%s
                          AND status IN ('APPROVED','PENDING','SUPERSEDED')
                          AND semester_id IN (SELECT id FROM semesters WHERE active)""",
                (student_id,),
            )
        db.execute(
            """UPDATE semesters SET roster_version=roster_version+1 WHERE active AND id IN
                      (SELECT semester_id FROM memberships WHERE student_id=%s)""",
            (student_id,),
        )
        audit(db, user.subject, app.clock(), student_id, "STUDENT_EDITED")
        return row


@router.get("/complexes")
def complexes(app: App, user: User, limit: Limit = 50, offset: Offset = 0):
    with app.db.transaction() as db:
        return page(db, "SELECT * FROM complexes ORDER BY id", (), limit, offset)


@router.post("/complexes", status_code=201)
def add_complex(body: ComplexInput, app: App, user: Admin):
    if COMPLEX_GROUP.get(body.id) != body.duty_group:
        raise APIError(422, "COMPLEX_GROUP", "Kompleks dan kelompok harus mengikuti pemetaan Ndalem.")
    with app.db.transaction() as db:
        row = db.execute(
            "INSERT INTO complexes VALUES (%s,%s) RETURNING *", (body.id, body.duty_group)
        ).fetchone()
        audit(db, user.subject, app.clock(), body.id, "COMPLEX_CREATED")
        return row


@router.get("/semesters")
def semesters(app: App, user: User, limit: Limit = 50, offset: Offset = 0):
    clause = " WHERE active OR EXISTS(SELECT 1 FROM memberships m WHERE m.semester_id=semesters.id AND m.student_id=%s)"
    with app.db.transaction() as db:
        return page(
            db,
            "SELECT id,starts,ends,active,commitment_open,synthetic FROM semesters"
            + (clause if user.student_id else "")
            + " ORDER BY starts DESC,id",
            (user.student_id,) if user.student_id else (),
            limit,
            offset,
        )


@router.get("/semesters/active")
def active_semester(app: App, user: User):
    with app.db.transaction() as db:
        row = db.execute(
            "SELECT id,starts,ends,active,commitment_open,synthetic FROM semesters WHERE active"
        ).fetchone()
        if row is None:
            raise APIError(404, "SEMESTER_NOT_FOUND", "Belum ada semester aktif.")
        return row


@router.post("/semesters", status_code=201)
def add_semester(body: SemesterInput, app: App, user: Admin):
    if body.starts.weekday() != 0 or not 7 <= (body.ends - body.starts).days + 1 <= 420:
        raise APIError(422, "SEMESTER_DATES", "Semester mulai Senin dan mencakup hingga 60 minggu.")
    with app.db.transaction() as db:
        db.execute("SELECT pg_advisory_xact_lock(60510003)")
        if body.active:
            db.execute("UPDATE semesters SET active=false,commitment_open=false WHERE active")
        row = db.execute(
            "INSERT INTO semesters(id,starts,ends,active) VALUES (%s,%s,%s,%s) RETURNING *",
            (body.id, body.starts, body.ends, body.active),
        ).fetchone()
        audit(db, user.subject, app.clock(), body.id, "SEMESTER_CREATED")
        return row


@router.post("/semesters/{semester_id}/activate")
def activate_semester(semester_id: str, app: App, user: Admin):
    with app.db.transaction() as db:
        db.execute("SELECT pg_advisory_xact_lock(60510003)")
        semester_row(db, semester_id, write=True)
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
        semester_row(db, semester_id, write=True, active=True)
        row = db.execute(
            """INSERT INTO memberships VALUES (%s,%s,%s)
            ON CONFLICT (semester_id,student_id) DO UPDATE SET active=EXCLUDED.active RETURNING *""",
            (semester_id, body.student_id, body.active),
        ).fetchone()
        if not body.active:
            db.execute(
                """UPDATE commitments SET status='REVOKED'
                WHERE semester_id=%s AND student_id=%s AND status IN ('APPROVED','PENDING','SUPERSEDED')""",
                (semester_id, body.student_id),
            )
        db.execute("UPDATE semesters SET roster_version=roster_version+1 WHERE id=%s", (semester_id,))
        audit(
            db,
            user.subject,
            app.clock(),
            semester_id,
            "MEMBERSHIP_UPDATED",
            {"student_id": body.student_id},
        )
        return row


@router.get("/regular-slots")
def slots(app: App, user: User, limit: Limit = 50, offset: Offset = 0):
    with app.db.transaction() as db:
        return page(db, "SELECT * FROM slots ORDER BY id", (), limit, offset)


@router.post("/regular-slots", status_code=201)
def add_slot(body: SlotInput, app: App, user: Admin):
    if (
        (body.kelompok_piket == "AB") != (body.lokasi == "Ndalem Ibu")
        or body.jam.tzinfo
        or body.jam.second
        or body.jam.microsecond
    ):
        raise APIError(422, "SLOT_RULE", "Lokasi harus sesuai kelompok dan waktu memakai jam-menit WIB.")
    data = body.model_dump(mode="json") | {
        "jam": body.jam.isoformat(timespec="minutes"),
        "kapasitas_komitmen": 5,
    }
    with app.db.transaction() as db:
        row = db.execute(
            "INSERT INTO slots VALUES (%s,%s) RETURNING *", (body.slot_id, document(data))
        ).fetchone()
        audit(db, user.subject, app.clock(), body.slot_id, "SLOT_CREATED")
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
        audit(db, user.subject, app.clock(), body.tugas_id, "TASK_CREATED")
        return row


@router.put("/semesters/{semester_id}/commitment-period")
def period(semester_id: str, body: PeriodInput, app: App, user: Admin):
    with app.db.transaction() as db:
        semester_row(db, semester_id, write=True, active=True)
        row = db.execute(
            "UPDATE semesters SET commitment_open=%s WHERE id=%s RETURNING id,commitment_open",
            (body.open, semester_id),
        ).fetchone()
        audit(
            db, user.subject, app.clock(), semester_id, "COMMITMENT_PERIOD_CHANGED", {"open": body.open}
        )
        return row


def eligible(db, semester_id, student_id):
    return db.execute(
        """
        SELECT t.id,t.payload,5-count(k.id) AS remaining FROM slots t
        JOIN memberships m ON m.semester_id=%s AND m.student_id=%s AND m.active
        JOIN students s ON s.id=m.student_id AND s.active JOIN complexes c ON c.id=s.complex_id
        LEFT JOIN commitments k ON k.slot_id=t.id AND k.semester_id=m.semester_id AND k.status='APPROVED'
        WHERE c.duty_group=t.payload->>'kelompok_piket' GROUP BY t.id ORDER BY t.id
    """,
        (semester_id, student_id),
    ).fetchall()


@router.get("/semesters/{semester_id}/commitments/eligible")
def eligible_slots(semester_id: str, app: App, user: Student):
    with app.db.transaction() as db:
        semester = semester_row(db, semester_id, active=True)
        return {"open": semester["commitment_open"], "items": eligible(db, semester_id, user.student_id)}


@router.get("/semesters/{semester_id}/commitments/me")
def my_commitments(semester_id: str, app: App, user: Student):
    with app.db.transaction() as db:
        return db.execute(
            """SELECT id,slot_id,status,reason,effective_from,submitted_at,reviewed_at
          FROM commitments WHERE semester_id=%s AND student_id=%s AND status IN ('APPROVED','PENDING')
          ORDER BY submitted_at DESC""",
            (semester_id, user.student_id),
        ).fetchall()


@router.get("/semesters/{semester_id}/commitments")
def commitment_list(semester_id: str, app: App, user: Admin, limit: Limit = 50, offset: Offset = 0):
    with app.db.transaction() as db:
        result = page(
            db,
            "SELECT * FROM commitments WHERE semester_id=%s ORDER BY submitted_at DESC,id",
            (semester_id,),
            limit,
            offset,
        )
        result["distribution"] = db.execute(
            """SELECT slot_id,count(*) AS approved FROM commitments
            WHERE semester_id=%s AND status='APPROVED' GROUP BY slot_id ORDER BY slot_id""",
            (semester_id,),
        ).fetchall()
        return result


@router.post("/semesters/{semester_id}/commitments", status_code=201)
def submit_commitment(semester_id: str, body: ChooseSlot, app: App, user: Student):
    with app.db.transaction() as db:
        semester = semester_row(db, semester_id, write=True, active=True)
        if not semester["commitment_open"]:
            raise APIError(409, "COMMITMENT_CLOSED", "Periode pemilihan sedang ditutup.")
        candidate = next(
            (r for r in eligible(db, semester_id, user.student_id) if r["id"] == body.slot_id), None
        )
        if candidate is None:
            raise APIError(422, "SLOT_NOT_ELIGIBLE", "Slot di luar kelompok piket atau keanggotaan.")
        if candidate["remaining"] <= 0:
            raise APIError(409, "SLOT_FULL", "Kapasitas komitmen slot sudah penuh.")
        now = app.clock()
        row = db.execute(
            """INSERT INTO commitments(id,semester_id,student_id,slot_id,status,submitted_at)
               VALUES (%s,%s,%s,%s,'PENDING',%s) RETURNING *""",
            (uuid4().hex, semester_id, user.student_id, body.slot_id, now),
        ).fetchone()
        audit(db, user.subject, now, row["id"], "COMMITMENT_SUBMITTED")
        return row


@router.post("/semesters/{semester_id}/commitments/{commitment_id}/review")
def review_commitment(semester_id: str, commitment_id: str, body: Review, app: App, user: Admin):
    with app.db.transaction() as db:
        semester = semester_row(db, semester_id, write=True, active=True)
        row = db.execute(
            "SELECT * FROM commitments WHERE semester_id=%s AND id=%s", (semester_id, commitment_id)
        ).fetchone()
        if row is None:
            raise APIError(404, "COMMITMENT_NOT_FOUND", "Komitmen tidak ditemukan.")
        if row["status"] != "PENDING":
            raise APIError(409, "COMMITMENT_REVIEWED", "Komitmen telah ditinjau.")
        now = app.clock()
        effective = None
        if body.approve:
            candidate = next(
                (r for r in eligible(db, semester_id, row["student_id"]) if r["id"] == row["slot_id"]),
                None,
            )
            if candidate is None or candidate["remaining"] <= 0:
                raise APIError(
                    409, "SLOT_UNAVAILABLE", "Slot penuh atau santri tidak lagi memenuhi syarat."
                )
            effective = max(semester["starts"], now.date() + timedelta(days=7 - now.weekday()))
            if effective + timedelta(days=6) > semester["ends"]:
                raise APIError(409, "SEMESTER_ENDING", "Tidak ada minggu efektif tersisa.")
            db.execute(
                """UPDATE commitments SET status='SUPERSEDED' WHERE semester_id=%s AND student_id=%s
                          AND status='APPROVED'""",
                (semester_id, row["student_id"]),
            )
            db.execute(
                "UPDATE semesters SET roster_version=roster_version+1 WHERE id=%s", (semester_id,)
            )
        result = db.execute(
            """UPDATE commitments SET status=%s,reviewed_at=%s,reviewed_by=%s,reason=%s,
                effective_from=%s WHERE id=%s RETURNING *""",
            (
                "APPROVED" if body.approve else "REJECTED",
                now,
                user.subject,
                body.reason,
                effective,
                commitment_id,
            ),
        ).fetchone()
        audit(db, user.subject, now, commitment_id, "COMMITMENT_REVIEWED", {"approved": body.approve})
        return result
