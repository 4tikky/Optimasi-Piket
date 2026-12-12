"""Regenerate Dashboard SQL from the canonical migration and importer on disposable PostgreSQL."""

from pathlib import Path
from tempfile import TemporaryDirectory

import psycopg
from pgserver import get_server
from psycopg import sql
from psycopg.types.json import Jsonb

from backend.app.db import ROOT, Database, migrate
from scripts.import_demo_data import seed
from scripts.manual_supabase_schema import (
    CATALOG, CONFIGURE_CATALOG, DEFAULT_ACL_INFO, FUNCTION_BODY, PORTABLE_FUNCTION, PORTABLE_FUNCTION_NAMES,
    SCOPED_REVOKE, SECURITY_DETAILS,
)

DEST = ROOT / "supabase/manual_setup"
FILE = "202612120001_backend.sql"
TERM = "2026-GENAP"
PACKAGE_VERSION = "2.0.2"
SEED_TABLES = (
    "complexes", "students", "semesters", "memberships", "slots", "tasks",
    "commitments", "weeks", "availability", "regular_demand", "roan_participants",
    "weekly_tasks", "merges", "execution_events",
)
# Historical v1 comparison, with the same line-ending treatment for canonical function bodies.
LEGACY_CATALOG = f"""WITH rel AS (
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
       CASE WHEN {PORTABLE_FUNCTION} AND p.prosrc<>''
                 AND strpos(pg_get_functiondef(p.oid),p.prosrc)>0
            THEN overlay(pg_get_functiondef(p.oid) placing {FUNCTION_BODY}
                         from strpos(pg_get_functiondef(p.oid),p.prosrc) for length(p.prosrc))
            ELSE pg_get_functiondef(p.oid) END
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang
WHERE n.nspname='piketopt' AND p.prokind IN ('f','p')
UNION ALL
SELECT 'policy', r.relname || '.' || p.polname, '' FROM rel r JOIN pg_policy p ON p.polrelid=r.oid"""

LEGACY_GRANTS = """SELECT count(*) FROM (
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


def catalog_manifest(conn, catalog):
    expected = sorted(conn.execute(catalog).fetchall())
    # Preserve expected text byte-for-byte even if the generated SQL is pasted as CRLF.
    # The legacy function deparser returns physically multiline definitions.
    values = ",\n".join(
        "    (" + ", ".join(
            f"convert_from(decode('{value.encode('utf-8').hex()}','hex'),'UTF8')"
            if "\n" in value or "\r" in value else literal(value, conn)
            for value in row
        ) + ")"
        for row in expected
    )
    return f"""WITH expected(kind,name,definition) AS (VALUES
{values}
), actual AS (
{catalog}
)"""


CATALOG_DETAILS = """SELECT coalesce(e.kind,a.kind) AS kind,coalesce(e.name,a.name) AS name,
       e.definition AS expected,a.definition AS actual
FROM expected e FULL JOIN actual a USING (kind,name)
WHERE e.definition IS DISTINCT FROM a.definition"""


CATALOG_DIFFS = """(SELECT * FROM expected EXCEPT ALL SELECT * FROM actual)
    UNION ALL
    (SELECT * FROM actual EXCEPT ALL SELECT * FROM expected)"""


CATALOG_SUMMARY = """SELECT 'catalog_' || kinds.kind AS check_name, count(d.kind)::text AS actual, '0' AS expected
FROM (SELECT DISTINCT kind FROM expected UNION SELECT kind FROM actual) kinds
LEFT JOIN differences d ON d.kind=kinds.kind GROUP BY kinds.kind
UNION ALL SELECT 'application_tables',count(*)::text,'23' FROM actual
    WHERE kind='relation' AND definition LIKE 'r:%'
