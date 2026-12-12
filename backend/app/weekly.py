from fastapi import APIRouter

from piketopt.rescheduling.models import REGULAR, ROAN

from .common import Admin, App
from .context import audit, context, monday_for, semester_row
from .errors import APIError
from .optimizer import diagnostics
from .schemas import PresenceInput, RoanWeeklyInput, WeeklyInput, WeekNumber
from .workflow import pending_regular

router = APIRouter(prefix="/semesters/{semester_id}/weeks", tags=["Input mingguan"])


def unique(items, key):
    result = {key(item): item for item in items}
    if len(result) != len(items):
        raise APIError(422, "DUPLICATE_INPUT", "Ada baris input dengan identitas ganda.")
    return result


def validate_catalog(templates, rows, merges, *, existing=()):
    task_rows = unique(rows, lambda r: r.task_id)
    mapping = unique(merges, lambda r: r.source)
    if set(task_rows) - templates.keys() or set(existing) - task_rows.keys():
        raise APIError(
            422,
            "TASK_REFERENCE",
            "Katalog berisi tugas tidak dikenal atau menghapus tugas aktif sebelumnya.",
        )
    if any((r.capacity > 0) != (r.status == "AKTIF") for r in rows):
        raise APIError(422, "TASK_CAPACITY", "Kapasitas positif hanya untuk tugas aktif.")
    essential = {key for key, row in templates.items() if row["prioritas_pekerjaan"] == "UTAMA"}
    if any(key not in task_rows or task_rows[key].status != "AKTIF" for key in essential):
        raise APIError(422, "ESSENTIAL_TASK", "Tugas utama wajib tetap aktif.")
    if set(mapping) != {r.task_id for r in rows if r.status == "DIGABUNG"} or any(
        r.source == r.target or r.target not in task_rows or task_rows[r.target].status != "AKTIF"
        for r in merges
    ):
        raise APIError(
            422, "INVALID_MERGE", "Setiap sumber gabung perlu tujuan aktif dan keputusan pengurus."
        )
    return task_rows, mapping


def templates(db):
    return {r["id"]: r["payload"] for r in db.execute("SELECT * FROM tasks")}


def write_roan(db, args, body):
    for table in ("merges", "weekly_tasks", "roan_participants"):
        db.execute(f"DELETE FROM {table} WHERE semester_id=%s AND week=%s", args)
    with db.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO roan_participants VALUES (%s,%s,%s,%s)",
            [(*args, r.student_id, r.status) for r in body.participants],
        )
        cursor.executemany(
            "INSERT INTO weekly_tasks VALUES (%s,%s,%s,%s,%s,%s,%s)",
            [(*args, r.task_id, r.capacity, r.status, r.weight, r.reason) for r in body.tasks],
        )
        cursor.executemany(
            "INSERT INTO merges VALUES (%s,%s,%s,%s,%s)",
            [(*args, r.source, r.target, r.reason) for r in body.merges],
        )


def serialize(db, semester_id, week, *, include_rows=True):
    current, ledger, stamp = context(db, semester_id, week)
    result = {
        "semester_id": semester_id,
        "week": week,
        "monday": current.monday,
        "sunday": current.sunday,
        "input_version": stamp,
        "regular": diagnostics(current, ledger, REGULAR),
        "roan": diagnostics(current, ledger, ROAN) | pending_regular(db, semester_id, week),
    }
    if include_rows:
        result.update(
            availability=db.execute(
                "SELECT student_id,slot_id,present,available FROM availability WHERE semester_id=%s AND week=%s ORDER BY student_id,slot_id",
                (semester_id, week),
            ).fetchall(),
            demand=list(current.demand.values()),
            participants=db.execute(
                "SELECT student_id,status FROM roan_participants WHERE semester_id=%s AND week=%s ORDER BY student_id",
                (semester_id, week),
            ).fetchall(),
            tasks=list(current.jobs.values()),
            merges=db.execute(
                "SELECT source,target,reason FROM merges WHERE semester_id=%s AND week=%s ORDER BY source",
                (semester_id, week),
            ).fetchall(),
            holiday=db.execute(
                "SELECT holiday,holiday_reason FROM weeks WHERE semester_id=%s AND number=%s",
                (semester_id, week),
            ).fetchone(),
        )
    return result


@router.get("/{week}")
def weekly(semester_id: str, week: WeekNumber, app: App, user: Admin):
    with app.db.transaction() as db:
        return serialize(db, semester_id, week)


@router.get("/{week}/feasibility")
def feasibility(semester_id: str, week: WeekNumber, app: App, user: Admin):
    with app.db.transaction() as db:
        return serialize(db, semester_id, week, include_rows=False)


