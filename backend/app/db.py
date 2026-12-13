import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import TypeAdapter

ROOT = Path(__file__).resolve().parents[2]
CONNECT_TIMEOUT_SECONDS = 5
READINESS_QUERY = "SELECT 1 FROM profiles LIMIT 1"


def document(value):
    return Jsonb(TypeAdapter(type(value)).dump_python(value, mode="json"))


class Database:
    def __init__(self, dsn):
        self.dsn = dsn

    @contextmanager
    def transaction(self, *, read_only=False):
        with psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=CONNECT_TIMEOUT_SECONDS) as conn:
            if read_only:
                conn.execute("SET TRANSACTION READ ONLY")
            conn.execute("SET LOCAL search_path = piketopt, pg_catalog")
            conn.execute("SET LOCAL statement_timeout = '20s'")
            yield conn


def migrate(dsn, *, through=None):
    migrations = sorted((ROOT / "supabase/migrations").glob("*.sql"))
    if through is not None:
        if through not in {file.name for file in migrations}:
            raise ValueError("Unknown migration boundary")
        migrations = [file for file in migrations if file.name <= through]
    with psycopg.connect(dsn) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(60510001)")
        conn.execute("CREATE SCHEMA IF NOT EXISTS piketopt_meta")
        conn.execute("REVOKE ALL ON SCHEMA piketopt_meta FROM PUBLIC")
        conn.execute("CREATE TABLE IF NOT EXISTS piketopt_meta.migrations (name text PRIMARY KEY)")
        applied = {row[0] for row in conn.execute("SELECT name FROM piketopt_meta.migrations")}
        for file in migrations:
            if file.name not in applied:
                conn.execute(file.read_text())
                conn.execute("INSERT INTO piketopt_meta.migrations VALUES (%s)", (file.name,))


if __name__ == "__main__":
    migrate(os.environ["DATABASE_URL"])
