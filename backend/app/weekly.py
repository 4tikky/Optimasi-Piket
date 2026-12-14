from datetime import timedelta

from fastapi import APIRouter

from piketopt.rescheduling.models import REGULAR, ROAN, WIB

from .common import Admin, App
from .context import audit, context, monday_for, semester_row
from .errors import APIError
from .optimizer import diagnostics
from .schemas import DecisionInput, InitializeWeek, PresenceInput, RoanWeeklyInput, WeeklyInput, WeekNumber
from .workflow import pending_regular
from .planning import regular_planning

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


def serialize(db, semester_id, week, *, include_rows=True, planning_at=None):
    current, ledger, stamp = context(db, semester_id, week, active=False)
    result = {
        "semester_id": semester_id,
        "week": week,
        "monday": current.monday,
        "sunday": current.sunday,
        "input_version": stamp,
        "regular": diagnostics(current, ledger, REGULAR),
        "roan": diagnostics(current, ledger, ROAN) | pending_regular(db, semester_id, week),
    }
    if planning_at is not None:
        _, _, planning = regular_planning(db, current, ledger, stamp, planning_at)
        result["regular"]["planning"] = planning
    attendance = db.execute(
        "SELECT attendance_confirmed,historical_roster IS NOT NULL AS frozen FROM weeks WHERE semester_id=%s AND number=%s",
        (semester_id, week),
    ).fetchone()
    rebase = not attendance["attendance_confirmed"] and not attendance["frozen"]
    attendance = attendance["attendance_confirmed"]
    result["attendance_confirmed"] = attendance
    if not attendance:
        for kind in ("regular", "roan"):
            result[kind].update(feasible=False, reason="Konfirmasi grid kehadiran sebelum optimasi.")
    if include_rows:
        result.update(
            availability=db.execute(
                """SELECT m.student_id,t.id AS slot_id,coalesce(a.present,false) AS present,
                   coalesce(a.available,false) AS available
                   FROM memberships m JOIN students s ON s.id=m.student_id CROSS JOIN slots t
                   LEFT JOIN availability a ON a.semester_id=%s AND a.week=%s AND a.student_id=m.student_id AND a.slot_id=t.id
                   WHERE m.semester_id=%s AND m.active AND s.active ORDER BY m.student_id,t.id""",
                (semester_id, week, semester_id),
            ).fetchall() if rebase else db.execute(
                """SELECT student_id,slot_id,present,available FROM availability
                   WHERE semester_id=%s AND week=%s ORDER BY student_id,slot_id""", (semester_id, week),
            ).fetchall(),
            demand=list(current.demand.values()),
            participants=db.execute(
                """SELECT m.student_id,coalesce(r.status,'TIDAK_HADIR') AS status FROM memberships m
                   JOIN students s ON s.id=m.student_id LEFT JOIN roan_participants r
                     ON r.semester_id=m.semester_id AND r.student_id=m.student_id AND r.week=%s
                   WHERE m.semester_id=%s AND m.active AND s.active ORDER BY m.student_id""",
                (week, semester_id),
            ).fetchall() if rebase else db.execute(
                """SELECT student_id,status FROM roan_participants
                   WHERE semester_id=%s AND week=%s ORDER BY student_id""", (semester_id, week),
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
        return serialize(db, semester_id, week, include_rows=False, planning_at=app.clock())


@router.put("/{week}")
def put_week(semester_id: str, week: WeekNumber, body: WeeklyInput, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id, write=True, active=True)
        valid_week_write(term, week, app.clock())
        return save_week(db, term, week, body, app.clock(), user.subject, confirmed=True)


def save_week(db, term, week, body, now, subject, *, confirmed):
    semester_id = term["id"]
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
    policies = slot_policies(db, semester_id)
    resolved = [regular_target(r, policies[r.slot_id], body.holiday) for r in body.demand]
    validate_catalog(templates(db), body.tasks, body.merges)
    db.execute(
        """INSERT INTO weeks(semester_id,number,holiday,holiday_reason,attendance_confirmed) VALUES (%s,%s,%s,%s,%s)
        ON CONFLICT (semester_id,number) DO UPDATE SET input_version=weeks.input_version+1,
        holiday=EXCLUDED.holiday,holiday_reason=EXCLUDED.holiday_reason,attendance_confirmed=EXCLUDED.attendance_confirmed""",
        (*args, body.holiday, body.holiday_reason, confirmed),
    )
    for table in ("regular_demand", "availability"):
        db.execute(f"DELETE FROM {table} WHERE semester_id=%s AND week=%s", args)
    with db.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO regular_demand(semester_id,week,slot_id,workers,desired_workers,exception_reason)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            [(*args, *r) for r in resolved],
        )
        cursor.executemany(
            "INSERT INTO availability VALUES (%s,%s,%s,%s,%s,%s)",
            [(*args, r.student_id, r.slot_id, r.present, r.available) for r in body.availability],
        )
    write_roan(db, args, body)
    audit(db, subject, now, semester_id, "WEEK_INPUT_UPDATED", {"week": week, "attendance_confirmed": confirmed})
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


def valid_week_write(term, week, now):
    monday = monday_for(term, week)
    if term["archived_at"] or not term["active"] or monday + timedelta(days=6) < now.astimezone(WIB).date():
        raise APIError(409, "WEEK_HISTORICAL", "Input minggu historis atau semester nonaktif hanya dapat dibaca.")
    return monday


def slot_policies(db, semester_id):
    return {
        row["id"]: row["active"]
        for row in db.execute(
            """SELECT s.id,coalesce(c.operational_active,true) AS active FROM slots s
               LEFT JOIN semester_slot_settings c ON c.slot_id=s.id AND c.semester_id=%s ORDER BY s.id""",
            (semester_id,),
        )
    }


def regular_target(row, active, holiday):
    default = 2 if active and not holiday else row.workers
    target = row.desired_workers if row.desired_workers is not None else default
    if row.workers > target or (not active and (row.workers or target)) or (
        active and not holiday and (target != 2 or row.workers == 0) and not row.exception_reason
    ):
        raise APIError(422, "REGULAR_DEMAND", "Periksa target, status slot dan alasan pengecualian Reguler.")
    return row.slot_id, row.workers, target, row.exception_reason


@router.get("")
def week_list(semester_id: str, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id)
        today = app.clock().astimezone(WIB).date()
        prepared = {
            row["number"]: row for row in db.execute(
                """SELECT w.number,w.attendance_confirmed,
                       EXISTS (SELECT 1 FROM schedules s WHERE s.semester_id=w.semester_id
                           AND s.week=w.number AND s.kind='REGULER' AND s.published) AS regular_published
                   FROM weeks w WHERE w.semester_id=%s""", (semester_id,),
            )
        }
        weeks = []
        for index in range(((term["ends"] - term["starts"]).days + 1) // 7):
            number = index + 1
            monday = term["starts"] + timedelta(weeks=index)
            sunday = monday + timedelta(days=6)
            stage = "HISTORICAL" if sunday < today else "UPCOMING" if monday > today else "CURRENT"
            item = prepared.get(number, {})
            weeks.append({"number": number, "starts": monday, "ends": sunday, "stage": stage,
                          "prepared": number in prepared, "regular_published": item.get("regular_published", False),
                          "attendance_confirmed": item.get("attendance_confirmed", False)})
        current = next((row for row in weeks if row["stage"] == "CURRENT"), None)
        selection = default_prepared_week(term, today, prepared)
        default = selection or (current["number"] if current else weeks[0]["number"])
        return {"default_week": default, "items": weeks}


def default_prepared_week(term, today, prepared):
    current = 1 + (today - term["starts"]).days // 7
    return current if current in prepared else next(
        (number for number in sorted(prepared) if number > current), max(prepared, default=None)
    )


@router.post("/{week}/initialize", status_code=201)
def initialize_week(semester_id: str, week: WeekNumber, body: InitializeWeek, app: App, user: Admin):
    with app.db.transaction() as db:
        now = app.clock()
        term = semester_row(db, semester_id, write=True, active=True)
        monday = valid_week_write(term, week, now)
        if db.execute("SELECT 1 FROM weeks WHERE semester_id=%s AND number=%s", (semester_id, week)).fetchone():
            raise APIError(409, "WEEK_PREPARED", "Input minggu ini sudah disiapkan.")
        roster = [r["student_id"] for r in db.execute(
            """SELECT m.student_id FROM memberships m JOIN students s ON s.id=m.student_id
               WHERE m.semester_id=%s AND m.active AND s.active ORDER BY m.student_id""", (semester_id,),
        )]
        policies = slot_policies(db, semester_id)
        commitments = {
            row["student_id"]: row["slot_id"] for row in db.execute(
                "SELECT student_id,slot_id FROM commitment_intervals(%s) WHERE span @> %s::date",
                (semester_id, monday),
            )
        }
        catalog = templates(db)
        task_rows = [
            {"task_id": key, "capacity": value["kapasitas_default"], "status": "AKTIF",
             "weight": value["bobot_beban"], "reason": "Katalog awal semester"}
            for key, value in catalog.items()
        ]
        merges = []
        copied_demand = {}
        if body.copy_from is not None:
            if body.copy_from >= week:
                raise APIError(422, "COPY_WEEK", "Pilih minggu sebelumnya.")
            source = serialize(db, semester_id, body.copy_from)
            if source["holiday"]["holiday"]:
                raise APIError(422, "COPY_HOLIDAY", "Siapkan minggu normal dari katalog atau minggu normal lain.")
            copied_demand = {row["slot_id"]: row for row in source["demand"]}
            by_task = {item["task_id"]: item for item in task_rows}
            for row in source["tasks"]:
                by_task[row["tugas_id"]] = dict(task_id=row["tugas_id"], capacity=row["kapasitas_aktual"],
                                               status=row["status_tugas"], weight=row["bobot_beban_aktual"],
                                               reason=row["persetujuan_pengurus"])
            task_rows = list(by_task.values())
            merges = source["merges"]
        demand = []
        for slot, active in policies.items():
            copied = copied_demand.get(slot)
            if copied and copied["kebutuhan_petugas"] > 2:
                raise APIError(422, "COPY_LEGACY_DEMAND", "Kebutuhan historis di atas dua tidak bisa disalin.")
            workers = (
                copied["kebutuhan_petugas"] if active and copied
                and (copied["kebutuhan_petugas"] or copied["exception_reason"])
                else (2 if active else 0)
            )
            demand.append({"slot_id": slot, "workers": workers, "desired_workers": 2 if active else 0,
                           "exception_reason": copied["exception_reason"] if copied else None})
        draft = WeeklyInput(
            demand=demand, availability=[{"student_id": person, "slot_id": slot, "present": True,
                                           "available": commitments.get(person) == slot}
                                          for person in roster for slot in policies],
            participants=[{"student_id": person, "status": "TERSEDIA"} for person in roster],
            tasks=task_rows, merges=merges,
        )
        return save_week(db, term, week, draft, now, user.subject, confirmed=False)


@router.delete("/{week}")
def reset_week(semester_id: str, week: WeekNumber, body: DecisionInput, app: App, user: Admin):
    with app.db.transaction() as db:
        term = semester_row(db, semester_id, write=True, active=True)
        valid_week_write(term, week, app.clock())
        if term["synthetic"]:
            raise APIError(409, "PROTECTED_WEEK", "Minggu fixture arsip dilindungi.")
        args = semester_id, week
        if db.execute(
            """SELECT 1 FROM schedules WHERE semester_id=%s AND week=%s
               UNION ALL SELECT 1 FROM optimization_runs WHERE semester_id=%s AND week=%s
               UNION ALL SELECT 1 FROM execution_events WHERE semester_id=%s AND (payload->>'minggu')::int=%s""",
            (*args, *args, *args),
        ).fetchone():
            raise APIError(409, "WEEK_REFERENCED", "Input minggu sudah dirujuk dan tidak dapat direset.")
        for relation in ("merges", "weekly_tasks", "roan_participants", "regular_demand", "availability"):
            db.execute(f"DELETE FROM {relation} WHERE semester_id=%s AND week=%s", args)
        if not db.execute("DELETE FROM weeks WHERE semester_id=%s AND number=%s RETURNING number", args).fetchone():
            raise APIError(404, "WEEK_NOT_FOUND", "Input minggu belum disiapkan.")
        audit(db, user.subject, app.clock(), semester_id, "WEEK_RESET", {"week": week, "reason": body.reason})
        return {"week": week, "reset": True}
