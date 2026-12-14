from datetime import datetime
from uuid import uuid4

from backend.app.db import Database, document
from backend.tests.test_persisted_api import BASE, SEMESTER, database, demo, ok
from backend.tests.test_temporal_integrity import term
from piketopt.rescheduling.models import WIB

REASON = {"reason": "Penonaktifan keanggotaan untuk uji lokal"}


def test_all_memberships_excludes_inactive_and_only_reactivates_explicitly(demo):
    admin = demo.headers()
    with demo.client() as client:
        ok(client.post(BASE + "/students", headers=admin, json={
            "id": "QA-INACTIVE", "complex_id": "AB Atas", "active": False,
        }), 201)
        path = term(client, demo, "QA-BULK-ALL", ["S001", "S002"]) + "/memberships"
        ok(client.put(path, headers=admin, json={"student_id": "S002", "active": False, **REASON}))
        values = {"mode": "all"}
        preview = ok(client.post(path + "/bulk/preview", headers=admin, json=values))
        assert [preview[key] for key in ("eligible", "existing", "added", "excluded", "inactive_memberships")] == [98, 2, 96, 1, 1]
        assert ok(client.get(path + "/manage", headers=admin))["registered"] == 2
        assert ok(client.post(path + "/bulk", headers=admin, json=values)) == preview
        repeated = ok(client.post(path + "/bulk", headers=admin, json=values))
        assert repeated["added"] == 0 and repeated["skipped"] == 98
        roster = ok(client.get(path + "/manage", headers=admin))
        assert roster["active_students"] == 98 and roster["registered"] == 98
        assert next(row for row in roster["items"] if row["id"] == "S002")["membership_active"] is False
        reactivated = ok(client.post(path + "/bulk", headers=admin, json=values | {"reactivate": True}))
        assert reactivated["reactivated"] == 1


def test_selected_memberships_admin_duplicate_and_invalid_id_rollback(demo):
    admin, student = demo.headers(), demo.headers("S001")
    with demo.client() as client:
        path = term(client, demo, "QA-BULK-SELECT", []) + "/memberships"
        action = {"mode": "selected", "student_ids": ["S003", "S003", "S004"]}
        assert client.get(path + "/manage", headers=student).status_code == 403
        assert client.post(path + "/bulk/preview", headers=student, json=action).status_code == 403
        assert client.post(path + "/bulk", headers=student, json=action).status_code == 403
        invalid = action | {"student_ids": [*action["student_ids"], "QA-UNKNOWN"]}
        assert ok(client.post(path + "/bulk/preview", headers=admin, json=invalid))["rejected"] == ["QA-UNKNOWN"]
        assert client.post(path + "/bulk", headers=admin, json=invalid).status_code == 422
        assert ok(client.get(path + "/manage", headers=admin))["registered"] == 0
        assert ok(client.post(path + "/bulk", headers=admin, json=action))["added"] == 2
        assert ok(client.post(path + "/bulk", headers=admin, json=action))["skipped"] == 2


def test_copy_only_memberships_from_archived_source_preserves_history(demo):
    admin = demo.headers()
    old_clock = demo.clock
    with Database(demo.settings.dsn).transaction() as db:
        db.execute("UPDATE students SET active=false WHERE id='S010'")
    try:
        demo.clock = datetime(2026, 7, 1, tzinfo=WIB)
        with demo.client() as client:
            source = f"{BASE}/semesters/{SEMESTER}"
            earlier = term(client, demo, "QA-COPY-TARGET", ["S001"], starts="2026-07-06", ends="2026-08-02")
            assert client.post(source + "/memberships/bulk", headers=admin, json={"mode": "all"}).status_code == 409
            ok(client.post(source + "/archive", headers=admin, json={"approve": True, **REASON}))
            assert client.post(source + "/memberships/bulk", headers=admin, json={"mode": "all"}).status_code == 409
            path = earlier + "/memberships"
            action = {"mode": "copy", "source_semester_id": SEMESTER}
            preview = ok(client.post(path + "/bulk/preview", headers=admin, json=action))
            assert [preview[key] for key in ("source", "target", "eligible", "existing", "excluded", "added")] == [
                SEMESTER, "QA-COPY-TARGET", 97, 1, 1, 96,
            ]
            assert ok(client.post(path + "/bulk", headers=admin, json=action)) == preview
        with Database(demo.settings.dsn).transaction() as db:
            for table in ("commitments", "weeks", "schedules", "execution_events", "optimization_runs"):
                assert db.execute(f"SELECT 1 FROM {table} WHERE semester_id='QA-COPY-TARGET'").fetchone() is None
            assert db.execute("SELECT count(*) AS n FROM execution_events WHERE semester_id=%s", (SEMESTER,)).fetchone()["n"] == 583
            assert db.execute("SELECT count(*) AS n FROM commitments WHERE semester_id=%s", (SEMESTER,)).fetchone()["n"] == 98
    finally:
        demo.clock = old_clock
        with Database(demo.settings.dsn).transaction() as db:
            db.execute("UPDATE students SET active=true WHERE id='S010'")


