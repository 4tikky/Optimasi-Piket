"""Import only approved synthetic seed inputs and pre-target execution history."""

import argparse
import os
from collections import Counter
from datetime import date, datetime
from urllib.parse import urlsplit

from backend.app.db import Database, document, migrate
from piketopt.data_loader import load_dataset
from piketopt.history import CONFIRMED, Ledger
from piketopt.rescheduling.models import WIB
from scripts.inspect_hosted_supabase import ORIGIN, hosted_dsn, is_supabase_database


def insert(db, table, columns, rows):
    if rows:
        with db.cursor() as cursor:
            cursor.executemany(
                f"INSERT INTO {table} ({columns}) VALUES ({','.join(['%s'] * len(rows[0]))}) "
                "ON CONFLICT DO NOTHING",
                rows,
            )


def seed(db, *, dry_run=False, reset=False):
    dataset = load_dataset("b_with_history")
    tables = dataset.tables
    semester_id = dataset.config["semester_aktif"]
    prepared = dataset.week(5, semester_id)
    history = Ledger.before_week(dataset, prepared).records
    history = [r for r in history if r["status_konfirmasi_pengurus"] == CONFIRMED]
    counts = {
        "semester": semester_id,
        "week": prepared.number,
        "students": len(prepared.people),
        "historical_executions": len(history),
        "operational_schedules": 0,
        "synthetic": True,
    }
    if dry_run:
        return counts
    db.execute("SELECT pg_advisory_xact_lock(60510002)")
    phase_v2 = db.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='regular_demand'::regclass "
        "AND conname='regular_demand_operational_maximum') AS present"
    ).fetchone()["present"]
    if reset:
        # One schema transaction. Refuse even if the database also carries other application schemas.
        exists = db.execute("""SELECT EXISTS(SELECT 1 FROM students WHERE NOT synthetic)
            OR EXISTS(SELECT 1 FROM semesters WHERE NOT synthetic)
            OR EXISTS(SELECT 1 FROM profiles WHERE NOT synthetic) AS unsafe""").fetchone()["unsafe"]
        if exists:
            raise ValueError("Reset ditolak: ada data operasional.")
        truncate = (
            "placement_requests,semester_slot_settings,semester_group_capacity," if phase_v2 else ""
        )
        db.execute("TRUNCATE " + truncate + """audit_logs,execution_events,repair_previews,leaves,assignments,
            schedule_versions,schedules,fitness_history,optimization_runs,merges,weekly_tasks,
            roan_participants,regular_demand,availability,weeks,commitments,memberships,profiles,students,
            slots,tasks,semesters,complexes RESTART IDENTITY""")
    collision = db.execute(
        "SELECT synthetic FROM semesters WHERE id=%s OR active FOR UPDATE", (semester_id,)
    ).fetchall()
    if any(not row["synthetic"] for row in collision):
        raise ValueError("Impor demo berbenturan dengan semester operasional.")
    insert(
        db,
        "complexes",
        "id,duty_group",
        sorted({(r["kompleks"], r["kelompok_piket"]) for r in prepared.people.values()}),
    )
    insert(
        db,
        "students",
        "id,complex_id,active,synthetic",
        [(r["santri_id"], r["kompleks"], True, True) for r in prepared.people.values()],
    )
    if db.execute(
        "SELECT count(*) AS n FROM students WHERE id=ANY(%s) AND NOT synthetic", (list(prepared.people),)
    ).fetchone()["n"]:
        raise ValueError("ID demo berbenturan dengan santri operasional.")
    insert(
        db,
        "semesters",
        "id,starts,ends,active,synthetic",
        [
            (
                r["semester_id"],
                r["tanggal_mulai"],
                r["tanggal_selesai"],
                r["semester_id"] == semester_id,
                True,
            )
            for r in tables["semester"]
        ],
    )
    insert(
        db,
        "memberships",
        "semester_id,student_id,active",
        [(semester_id, key, True) for key in prepared.people],
    )
    insert(db, "slots", "id,payload", [(key, document(row)) for key, row in prepared.slots.items()])
    insert(db, "tasks", "id,payload", [(r["tugas_id"], document(r)) for r in tables["pekerjaan_roan"]])
    if phase_v2:
        # Mirror the forward migration's policy when seeding an empty v2 database.
        occupancy = Counter(
            row["slot_id"] for row in tables["komitmen"]
            if row["semester_id"] == semester_id and row["status_komitmen"] == "DISETUJUI"
        )
        for slot, count in sorted(occupancy.items()):
            db.execute(
                """INSERT INTO semester_slot_settings (semester_id,slot_id,capacity)
                SELECT %s,%s,%s WHERE %s > commitment_capacity(%s,%s)
                ON CONFLICT (semester_id,slot_id) DO NOTHING""",
                (semester_id, slot, count, count, semester_id, slot),
            )
    # No sample publication, leave or replacement approvals are loaded.
    insert(
        db,
        "commitments",
        "id,semester_id,student_id,slot_id,status,submitted_at,effective_from",
        [
            (
                r["komitmen_id"],
                semester_id,
                r["santri_id"],
                r["slot_id"],
                "APPROVED" if r["status_komitmen"] == "DISETUJUI" else "SUPERSEDED",
                datetime.fromisoformat(r["waktu_pengajuan"]).replace(tzinfo=WIB),
                r["berlaku_mulai"],
            )
            for r in tables["komitmen"]
            if r["semester_id"] == semester_id and r["status_komitmen"] in {"DISETUJUI", "DIREVISI"}
        ],
    )
    demand = next(iter(prepared.demand.values()))
    insert(
        db,
        "weeks",
        "semester_id,number,holiday,holiday_reason",
        [
            (
                semester_id,
                5,
                demand["mode_penjadwalan"] == "LIBUR",
                demand["persetujuan_pengurus"] or None,
            )
        ],
    )

    def rows(table):
        return [r for r in tables[table] if r["semester_id"] == semester_id and r["minggu"] == 5]

    insert(
        db,
        "availability",
        "semester_id,week,student_id,slot_id,present,available",
        [
            (semester_id, 5, r["santri_id"], r["slot_id"], bool(r["hadir"]), bool(r["tersedia"]))
            for r in rows("ketersediaan_mingguan")
        ],
    )
    # This local operational seed has a named compatibility override. The research CSV
    # keeps the original three-worker scenario, and existing database rows are untouched.
    demand = {slot: row["kebutuhan_petugas"] for slot, row in prepared.demand.items()}
    if phase_v2 and (semester_id, prepared.number, demand.get("R001")) == ("2026-GENAP", 5, 3):
        demand["R001"] = 2
        counts["operational_demand_override"] = {"slot_id": "R001", "original": 3, "workers": 2}
    insert(
        db,
        "regular_demand",
        "semester_id,week,slot_id,workers",
        [(semester_id, prepared.number, slot, workers) for slot, workers in demand.items()],
    )
    insert(
        db,
        "roan_participants",
        "semester_id,week,student_id,status",
        [(semester_id, 5, r["santri_id"], r["status_ketersediaan"]) for r in rows("peserta_roan")],
    )
    insert(
        db,
        "weekly_tasks",
        "semester_id,week,task_id,capacity,status,weight,reason",
        [
            (
                semester_id,
                5,
                key,
                r["kapasitas_aktual"],
                r["status_tugas"],
                r["bobot_beban_aktual"],
                r["persetujuan_pengurus"],
            )
            for key, r in prepared.jobs.items()
        ],
    )
    insert(
        db,
        "merges",
        "semester_id,week,source,target,reason",
        [
            (semester_id, 5, r["tugas_asal_id"], r["paket_id"], r["persetujuan_pengurus"])
            for r in rows("penggabungan_tugas_roan")
        ],
    )
    insert(
        db,
        "execution_events",
        "event_id,semester_id,assignment_id,terminal,scheduled_student,"
        "actual_student,recorded_at,payload,historical_import",
        [
            (
                f"DEMO:{r['pelaksanaan_id']}",
                semester_id,
                r["assignment_id"],
                True,
                r["santri_terjadwal"],
                r["santri_pelaksana"] or None,
                datetime.combine(date.fromisoformat(r["tanggal"]), datetime.min.time(), WIB),
                document(r | {"sumber_pelaksanaan": "IMPOR_SINTETIS"}),
                True,
            )
            for r in history
        ],
    )
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--reset-demo", action="store_true")
    parser.add_argument(
        "--hosted-project", help="Referensi proyek yang telah disetujui untuk impor sintetis."
    )
    args = parser.parse_args()
    if args.dry_run:
        print(seed(None, dry_run=True))
        return
    dsn = os.getenv("DATABASE_URL")
    if not dsn:
        parser.error("Atur DATABASE_URL secara privat sebelum impor.")
    if args.hosted_project:
        if args.reset_demo or os.getenv("SUPABASE_URL", "").rstrip("/") != ORIGIN:
            parser.error("Impor hosted memerlukan origin proyek yang disetujui dan tanpa reset.")
        try:
            dsn = hosted_dsn(dsn, args.hosted_project)
        except ValueError as exc:
            parser.error(str(exc))
    else:
        try:
            if is_supabase_database(dsn):
                parser.error("Impor Supabase hosted memerlukan --hosted-project dan migrasi terpisah.")
        except ValueError as exc:
            parser.error(str(exc))
    endpoint = urlsplit(dsn)
    if args.reset_demo and (
        os.getenv("APP_ENV") != "local"
        or endpoint.hostname not in {"localhost", "127.0.0.1", "db"}
        or endpoint.path != "/piketopt_demo"
    ):
        parser.error("--reset-demo hanya untuk basis lokal bernama piketopt_demo dengan APP_ENV=local")
    if not args.hosted_project:
        migrate(dsn)
    with Database(dsn).transaction() as db:
        print(seed(db, reset=args.reset_demo))


if __name__ == "__main__":
    main()
