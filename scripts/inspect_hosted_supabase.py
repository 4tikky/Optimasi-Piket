"""Inspect the selected hosted Supabase PostgreSQL database without writing data."""

import argparse
import json
import logging
import os
import re

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

from backend.app.supabase_tls import SupabaseCAError, ssl_root_cert

PROJECT = "lfgwrosendlnlqpznypr"
ORIGIN = f"https://{PROJECT}.supabase.co"
POOLER_HOST = re.compile(r"aws-\d+-[a-z0-9-]+\.pooler\.supabase\.com")


def connection_options(dsn):
    try:
        return conninfo_to_dict(dsn)
    except psycopg.ProgrammingError:
        raise ValueError("Format DATABASE_URL tidak valid.") from None


def is_supabase_database(dsn):
    hosts = connection_options(dsn).get("host", os.getenv("PGHOST", "")).split(",")
    return any(
        host.lower().endswith((".supabase.co", ".pooler.supabase.com", ".supabase.com"))
        for host in hosts
    )


def hosted_dsn(dsn, project):
    """Fence admin tools to the selected project and verified TLS transport."""
    if project != PROJECT:
        raise ValueError("Referensi proyek Supabase tidak cocok.")
    if not dsn:
        raise ValueError("Atur DATABASE_URL melalui berkas lingkungan privat atau pengelola secret.")
    config = connection_options(dsn)
    host = config.get("host", "")
    user = config.get("user", "")
    direct = host == f"db.{project}.supabase.co" and bool(user)
    pooler = POOLER_HOST.fullmatch(host) and user.rpartition(".")[2] == project
    if (
        not (direct or pooler)
        or config.get("port", "5432") != "5432"
        or config.get("sslmode") != "verify-full"
        or any(option in config for option in ("service", "hostaddr"))
        or any(os.getenv(name) for name in ("PGSERVICE", "PGHOSTADDR"))
    ):
        raise ValueError(
            "Gunakan Direct atau Session Pooler proyek yang dipilih, port 5432, dan sslmode=verify-full."
        )
    return make_conninfo(
        dsn, host=host, port=5432, sslrootcert=ssl_root_cert(config.get("sslrootcert", "system")), gssencmode="disable"
    )


