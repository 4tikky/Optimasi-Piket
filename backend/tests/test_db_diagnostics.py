import logging
from contextlib import contextmanager

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.db import CONNECT_TIMEOUT_SECONDS, READINESS_QUERY, Database, migrate
from backend.app.db_diagnostics import failure_details, run_probe
from backend.app.main import create_app
from scripts import inspect_hosted_supabase

PRIVATE_MARKER = "private-fixture-value"
PRIVATE_PASSWORD = "fixture-password-value"
PRIVATE_TOKEN = "fixture-access-token-value"
SETTINGS = Settings("unused", "https://piketopt.example.invalid", environment="test")


@pytest.mark.parametrize(
    ("error_type", "message", "expected", "sqlstate"),
    [
        (psycopg.OperationalError, "could not translate host name", "dns_resolution_failure", "unavailable"),
        (psycopg.OperationalError, "Connection refused", "tcp_connection_refused", "unavailable"),
        (psycopg.OperationalError, "Connection timed out", "tcp_timeout", "unavailable"),
        (psycopg.OperationalError, "SSL error: certificate verify failed", "tls_certificate_verification_failure", "unavailable"),
        (psycopg.OperationalError, "SSL error: certificate has expired", "tls_certificate_expired", "unavailable"),
        (psycopg.OperationalError, "certificate verify failed: unable to get local issuer certificate", "tls_trust_chain_failure", "unavailable"),
        (psycopg.OperationalError, "SSL error: tls alert handshake failure", "tls_other_failure", "unavailable"),
        (psycopg.OperationalError, "server certificate for database does not match host name", "tls_hostname_verification_failure", "unavailable"),
        (psycopg.errors.InvalidPassword, "password authentication failed", "invalid_database_credentials", "28P01"),
        (psycopg.OperationalError, "password authentication failed", "invalid_database_credentials", "unavailable"),
        (psycopg.OperationalError, "FATAL: Tenant or user not found", "session_pooler_authentication_failure", "unavailable"),
        (psycopg.errors.InvalidPassword, "Tenant or user not found", "session_pooler_authentication_failure", "28P01"),
        (psycopg.errors.InvalidAuthorizationSpecification, "no pg_hba.conf entry", "database_authentication_failure", "28000"),
        (psycopg.OperationalError, "connection timeout expired", "postgres_connection_timeout", "unavailable"),
        (psycopg.errors.InsufficientPrivilege, "permission denied for table profiles", "insufficient_privileges", "42501"),
        (psycopg.errors.QueryCanceled, "canceling statement due to statement timeout", "query_timeout", "57014"),
        (psycopg.errors.QueryCanceled, "canceling statement due to user request", "query_canceled", "57014"),
        (psycopg.errors.UndefinedTable, "relation missing", "schema_not_ready", "42P01"),
        (psycopg.OperationalError, "unexpected connection failure", "operational_error", "unavailable"),
    ],
)
def test_failure_details_allowlisted(error_type, message, expected, sqlstate):
    error = error_type(f"{message}: {PRIVATE_MARKER}")
    assert failure_details(error) == (expected, error_type.__name__, sqlstate)


class FailingDatabase:
    def __init__(self, failure):
        self.failure = failure
        self.attempts = []

    @contextmanager
    def transaction(self, *, read_only=False):
        self.attempts.append(read_only)
        if self.failure:
            raise self.failure
        yield self

    def execute(self, sql):
        assert sql == READINESS_QUERY


def test_ready_logs_category_without_raw_error(caplog):
    app = create_app(SETTINGS)
    dsn = f"postgresql://{PRIVATE_MARKER}:{PRIVATE_PASSWORD}@postgres.example.invalid/test"
    failure = psycopg.errors.InsufficientPrivilege(f"permission denied for {dsn}; token {PRIVATE_TOKEN}")
    app.state.db = FailingDatabase(failure)
    with TestClient(app) as client:
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert "category=insufficient_privileges exception=InsufficientPrivilege sqlstate=42501" in caplog.text
    for value in (dsn, PRIVATE_MARKER, PRIVATE_PASSWORD, PRIVATE_TOKEN):
        assert value not in caplog.text + response.text
    assert app.state.db.attempts == [True]


@pytest.mark.parametrize("enabled", [False, True])
def test_startup_probe_is_opt_in_and_failure_does_not_block_health(enabled, caplog):
    settings = Settings("unused", SETTINGS.supabase_url, database_startup_probe=enabled)
    app = create_app(settings)
    app.state.db = FailingDatabase(psycopg.OperationalError(f"Connection refused for {PRIVATE_MARKER}"))

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/health").status_code == 200

    assert app.state.db.attempts == ([True] if enabled else [])
    assert caplog.text.count("postgres_probe category=tcp_connection_refused") == int(enabled)
    assert PRIVATE_MARKER not in caplog.text


def test_cli_probe_reuses_hosted_guard_and_logs_only_category(monkeypatch, caplog):
    monkeypatch.setattr("sys.argv", ["inspect_hosted_supabase", "--probe"])
    monkeypatch.setenv("SUPABASE_URL", inspect_hosted_supabase.ORIGIN)
    monkeypatch.setenv("DATABASE_URL", PRIVATE_MARKER)

    def validate(dsn, project):
        assert dsn == PRIVATE_MARKER and project == inspect_hosted_supabase.PROJECT
        return dsn

    database = FailingDatabase(psycopg.errors.InvalidPassword(f"password authentication failed for {PRIVATE_MARKER}"))
    monkeypatch.setattr(inspect_hosted_supabase, "hosted_dsn", validate)
    monkeypatch.setattr("backend.app.db.Database", lambda dsn: database)
    with pytest.raises(SystemExit) as exc:
        inspect_hosted_supabase.main()

    assert exc.value.code == 1
    assert database.attempts == [True]
    assert "category=invalid_database_credentials exception=InvalidPassword sqlstate=28P01" in caplog.text
    assert PRIVATE_MARKER not in caplog.text


def test_probe_selects_existing_profile_table_in_read_only_transaction(tmp_path, caplog):
    pgserver = pytest.importorskip("pgserver")
    with pgserver.get_server(tmp_path / "db", cleanup_mode="delete") as server:
        database = Database(server.get_uri())
        assert not run_probe(database)
        assert "category=schema_not_ready" in caplog.text

        migrate(server.get_uri())
        with database.transaction(read_only=True) as conn:
            assert conn.execute("SHOW transaction_read_only").fetchone()["transaction_read_only"] == "on"
            assert conn.info.get_parameters()["connect_timeout"] == str(CONNECT_TIMEOUT_SECONDS)
            with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
                conn.execute("DELETE FROM profiles")

        with caplog.at_level(logging.INFO):
            assert run_probe(database)
        assert "postgres_probe category=ready" in caplog.text
