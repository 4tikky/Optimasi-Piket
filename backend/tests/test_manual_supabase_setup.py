"""Exercise the Dashboard SQL against disposable PostgreSQL, never a configured DSN."""

import json
import os
import subprocess
from pathlib import Path
from uuid import UUID

import psycopg
import pytest
from psycopg import sql

from backend.app.db import ROOT, Database, migrate
from scripts.import_demo_data import seed

pgserver = pytest.importorskip("pgserver")
PACKAGE = ROOT / "supabase/manual_setup"
PSQL = Path(pgserver.__file__).parent / "pginstall/bin/psql"
ADMIN = str(UUID(int=1))
STUDENT = str(UUID(int=2))
OTHER = str(UUID(int=3))
EMPTY_UUID = str(UUID(int=0))
DIAGNOSTIC_SOURCE = PACKAGE / "00b_schema_diagnostics.sql"
DIAGNOSTIC_MESSAGE = "PIKETOPT_DIAGNOSTIC_COMPLETE "


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        if binary_dir := os.environ.get("PIKETOPT_MANUAL_PG_BIN"):
            patch.setattr(pgserver._commands, "POSTGRES_BIN_PATH", Path(binary_dir))
        with pgserver.get_server(tmp_path_factory.mktemp("manual-sql") / "db", cleanup_mode="delete") as pg:
            with psycopg.connect(pg.get_uri(), autocommit=True) as conn:
                conn.execute("""CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role BYPASSRLS;
                    CREATE ROLE piketopt_test_reader; GRANT piketopt_test_reader TO authenticated""")
                print(f"Manual SQL PostgreSQL {conn.info.server_version}")
            yield pg


