"""Regenerate Dashboard SQL from the canonical migration and importer on disposable PostgreSQL."""

from pathlib import Path
from tempfile import TemporaryDirectory

import psycopg
from pgserver import get_server
from psycopg import sql
from psycopg.types.json import Jsonb

from backend.app.db import ROOT, Database, migrate
from scripts.import_demo_data import seed

DEST = ROOT / "supabase/manual_setup"
FILE = "202612120001_backend.sql"
TERM = "2026-GENAP"
SEED_TABLES = (
    "complexes", "students", "semesters", "memberships", "slots", "tasks",
    "commitments", "weeks", "availability", "regular_demand", "roan_participants",
    "weekly_tasks", "merges", "execution_events",
)
# Catalog identities and definitions, with a fixed search_path for deparsing.
CATALOG = """WITH rel AS (
    SELECT c.* FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'piketopt' AND c.relkind IN ('r', 'p', 'S', 'v', 'm', 'f')
)
SELECT 'relation' AS kind, relname::text AS name,
       relkind::text || ':' || relrowsecurity || ':' || relforcerowsecurity AS definition FROM rel
UNION ALL
SELECT 'column', r.relname || '.' || a.attname,
       concat_ws('|', a.attnum, format_type(a.atttypid,a.atttypmod), a.attnotnull,
                 a.attidentity, a.attgenerated, coalesce(pg_get_expr(d.adbin,d.adrelid),''))
FROM rel r JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum>0 AND NOT a.attisdropped
LEFT JOIN pg_attrdef d ON d.adrelid=r.oid AND d.adnum=a.attnum
UNION ALL
SELECT 'constraint', r.relname || '.' || c.conname,
       pg_get_constraintdef(c.oid) || '|validated=' || c.convalidated
FROM rel r JOIN pg_constraint c ON c.conrelid=r.oid
UNION ALL
SELECT 'index', c.relname, pg_get_indexdef(c.oid) || '|valid=' || i.indisvalid
FROM rel r JOIN pg_index i ON i.indrelid=r.oid JOIN pg_class c ON c.oid=i.indexrelid
UNION ALL
SELECT 'trigger', r.relname || '.' || t.tgname, pg_get_triggerdef(t.oid) || '|' || t.tgenabled::text
FROM rel r JOIN pg_trigger t ON t.tgrelid=r.oid AND NOT t.tgisinternal
UNION ALL
SELECT 'function', p.proname || '(' || pg_get_function_identity_arguments(p.oid) || ')',
       pg_get_functiondef(p.oid)
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname='piketopt' AND p.prokind IN ('f','p')
UNION ALL
SELECT 'policy', r.relname || '.' || p.polname, '' FROM rel r JOIN pg_policy p ON p.polrelid=r.oid"""

GRANTS = """SELECT count(*) FROM (
    SELECT n.oid
    FROM pg_namespace n
    WHERE n.nspname IN ('piketopt','piketopt_meta') AND (
        EXISTS (SELECT 1 FROM aclexplode(n.nspacl) a WHERE a.grantee=0)
        OR EXISTS (
            SELECT 1 FROM pg_roles r WHERE r.rolname IN ('anon','authenticated','service_role')
            AND has_schema_privilege(r.oid,n.oid,'USAGE,CREATE')
        )
    )
    UNION ALL
    SELECT c.oid
    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','S','v','m','f')
    AND (
        EXISTS (SELECT 1 FROM aclexplode(c.relacl) a WHERE a.grantee=0)
        OR EXISTS (
            SELECT 1 FROM pg_attribute a CROSS JOIN LATERAL aclexplode(a.attacl) acl
            WHERE a.attrelid=c.oid AND acl.grantee=0
        )
        OR EXISTS (
            SELECT 1 FROM pg_roles r WHERE r.rolname IN ('anon','authenticated','service_role')
            AND CASE WHEN c.relkind='S' THEN has_sequence_privilege(r.oid,c.oid,'USAGE,SELECT,UPDATE')
                ELSE has_table_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
                  OR has_any_column_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,REFERENCES') END
        )
    )
) AS exposed"""


