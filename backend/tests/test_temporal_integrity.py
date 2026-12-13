from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from uuid import uuid4

import pytest

from backend.app.context import context
from backend.app.db import Database, document
from piketopt.rescheduling.models import WIB
from backend.tests.test_persisted_api import BASE, SEMESTER, database, demo, ok

REASON = {"reason": "Keputusan pengurus fixture"}


def clock(demo, day):
    demo.clock = datetime.fromisoformat(day).replace(tzinfo=WIB)


def term(client, demo, key, students, *, active=False, starts="2026-05-04", ends="2026-05-31"):
    admin = demo.headers()
    ok(client.post(f"{BASE}/semesters", headers=admin, json={
        "id": key, "starts": starts, "ends": ends, "active": active,
    }), 201)
    path = f"{BASE}/semesters/{key}"
    for student in students:
        ok(client.put(path + "/memberships", headers=admin, json={"student_id": student}))
    return path


def placement(client, path, headers, student, slot):
    return client.put(path + "/commitments/manual", headers=headers,
                      json={"student_id": student, "slot_id": slot, **REASON})


def slot_capacity(client, path, headers, slot, capacity):
    return client.put(path + f"/commitments/slots/{slot}", headers=headers,
                      json={"capacity": capacity, "enrollment_open": True, "operational_active": True, **REASON})


def test_capacity_from_current_future_and_adjacent_intervals(demo):
    clock(demo, "2026-05-01T09:00")
    admin = demo.headers()
    with demo.client() as client:
        path = term(client, demo, "QA-CAP", ["S001", "S002"])
        ok(placement(client, path, admin, "S001", "R001"))
        ok(placement(client, path, admin, "S002", "R001"))
        assert slot_capacity(client, path, admin, "R001", 1).status_code == 409  # upcoming
        clock(demo, "2026-05-05T09:00")
        move = ok(placement(client, path, admin, "S001", "R002"))
        assert move["effective_from"] == "2026-05-11"
        denied = slot_capacity(client, path, admin, "R001", 1)
        assert denied.status_code == 409 and denied.json()["error"]["details"]["occupied"] == 2
        denied_group = client.put(path + "/commitments/capacity/AB", headers=admin, json={"capacity": 1, **REASON})
        assert denied_group.status_code == 409
        ok(slot_capacity(client, path, admin, "R002", 1))  # incoming only
        # The losing movement must leave its original interval intact.
        assert placement(client, path, admin, "S002", "R002").status_code == 409
        clock(demo, "2026-05-11T09:00")
        ok(slot_capacity(client, path, admin, "R001", 1))
        ok(client.put(path + "/commitments/capacity/AB", headers=admin, json={"capacity": 1, **REASON}))


def test_capacity_and_enrollment_use_same_lock(demo):
    clock(demo, "2026-05-01T09:00")
    admin = demo.headers()
    with demo.client() as client:
        path = term(client, demo, "QA-RACE", ["S001", "S002"])
        ok(placement(client, path, admin, "S001", "R001"))
        ok(client.put(path + "/commitment-period", headers=admin, json={"open": True}))
    def enroll():
        with demo.client() as client:
            return client.post(path + "/commitments", headers=demo.headers("S002"),
                               json={"slot_id": "R001", "confirmed": True}).status_code
    def shrink():
        with demo.client() as client:
            return slot_capacity(client, path, admin, "R001", 1).status_code
    with ThreadPoolExecutor(2) as pool:
        result = (pool.submit(enroll), pool.submit(shrink))
        actual = tuple(item.result() for item in result)
    assert actual in ((201, 409), (409, 200))


