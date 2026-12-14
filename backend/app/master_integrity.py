"""Protect master records against relational and historical JSON dependencies."""
from psycopg import sql
from psycopg.errors import LockNotAvailable

from .errors import APIError

# Row locks alone cannot protect references held only in JSON. These locks allow
# reads, but serialize the short check/write with operational writes and FOR UPDATE.
TABLES = (
    "assignments", "audit_logs", "availability", "commitments", "complexes", "execution_events",
    "fitness_history", "leaves", "memberships", "merges", "optimization_runs", "placement_requests",
    "profiles", "regular_demand", "repair_previews", "roan_participants", "schedule_versions", "schedules",
    "semester_group_capacity", "semester_slot_settings", "semesters", "slots", "students", "tasks",
    "weekly_tasks", "weeks",
)
HISTORICAL_JSON = {
    "execution_events": ("payload",),
    "fitness_history": ("payload",),
    "leaves": ("payload",),
    "optimization_runs": ("config", "diagnostics", "metrics"),
    "repair_previews": ("payload",),
    "schedule_versions": ("snapshot", "revision"),
    "schedules": ("workflow",),
    "weeks": ("historical_roster",),
    "audit_logs": ("detail",),
}
ALTERNATIVES = {
    "students": "Nonaktifkan santri melalui Data Induk untuk menjaga riwayat.",
    "semesters": "Pertahankan data semester dan gunakan arsip setelah semester berakhir.",
    "complexes": "Pertahankan kompleks agar pemetaan dan riwayat tidak berubah.",
    "slots": "Gunakan pengaturan kapasitas atau nonaktifkan slot untuk semester terkait.",
    "tasks": "Sesuaikan kapasitas atau status pada input Roan mingguan.",
}
MASTER_AUDIT = tuple(
    f"{kind}_{action}"
    for kind in ("STUDENT", "SEMESTER", "COMPLEX", "SLOT", "TASK")
    for action in ("CREATED", "EDITED", "DELETED")
)


def lock_master_data(db):
    try:
        db.execute(sql.SQL("LOCK TABLE {} IN EXCLUSIVE MODE NOWAIT").format(
            sql.SQL(", ").join(sql.Identifier("piketopt", table) for table in TABLES)
        ))
    except LockNotAvailable:
        raise APIError(409, "MASTER_BUSY", "Data sedang digunakan oleh proses lain. Coba lagi.") from None


def require_unused(db, table, record_id):
    foreign_keys = db.execute(
        """SELECT DISTINCT c.conrelid::regclass::text AS relation, n.nspname, t.relname, a.attname
        FROM pg_constraint c
        JOIN pg_class t ON t.oid=c.conrelid
        JOIN pg_namespace n ON n.oid=t.relnamespace
        JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=c.conkey[1]
        WHERE c.contype='f' AND c.confrelid=%s::regclass AND cardinality(c.conkey)=1
        ORDER BY relation, a.attname""",
        (f"piketopt.{table}",),
    ).fetchall()
    for row in foreign_keys:
        if db.execute(sql.SQL("SELECT 1 FROM {} WHERE {}=%s LIMIT 1").format(
            sql.Identifier(row["nspname"], row["relname"]), sql.Identifier(row["attname"]),
        ), (record_id,)).fetchone():
            break
    else:
        reference = json_reference(db, table, record_id)
        if reference is None:
            return
        row = {"relname": reference}
    raise APIError(409, "MASTER_IN_USE", f"Data masih dirujuk oleh catatan lain. {ALTERNATIVES[table]}",
                   {"source": row["relname"]})


def json_reference(db, table, record_id):
    sources = HISTORICAL_JSON
    if table == "complexes":
        sources = sources | {"tasks": ("payload",), "slots": ("payload",)}
    for relation, columns in sources.items():
        # JSONB serialization quotes whole values and object keys, including roster keys.
        # Catalog IDs also occur as segments of serialized assignment IDs.
        match = sql.SQL(" OR ").join(
            sql.SQL("strpos({0}::text,to_jsonb(%s::text)::text)>0").format(sql.Identifier(column))
            for column in columns
        )
        params = [record_id] * len(columns)
        if table in ("slots", "tasks") and relation != "audit_logs":
            match += sql.SQL(" OR ") + sql.SQL(" OR ").join(
                sql.SQL("strpos({}::text,%s)>0").format(sql.Identifier(column)) for column in columns
            )
            params += [f":{record_id}:"] * len(columns)
        query = sql.SQL("SELECT 1 FROM {} WHERE ({})").format(sql.Identifier(relation), match)
        if relation == "audit_logs":
            query += sql.SQL(" AND NOT (action=ANY(%s))")
            params.append(list(MASTER_AUDIT))
        if db.execute(query + sql.SQL(" LIMIT 1"), params).fetchone():
            return relation
    if table in ("slots", "tasks") and db.execute(
        "SELECT 1 FROM execution_events WHERE strpos(assignment_id,%s)>0 LIMIT 1", (f":{record_id}:",)
    ).fetchone():
        return "execution_events"
    return None
