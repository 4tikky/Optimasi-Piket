"""Run non-destructive schema checks against an initialized PostgreSQL database."""

import argparse
import json
import os

from backend.app.context import context
from backend.app.db import Database
from backend.app.optimizer import diagnostics
from piketopt.rescheduling.models import REGULAR, ROAN


def inspect(db, semester_id=None, week=None):
    tables = db.execute("""SELECT c.relname,c.relrowsecurity FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                        WHERE n.nspname='piketopt' AND c.relkind='r' ORDER BY c.relname""").fetchall()
    counts = db.execute("""SELECT (SELECT count(*) FROM students WHERE synthetic) AS synthetic_students,
              (SELECT count(*) FROM execution_events WHERE historical_import) AS historical_executions,
              (SELECT count(*) FROM schedules WHERE published) AS published_schedules""").fetchone()
    privilege_leaks = db.execute("""SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role')
                                  AND has_schema_privilege(rolname,'piketopt','USAGE')""").fetchall()
    result = {
        "postgresql": db.execute("SHOW server_version").fetchone()["server_version"],
        "tables": len(tables),
        "row_level_security": bool(tables) and all(row["relrowsecurity"] for row in tables),
        "client_schema_privilege_leaks": privilege_leaks,
        "counts": counts,
    }
    if semester_id and week:
        fixture, ledger, _ = context(db, semester_id, week, active=False)
        result["feasibility"] = {kind: diagnostics(fixture, ledger, kind) for kind in (REGULAR, ROAN)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--semester")
    parser.add_argument("--week", type=int)
    args = parser.parse_args()
    if bool(args.semester) != bool(args.week):
        parser.error("Gunakan --semester dan --week bersamaan.")
    with Database(os.environ["DATABASE_URL"]).transaction() as db:
        result = inspect(db, args.semester, args.week)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["row_level_security"] or result["client_schema_privilege_leaks"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