UNION ALL SELECT 'user_triggers',count(*)::text,'5' FROM actual WHERE kind='trigger'
UNION ALL SELECT 'private_grant_violations',(SELECT count(*) FROM security_issues)::text,'0'"""


# The same ACL predicates as v1, retaining the identities that the old count hid.
LEGACY_ACL_DETAILS = (
    LEGACY_GRANTS.removeprefix("SELECT count(*) FROM (").removesuffix(") AS exposed")
    .replace("SELECT n.oid", "SELECT 'schema' AS kind,n.nspname::text AS name")
    .replace("SELECT c.oid", "SELECT 'relation',format('%I.%I',n.nspname,c.relname)")
)


def catalog_context(manifest, security):
    return f"""{manifest},
differences AS ({CATALOG_DIFFS}),
security_issues AS ({security})"""


INSTALLER_OWNER = """SELECT 'installer_schema_owner' AS kind,nspname::text AS name,
       current_user::text AS expected,pg_get_userbyid(nspowner)::text AS actual
FROM pg_namespace WHERE nspname IN ('piketopt','piketopt_meta')
AND pg_get_userbyid(nspowner)<>current_user"""


def write(name, content):
    (DEST / name).write_text(content, encoding="utf-8", newline="\n")


def validation(checks, *, check_ledger=False):
    settings = CONFIGURE_CATALOG if check_ledger else """SET LOCAL search_path = pg_catalog;
SET LOCAL timezone = 'UTC';
SET LOCAL datestyle = 'ISO, YMD';
"""
    return f"""BEGIN READ ONLY;
{settings}{LEDGER_PROBE if check_ledger else ''}SELECT check_name,
    CASE WHEN actual=expected THEN 'PASS' ELSE 'STOP' END AS status, actual, expected
FROM (
{checks}
) checks ORDER BY check_name;
COMMIT;
"""


def verify_portable_function_bodies(conn):
    bodies = dict(conn.execute(f"""SELECT p.proname,p.prosrc
        FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang
        WHERE n.nspname='piketopt' AND {PORTABLE_FUNCTION}"""))
    if set(bodies) != set(PORTABLE_FUNCTION_NAMES):
        raise ValueError("Missing canonical functions for line-ending normalization")
    for name, body in bodies.items():
        # A conservative check for the simple canonical bodies. If their syntax changes,
        # review which newlines can be normalized without changing literal values.
        if any(token in body for token in ('$', '"', '\\', '--', '/*', '*/')) or any(
            line.count("'") % 2 for line in body.replace("\r\n", "\n").split("\n")
        ):
            raise ValueError(f"Review line-ending normalization for {name}: possible multiline literal")


def schema_package(conn):
    verify_portable_function_bodies(conn)
    canonical = (ROOT / "supabase/migrations" / FILE).read_text(encoding="utf-8")
    manifest = catalog_manifest(conn, CATALOG)
    legacy = catalog_manifest(conn, LEGACY_CATALOG)
    current_context = catalog_context(manifest, SECURITY_DETAILS)
    legacy_context = catalog_context(legacy, LEGACY_ACL_DETAILS)
    check = f"{current_context}\n{CATALOG_SUMMARY}"
    guard = f"""SELECT pg_catalog.pg_advisory_xact_lock(60510001);
SET LOCAL search_path = pg_catalog;
{LEDGER_PROBE}DO $guard$
BEGIN
    IF to_regnamespace('piketopt') IS NOT NULL OR to_regnamespace('piketopt_meta') IS NOT NULL
       OR {CLI_COUNT} <> '0' THEN
        RAISE EXCEPTION 'STOP: existing PiketOpt schema or conflicting/unrecognized migration ledger';
    END IF;
END $guard$;
"""
    canonical_block = f"""-- BEGIN CANONICAL MIGRATION
{canonical}-- END CANONICAL MIGRATION
"""
    metadata_ddl = """CREATE SCHEMA piketopt_meta;
REVOKE ALL ON SCHEMA piketopt_meta FROM PUBLIC;
CREATE TABLE piketopt_meta.migrations (name text PRIMARY KEY);
"""
    create = CONFIGURE_CATALOG + "SET LOCAL default_table_access_method = heap;\n"
    errors = f"""{current_context}