@pytest.mark.parametrize("origin,same_group,destination,slot", [
    ("AB Atas", "AB Bawah", "DS Atas", "R001"),
    ("DS Atas", "DS Bawah", "AB Atas", "R003"),
])
def test_cross_group_move_blocks_preparation_and_active_then_allows_resolution(
    demo, origin, same_group, destination, slot,
):
    clock(demo, "2026-05-01T09:00")
    admin = demo.headers()
    student = f"GROUP-{slot}"
    with demo.client() as client:
        ok(client.post(f"{BASE}/students", headers=admin, json={"id": student, "complex_id": origin}), 201)
        path = term(client, demo, student, [student])
        person = f"{BASE}/students/{student}"
        commitment = ok(placement(client, path, admin, student, slot))
        blocked = client.patch(person, headers=admin, json={"complex_id": destination})
        assert blocked.status_code == 409
        assert blocked.json()["error"]["details"]["commitments"][0]["slot_id"] == slot
        ok(client.patch(person, headers=admin, json={"complex_id": same_group}))
        ok(client.post(path + "/activate", headers=admin))
        clock(demo, "2026-05-05T09:00")
        assert client.patch(person, headers=admin, json={"complex_id": destination}).status_code == 409
        ok(placement(client, path, admin, student, None))
        assert client.patch(person, headers=admin, json={"complex_id": destination}).status_code == 409
        clock(demo, "2026-05-11T09:00")
        ok(client.patch(person, headers=admin, json={"complex_id": destination}))
        new_slot = "R003" if slot == "R001" else "R001"
        refreshed = ok(placement(client, path, admin, student, new_slot))
        assert refreshed["id"] != commitment["id"]
        clock(demo, "2026-06-01T09:00")
        ok(client.post(path + "/archive", headers=admin, json={"approve": True, **REASON}))
        ok(client.patch(person, headers=admin, json={"complex_id": same_group}))
    with Database(demo.settings.dsn).transaction() as db:
        old = db.execute("SELECT status,effective_until FROM commitments WHERE id=%s", (commitment["id"],)).fetchone()
        assert old["status"] == "SUPERSEDED" and old["effective_until"].isoformat() == "2026-05-10"


def test_deactivation_preserves_earlier_context_and_does_not_close_pending(demo):
    clock(demo, "2026-02-10T09:00")
    store = Database(demo.settings.dsn)
    with store.transaction() as db:
        original, ledger, stamp = context(db, SEMESTER, 5, active=False)
        if not db.execute("SELECT active FROM semesters WHERE id=%s", (SEMESTER,)).fetchone()["active"]:
            db.execute("UPDATE semesters SET active=false WHERE active")
            db.execute("UPDATE semesters SET active=true WHERE id=%s", (SEMESTER,))
        db.execute("""INSERT INTO commitments(id,semester_id,student_id,slot_id,status,submitted_at)
                      VALUES ('QA-PENDING',%s,'S001','R001','PENDING',now())""", (SEMESTER,))
    with demo.client() as client:
        admin = demo.headers()
        person = f"{BASE}/students/S001"
        assert client.patch(person, headers=admin, json={"active": False}).status_code == 422
        ok(client.patch(person, headers=admin, json={"active": False, **REASON}))
        denied = client.get(f"{BASE}/semesters/{SEMESTER}/commitments/eligible", headers=demo.headers("S001"))
        assert denied.status_code == 403
    with store.transaction() as db:
        restored, after, current_stamp = context(db, SEMESTER, 5, active=False)
        assert restored == original and ledger.records == after.records and stamp == current_stamp
        assert ledger.state(original) == after.state(restored)
        rows = db.execute("""SELECT status,effective_until FROM commitments WHERE semester_id=%s
                             AND student_id='S001' ORDER BY status""", (SEMESTER,)).fetchall()
        assert {row["status"] for row in rows} >= {"PENDING", "SUPERSEDED"}
        assert db.execute("SELECT active FROM memberships WHERE semester_id=%s AND student_id='S001'", (SEMESTER,)).fetchone()["active"]


@pytest.mark.parametrize("day", ["04", "05", "09"])
def test_midweek_scope_only_revalidates_affected_weeks(demo, day):
    clock(demo, "2026-04-26T09:00")
    admin = demo.headers()
    key = f"QA-WEEK-{day}"
    with demo.client() as client:
        path = term(client, demo, key, ["S002"], starts="2026-04-27")
        with Database(demo.settings.dsn).transaction() as db:
            db.execute("INSERT INTO weeks(semester_id,number) SELECT %s,i FROM generate_series(1,3) i", (key,))
        clock(demo, f"2026-05-{day}T09:00")
        ok(client.put(path + "/memberships", headers=admin,
                      json={"student_id": "S002", "active": False, **REASON}))
    with Database(demo.settings.dsn).transaction() as db:
        weeks = db.execute("""SELECT number,attendance_confirmed,input_version,historical_roster
                              FROM weeks WHERE semester_id=%s ORDER BY number""", (key,)).fetchall()
        assert [(row["attendance_confirmed"], row["input_version"]) for row in weeks] == [
            (True, 0), (False, 1), (False, 1),
        ]
        assert "S002" in weeks[0]["historical_roster"]