LEDGER_PROBE = f"""DO $ledger$
DECLARE
    cli_count bigint := 0;
    app_ok boolean;
BEGIN
    IF to_regnamespace('supabase_migrations') IS NOT NULL THEN
        IF NOT EXISTS (
            SELECT 1 FROM pg_attribute WHERE attrelid=to_regclass('supabase_migrations.schema_migrations')
            AND attname='version' AND NOT attisdropped
        ) THEN
            cli_count := -1;
        ELSIF NOT has_table_privilege(to_regclass('supabase_migrations.schema_migrations'),'SELECT')
           OR row_security_active(to_regclass('supabase_migrations.schema_migrations')::oid) THEN
            cli_count := -1;
        ELSE
            EXECUTE 'SELECT count(*) FROM supabase_migrations.schema_migrations WHERE version::text = $1'
                INTO cli_count USING '202612120001';
        END IF;
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_attribute a
        JOIN pg_constraint c ON c.conrelid=a.attrelid AND c.contype='p' AND c.convalidated
        WHERE a.attrelid=to_regclass('piketopt_meta.migrations')
        AND a.attname='name' AND a.atttypid='text'::regtype AND NOT a.attisdropped
        AND c.conkey=ARRAY[a.attnum]
        AND has_table_privilege(a.attrelid,'SELECT') AND NOT row_security_active(a.attrelid)
    ) THEN
        EXECUTE 'SELECT count(*) = 1 AND count(*) FILTER (WHERE name = $1) = 1 FROM piketopt_meta.migrations'
            INTO app_ok USING '{FILE}';
    END IF;
    PERFORM set_config('piketopt.manual_cli_count',cli_count::text,true);
    PERFORM set_config('piketopt.manual_ledger_status',
        CASE WHEN app_ok THEN 'ok' WHEN app_ok IS NULL THEN 'absent_or_invalid'
             ELSE 'unexpected_entries' END,true);
END $ledger$;
"""
CLI_COUNT = "current_setting('piketopt.manual_cli_count')"
LEDGER_STATUS = "current_setting('piketopt.manual_ledger_status')"


def literal(value, conn):
    return sql.Literal(value).as_string(conn)


def catalog_checks(conn):
    expected = sorted(conn.execute(CATALOG).fetchall())
    values = ",\n".join("    (" + ", ".join(literal(v, conn) for v in row) + ")" for row in expected)
    return f"""WITH expected(kind,name,definition) AS (VALUES
{values}
), actual AS (
{CATALOG}
), differences AS (
    (SELECT * FROM expected EXCEPT ALL SELECT * FROM actual)
    UNION ALL
    (SELECT * FROM actual EXCEPT ALL SELECT * FROM expected)
)
SELECT 'catalog_' || kinds.kind AS check_name, count(d.kind)::text AS actual, '0' AS expected
FROM (SELECT DISTINCT kind FROM expected UNION SELECT kind FROM actual) kinds
LEFT JOIN differences d ON d.kind=kinds.kind GROUP BY kinds.kind
UNION ALL SELECT 'application_tables',count(*)::text,'23' FROM actual
    WHERE kind='relation' AND definition LIKE 'r:%'
UNION ALL SELECT 'user_triggers',count(*)::text,'5' FROM actual WHERE kind='trigger'
UNION ALL SELECT 'private_grant_violations',({GRANTS})::text,'0'"""


def write(name, content):
    (DEST / name).write_text(content, encoding="utf-8")


def validation(checks, *, check_ledger=False):
    return f"""BEGIN READ ONLY;
SET LOCAL search_path = pg_catalog;
SET LOCAL timezone = 'UTC';
SET LOCAL datestyle = 'ISO, YMD';
{LEDGER_PROBE if check_ledger else ''}SELECT check_name, CASE WHEN actual=expected THEN 'PASS' ELSE 'STOP' END AS status, actual, expected
FROM (
{checks}
) checks ORDER BY check_name;
COMMIT;
"""


