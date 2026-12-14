from collections import Counter
from datetime import datetime

from backend.app.db import Database
from backend.tests.test_persisted_api import BASE, SEMESTER, database, demo, ok
from backend.tests.test_temporal_integrity import slot_capacity, term
from piketopt.rescheduling.models import WIB

REASON = "Data sintetis untuk demonstrasi akademik."


def preview(client, path, admin, payload):
    return ok(client.post(path + "/preview", headers=admin, json=payload))


def apply(client, path, admin, payload, plan):
    return client.post(path, headers=admin, json=payload | {"preview_token": plan["preview_token"], "reason": REASON})


def test_manual_placement_skips_existing_and_rejects_atomic_conflicts(demo):
    admin = demo.headers()
    demo.clock = datetime(2026, 4, 30, 9, tzinfo=WIB)
    with demo.client() as client:
        root = term(client, demo, "QA-PLACEMENT", ["S001", "S002", "S003"])
        base = root + "/commitments"
        path = base + "/bulk"
        existing = ok(client.put(base + "/manual", headers=admin,
                                 json={"student_id": "S001", "slot_id": "R021", "reason": REASON}))
        payload = {"assignments": [
            {"student_id": "S001", "slot_id": "R002"},
            {"student_id": "S002", "slot_id": "R002"},
            {"student_id": "S003", "slot_id": "R002"},
        ]}
        assert client.get(path + "/options", headers=demo.headers("S001")).status_code == 403
        assert client.post(path + "/preview", headers=demo.headers("S001"), json=payload).status_code == 403
        plan = preview(client, path, admin, payload)
        assert (plan["proposed"], plan["skipped"], plan["conflicts"]) == (1, 1, 1)
        assert apply(client, path, admin, payload, plan).status_code == 409
        assert len(ok(client.get(base, headers=admin))["items"]) == 1
        payload["assignments"].pop()
        plan = preview(client, path, admin, payload)
        assert client.post(path, headers=demo.headers("S001"), json=payload | {
            "preview_token": plan["preview_token"], "reason": REASON,
        }).status_code == 403
        assert ok(apply(client, path, admin, payload, plan))["added"] == 1
        saved = {row["student_id"]: row for row in ok(client.get(base, headers=admin))["items"]}
        assert saved["S001"]["id"] == existing["id"] and saved["S001"]["slot_id"] == "R021"
        assert saved["S002"]["admin_assigned"] and saved["S002"]["reviewed_by"]
        assert apply(client, path, admin, payload, plan).json()["error"]["code"] == "COMMITMENT_PREVIEW_CHANGED"