def test_future_cancellation_and_published_assignment_block(demo):
    clock(demo, "2026-06-01T09:00")
    admin = demo.headers()
    key = "QA-PUBLISHED"
    with demo.client() as client:
        path = term(client, demo, key, ["S002"], starts="2026-06-08", ends="2026-06-28")
        approved = ok(placement(client, path, admin, "S002", "R001"))
        with Database(demo.settings.dsn).transaction() as db:
            db.execute("INSERT INTO weeks(semester_id,number) VALUES (%s,1),(%s,2)", (key, key))
        ok(placement(client, path, admin, "S002", "R002"))
        with Database(demo.settings.dsn).transaction() as db:
            row = db.execute("SELECT status FROM commitments WHERE id=%s", (approved["id"],)).fetchone()
            assert row["status"] == "REVOKED"
            schedule = uuid4()
            db.execute("""INSERT INTO schedules (id,semester_id,week,kind,published,input_stamp)
                          VALUES (%s,%s,1,'REGULER',true,'[]')""", (schedule, key))
            db.execute("""INSERT INTO schedule_versions (id,schedule_id,version,snapshot)
                          VALUES ('qa-pub-v0',%s,0,%s)""", (schedule, document({"assignments": []})))
            db.execute("""INSERT INTO assignments(schedule_id,version_id,id,student_id,semester_id,work_date,work_time)
                          VALUES (%s,'qa-pub-v0','qa-assignment','S002',%s,'2026-06-08','07:00')""", (schedule, key))
        blocked = client.patch(f"{BASE}/students/S002", headers=admin, json={"active":False, **REASON})
        assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "PUBLISHED_ASSIGNMENT_REPAIR_REQUIRED"
        ok(client.put(path + "/memberships", headers=admin, json={"student_id":"S003"}))
        with Database(demo.settings.dsn).transaction() as db:
            assert db.execute("SELECT active FROM students WHERE id='S002'").fetchone()["active"]
            assert db.execute("SELECT count(*) AS n FROM assignments WHERE schedule_id=%s", (schedule,)).fetchone()["n"] == 1
            assert db.execute("SELECT published FROM schedules WHERE id=%s", (schedule,)).fetchone()["published"]


def test_lower_capacity_allows_nonoverlapping_reservations_in_database(demo):
    clock(demo, "2026-05-01T09:00")
    admin = demo.headers()
    key = "QA-ADJACENT"
    with demo.client() as client:
        ok(client.post(f"{BASE}/students", headers=admin, json={"id":"QA-EXTRA","complex_id":"AB Atas"}), 201)
        ok(client.post(f"{BASE}/students", headers=admin, json={"id":"QA-BOUNDED","complex_id":"AB Atas"}), 201)
        path = term(client, demo, key, ["QA-BOUNDED", "S002", "QA-EXTRA"])
        with Database(demo.settings.dsn).transaction() as db:
            db.execute("""INSERT INTO commitments(id,semester_id,student_id,slot_id,status,submitted_at,
                              effective_from,effective_until)
                          VALUES ('qa-bounded',%s,'QA-BOUNDED','R001','APPROVED',now(),'2026-05-04','2026-05-10')""", (key,))
        ok(slot_capacity(client, path, admin, "R001", 1))
        clock(demo, "2026-05-05T09:00")
        ok(placement(client, path, admin, "S002", "R001"))
        denied = placement(client, path, admin, "QA-EXTRA", "R001")
        assert denied.status_code == 409 and denied.json()["error"]["code"] == "SLOT_FULL"
        with Database(demo.settings.dsn).transaction() as db:
            assert db.execute("SELECT count(*) AS n FROM commitments WHERE semester_id=%s AND status='APPROVED'",
                              (key,)).fetchone()["n"] == 2


