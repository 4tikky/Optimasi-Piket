from pathlib import Path

from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
import pytest

from backend.app.db import migrate


MIGRATIONS = Path(__file__).resolve().parents[2] / "supabase/migrations"
BASELINE = MIGRATIONS / "202612120001_backend.sql"
FORWARD = MIGRATIONS / "202612130001_operational_lifecycle.sql"


@pytest.fixture
def migration_dsn(tmp_path):
    pgserver = pytest.importorskip("pgserver")
    with pgserver.get_server(tmp_path / "db", cleanup_mode="delete") as postgres:
        yield postgres.get_uri()


def test_fresh_operational_migration_has_private_relations(migration_dsn):
    with psycopg.connect(migration_dsn) as db:
        for role in ("anon", "authenticated", "service_role"):
            db.execute(f"CREATE ROLE {role}")
        db.execute("ALTER DEFAULT PRIVILEGES GRANT SELECT ON TABLES TO authenticated")
        db.execute("ALTER DEFAULT PRIVILEGES GRANT EXECUTE ON FUNCTIONS TO anon")
    migrate(migration_dsn)
    migrate(migration_dsn)
    with psycopg.connect(migration_dsn) as db:
        assert db.execute("SELECT name FROM piketopt_meta.migrations ORDER BY name").fetchall() == [
            (BASELINE.name,), (FORWARD.name,), ("202612130002_weekly_preparation.sql",),
            ("202612130003_regular_version_guard.sql",),
            ("202612130004_temporal_integrity.sql",),
        ]
        for relation in ("placement_requests", "semester_group_capacity", "semester_slot_settings"):
            assert db.execute(
                "SELECT relrowsecurity FROM pg_class WHERE oid=%s::regclass",
                (f"piketopt.{relation}",),
            ).fetchone() == (True,)
            for role in ("anon", "authenticated", "service_role"):
                assert not db.execute(
                    "SELECT has_table_privilege(%s,%s,'SELECT,INSERT,UPDATE,DELETE')",
                    (role, f"piketopt.{relation}"),
                ).fetchone()[0]
        assert not db.execute(
            "SELECT has_function_privilege('anon','piketopt.commitment_capacity(text,text)','EXECUTE')"
        ).fetchone()[0]


def test_upgrade_preserves_legacy_demand_and_commitments(migration_dsn):
    with psycopg.connect(migration_dsn) as db:
        db.execute("CREATE SCHEMA piketopt_meta")
        db.execute("CREATE TABLE piketopt_meta.migrations (name text PRIMARY KEY)")
        db.execute(BASELINE.read_text())
        db.execute("INSERT INTO piketopt_meta.migrations VALUES (%s)", (BASELINE.name,))
        db.execute("INSERT INTO semesters (id,starts,ends) VALUES ('TERM','2026-12-14','2027-01-10')")
        db.execute("INSERT INTO complexes VALUES ('DS Atas','DS')")
        db.execute("INSERT INTO slots VALUES ('R1', jsonb_build_object('kelompok_piket','DS'))")
        db.execute("INSERT INTO weeks (semester_id,number) VALUES ('TERM',1),('TERM',2)")
        db.execute("INSERT INTO regular_demand VALUES ('TERM',1,'R1',3)")
        for student in range(7):
            key = f"S{student}"
            db.execute("INSERT INTO students (id,complex_id) VALUES (%s,'DS Atas')", (key,))
            db.execute("INSERT INTO memberships VALUES ('TERM',%s,true)", (key,))
            status = "APPROVED" if student < 5 else "PENDING"
            db.execute(
                """INSERT INTO commitments (id,semester_id,student_id,slot_id,status,submitted_at,effective_from)
                VALUES (%s,'TERM',%s,'R1',%s,now(),'2026-12-14')""",
                (key, key, status),
            )

    with pytest.raises(psycopg.errors.DivisionByZero), psycopg.connect(migration_dsn) as db:
        db.execute(FORWARD.read_text())
        db.execute("SELECT 1/0")
    with psycopg.connect(migration_dsn) as db:
        assert db.execute("SELECT to_regclass('piketopt.placement_requests')").fetchone() == (None,)

    identifier = uuid4()
    snapshot = Jsonb({"assignments": [{"key": "R1"}] * 3})
    with psycopg.connect(migration_dsn) as db:
        db.execute("SET LOCAL search_path=piketopt,pg_catalog")
        db.execute(
            "INSERT INTO schedules (id,semester_id,week,kind,input_stamp) VALUES (%s,'TERM',1,'REGULER','[]')",
            (identifier,),
        )
        db.execute("INSERT INTO schedule_versions (id,schedule_id,version,snapshot) VALUES ('legacy',%s,0,%s)",
                   (identifier, snapshot))
    migrate(migration_dsn)
    with psycopg.connect(migration_dsn) as db:
        db.execute("SET LOCAL search_path=piketopt,pg_catalog")
        assert db.execute("SELECT id FROM schedule_versions").fetchone() == ("legacy",)
        with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
            db.execute("""INSERT INTO schedule_versions (id,schedule_id,version,parent_id,snapshot)
                          VALUES ('over-limit',%s,1,'legacy',%s)""", (identifier, snapshot))
        assert db.execute("SELECT workers FROM regular_demand").fetchone() == (3,)
        assert db.execute("SELECT capacity FROM semester_slot_settings").fetchone() == (5,)
        assert db.execute("SELECT status,count(*) FROM commitments GROUP BY status ORDER BY status").fetchall() == [
            ("APPROVED", 5), ("PENDING", 2),
        ]
        with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
            db.execute("INSERT INTO regular_demand VALUES ('TERM',2,'R1',3)")
        db.execute("INSERT INTO regular_demand VALUES ('TERM',2,'R1',2)")
        with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
            db.execute("UPDATE commitments SET status='APPROVED' WHERE id='S5'")
        db.execute("UPDATE semester_slot_settings SET capacity=7")
        db.execute("UPDATE commitments SET status='APPROVED' WHERE id IN ('S5','S6')")
        assert db.execute("SELECT count(*) FROM commitments WHERE status='APPROVED'").fetchone() == (7,)
