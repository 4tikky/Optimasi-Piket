from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from uuid import uuid4

from backend.app.db import Database, document
from backend.tests.test_persisted_api import BASE, SEMESTER, database, demo, ok
from backend.tests.test_temporal_integrity import slot_capacity, term
from piketopt.rescheduling.models import WIB


def clock(demo, value):
    demo.clock = datetime.fromisoformat(value).replace(tzinfo=WIB)


def choose(client, path, person, slot, *, replace=False):
    return client.post(path, headers=person, json={"slot_id": slot, "confirmed": True, "replace": replace})


def cancel(client, path, person, commitment_id):
    return client.post(f"{path}/{commitment_id}/cancel", headers=person)


def test_cancellation_retains_effective_history_and_releases_capacity(demo):
    clock(demo, "2026-05-01T09:00")
    admin, first, second = demo.headers(), demo.headers("S001"), demo.headers("S002")
    with demo.client() as client:
        semester = "QA-CANCEL-CAP"
        root = term(client, demo, semester, ["S001", "S002"])
        path = root + "/commitments"
        ok(slot_capacity(client, root, admin, "R021", 1))
        ok(client.put(root + "/commitment-period", headers=admin, json={"open": True}))
        original = ok(choose(client, path, first, "R021"), 201)
        assert cancel(client, path, second, original["id"]).status_code == 404
        assert cancel(client, path, admin, original["id"]).status_code == 403
        clock(demo, "2026-05-06T09:00")
        ok(client.put(root + "/commitment-period", headers=admin, json={"open": False}))
        assert cancel(client, path, first, original["id"]).json()["error"]["code"] == "COMMITMENT_CLOSED"
        ok(client.put(root + "/commitment-period", headers=admin, json={"open": True}))
        assert choose(client, path, second, "R021").json()["error"]["code"] == "SLOT_FULL"
        saved = ok(cancel(client, path, first, original["id"]))
        assert saved["status"] == "SUPERSEDED" and saved["effective_until"] == "2026-05-10"
        assert saved["cancellation_effective_from"] == "2026-05-11"
        assert cancel(client, path, first, original["id"]).status_code == 409
        history = ok(client.get(path + "/me", headers=first))
        assert history[0]["is_current"] and not history[0]["is_scheduled"]
        assert history[0]["current_until"] == "2026-05-10"
        with Database(demo.settings.dsn).transaction() as db:
            assert db.execute("SELECT span @> %s::date AS occupies, span @> %s::date AS released FROM commitment_intervals(%s) WHERE commitment_id=%s",
                              (date(2026, 5, 10), date(2026, 5, 11), semester, original["id"])).fetchone() == {
                                  "occupies": True, "released": False,
                              }
        matrix = ok(client.get(path + "/eligible", headers=second))
        assert next(row for row in matrix["items"] if row["id"] == "R021")["remaining"] == 1
        ok(choose(client, path, second, "R021"), 201)
        future = ok(choose(client, path, first, "R002"), 201)
        history = ok(client.get(path + "/me", headers=first))
        assert {row["id"] for row in history} == {future["id"], original["id"]}
        assert next(row for row in history if row["id"] == future["id"])["is_scheduled"]
        clock(demo, "2026-07-01T09:00")
        assert cancel(client, path, first, future["id"]).json()["error"]["code"] == "SEMESTER_ARCHIVED"