def test_copy_97_reserve_s001_direct_enrollment_and_regular_publication(demo):
    admin = demo.headers()
    student = demo.headers("S001")
    demo.clock = datetime(2026, 12, 14, 9, tzinfo=WIB)
    with Database(demo.settings.dsn).transaction() as db:
        original_demand = db.execute("SELECT * FROM regular_demand WHERE semester_id=%s ORDER BY week,slot_id",
                                     (SEMESTER,)).fetchall()
        original_commitments = db.execute("SELECT * FROM commitments WHERE semester_id=%s ORDER BY id",
                                          (SEMESTER,)).fetchall()
    with demo.client() as client:
        root = term(client, demo, "QA-ACADEMIC", [], starts="2026-12-21", ends="2027-01-17")
        assert ok(client.post(root + "/memberships/bulk", headers=admin, json={"mode": "all"}))["added"] == 98
        base = root + "/commitments"
        path = base + "/bulk"
        expired = f"{BASE}/semesters/{SEMESTER}/commitments/bulk/preview"
        assert client.post(expired, headers=admin, json={
            "assignments": [{"student_id": "S001", "slot_id": "R021"}],
        }).status_code == 409
        payload = {"source_semester_id": SEMESTER, "reserve_student_id": "S001"}
        plan = preview(client, path, admin, payload)
        assert plan["conflicts"] > 0 and plan["reserved"] == {"student_id": "S001", "slot_id": "R021", "detail": None}
        assert apply(client, path, admin, payload, plan).status_code == 409
        assert not ok(client.get(base, headers=admin))["items"]
        overfull = {row["slot_id"] for row in plan["rows"] if row["state"] == "conflict"}
        assert overfull == {"R007", "R008", "R016", "R023"}
        for slot in overfull:  # Explicit administrator decisions, never made by the copy service.
            ok(slot_capacity(client, root, admin, slot, 5))
        plan = preview(client, path, admin, payload)
        assert (plan["proposed"], plan["excluded"], plan["conflicts"]) == (97, 1, 0)
        assert ok(apply(client, path, admin, payload, plan))["added"] == 97
        assert ok(client.get(base + "/me", headers=student)) == []
        ok(client.put(root + "/commitment-period", headers=admin, json={"open": True}))
        matrix = ok(client.get(base + "/eligible", headers=student))
        assert next(row for row in matrix["items"] if row["id"] == "R021")["remaining"] == 1
        ok(client.post(base, headers=student, json={"slot_id": "R021", "confirmed": True}), 201)
        assert not ok(client.get(base + "/me", headers=student))[0]["admin_assigned"]
        options = ok(client.get(path + "/options", headers=admin))
        assert len(options["roster"]) == sum(row["assigned"] for row in options["roster"]) == 98

        ok(client.post(root + "/activate", headers=admin))
        week = root + "/weeks/1"
        ok(client.post(week + "/initialize", headers=admin, json={"confirmed": True}), 201)
        draft = ok(client.get(week, headers=admin))
        assert not draft["attendance_confirmed"] and len(draft["availability"]) == 2352
        assert len(draft["demand"]) == 24 and all(row["kebutuhan_petugas"] == 2 for row in draft["demand"])
        inputs = {
            "demand": [{"slot_id": r["slot_id"], "workers": r["kebutuhan_petugas"]} for r in draft["demand"]],
            "availability": draft["availability"], "participants": draft["participants"], "merges": draft["merges"],
            "tasks": [{"task_id": r["tugas_id"], "capacity": r["kapasitas_aktual"], "status": r["status_tugas"],
                       "weight": r["bobot_beban_aktual"], "reason": r["persetujuan_pengurus"]} for r in draft["tasks"]],
        }
        assert ok(client.put(week, headers=admin, json=inputs))["attendance_confirmed"]
        assert ok(client.get(week + "/feasibility", headers=admin))["regular"]["feasible"]
        run = ok(client.post(BASE + "/optimization/regular", headers=admin,
                             json={"semester_id": "QA-ACADEMIC", "week": 1, "seed": 42}))
        assert run["status"] == "COMPLETED"
        schedule = BASE + "/schedules/" + run["schedule_id"]
        assignments = ok(client.get(schedule, headers=admin))["snapshot"]["assignments"]
        assert len(assignments) == 48 and max(Counter(a["key"] for a in assignments).values()) == 2
        ok(client.post(schedule + "/publish", headers=admin, json={"reason": REASON}))
    with Database(demo.settings.dsn).transaction() as db:
        historical = db.execute("SELECT count(*) AS n FROM execution_events WHERE semester_id=%s", (SEMESTER,)).fetchone()
        assert historical["n"] == 583
        assert db.execute("SELECT * FROM regular_demand WHERE semester_id=%s ORDER BY week,slot_id",
                          (SEMESTER,)).fetchall() == original_demand
        assert db.execute("SELECT * FROM commitments WHERE semester_id=%s ORDER BY id",
                          (SEMESTER,)).fetchall() == original_commitments
        assert db.execute("SELECT 1 FROM execution_events WHERE semester_id='QA-ACADEMIC'").fetchone() is None


def test_bulk_preview_accounts_for_future_reservations(demo):
    admin = demo.headers()
    demo.clock = datetime(2026, 5, 11, 9, tzinfo=WIB)
    with demo.client() as client:
        root = term(client, demo, "QA-BULK-FUTURE", ["S001", "S002"])
        ok(slot_capacity(client, root, admin, "R021", 1))
        ok(client.put(root + "/commitments/manual", headers=admin,
                      json={"student_id": "S001", "slot_id": "R021", "reason": REASON}))
        demo.clock = datetime(2026, 5, 1, 9, tzinfo=WIB)
        path = root + "/commitments/bulk"
        payload = {"assignments": [{"student_id": "S002", "slot_id": "R021"}]}
        plan = preview(client, path, admin, payload)
        assert plan["conflicts"] == 1 and "2026-05-18" in plan["rows"][0]["detail"]
        assert apply(client, path, admin, payload, plan).status_code == 409