def schema_package(conn):
    canonical = (ROOT / "supabase/migrations" / FILE).read_text()
    check = catalog_checks(conn)
    write("01_schema_migration.sql", f"""-- Generated from supabase/migrations/{FILE}; run the entire file.
BEGIN;
SELECT pg_catalog.pg_advisory_xact_lock(60510001);
SET LOCAL search_path = pg_catalog;
{LEDGER_PROBE}DO $guard$
BEGIN
    IF to_regnamespace('piketopt') IS NOT NULL OR to_regnamespace('piketopt_meta') IS NOT NULL
       OR {CLI_COUNT} <> '0' THEN
        RAISE EXCEPTION 'STOP: existing PiketOpt schema or conflicting/unrecognized migration ledger';
    END IF;
END $guard$;

-- BEGIN CANONICAL MIGRATION
{canonical}-- END CANONICAL MIGRATION

SET LOCAL search_path = pg_catalog;
DO $validate$
BEGIN
    IF EXISTS (SELECT 1 FROM (
{check}
    ) checks WHERE actual IS DISTINCT FROM expected) THEN
        RAISE EXCEPTION 'STOP: schema or private grants differ from the canonical migration';
    END IF;
END $validate$;

CREATE SCHEMA piketopt_meta;
REVOKE ALL ON SCHEMA piketopt_meta FROM PUBLIC;
CREATE TABLE piketopt_meta.migrations (name text PRIMARY KEY);
DO $validate_meta$
BEGIN
    IF ({GRANTS}) <> 0 THEN
        RAISE EXCEPTION 'STOP: unexpected client grants in PiketOpt schemas';
    END IF;
END $validate_meta$;
INSERT INTO piketopt_meta.migrations (name) VALUES ('{FILE}');
SELECT 'schema_installed' AS result, '{FILE}' AS application_migration;
COMMIT;
""")
    return f"""({check})
UNION ALL SELECT 'application_ledger',{LEDGER_STATUS},'ok'
UNION ALL SELECT 'cli_version_collision_or_invalid',{CLI_COUNT},'0'"""


def get_seed_rows(conn, table):
    return conn.execute(
        sql.SQL("SELECT * FROM piketopt.{} AS row ORDER BY to_jsonb(row)::text COLLATE \"C\"")
        .format(sql.Identifier(table))
    ).fetchall()