def test_cancellation_invalidates_only_affected_week_and_existing_draft(demo):
    clock(demo, "2026-01-31T09:00")
    admin, student = demo.headers(), demo.headers("S001")
    root = f"{BASE}/semesters/{SEMESTER}"
    path = root + "/commitments"
    with demo.client() as client:
        ok(client.put(root + "/commitment-period", headers=admin, json={"open": True}))
        run = ok(client.post(BASE + "/optimization/regular", headers=admin,
                             json={"semester_id": SEMESTER, "week": 5, "seed": 42}))
        assert run["status"] == "COMPLETED"
        original = next(row for row in ok(client.get(path + "/me", headers=student)) if row["status"] == "APPROVED")
        with Database(demo.settings.dsn).transaction() as db:
            before = db.execute("SELECT number,input_version FROM weeks WHERE semester_id=%s", (SEMESTER,)).fetchall()
        ok(cancel(client, path, student, original["id"]))
        stale = client.post(f"{BASE}/schedules/{run['schedule_id']}/publish", headers=admin,
                            json={"reason": "Uji draf usang setelah komitmen dibatalkan"})
        assert stale.status_code == 409 and stale.json()["error"]["code"] == "STALE_DRAFT"
        with Database(demo.settings.dsn).transaction() as db:
            after = db.execute("SELECT number,input_version FROM weeks WHERE semester_id=%s", (SEMESTER,)).fetchall()
            assert {row["number"]: row["input_version"] for row in after} == {
                row["number"]: row["input_version"] + (row["number"] >= 5) for row in before
            }
            assert db.execute("SELECT count(*) AS n FROM execution_events WHERE semester_id=%s", (SEMESTER,)).fetchone()["n"] == 583


def test_cancellation_with_published_assignment_directs_to_pengurus(demo):
    clock(demo, "2026-05-01T09:00")
    admin, student = demo.headers(), demo.headers("S001")
    with demo.client() as client:
        semester = "QA-CANCEL-PUBLISHED"
        root = term(client, demo, semester, ["S001"])
        path = root + "/commitments"
        ok(client.put(root + "/commitment-period", headers=admin, json={"open": True}))
        original = ok(choose(client, path, student, "R021"), 201)
        with Database(demo.settings.dsn).transaction() as db:
            schedule = uuid4()
            db.execute("INSERT INTO weeks(semester_id,number) VALUES (%s,1)", (semester,))
            db.execute("""INSERT INTO schedules (id,semester_id,week,kind,published,input_stamp)
                          VALUES (%s,%s,1,'REGULER',true,'[]')""", (schedule, semester))
            db.execute("""INSERT INTO schedule_versions (id,schedule_id,version,snapshot)
                          VALUES ('cancel-published-v0',%s,0,%s)""", (schedule, document({"assignments": []})))
            db.execute("""INSERT INTO assignments (schedule_id,version_id,id,student_id,semester_id,work_date,work_time)
                          VALUES (%s,'cancel-published-v0','cancel-published','S001',%s,'2026-05-09','07:00')""",
                       (schedule, semester))
        denied = cancel(client, path, student, original["id"])
        assert denied.status_code == 409 and "Hubungi Pengurus" in denied.json()["error"]["message"]
        assert ok(client.get(path + "/me", headers=student))[0]["status"] == "APPROVED"


def test_concurrent_cancellation_never_revokes_replacement(demo):
    clock(demo, "2026-05-01T09:00")
    admin, student = demo.headers(), demo.headers("S001")
    with demo.client() as client:
        root = term(client, demo, "QA-CANCEL-RACE", ["S001"])
        path = root + "/commitments"
        ok(client.put(root + "/commitment-period", headers=admin, json={"open": True}))
        original = ok(choose(client, path, student, "R021"), 201)

    def remove():
        with demo.client() as client:
            return cancel(client, path, student, original["id"]).status_code

    def replace():
        with demo.client() as client:
            return choose(client, path, student, "R002", replace=True).status_code

    with ThreadPoolExecutor(2) as pool:
        removal, replacement = pool.submit(remove), pool.submit(replace)
        assert removal.result() in {200, 409}
        assert replacement.result() == 201

    with demo.client() as client:
        records = ok(client.get(path + "/me", headers=student))
        assert [(row["slot_id"], row["status"]) for row in records if row["status"] == "APPROVED"] == [("R002", "APPROVED")]
        assert next(row for row in records if row["id"] == original["id"])["status"] == "REVOKED"
        assert cancel(client, path, student, original["id"]).status_code == 409
        current = next(row for row in records if row["slot_id"] == "R002")
        saved = ok(cancel(client, path, student, current["id"]))
        assert saved["status"] == "REVOKED" and saved["effective_until"] is None
        assert len(ok(client.get(path + "/me", headers=student))) == 2