SELECT check_name AS kind,'' AS name,expected,actual
FROM ({CATALOG_SUMMARY}) summary WHERE actual IS DISTINCT FROM expected
UNION ALL
{CATALOG_DETAILS}
UNION ALL
SELECT * FROM security_issues
UNION ALL
{INSTALLER_OWNER}"""
    v2_rehearsal = f"""{current_context}
SELECT 'v2',CASE WHEN actual=expected THEN 'PASS' ELSE 'STOP' END,check_name,'',expected,actual
FROM ({CATALOG_SUMMARY}) summary
UNION ALL
SELECT 'v2_detail','STOP',kind,name,expected,actual FROM (
    {CATALOG_DETAILS}
    UNION ALL SELECT * FROM security_issues
    UNION ALL {INSTALLER_OWNER}
) details"""
    write("01_schema_migration.sql", f"""-- Phase 6.3A v{PACKAGE_VERSION}. Run the entire file.
BEGIN;
{guard}
{create}
{canonical_block}
{create}
{metadata_ddl}
{SCOPED_REVOKE}
DO $validate$
DECLARE failures jsonb;
BEGIN
    SELECT jsonb_agg(to_jsonb(problem)) INTO failures FROM (
        SELECT * FROM (
{errors}
        ) details ORDER BY kind,name LIMIT 12
    ) problem;
    IF failures IS NOT NULL THEN
        RAISE EXCEPTION 'STOP: schema or private grants differ from the canonical migration'
            USING DETAIL=failures::text,
                  HINT='Run 00b_schema_diagnostics.sql in full on the clean project to inspect all differences.';
    END IF;
END $validate$;

INSERT INTO piketopt_meta.migrations (name) VALUES ('{FILE}');
SELECT 'schema_installed' AS result, '{FILE}' AS application_migration;
COMMIT;
""")
    legacy_rehearsal = f"""{legacy_context}
SELECT 'v1',CASE WHEN actual=expected THEN 'PASS' ELSE 'STOP' END,check_name,'',expected,actual
FROM ({CATALOG_SUMMARY}) summary
UNION ALL
SELECT 'v1_detail','STOP',kind,name,expected,actual FROM ({CATALOG_DETAILS}) details
UNION ALL
SELECT 'v1_detail','STOP','legacy_' || kind || '_acl',name,'no PUBLIC or client grant',
       'legacy ACL predicate matched; see before_acl' FROM security_issues
UNION ALL
SELECT 'before_acl','INFO',kind,name,expected,actual FROM ({SECURITY_DETAILS}) details
UNION ALL
SELECT 'context','INFO',kind,name,expected,actual FROM ({DEFAULT_ACL_INFO}) details"""
    write("00b_schema_diagnostics.sql", f"""-- Phase 6.3A diagnostic v{PACKAGE_VERSION}. Execute this complete single DO statement.
-- Expected output transport: ERROR P6302: PIKETOPT_DIAGNOSTIC_COMPLETE <JSON>.
-- Read the JSON v2_passed flag; P6302 confirms delivery, not that checks passed.
DO $piketopt_diagnostics$
DECLARE
    -- Change these only if the SQL Editor truncates the JSON response.
    report_stage text := NULL;
    page_offset integer := 0;
    page_size integer := NULL;
    original_context jsonb;
    legacy_report jsonb;
    corrected_report jsonb;
    complete_report jsonb;
    page jsonb;
    matching_rows bigint;
    v2_passed boolean;
    payload jsonb;