def seed_package(conn):
    counts = []
    inserts = []
    for table in SEED_TABLES:
        rows = get_seed_rows(conn, table)
        counts.append((table, f"SELECT count(*) FROM piketopt.{table}", len(rows)))
        digest = f"""SELECT md5(coalesce(string_agg(encoded, E'\\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.{table} AS row) snapshot"""
        counts.append((f"{table}_row_checksum", digest, conn.execute(digest).fetchone()[0]))
        jsonb_columns = {
            number - 1 for (number,) in conn.execute(
                """SELECT attnum FROM pg_attribute
                   WHERE attrelid=%s::regclass AND atttypid='jsonb'::regtype""", (f"piketopt.{table}",)
            )
        }
        for start in range(0, len(rows), 200):
            values = ",\n".join(
                "(" + ", ".join(literal(Jsonb(v) if i in jsonb_columns and v is not None else v, conn)
                                for i, v in enumerate(row)) + ")"
                for row in rows[start:start + 200]
            )
            inserts.append(f"INSERT INTO pg_temp.{table} VALUES\n{values};")
    tables = ", ".join(literal(t, conn) for t in SEED_TABLES)
    app_tables = [row[0] for row in conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname='piketopt' ORDER BY tablename"
    )]
    qualified_tables = ", ".join(f"piketopt.{table}" for table in app_tables)
    stages = "\n".join(
        f"CREATE TEMP TABLE {t} (LIKE piketopt.{t}) ON COMMIT DROP;" for t in SEED_TABLES
    )
    insert_sql = "\n\n".join(inserts)
    write("03_seed_synthetic_data.sql", f"""-- Generated by the canonical b_with_history importer. Run as a single transaction.
BEGIN;
SET LOCAL search_path = pg_catalog;
SET LOCAL timezone = 'UTC';
SET LOCAL datestyle = 'ISO, YMD';
SELECT pg_advisory_xact_lock(60510002);
{LEDGER_PROBE}DO $guard$
BEGIN
    IF {LEDGER_STATUS} <> 'ok' OR {CLI_COUNT} <> '0' THEN
        RAISE EXCEPTION 'STOP: expected single application migration';
    END IF;
END $guard$;
LOCK TABLE {qualified_tables} IN SHARE ROW EXCLUSIVE MODE;
{stages}

{insert_sql}

DO $seed$
DECLARE target text;
DECLARE has_rows boolean;
DECLARE differs boolean;
DECLARE empty_database boolean := true;
BEGIN
    FOREACH target IN ARRAY ARRAY[{", ".join(literal(t, conn) for t in app_tables)}]
    LOOP
        EXECUTE format('SELECT EXISTS (SELECT 1 FROM piketopt.%I)',target) INTO has_rows;
        empty_database := empty_database AND NOT has_rows;
    END LOOP;
    FOREACH target IN ARRAY ARRAY[{tables}]
    LOOP
        IF empty_database THEN
            EXECUTE format('INSERT INTO piketopt.%I SELECT * FROM pg_temp.%I',target,target);
        END IF;
        EXECUTE format(
            'SELECT EXISTS ((TABLE piketopt.%1$I EXCEPT ALL TABLE pg_temp.%1$I)
               UNION ALL (TABLE pg_temp.%1$I EXCEPT ALL TABLE piketopt.%1$I))',target
        ) INTO differs;
        IF differs THEN
            RAISE EXCEPTION 'STOP: existing data differs from the approved synthetic seed in %',target;
        END IF;
    END LOOP;
    IF empty_database THEN
        RAISE NOTICE 'Synthetic seed imported';
    ELSE
        RAISE NOTICE 'Exact synthetic seed already present; no rows changed';
    END IF;
END $seed$;
SELECT 'seed_verified' AS result, (SELECT count(*) FROM piketopt.students) AS students,
       (SELECT count(*) FROM piketopt.execution_events) AS historical_executions;
COMMIT;
""")
    metrics = [
        ("complex_distribution", """SELECT string_agg(complex_id || '=' || n, ', ' ORDER BY complex_id COLLATE "C")
            FROM (SELECT complex_id,count(*) n FROM piketopt.students GROUP BY complex_id) s"""),
        ("active_synthetic_semester", f"""SELECT count(*) FROM piketopt.semesters
            WHERE id='{TERM}' AND active AND synthetic"""),
        ("non_synthetic_or_inactive_students", "SELECT count(*) FROM piketopt.students WHERE NOT synthetic OR NOT active"),
        ("non_synthetic_semesters", "SELECT count(*) FROM piketopt.semesters WHERE NOT synthetic"),
        ("approved_commitments", "SELECT count(*) FROM piketopt.commitments WHERE status='APPROVED'"),
        ("approved_slot_overflows", """SELECT count(*) FROM (
            SELECT c.slot_id FROM piketopt.commitments c
            WHERE c.status='APPROVED' GROUP BY c.slot_id
            HAVING count(*) > 5) violations"""),
        ("regular_demand_workers", "SELECT sum(workers) FROM piketopt.regular_demand"),
        ("largest_approved_commitment_slot", """SELECT max(n) FROM (
            SELECT count(*) n FROM piketopt.commitments WHERE status='APPROVED' GROUP BY slot_id) slots"""),
        ("roan_participation_by_status", """SELECT string_agg(status || '=' || n, ', ' ORDER BY status COLLATE "C")
            FROM (SELECT status,count(*) n FROM piketopt.roan_participants GROUP BY status) counts"""),
        ("roan_capacity_by_status", """SELECT string_agg(status || '=' || capacity, ', ' ORDER BY status COLLATE "C")
            FROM (SELECT status,sum(capacity) capacity FROM piketopt.weekly_tasks GROUP BY status) counts"""),
        ("roan_capacity", "SELECT sum(capacity) FROM piketopt.weekly_tasks"),
        ("history_by_week", """SELECT string_agg(week || '=' || n, ', ' ORDER BY week)
            FROM (SELECT payload->>'minggu' AS week,count(*) n FROM piketopt.execution_events GROUP BY 1) h"""),
        ("unexpected_execution", f"""SELECT count(*) FROM piketopt.execution_events WHERE semester_id<>'{TERM}'
            OR NOT historical_import OR NOT terminal OR schedule_id IS NOT NULL OR version_id IS NOT NULL
            OR event_id NOT LIKE 'DEMO:%' OR (payload->>'minggu')::int NOT BETWEEN 1 AND 4
            OR payload->>'minggu' IS NULL OR payload->>'sumber_pelaksanaan' IS DISTINCT FROM 'IMPOR_SINTETIS'"""),
        ("memberships_without_active_approved_commitment", """SELECT count(*) FROM piketopt.memberships m
            WHERE NOT m.active OR NOT EXISTS (SELECT 1 FROM piketopt.commitments c WHERE
                c.semester_id=m.semester_id AND c.student_id=m.student_id AND c.status='APPROVED')"""),
    ]
    weekly = ("weeks", "availability", "regular_demand", "roan_participants", "weekly_tasks", "merges")
    for table in weekly:
        column = "number" if table == "weeks" else "week"
        metrics.append((f"{table}_out_of_scope",
                        f"SELECT count(*) FROM piketopt.{table} WHERE semester_id<>'{TERM}' OR {column}<>5"))
    for table in ("memberships", "commitments"):
        metrics.append((f"{table}_out_of_scope",
                        f"SELECT count(*) FROM piketopt.{table} WHERE semester_id<>'{TERM}'"))
    for table in set(app_tables).difference(SEED_TABLES, {"profiles"}):
        metrics.append((f"unseeded_{table}", f"SELECT count(*) FROM piketopt.{table}"))
    counts.extend((name, query, conn.execute(query).fetchone()[0]) for name, query in sorted(metrics))
    return "\nUNION ALL\n".join(
        f"SELECT '{name}' AS check_name, ({query})::text AS actual, {literal(str(expected), conn)} AS expected"
        for name, query, expected in counts
    )


