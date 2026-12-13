from dataclasses import replace
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

from piketopt.data_loader import Week
from piketopt.history import Ledger
from scripts.dataset import load_config, slot_date

from .db import document
from .errors import APIError


@lru_cache
def policy():
    return load_config(Path(__file__).resolve().parents[2] / "data/b_with_history/config.json")


def semester_row(db, semester_id, *, write=False, active=False):
    suffix = " FOR UPDATE" if write else " FOR SHARE"
    row = db.execute("SELECT * FROM semesters WHERE id=%s" + suffix, (semester_id,)).fetchone()
    if row is None:
        raise APIError(404, "SEMESTER_NOT_FOUND", "Semester tidak ditemukan.")
    if active and not row["active"]:
        raise APIError(409, "SEMESTER_ARCHIVED", "Semester sudah diarsipkan.")
    return row


def monday_for(semester, week):
    monday = semester["starts"] + timedelta(weeks=week - 1)
    if week < 1 or monday + timedelta(days=6) > semester["ends"]:
        raise APIError(422, "INVALID_WEEK", "Minggu berada di luar rentang semester.")
    return monday


def context(db, semester_id, number, *, active=True):
    semester = semester_row(db, semester_id, active=active)
    monday = monday_for(semester, number)
    args = semester_id, number
    row = db.execute("SELECT * FROM weeks WHERE semester_id=%s AND number=%s FOR SHARE", args).fetchone()
    if row is None:
        raise APIError(404, "WEEK_NOT_FOUND", "Input minggu belum disiapkan.")
    people = {
        r["santri_id"]: r
        for r in db.execute(
            """
        SELECT s.id AS santri_id, s.complex_id AS kompleks, c.duty_group AS kelompok_piket, 1 AS status_aktif
        FROM memberships m JOIN students s ON s.id=m.student_id JOIN complexes c ON c.id=s.complex_id
        WHERE m.semester_id=%s AND m.active AND s.active ORDER BY s.id
    """,
            (semester_id,),
        )
    }
    slots = {r["id"]: r["payload"] for r in db.execute("SELECT * FROM slots ORDER BY id")}
    commitments = {
        r["student_id"]: r["slot_id"]
        for r in db.execute(
            """
        SELECT DISTINCT ON (student_id) student_id,slot_id FROM commitments
        WHERE semester_id=%s AND status IN ('APPROVED','SUPERSEDED') AND effective_from<=%s
        AND (effective_until IS NULL OR effective_until >= %s)
        ORDER BY student_id,effective_from DESC, reviewed_at DESC NULLS LAST, id DESC
    """,
            (semester_id, monday, monday),
        )
    }
    demand = {
        r["slot_id"]: {
            "semester_id": semester_id,
            "minggu": number,
            "slot_id": r["slot_id"],
            "tanggal": slot_date(monday, slots[r["slot_id"]]),
            "kebutuhan_petugas": r["workers"],
            "desired_workers": r["desired_workers"] if r["desired_workers"] is not None else r["workers"],
            "exception_reason": r["exception_reason"],
            "status_slot": "AKTIF" if r["workers"] else "NONAKTIF",
            "mode_penjadwalan": "LIBUR" if row["holiday"] else "NORMAL",
            "persetujuan_pengurus": row["holiday_reason"] or "",
        }
        for r in db.execute(
            "SELECT * FROM regular_demand WHERE semester_id=%s AND week=%s ORDER BY slot_id", args
        )
    }
    available = {
        (r["student_id"], r["slot_id"])
        for r in db.execute(
            """
        SELECT student_id,slot_id FROM availability WHERE semester_id=%s AND week=%s AND present AND available
    """,
            args,
        )
        if r["student_id"] in people
    }
    participants = tuple(
        r["student_id"]
        for r in db.execute(
            """
        SELECT student_id FROM roan_participants WHERE semester_id=%s AND week=%s AND status='TERSEDIA'
        ORDER BY student_id
    """,
            args,
        )
        if r["student_id"] in people
    )
    jobs = {
        r["task_id"]: r["payload"]
        | {
            "semester_id": semester_id,
            "minggu": number,
            "tanggal": (monday + timedelta(days=6)).isoformat(),
            "kapasitas_aktual": r["capacity"],
            "status_tugas": r["status"],
            "bobot_beban_aktual": r["weight"],
            "persetujuan_pengurus": r["reason"],
        }
        for r in db.execute(
            """
        SELECT w.*,t.payload FROM weekly_tasks w JOIN tasks t ON t.id=w.task_id
        WHERE w.semester_id=%s AND w.week=%s ORDER BY w.task_id
    """,
            args,
        )
    }
    week = Week(
        "backend",
        policy(),
        semester_id,
        number,
        monday,
        people,
        slots,
        commitments,
        demand,
        available,
        participants,
        jobs,
        {},
        {},
        {},
        (),
        (),
    )
    ledger = Ledger(
        r["payload"]
        for r in db.execute(
            """
        SELECT DISTINCT ON (assignment_id) payload FROM execution_events WHERE semester_id=%s
        AND (payload->>'minggu')::int <= %s ORDER BY assignment_id,terminal DESC
    """,
            args,
        )
    )
    return week, ledger, [semester["roster_version"], row["input_version"], semester["history_version"]]


def baseline(week):
    return {
        "people": week.people,
        "demand": week.demand,
        "slots": week.slots,
        "availability": sorted(week.availability),
        "participants": week.participants,
        "commitments": week.commitments,
        "jobs": week.jobs,
    }


def restore_baseline(week, snapshot_context):
    frozen = dict(snapshot_context)
    frozen["availability"] = {tuple(row) for row in frozen["availability"]}
    frozen["participants"] = tuple(frozen["participants"])
    return replace(week, **frozen)


def audit(db, subject, now, object_id, action, detail=None):
    db.execute(
        "INSERT INTO audit_logs(subject,at,object_id,action,detail) VALUES (%s,%s,%s,%s,%s)",
        (subject, now, str(object_id), action, document(detail or {})),
    )