def inspect(conn):
    conn.execute("SET TRANSACTION READ ONLY")
    conn.execute("SET LOCAL statement_timeout = '10s'")
    conn.execute("SET LOCAL search_path = pg_catalog")
    connection = conn.execute("""
        SELECT current_database() AS database, current_user AS role,
               current_setting('server_version') AS postgresql,
               current_setting('transaction_read_only') = 'on' AS read_only,
               (SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()) AS tls,
               has_database_privilege(current_database(), 'CREATE') AS can_create_schema
    """).fetchone()
    schemas = conn.execute("""
        SELECT nspname AS schema,
               has_schema_privilege(oid, 'USAGE') AS usage,
               has_schema_privilege(oid, 'CREATE') AS can_create
        FROM pg_namespace
        WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'
        ORDER BY nspname
    """).fetchall()
    tables = conn.execute("""
        SELECT n.nspname AS schema, c.relname AS name, c.relrowsecurity AS rls,
               c.reltuples::bigint AS estimated_rows, c.relowner = (SELECT oid
                   FROM pg_roles WHERE rolname = current_user) AS owned_by_connection_role
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind IN ('r','p') AND n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
        ORDER BY n.nspname, c.relname
    """).fetchall()
    private_tables = [table["name"] for table in tables if table["schema"] == "piketopt"]
    counts = {}
    for table in ("students", "profiles", "schedules", "execution_events"):
        if table in private_tables:
            counts[table] = conn.execute(
                sql.SQL("SELECT count(*) AS count FROM piketopt.{}").format(sql.Identifier(table))
            ).fetchone()["count"]

    history = {}
    for schema, field in (("piketopt_meta", "name"), ("supabase_migrations", "version")):
        table = "migrations" if schema == "piketopt_meta" else "schema_migrations"
        if any(row["schema"] == schema and row["name"] == table for row in tables):
            history[schema] = [
                row[field]
                for row in conn.execute(
                    sql.SQL("SELECT {} FROM {}.{} ORDER BY 1").format(
                        sql.Identifier(field), sql.Identifier(schema), sql.Identifier(table)
                    )
                )
            ]

    access = conn.execute("""
        SELECT r.rolname AS role,
               has_schema_privilege(r.oid, n.oid, 'USAGE') AS schema_usage,
               has_schema_privilege(r.oid, n.oid, 'CREATE') AS schema_create,
               (SELECT count(*) FROM pg_class c WHERE c.relnamespace = n.oid
                   AND c.relkind IN ('r','p') AND (
                       has_table_privilege(r.oid, c.oid, 'SELECT') OR
                       has_table_privilege(r.oid, c.oid, 'INSERT') OR
                       has_table_privilege(r.oid, c.oid, 'UPDATE') OR
                       has_table_privilege(r.oid, c.oid, 'DELETE')
                   )) AS accessible_tables
        FROM pg_roles r CROSS JOIN pg_namespace n
        WHERE r.rolname IN ('anon','authenticated','service_role') AND n.nspname = 'piketopt'
        ORDER BY r.rolname
    """).fetchall()
    integrity = conn.execute("""
        SELECT
            (SELECT count(*) FROM pg_constraint q JOIN pg_namespace n ON n.oid=q.connamespace
                WHERE n.nspname='piketopt' AND q.contype='p') AS primary_keys,
            (SELECT count(*) FROM pg_constraint q JOIN pg_namespace n ON n.oid=q.connamespace
                WHERE n.nspname='piketopt' AND q.contype='f') AS foreign_keys,
            (SELECT count(*) FROM pg_constraint q JOIN pg_namespace n ON n.oid=q.connamespace
                WHERE n.nspname='piketopt' AND q.contype='u') AS unique_constraints,
            (SELECT count(*) FROM pg_constraint q JOIN pg_namespace n ON n.oid=q.connamespace
                WHERE n.nspname='piketopt' AND q.contype='c') AS check_constraints,
            (SELECT count(*) FROM pg_indexes WHERE schemaname='piketopt') AS indexes,
            (SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
                JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='piketopt' AND NOT t.tgisinternal AND t.tgenabled <> 'D') AS enabled_triggers,
            (SELECT count(*) FROM pg_policies WHERE schemaname='piketopt') AS policies
    """).fetchone()
    return {
        "connection": connection,
        "schemas": schemas,
        "tables": tables,
        "piketopt_table_count": len(private_tables),
        "piketopt_counts": counts,
        "migration_history": history,
        "client_grants": access,
        "integrity": integrity,
        "auth_users_exists": any(row["schema"] == "auth" and row["name"] == "users" for row in tables),
    }


def main():
    from backend.app.db import CONNECT_TIMEOUT_SECONDS, Database
    from backend.app.db_diagnostics import log_failure, run_probe

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true", help="Log only one sanitized readiness result.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        if os.getenv("SUPABASE_URL", "").rstrip("/") != ORIGIN:
            raise ValueError("Atur SUPABASE_URL ke origin proyek yang dipilih.")
        dsn = hosted_dsn(os.getenv("DATABASE_URL"), PROJECT)
    except SupabaseCAError as exc:
        log_failure(logging.getLogger(__name__), exc, probe=True)
        raise SystemExit(1) from None
    except ValueError as exc:
        if args.probe:
            logging.error("postgres_probe category=configuration_invalid")
            raise SystemExit(1) from None
        raise SystemExit(str(exc)) from None

    if args.probe:
        raise SystemExit(0 if run_probe(Database(dsn)) else 1)

    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=CONNECT_TIMEOUT_SECONDS) as conn:
            result = inspect(conn)
            if not result["connection"]["tls"]:
                raise ValueError("PostgreSQL tidak melaporkan TLS untuk sesi aktif.")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except psycopg.Error as exc:
        log_failure(logging.getLogger(__name__), exc, probe=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