def test_midweek_roster_change_fences_pending_draft(demo):
    from datetime import date, time
    from backend.tests.test_persisted_api import auth_id
    from piketopt.rescheduling.models import Assignment, Snapshot

    clock(demo, "2026-06-01T09:00")
    admin = demo.headers()
    key = "QA-DRAFT-FENCE"
    with demo.client() as client:
        path = term(client, demo, key, ["S001"], active=True, starts="2026-06-08", ends="2026-06-28")
        store = Database(demo.settings.dsn)
        sid, rid = uuid4(), uuid4()
        with store.transaction() as db:
            db.execute("INSERT INTO weeks(semester_id,number) VALUES (%s,1),(%s,2)", (key, key))
            _, _, stamp = context(db, key, 1)
            db.execute("""INSERT INTO optimization_runs(id,semester_id,week,kind,status,subject,input_stamp,config,created_at)
                          VALUES (%s,%s,1,'REGULER','COMPLETED',%s,%s,'{}',now())""",
                       (rid, key, auth_id("admin"), document(stamp)))
            snapshot = Snapshot(str(sid), "qa-fence-v0", key, 1, "REGULER",
                                (Assignment("qa-fence-work", "R001", 1, "S001", date(2026, 6, 13), time(7)),),
                                demo.clock, status="DRAF")
            db.execute("""INSERT INTO schedules(id,semester_id,week,kind,run_id,input_stamp)
                          VALUES (%s,%s,1,'REGULER',%s,%s)""", (sid, key, rid, document(stamp)))
            db.execute("""INSERT INTO schedule_versions(id,schedule_id,version,snapshot)
                          VALUES ('qa-fence-v0',%s,0,%s)""", (sid, document(snapshot)))
        clock(demo, "2026-06-09T09:00")
        ok(client.put(path + "/memberships", headers=admin, json={"student_id":"S002"}))
        result = client.post(f"{BASE}/schedules/{sid}/publish", headers=admin, json=REASON)
        assert result.status_code == 409 and result.json()["error"]["code"] == "STALE_DRAFT"
        with store.transaction() as db:
            assert not db.execute("SELECT published FROM schedules WHERE id=%s", (sid,)).fetchone()["published"]


def test_deactivation_after_completed_work_preserves_actual_worker_and_releases_future_reservation(demo):
    clock(demo, "2026-06-01T09:00")
    admin = demo.headers()
    key = "QA-CREDIT"
    student = "QA-ACTUAL"
    store = Database(demo.settings.dsn)
    with demo.client() as client:
        ok(client.post(f"{BASE}/students", headers=admin, json={"id": student, "complex_id": "AB Atas"}), 201)
        path = term(client, demo, key, [student], starts="2026-06-08", ends="2026-06-28")
        approved = ok(placement(client, path, admin, student, "R001"))
        clock(demo, "2026-06-05T10:00")
        # Cancel the future commitment without fabricating a replacement.
        result = ok(client.patch(f"{BASE}/students/{student}", headers=admin, json={"active": False, **REASON}))
        assert result["active"] is False
        with store.transaction() as db:
            assert db.execute("SELECT status FROM commitments WHERE id=%s", (approved["id"],)).fetchone()["status"] == "REVOKED"
        ok(client.patch(f"{BASE}/students/{student}", headers=admin, json={"active": True, **REASON}))
        ok(placement(client, path, admin, student, "R001"))
        clock(demo, "2026-06-08T14:00")
        schedule = uuid4()
        with store.transaction() as db:
            db.execute("INSERT INTO weeks(semester_id,number) VALUES (%s,1)", (key,))
            db.execute("""INSERT INTO schedules(id,semester_id,week,kind,published,input_stamp)
                          VALUES (%s,%s,1,'REGULER',true,'[]')""", (schedule, key))
            db.execute("""INSERT INTO schedule_versions(id,schedule_id,version,snapshot)
                          VALUES ('qa-done-v0',%s,0,%s)""", (schedule, document({"assignments": []})))
            db.execute("""INSERT INTO assignments(schedule_id,version_id,id,student_id,semester_id,work_date,work_time)
                          VALUES (%s,'qa-done-v0','qa-done',%s,%s,'2026-06-08','07:00')""", (schedule, student, key))
            event = {
                "pelaksanaan_id": "qa-done-event", "semester_id": key, "assignment_id": "qa-done",
                "status_pelaksanaan": "SELESAI", "jenis_piket": "REGULER", "status_konfirmasi_pengurus": "DIKONFIRMASI",
                "santri_terjadwal": student, "santri_pelaksana": student, "bobot_beban_aktual": 2,
                "tanggal": "2026-06-08", "minggu": 1,
            }
            db.execute("""INSERT INTO execution_events(event_id,semester_id,assignment_id,schedule_id,version_id,
                              terminal,scheduled_student,actual_student,recorded_at,payload)
                          VALUES ('qa-done-event',%s,'qa-done',%s,'qa-done-v0',true,%s,%s,now(),%s)""",
                       (key, schedule, student, student, document(event)))
        ok(client.patch(f"{BASE}/students/{student}", headers=admin, json={"active": False, **REASON}))
        with store.transaction() as db:
            actual = db.execute("SELECT actual_student,payload FROM execution_events WHERE event_id='qa-done-event'").fetchone()
            assert actual == {"actual_student": student, "payload": event}
            assert db.execute("SELECT count(*) AS n FROM schedule_versions WHERE schedule_id=%s", (schedule,)).fetchone()["n"] == 1
