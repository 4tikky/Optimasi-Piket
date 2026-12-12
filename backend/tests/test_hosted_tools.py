from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

from backend.app.db import migrate
from scripts.inspect_hosted_supabase import (
    PROJECT,
    hosted_dsn,
    inspect,
    is_supabase_database,
)
from scripts.verify_hosted_auth import api_origin

DIRECT = f"postgresql://postgres@db.{PROJECT}.supabase.co:5432/postgres?sslmode=verify-full"
POOLER = f"postgresql://postgres.{PROJECT}@aws-0-test-region.pooler.supabase.com:5432/postgres?sslmode=verify-full"


@pytest.mark.parametrize("dsn", [DIRECT, POOLER])
def test_approved_dsn_keeps_verified_tls(dsn, monkeypatch):
    monkeypatch.delenv("PGSERVICE", raising=False)
    monkeypatch.delenv("PGHOSTADDR", raising=False)
    result = conninfo_to_dict(hosted_dsn(dsn, PROJECT))
    assert is_supabase_database(dsn)
    assert result["sslmode"] == "verify-full"
    assert result["sslrootcert"] == "system"
    assert result["port"] == "5432"


@pytest.mark.parametrize(
    "dsn",
    [
        POOLER.replace(":5432", ":6543"),
        POOLER.replace(f"postgres.{PROJECT}", "postgres.other-project"),
        POOLER.replace("verify-full", "require"),
        DIRECT + "&hostaddr=127.0.0.1",
        DIRECT + "&service=unexpected",
        DIRECT.replace("supabase.co", "example.invalid"),
    ],
)
def test_hosted_dsn_rejects_wrong_target_or_unsafe_transport(dsn):
    with pytest.raises(ValueError, match="Session Pooler"):
        hosted_dsn(dsn, PROJECT)


def test_hosted_dsn_rejects_project_and_libpq_address_override(monkeypatch):
    with pytest.raises(ValueError, match="^Format DATABASE_URL tidak valid[.]$"):
        is_supabase_database("not-a-valid-dsn")
    with pytest.raises(ValueError, match="Referensi"):
        hosted_dsn(DIRECT, "other")
    monkeypatch.setenv("PGHOSTADDR", "127.0.0.1")
    with pytest.raises(ValueError, match="Session Pooler"):
        hosted_dsn(DIRECT, PROJECT)


def test_login_verifier_restricts_api_token_destination():
    assert api_origin("http://127.0.0.1:8000/") == "http://127.0.0.1:8000"
    with pytest.raises(ValueError, match="loopback"):
        api_origin("https://localhost.example.invalid")


def test_catalog_preflight_reads_empty_and_migrated_local_postgres(tmp_path):
    pgserver = pytest.importorskip("pgserver")
    with pgserver.get_server(Path(tmp_path) / "db", cleanup_mode="delete") as server:
        dsn = server.get_uri()
        with psycopg.connect(dsn, autocommit=True) as conn:
            for role in ("anon", "authenticated", "service_role"):
                conn.execute(psycopg.sql.SQL("CREATE ROLE {}").format(psycopg.sql.Identifier(role)))
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            inspected = inspect(conn)
            assert inspected["connection"]["read_only"]
            assert inspected["piketopt_table_count"] == 0
            assert inspected["migration_history"] == {}
            with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
                conn.execute("CREATE SCHEMA no_write")
            conn.rollback()
        migrate(dsn)
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            inspected = inspect(conn)
            assert inspected["piketopt_table_count"] == 23
            assert inspected["piketopt_counts"] == dict.fromkeys(
                ("students", "profiles", "schedules", "execution_events"), 0
            )
            assert inspected["migration_history"]["piketopt_meta"] == ["202612120001_backend.sql"]
            assert inspected["integrity"]["enabled_triggers"] == 5
            assert all(row["rls"] for row in inspected["tables"] if row["schema"] == "piketopt")
            assert len(inspected["client_grants"]) == 3
            assert not any(
                row["schema_usage"] or row["accessible_tables"] for row in inspected["client_grants"]
            )