def test_bulk_deactivation_protects_published_assignments_and_previous_roster(demo):
    admin = demo.headers()
    old_clock = demo.clock
    demo.clock = datetime(2026, 6, 1, tzinfo=WIB)
    try:
        with demo.client() as client:
            semester = "QA-BULK-REMOVE"
            root = term(client, demo, semester, ["S001", "S002", "S003"], starts="2026-06-08", ends="2026-07-05")
            ok(client.put(root + "/commitments/manual", headers=admin, json={"student_id": "S001", "slot_id": "R001", **REASON}))
            schedule = uuid4()
            with Database(demo.settings.dsn).transaction() as db:
                db.execute("INSERT INTO weeks(semester_id,number) VALUES (%s,1),(%s,2),(%s,3)", (semester, semester, semester))
                db.execute("""INSERT INTO schedules(id,semester_id,week,kind,published,input_stamp)
                              VALUES (%s,%s,3,'REGULER',true,'[]')""", (schedule, semester))
                db.execute("""INSERT INTO schedule_versions(id,schedule_id,version,snapshot)
                              VALUES ('bulk-fixture-v0',%s,0,%s)""", (schedule, document({"assignments": []})))
                db.execute("""INSERT INTO assignments(schedule_id,version_id,id,student_id,semester_id,work_date,work_time)
                              VALUES (%s,'bulk-fixture-v0','bulk-published','S002',%s,'2026-06-22','07:00')""",
                           (schedule, semester))
            demo.clock = datetime(2026, 6, 16, tzinfo=WIB)
            payload = {"mode": "deactivate", "student_ids": ["S001", "S002"]}
            path = root + "/memberships/bulk"
            assert client.post(path, headers=admin, json=payload).status_code == 422
            blocked = client.post(path, headers=admin, json=payload | REASON)
            assert blocked.status_code == 409
            assert blocked.json()["error"]["code"] == "PUBLISHED_ASSIGNMENT_REPAIR_REQUIRED"
            assert blocked.json()["error"]["details"]["assignments"][0]["student_id"] == "S002"
            with Database(demo.settings.dsn).transaction() as db:
                assert db.execute("SELECT count(*) AS n FROM memberships WHERE semester_id=%s AND active", (semester,)).fetchone()["n"] == 3
                assert db.execute("SELECT status FROM commitments WHERE semester_id=%s", (semester,)).fetchone()["status"] == "APPROVED"
            assert ok(client.post(path, headers=admin, json=payload | REASON | {"student_ids": ["S001", "S003"]}))["deactivated"] == 2
            with Database(demo.settings.dsn).transaction() as db:
                assert db.execute("SELECT active FROM students WHERE id='S001'").fetchone()["active"]
                assert db.execute("SELECT active FROM memberships WHERE semester_id=%s AND student_id='S001'", (semester,)).fetchone()["active"] is False
                assert db.execute("SELECT historical_roster FROM weeks WHERE semester_id=%s AND number=1", (semester,)).fetchone()["historical_roster"]["S001"]
                assert db.execute("SELECT input_version FROM weeks WHERE semester_id=%s AND number=2", (semester,)).fetchone()["input_version"] == 1
                assert db.execute("SELECT status,effective_until FROM commitments WHERE semester_id=%s", (semester,)).fetchone()["status"] == "SUPERSEDED"
                assert db.execute("SELECT id FROM assignments WHERE schedule_id=%s", (schedule,)).fetchone()["id"] == "bulk-published"
    finally:
        demo.clock = old_clock