@pytest.fixture
def fresh(server, request):
    name = request.node.name.removeprefix("test_")
    with psycopg.connect(server.get_uri(), autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    dsn = server.get_uri(database=name)
    with psycopg.connect(dsn) as conn:
        conn.execute("CREATE SCHEMA auth; CREATE TABLE auth.users (id uuid PRIMARY KEY)")
        with conn.cursor() as cursor:
            cursor.executemany("INSERT INTO auth.users VALUES (%s)", [(ADMIN,), (STUDENT,), (OTHER,)])
    return dsn


def run(dsn, prefix, *, replace=None, failure=None):
    path = next(PACKAGE.glob(f"{prefix}_*.sql"))
    command = [str(PSQL), "-X", "-A", "-t", "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose",
               "--dbname", dsn, "-f", "-"]
    clean_env = {key: val for key, val in os.environ.items()
                 if not key.startswith("PG") and key not in {"DATABASE_URL", "PIKETOPT_TEST_DSN"}}
    source = path.read_text()
    if replace:
        source = replace(source)
    result = subprocess.run(command, input=source, capture_output=True, text=True, env=clean_env, check=False)
    if failure:
        assert result.returncode != 0 and failure in result.stderr, result
        return result.stderr
    assert result.returncode == 0, result.stderr
    return result.stdout


def psql_diagnostics(dsn, *, replace=None):
    error = run(dsn, "00b", replace=replace, failure=f"P6302: {DIAGNOSTIC_MESSAGE}")
    primary = next(line for line in error.splitlines() if DIAGNOSTIC_MESSAGE in line)
    return json.loads(primary.split(DIAGNOSTIC_MESSAGE, 1)[1])


def driver_diagnostics(connection, source):
    with pytest.raises(psycopg.Error) as error:
        with connection.cursor() as cursor:
            # Psycopg otherwise uses simple protocol for parameterless SQL.
            cursor.execute(source, prepare=False, binary=not isinstance(cursor, psycopg.ClientCursor))
    assert error.value.sqlstate == "P6302", error.value
    assert error.value.diag.message_primary.startswith(DIAGNOSTIC_MESSAGE)
    return json.loads(error.value.diag.message_primary.removeprefix(DIAGNOSTIC_MESSAGE))


def diagnostic_checks(report, **fields):
    return [row for row in report["rows"] if all(row[key] == value for key, value in fields.items())]


def query(dsn, statement):
    with psycopg.connect(dsn) as conn:
        cursor = conn.execute(statement)
        while cursor.nextset():
            pass
        if cursor.description:
            return cursor.fetchall()


def snapshot(dsn):
    result = {}
    with psycopg.connect(dsn) as conn:
        conn.execute("SET LOCAL timezone='UTC'")
        for (table,) in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='piketopt'"):
            result[table] = conn.execute(
                sql.SQL("SELECT to_jsonb(t)::text FROM piketopt.{} t ORDER BY 1").format(sql.Identifier(table))
            ).fetchall()
    return result


def link(source, *, admin=ADMIN, student=STUDENT, approved="S001"):
    return (source.replace(EMPTY_UUID, admin, 1).replace(EMPTY_UUID, student, 1)
            .replace("'S001'", f"'{approved}'", 1))


def assert_checks_pass(output):
    checks = [line for line in output.splitlines() if "|" in line]
    assert checks
    assert all(line.split("|")[1] == "PASS" for line in checks), output


def test_dashboard_end_to_end(server, fresh):
    assert "potential_conflict|CLEAR_FRESH_INSTALL" in run(fresh, "00")
    assert query(fresh, "SELECT to_regnamespace('piketopt')") == [(None,)]
    assert "schema_installed|202612120001_backend.sql" in run(fresh, "01")
    assert "potential_conflict|STOP_EXISTING_PIKETOPT_SCHEMA_OR_LEDGER" in run(fresh, "00")
    assert_checks_pass(run(fresh, "02"))
    run(fresh, "01", failure="existing PiketOpt schema")
    assert "seed_verified|98|583" in run(fresh, "03")
    assert_checks_pass(run(fresh, "04"))
    expected = snapshot(fresh)
    assert len(expected) == 23
    assert "seed_verified|98|583" in run(fresh, "03")
    assert snapshot(fresh) == expected

    with psycopg.connect(server.get_uri(), autocommit=True) as conn:
        conn.execute("CREATE DATABASE manual_reference")
    reference = server.get_uri(database="manual_reference")
    migrate(reference)
    with Database(reference).transaction() as db:
        assert seed(db)["historical_executions"] == 583
    assert snapshot(reference) == expected
    reference_checks = run(reference, "02")
    # Python uses the same DDL; the manual hosted installer additionally removes PUBLIC function EXECUTE.
    stopped = [line.split("|")[0] for line in reference_checks.splitlines() if "|STOP|" in line]
    assert stopped == ["private_grant_violations"]

    def structural(output):
        return [line for line in output.splitlines() if line.startswith("catalog_")]
    assert structural(reference_checks) == structural(run(fresh, "02"))
    assert_checks_pass("\n".join(structural(reference_checks)))
    migrate(fresh)
    assert query(fresh, "TABLE piketopt_meta.migrations") == [("202612120001_backend.sql",)]

    # Check actual enforcement, not merely the presence of foreign key definitions.
    with psycopg.connect(fresh) as conn, pytest.raises(psycopg.errors.ForeignKeyViolation):
        conn.execute("INSERT INTO piketopt.memberships(semester_id,student_id) VALUES ('2026-GENAP','missing')")
    with psycopg.connect(fresh) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute("SET LOCAL ROLE authenticated; SELECT * FROM piketopt.students")

    run(fresh, "05", failure="supply two distinct")
    run(fresh, "05", replace=lambda script: link(script, admin=str(UUID(int=4))), failure="must exist")
    run(fresh, "05", replace=lambda script: link(script, approved="missing"), failure="lacks an active")
    assert "setup_profiles_total|STOP|0|2" in run(fresh, "06")
    assert "profiles_linked|1|1" in run(fresh, "05", replace=link)
    assert "profiles_linked|1|1" in run(fresh, "05", replace=link)
    run(fresh, "05", replace=lambda script: link(script, student=OTHER), failure="profile conflicts")
    assert_checks_pass(run(fresh, "06"))
    assert query(fresh, "SELECT count(*) FROM auth.users") == [(3,)]
    assert query(fresh, "SELECT role,student_id FROM piketopt.profiles ORDER BY role") == [
        ("ADMIN", None), ("STUDENT", "S001"),
    ]
    assert "seed_verified|98|583" in run(fresh, "03")


def test_schema_rollback_and_cli_collision(fresh):
    run(fresh, "01", replace=lambda s: s.replace("COMMIT;", "SELECT 1 / 0;\nCOMMIT;"),
        failure="division by zero")
    assert query(fresh, "SELECT to_regnamespace('piketopt'),to_regnamespace('piketopt_meta')") == [(None, None)]
    query(fresh, """CREATE SCHEMA supabase_migrations;
        CREATE TABLE supabase_migrations.schema_migrations(version text PRIMARY KEY);
        INSERT INTO supabase_migrations.schema_migrations VALUES ('202612120001') RETURNING version""")
    assert "STOP_CLI_VERSION_ALREADY_PRESENT" in run(fresh, "00")
    run(fresh, "01", failure="conflicting/unrecognized migration ledger")
    query(fresh, """UPDATE supabase_migrations.schema_migrations
        SET version='199901010001' RETURNING version""")
    assert "CLEAR_UNRELATED_CLI_LEDGER" in run(fresh, "00")
    run(fresh, "01")
    assert query(fresh, "TABLE supabase_migrations.schema_migrations") == [("199901010001",)]


def test_seed_rollback_and_conflicting_data(fresh):
    run(fresh, "01")
    run(fresh, "03", replace=lambda s: s.replace("COMMIT;", "SELECT 1 / 0;\nCOMMIT;"),
        failure="division by zero")
    assert all(not rows for rows in snapshot(fresh).values())
    query(fresh, "INSERT INTO piketopt.complexes VALUES ('OTHER','AB') RETURNING id")
    run(fresh, "03", failure="existing data differs")
    assert query(fresh, "TABLE piketopt.complexes") == [("OTHER", "AB")]
    assert query(fresh, "SELECT count(*) FROM piketopt.students") == [(0,)]


def test_validation_detects_catalog_and_grant_drift(fresh):
    run(fresh, "01")
    query(fresh, """ALTER TABLE piketopt.students DISABLE ROW LEVEL SECURITY;
        GRANT SELECT (id) ON piketopt.students TO anon;
        SELECT 1""")
    output = run(fresh, "02")
    assert "catalog_relation|STOP|" in output
    assert "private_grant_violations|STOP|" in output



def test_legacy_catalog_quoting_and_rollback_only_diagnostic(fresh):
    def enable_quoting(source):
        return "SET quote_all_identifiers=on;\n" + source

    report = psql_diagnostics(fresh, replace=enable_quoting)
    assert diagnostic_checks(report, stage="v1", status="STOP", check_name="catalog_column")
    index_diffs = diagnostic_checks(report, stage="v1_detail", status="STOP", check_name="index")
    assert index_diffs and all(row["expected"] != row["actual"] for row in index_diffs)
    assert report["v2_passed"] and not diagnostic_checks(report, stage="v2_detail")
    assert diagnostic_checks(report, stage="v2", status="PASS", check_name="application_tables",
                             expected="23", actual="23")
    assert report["rollback_verified"]
    assert query(fresh, "SELECT to_regnamespace('piketopt'),to_regnamespace('piketopt_meta')") == [(None, None)]
    run(fresh, "01", replace=enable_quoting)
    assert_checks_pass(run(fresh, "02", replace=enable_quoting))


def test_inherited_default_grants_repaired_only_on_private_objects(fresh):
    query(fresh, """ALTER DEFAULT PRIVILEGES GRANT SELECT ON TABLES TO piketopt_test_reader;
        ALTER DEFAULT PRIVILEGES GRANT USAGE ON SEQUENCES TO piketopt_test_reader;
        ALTER DEFAULT PRIVILEGES GRANT EXECUTE ON FUNCTIONS TO service_role;
        CREATE SCHEMA unrelated;
        CREATE TABLE unrelated.keep_grant (id int)""")
    report = psql_diagnostics(fresh)
    assert diagnostic_checks(report, stage="v1", status="STOP", check_name="private_grant_violations")
    assert diagnostic_checks(report, stage="v1_detail", status="STOP", check_name="legacy_relation_acl",
                             object_name="piketopt.students")
    assert any("authenticated SELECT via piketopt_test_reader" in row["actual"]
               for row in diagnostic_checks(report, stage="before_acl"))
    assert any("service_role EXECUTE" in row["actual"] for row in diagnostic_checks(report, stage="before_acl"))
    assert report["v2_passed"]
    run(fresh, "01")
    assert_checks_pass(run(fresh, "02"))
    assert query(fresh, """SELECT has_table_privilege('authenticated','unrelated.keep_grant','SELECT'),
        has_table_privilege('authenticated','piketopt.students','SELECT'),
        has_table_privilege('authenticated','piketopt_meta.migrations','SELECT'),
        has_sequence_privilege('authenticated','piketopt.audit_logs_id_seq','USAGE'),
        has_function_privilege('service_role','piketopt.guard_commitment()','EXECUTE')""") == [
        (True, False, False, False, False),
    ]
    query(fresh, "CREATE TABLE unrelated.future (id int)")
    assert query(fresh, "SELECT has_table_privilege('authenticated','unrelated.future','SELECT')") == [(True,)]


def test_unfixable_role_privileges_stop_and_roll_back(fresh):
    query(fresh, "GRANT pg_read_all_data TO anon")
    try:
        report = psql_diagnostics(fresh)
        assert diagnostic_checks(report, stage="v1", status="STOP", check_name="private_grant_violations")
        leftover = diagnostic_checks(report, stage="v2_detail", status="STOP", check_name="client_privilege",
                                     object_name="SCHEMA piketopt", expected="none")
        assert any(row["actual"].startswith("anon USAGE") for row in leftover)
        assert not report["v2_passed"] and report["rollback_verified"]
        run(fresh, "01", failure="schema or private grants differ from the canonical migration")
        assert query(fresh, "SELECT to_regnamespace('piketopt'),to_regnamespace('piketopt_meta')") == [(None, None)]
    finally:
        query(fresh, "REVOKE pg_read_all_data FROM anon")


def test_real_foreign_key_drift_blocks_ledger(fresh):
    def drop_fk(source):
        return source.replace("DO $validate$", """
            ALTER TABLE piketopt.students DROP CONSTRAINT students_complex_id_fkey;
            DO $validate$
        """, 1)

    run(fresh, "01", replace=drop_fk, failure="students.students_complex_id_fkey")
    assert query(fresh, "SELECT to_regnamespace('piketopt'),to_regnamespace('piketopt_meta')") == [(None, None)]


def test_rehearsal_and_install_with_non_superuser_owner(fresh):
    query(fresh, """CREATE ROLE piketopt_test_installer;
        DO $grant$ BEGIN
            EXECUTE format('GRANT CREATE ON DATABASE %I TO piketopt_test_installer',current_database());
        END $grant$""")

    def as_installer(source):
        return "SET ROLE piketopt_test_installer;\n" + source

    report = psql_diagnostics(fresh, replace=as_installer)
    assert diagnostic_checks(report, stage="v2", status="PASS", check_name="private_grant_violations",
                             expected="0", actual="0")
    assert report["v2_passed"] and not diagnostic_checks(report, stage="v2_detail")
    run(fresh, "01", replace=as_installer)
    assert_checks_pass(run(fresh, "02", replace=as_installer))
    assert query(fresh, """SELECT pg_get_userbyid(nspowner) FROM pg_namespace
        WHERE nspname IN ('piketopt','piketopt_meta') ORDER BY nspname""") == [
        ("piketopt_test_installer",), ("piketopt_test_installer",),
    ]



def test_legacy_temp_relation_is_dropped_at_a_commit_boundary(fresh):
    with psycopg.connect(fresh, autocommit=True) as conn:
        conn.execute("BEGIN")
        conn.execute("CREATE TEMP TABLE piketopt_schema_diagnostics(stage text) ON COMMIT DROP")
        assert conn.execute(
            "SELECT to_regclass('pg_temp.piketopt_schema_diagnostics') IS NOT NULL"
        ).fetchone() == (True,)
        conn.execute("COMMIT")
        with pytest.raises(psycopg.errors.UndefinedTable) as error:
            conn.execute("INSERT INTO pg_temp.piketopt_schema_diagnostics VALUES ('context')")
        assert error.value.sqlstate == "42P01"


@pytest.mark.parametrize("factory", [psycopg.ClientCursor, psycopg.Cursor], ids=["simple", "extended"])
def test_diagnostic_full_payload_through_driver_rolls_back(fresh, factory):
    source = DIAGNOSTIC_SOURCE.read_text()
    clean = """SELECT to_regnamespace('piketopt'),to_regnamespace('piketopt_meta'),
        to_regclass('pg_temp.piketopt_schema_diagnostics'),
        to_regclass('piketopt_meta.migrations')"""
    query(fresh, """CREATE SCHEMA unrelated;
        CREATE TABLE unrelated.keep_grant (id int);
        GRANT SELECT ON unrelated.keep_grant TO authenticated""")
    with psycopg.connect(fresh, autocommit=True, cursor_factory=factory) as conn:
        conn.execute("SET search_path=public,auth")
        conn.execute("SET quote_all_identifiers=on")
        report = driver_diagnostics(conn, source)
        assert report["version"] == "2.0.1" and report["v2_passed"] and report["rollback_verified"]
        assert report["returned_rows"] == report["matching_rows"] == len(report["rows"])
        assert diagnostic_checks(report, stage="v1_detail", status="STOP", check_name="index")
        assert diagnostic_checks(report, stage="before_acl", check_name="non_owner_acl")
        assert diagnostic_checks(report, stage="v2", check_name="application_tables", expected="23", actual="23")
        assert conn.execute(clean).fetchone() == (None, None, None, None)
        assert conn.execute("SHOW search_path").fetchone() == ("public, auth",)
        assert conn.execute("SHOW quote_all_identifiers").fetchone() == ("on",)
    assert query(fresh, clean) == [(None, None, None, None)]
    assert query(fresh, """SELECT has_table_privilege('authenticated','unrelated.keep_grant','SELECT'),
        pg_try_advisory_xact_lock(60510001)""") == [(True, True)]


def test_diagnostics_pages_preserve_check_status_and_expected_actual(fresh):
    source = DIAGNOSTIC_SOURCE.read_text()
    page_source = source.replace("report_stage text := NULL;", "report_stage text := 'v1_detail';", 1)
    page_source = page_source.replace("page_size integer := NULL;", "page_size integer := 3;", 1)
    query(fresh, "GRANT pg_read_all_data TO anon")
    try:
        with psycopg.connect(fresh, autocommit=True) as conn:
            conn.execute("SET quote_all_identifiers=on")
            complete = driver_diagnostics(conn, source)
            expected = diagnostic_checks(complete, stage="v1_detail")
            assert len(expected) > 3
            assert not complete["v2_passed"]
            assert diagnostic_checks(complete, stage="v2_detail", status="STOP")
            for offset in (0, 3):
                paged = driver_diagnostics(conn, page_source.replace("page_offset integer := 0;",
                                                                     f"page_offset integer := {offset};", 1))
                assert paged["page_offset"] == offset and paged["returned_rows"] == 3
                assert paged["matching_rows"] == len(expected)
                assert not paged["v2_passed"] and paged["rollback_verified"]
                assert paged["rows"] == expected[offset:offset + 3]
                assert all(row["expected"] != row["actual"] for row in paged["rows"])
    finally:
        query(fresh, "REVOKE pg_read_all_data FROM anon")