def local_server(directory):
    return get_server(Path(directory) / "db", cleanup_mode="delete")


def main():
    with TemporaryDirectory(prefix="piketopt-sql-") as directory, local_server(directory) as server:
        dsn = server.get_uri()
        migrate(dsn)
        with Database(dsn).transaction() as conn:
            seed(conn)
        with psycopg.connect(dsn) as conn:
            conn.execute("SET LOCAL search_path=pg_catalog")
            conn.execute("SET LOCAL timezone='UTC'")
            conn.execute("SET LOCAL datestyle='ISO, YMD'")
            schema = schema_package(conn)
            data = seed_package(conn)
    write("02_schema_validation.sql", validation(schema, check_ledger=True))
    write("04_seed_validation.sql", validation(data))
    auth = """SELECT 'active_synthetic_admin',count(*)::text,'1'
FROM piketopt.profiles p JOIN auth.users u ON u.id=p.subject
WHERE p.role='ADMIN' AND p.active AND p.synthetic AND p.student_id IS NULL
UNION ALL
SELECT 'active_synthetic_student_with_active_commitment',count(*)::text,'1'
FROM piketopt.profiles p JOIN auth.users u ON u.id=p.subject
JOIN piketopt.students s ON s.id=p.student_id
JOIN piketopt.memberships m ON m.student_id=s.id
JOIN piketopt.semesters term ON term.id=m.semester_id
JOIN piketopt.commitments c ON c.semester_id=m.semester_id AND c.student_id=m.student_id
WHERE p.role='STUDENT' AND p.active AND p.synthetic AND s.active AND s.synthetic
  AND term.active AND term.synthetic AND m.active AND c.status='APPROVED'
UNION ALL SELECT 'setup_profiles_total', count(*)::text,'2' FROM piketopt.profiles"""
    write("06_final_validation.sql", validation(f"{schema}\nUNION ALL\n{data}\nUNION ALL\n{auth}", check_ledger=True))


if __name__ == "__main__":
    main()