@router.put("/{week}")
def put_week(semester_id: str, week: WeekNumber, body: WeeklyInput, app: App, user: Admin):
    with app.db.transaction() as db:
        semester = semester_row(db, semester_id, write=True, active=True)
        monday_for(semester, week)
        args = semester_id, week
        if db.execute(
            "SELECT 1 FROM schedules WHERE semester_id=%s AND week=%s AND published", args
        ).fetchone():
            raise APIError(
                409, "SCHEDULE_PUBLISHED", "Gunakan pembaruan kehadiran atau alur revisi jadwal."
            )
        roster = {
            r["student_id"]
            for r in db.execute(
                """SELECT m.student_id FROM memberships m JOIN students s
                 ON s.id=m.student_id WHERE m.semester_id=%s AND m.active AND s.active""",
                (semester_id,),
            )
        }
        slots = {r["id"] for r in db.execute("SELECT id FROM slots")}
        if not roster or len(roster) > 250 or not slots or len(slots) > 120:
            raise APIError(422, "ROSTER_LIMIT", "Roster 1–250 santri dan 1–120 slot diperlukan.")
        demand = unique(body.demand, lambda r: r.slot_id)
        avail = unique(body.availability, lambda r: (r.student_id, r.slot_id))
        participants = unique(body.participants, lambda r: r.student_id)
        if (
            set(demand) != slots
            or set(participants) != roster
            or set(avail) != {(p, s) for p in roster for s in slots}
        ):
            raise APIError(
                422, "INPUT_GRID", "Kebutuhan, roster Roan, dan grid ketersediaan harus lengkap."
            )
        if any(r.available and not r.present for r in body.availability) or body.holiday != bool(
            body.holiday_reason
        ):
            raise APIError(422, "PRESENCE_HOLIDAY", "Periksa kehadiran serta alasan pengecualian libur.")
        validate_catalog(templates(db), body.tasks, body.merges)
        db.execute(
            """INSERT INTO weeks(semester_id,number,holiday,holiday_reason) VALUES (%s,%s,%s,%s)
            ON CONFLICT (semester_id,number) DO UPDATE SET input_version=weeks.input_version+1,
            holiday=EXCLUDED.holiday,holiday_reason=EXCLUDED.holiday_reason""",
            (*args, body.holiday, body.holiday_reason),
        )
        for table in ("regular_demand", "availability"):
            db.execute(f"DELETE FROM {table} WHERE semester_id=%s AND week=%s", args)
        with db.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO regular_demand VALUES (%s,%s,%s,%s)",
                [(*args, r.slot_id, r.workers) for r in body.demand],
            )
            cursor.executemany(
                "INSERT INTO availability VALUES (%s,%s,%s,%s,%s,%s)",
                [(*args, r.student_id, r.slot_id, r.present, r.available) for r in body.availability],
            )
        write_roan(db, args, body)
        audit(db, user.subject, app.clock(), semester_id, "WEEK_INPUT_UPDATED", {"week": week})
        return serialize(db, semester_id, week, include_rows=False)


@router.put("/{week}/roan")
def update_roan(semester_id: str, week: WeekNumber, body: RoanWeeklyInput, app: App, user: Admin):
    participants = unique(body.participants, lambda r: r.student_id)
    with app.db.transaction() as db:
        semester_row(db, semester_id, write=True, active=True)
        current, _, _ = context(db, semester_id, week)
        args = semester_id, week
        if db.execute(
            "SELECT 1 FROM schedules WHERE semester_id=%s AND week=%s AND kind='ROAN' AND published",
            args,
        ).fetchone():
            raise APIError(
                409, "ROAN_PUBLISHED", "Ubah jadwal Roan melalui alur persetujuan dan revisi."
            )
        if set(participants) != set(current.people):
            raise APIError(
                422, "ROAN_ROSTER", "Status Roan diperlukan untuk seluruh anggota aktif minggu ini."
            )
        validate_catalog(templates(db), body.tasks, body.merges)
        write_roan(db, args, body)
        db.execute(
            "UPDATE weeks SET input_version=input_version+1 WHERE semester_id=%s AND number=%s", args
        )
        audit(db, user.subject, app.clock(), semester_id, "ROAN_INPUT_UPDATED", {"week": week})
        return serialize(db, semester_id, week, include_rows=False)


@router.patch("/{week}/presence")
def update_presence(semester_id: str, week: WeekNumber, body: PresenceInput, app: App, user: Admin):
    unique(body.rows, lambda r: (r.student_id, r.slot_id))
    if any(r.available and not r.present for r in body.rows):
        raise APIError(
            422, "PRESENCE_INVALID", "Santri yang tidak hadir tidak dapat dinyatakan tersedia."
        )
    with app.db.transaction() as db:
        semester_row(db, semester_id, write=True, active=True)
        current, _, _ = context(db, semester_id, week)
        for row in body.rows:
            if row.student_id not in current.people or row.slot_id not in current.demand:
                raise APIError(
                    422, "PRESENCE_REFERENCE", "Referensi kehadiran di luar roster atau slot minggu."
                )
            db.execute(
                """INSERT INTO availability VALUES (%s,%s,%s,%s,%s,%s)
                          ON CONFLICT (semester_id,week,student_id,slot_id) DO UPDATE
                          SET present=EXCLUDED.present,available=EXCLUDED.available""",
                (semester_id, week, row.student_id, row.slot_id, row.present, row.available),
            )
        db.execute(
            "UPDATE weeks SET input_version=input_version+1 WHERE semester_id=%s AND number=%s",
            (semester_id, week),
        )
        audit(
            db,
            user.subject,
            app.clock(),
            semester_id,
            "PRESENCE_UPDATED",
            {"week": week, "rows": len(body.rows)},
        )
        return serialize(db, semester_id, week, include_rows=False)
