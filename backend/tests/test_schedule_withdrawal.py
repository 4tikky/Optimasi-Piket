from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from statistics import pvariance

from backend.app import operational, optimizer
from backend.app.context import context
from backend.app.db import Database, document
from backend.tests.test_multiweek_rotation import REASON, TARGET, optimize, prepare, repeated_workers
from backend.tests.test_persisted_api import BASE, database, demo, ok
from piketopt.regular import RegularProblem
from piketopt.rescheduling.models import WIB


CONFIRM = REASON | {"confirmed": True}


def test_withdraw_three_weeks_and_publish_rotated_replacements(demo, monkeypatch):
    admin, student = demo.headers(), demo.headers("S001")
    store = Database(demo.settings.dsn)
    with demo.client() as client:
        prepare(client, demo)

        def generate(number):
            run = ok(optimize(client, admin, number))
            assert run["status"] == "COMPLETED"
            return f"{BASE}/schedules/{run['schedule_id']}", run

        def publish(path):
            return ok(client.post(path + "/publish", headers=admin, json=REASON))

        def withdraw(path, body=CONFIRM, headers=admin):
            return client.post(path + "/withdraw", headers=headers, json=body)

        def versions(path):
            return ok(client.get(path + "/versions", headers=admin))

        def student_ids():
            return {item["id"] for item in ok(client.get(
                f"{BASE}/schedules?semester_id={TARGET}&kind=regular", headers=student,
            ))["items"]}

        # Reproduce published roots created before the projection fix.
        with monkeypatch.context() as earlier:
            def legacy(_db, week, ledger, stamp, _now):
                return stamp, ledger.state(week), {}
            earlier.setattr(optimizer, "regular_planning", legacy)
            earlier.setattr(operational, "regular_planning", legacy)
            old = [generate(number)[0] for number in (1, 2, 3)]
            before = [publish(path)["assignments"] for path in old]
        assert repeated_workers(before) == [48, 48]
        historical_versions = {path: versions(path) for path in old}
        old_ids = {path.rsplit("/", 1)[1] for path in old}
        assert student_ids() == old_ids  # S001 is assigned in the pre-fix fixture.
        with store.transaction() as db:
            historical_ledger = db.execute("SELECT * FROM execution_events ORDER BY event_id").fetchall()
        fourth, _ = generate(4)
        assert ok(client.get(fourth, headers=admin))["publication"]["allowed"]

        assert withdraw(old[2], headers=student).status_code == 403
        for invalid in (REASON, REASON | {"confirmed": False}, {"reason": " ", "confirmed": True}):
            assert withdraw(old[2], invalid).status_code == 422
        blocked = withdraw(old[0])
        assert blocked.status_code == 409
        assert blocked.json()["error"]["code"] == "WITHDRAWAL_LATER_PUBLISHED"
        assert "minggu 3" in blocked.json()["error"]["message"]

        # An active lock and a repair preview are both rejected without changing publication.
        item = before[2][0]
        lock = f"{old[2]}/assignments/{item['assignment_id']}/lock"
        for locked in (True, False):
            ok(client.put(lock, headers=admin, json=REASON | {"locked": locked}))
            if locked:
                assert withdraw(old[2]).json()["error"]["code"] == "WITHDRAWAL_LOCKED"
        repair = f"{BASE}/rescheduling/{old[2].rsplit('/', 1)[1]}/regular/preview"
        preview = ok(client.post(repair, headers=admin, json={"method": "exact"}))
        assert withdraw(old[2]).json()["error"]["code"] == "WITHDRAWAL_REPAIR"
        ok(client.post(f"{BASE}/rescheduling/previews/{preview['preview_id']}/cancel", headers=admin, json=REASON))

        # Concurrent requests serialize on the semester and yield exactly one withdrawal.
        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = list(pool.map(withdraw, (old[2], old[2])))
        assert sorted(response.status_code for response in attempts) == [200, 409]
        assert client.post(fourth + "/publish", headers=admin, json=REASON).json()["error"]["code"] == "STALE_DRAFT"
        for path in reversed(old[:2]):
            assert ok(withdraw(path))["withdrawn"]
        assert not student_ids()
        for path in old:
            assert client.get(path, headers=student).status_code == 404
            assert client.get(path + "/versions", headers=student).status_code == 404
            detail = ok(client.get(path, headers=admin))
            assert detail["withdrawn"] and not detail["published"] and not detail["publication"]["allowed"]
            assert versions(path) == historical_versions[path]
            assert client.post(path + "/publish", headers=admin, json=REASON).json()["error"]["code"] == "SCHEDULE_WITHDRAWN"

        replacements, after = [], []
        for number in (1, 2, 3):
            path, run = generate(number)
            replacements.append(path)
            assert run["diagnostics"]["planning"]["projected_assignments"] == 48 * (number - 1)
            rows = ok(client.get(path, headers=admin))["snapshot"]["assignments"]
            with store.transaction() as db:
                week, ledger, _ = context(db, TARGET, number)
                problem = RegularProblem(week, ledger.state(week))
                assert not problem.validate(problem.encode([dict(row, slot_id=row["key"]) for row in rows]))
            assert len(rows) == 48 and max(Counter(row["key"] for row in rows).values()) == 2
            after.append(rows)
        assert repeated_workers(after) == [12, 12]
        old_counts, new_counts = (Counter(row["santri_id"] for rows in sample for row in rows) for sample in (before, after))
        assert pvariance(new_counts[p] for p in week.people) < pvariance(old_counts[p] for p in week.people)
        assert len(new_counts) == 98
        assert not student_ids()
        for path in replacements:
            publish(path)
        assert student_ids() == {path.rsplit("/", 1)[1] for path, rows in zip(replacements, after)
                                 if any(row["santri_id"] == "S001" for row in rows)}
        assert all(versions(path) == historical_versions[path] for path in old)
        with store.transaction() as db:
            assert db.execute("SELECT * FROM execution_events ORDER BY event_id").fetchall() == historical_ledger
            audit = db.execute("""SELECT object_id,subject,detail FROM audit_logs
                                  WHERE action='SCHEDULE_PUBLICATION_WITHDRAWN' ORDER BY id""").fetchall()
            assert [row["object_id"] for row in audit] == [path.rsplit("/", 1)[1] for path in reversed(old)]
            assert all(row["subject"] and row["detail"]["reason"] == REASON["reason"] for row in audit)

        first_assignment = after[0][0]
        ok(client.post(
            f"{BASE}/leave-requests", headers=demo.headers(first_assignment["santri_id"]),
            json=REASON | {"schedule_id": replacements[0].rsplit("/", 1)[1],
                           "assignment_id": first_assignment["assignment_id"]},
        ), 201)
        assert withdraw(replacements[0]).json()["error"]["code"] == "WITHDRAWAL_LEAVE"
        roan = ok(client.post(
            f"{BASE}/optimization/roan", headers=admin,
            json={"semester_id": TARGET, "week": 2, "seed": 42, "provisional_reason": REASON["reason"]},
        ))
        assert roan["status"] == "COMPLETED"
        publish(f"{BASE}/schedules/{roan['schedule_id']}")
        assert withdraw(replacements[1]).json()["error"]["code"] == "WITHDRAWAL_PUBLISHED_ROAN"

        # Use an immutable fixture event on a still-future assignment to isolate the
        # execution safeguard from the independent first-start safeguard.
        future = replacements[2].rsplit("/", 1)[1]
        with store.transaction() as db:
            db.execute("""INSERT INTO execution_events
                          SELECT 'withdrawal-guard-event',semester_id,id,schedule_id,version_id,false,
                                 student_id,NULL,%s,%s,false
                          FROM assignments WHERE version_id=%s LIMIT 1""",
                       (demo.clock, document({}), f"{future}:v1"))
        assert withdraw(replacements[2]).json()["error"]["code"] == "WITHDRAWAL_EXECUTION"
        first = min(datetime.fromisoformat(f"{row['tanggal']}T{row['jam']}").replace(tzinfo=WIB) for row in after[1])
        demo.clock = first
        assert withdraw(replacements[1]).json()["error"]["code"] == "ASSIGNMENT_STARTED"