BEGIN
    IF page_offset IS NULL OR page_offset < 0 OR page_size <= 0 OR (
        report_stage IS NOT NULL AND report_stage NOT IN ('context','v1','v1_detail','before_acl','v2','v2_detail')
    ) THEN
        RAISE EXCEPTION 'STOP: invalid diagnostic page settings';
    END IF;
    EXECUTE $fresh_install_guard$
{guard}
$fresh_install_guard$;
    SELECT jsonb_agg(to_jsonb(item)) INTO original_context FROM (
        SELECT 'context','INFO',key,'','informational',value FROM (VALUES
            ('server_version',current_setting('server_version')),
            ('role',current_user::text),
            ('quote_all_identifiers',current_setting('quote_all_identifiers')),
            ('standard_conforming_strings',current_setting('standard_conforming_strings')),
            ('default_table_access_method',current_setting('default_table_access_method'))
        ) AS context(key,value)
    ) AS item(stage,status,check_name,object_name,expected,actual);

    BEGIN
        EXECUTE $legacy_migration$
{canonical_block}
$legacy_migration$;
        PERFORM pg_catalog.set_config('search_path','pg_catalog',true);
        SELECT jsonb_agg(to_jsonb(item)) INTO legacy_report FROM (
{legacy_rehearsal}
        ) AS item(stage,status,check_name,object_name,expected,actual);
        RAISE SQLSTATE 'P6301' USING MESSAGE='PIKETOPT_REHEARSAL_ROLLBACK';
    EXCEPTION WHEN SQLSTATE 'P6301' THEN
        -- The exception rolls back the nested DDL. PL/pgSQL variables retain the report.
        IF SQLERRM <> 'PIKETOPT_REHEARSAL_ROLLBACK' OR legacy_report IS NULL THEN
            RAISE;
        END IF;
    END;

    BEGIN
        EXECUTE $corrected_migration$
{create}
{canonical_block}
{create}
{metadata_ddl}
{SCOPED_REVOKE}
$corrected_migration$;
        SELECT jsonb_agg(to_jsonb(item)) INTO corrected_report FROM (
{v2_rehearsal}
        ) AS item(stage,status,check_name,object_name,expected,actual);
        RAISE SQLSTATE 'P6301' USING MESSAGE='PIKETOPT_REHEARSAL_ROLLBACK';
    EXCEPTION WHEN SQLSTATE 'P6301' THEN
        IF SQLERRM <> 'PIKETOPT_REHEARSAL_ROLLBACK' OR corrected_report IS NULL THEN
            RAISE;
        END IF;
    END;

    IF pg_catalog.to_regnamespace('piketopt') IS NOT NULL OR pg_catalog.to_regnamespace('piketopt_meta') IS NOT NULL THEN
        RAISE EXCEPTION 'STOP: rehearsal rollback did not restore the fresh schema state';
    END IF;
    complete_report := original_context || legacy_report || corrected_report;
    v2_passed := EXISTS (
        SELECT 1 FROM jsonb_array_elements(corrected_report) item WHERE item->>'stage'='v2'
    ) AND NOT EXISTS (
        SELECT 1 FROM jsonb_array_elements(corrected_report) item WHERE item->>'status'<>'PASS'
    );

    SELECT count(*) INTO matching_rows
    FROM jsonb_array_elements(complete_report) item
    WHERE report_stage IS NULL OR item->>'stage'=report_stage;
    SELECT coalesce(jsonb_agg(item ORDER BY item->>'stage',item->>'status',item->>'check_name',
                                     item->>'object_name',item->>'actual',item->>'expected'),'[]'::jsonb)
    INTO page FROM (
        SELECT item FROM jsonb_array_elements(complete_report) item
        WHERE report_stage IS NULL OR item->>'stage'=report_stage
        ORDER BY item->>'stage',item->>'status',item->>'check_name',item->>'object_name',item->>'actual',item->>'expected'
        LIMIT page_size OFFSET page_offset
    ) items;
    payload := jsonb_build_object('version','{PACKAGE_VERSION}','rollback_verified',true,'v2_passed',v2_passed,
        'report_stage',report_stage,'page_offset',page_offset,'matching_rows',matching_rows,
        'returned_rows',jsonb_array_length(page),'rows',page);

    -- Return via the Dashboard error message; it does not need to surface NOTICE or a result grid.
    -- This final uncaught diagnostic signal also aborts the enclosing statement.
    RAISE SQLSTATE 'P6302' USING MESSAGE='PIKETOPT_DIAGNOSTIC_COMPLETE ' || payload::text;
END $piketopt_diagnostics$;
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
            conn.execute(CONFIGURE_CATALOG)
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
