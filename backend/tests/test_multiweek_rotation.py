from collections import Counter
import csv
from datetime import datetime, timedelta
import os
from pathlib import Path
from statistics import pvariance
from uuid import uuid4

from backend.app.context import context
from backend.app.db import Database, document
from backend.app.optimizer import selected
from backend.app.planning import regular_planning
from backend.tests.test_persisted_api import BASE, SEMESTER, database, demo, ok
from backend.tests.test_temporal_integrity import slot_capacity, term
from piketopt.config import GAConfig
from piketopt.ga import run_ga
from piketopt.regular import RegularProblem
from piketopt.rescheduling.models import REGULAR, WIB

TARGET = "QA-ROTATION"
SEED = 42
REASON = {"reason": "Fixture sintetis proyeksi rotasi"}


def prepare(client, demo):
    admin = demo.headers()
    demo.clock = datetime(2026, 12, 14, 9, tzinfo=WIB)
    root = term(client, demo, TARGET, [], starts="2026-12-21", ends="2027-01-17", active=True)
    assert ok(client.post(root + "/memberships/bulk", headers=admin, json={"mode": "all"}))["added"] == 98
    for slot in ("R007", "R008", "R016", "R023"):
        ok(slot_capacity(client, root, admin, slot, 5))
    payload = {"source_semester_id": SEMESTER}
    bulk = root + "/commitments/bulk"
    plan = ok(client.post(bulk + "/preview", headers=admin, json=payload))
    assert ok(client.post(bulk, headers=admin, json=payload | REASON | {"preview_token": plan["preview_token"]}))["added"] == 98
    for number in range(1, 5):
        path = root + f"/weeks/{number}"
        ok(client.post(path + "/initialize", headers=admin, json={"confirmed": True}), 201)
        week = ok(client.get(path, headers=admin))
        inputs = {
            "demand": [{"slot_id": row["slot_id"], "workers": row["kebutuhan_petugas"]} for row in week["demand"]],
            "availability": week["availability"], "participants": week["participants"], "merges": week["merges"],
            "tasks": [{"task_id": row["tugas_id"], "capacity": row["kapasitas_aktual"], "status": row["status_tugas"],
                       "weight": row["bobot_beban_aktual"], "reason": row["persetujuan_pengurus"]}
                      for row in week["tasks"]],
        }
        assert ok(client.put(path, headers=admin, json=inputs))["attendance_confirmed"]
    return root


def optimize(client, admin, number, *, key=None):
    headers = admin | ({"Idempotency-Key": key} if key else {})
    return client.post(BASE + "/optimization/regular", headers=headers,
                       json={"semester_id": TARGET, "week": number, "seed": SEED})


def frequencies(schedules):
    return Counter(row["santri_id"] for rows in schedules for row in rows)


def repeated_workers(schedules):
    weekly = [{row["santri_id"] for row in rows} for rows in schedules]
    return [len(a & b) for a, b in zip(weekly, weekly[1:])]


def report(people, before, after):
    path = os.environ.get("PIKETOPT_ROTATION_REPORT")
    if path:
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        with (path / "frekuensi.csv").open("w", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["santri_id", *[f"sebelum_m{i}" for i in range(1, 5)], "sebelum_total",
                             *[f"sesudah_m{i}" for i in range(1, 5)], "sesudah_total"])
            for person in sorted(people):
                initial, changed = ([sum(row["santri_id"] == person for row in rows) for rows in sample]
                                    for sample in (before, after))
                writer.writerow([person, *initial, sum(initial), *changed, sum(changed)])
        with (path / "penugasan.csv").open("w", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["metode", "minggu", "slot_id", "posisi", "santri_id"])
            for label, sample in (("sebelum", before), ("sesudah", after)):
                for number, rows in enumerate(sample, 1):
                    for row in rows:
                        writer.writerow([label, number, row["slot_id"], row["posisi"], row["santri_id"]])


def test_four_week_projection_rotation_staleness_and_actual_override(demo):
    store = Database(demo.settings.dsn)
    admin = demo.headers()
    before, after, runs = [], [], []
    with demo.client() as client:
        root = prepare(client, demo)
        for number in range(1, 5):
            with store.transaction() as db:
                week, ledger, _ = context(db, TARGET, number)
                assert not ledger.records and len(week.people) == 98
                baseline = RegularProblem(week, ledger.state(week))
                before.append(run_ga(baseline, GAConfig(**selected(REGULAR, SEED)["ga"])).schedule)
            run = ok(optimize(client, admin, number))
            assert run["status"] == "COMPLETED"
            runs.append(run)
            plan = run["diagnostics"]["planning"]
            assert plan["actual_assignments"] == 0 and plan["projected_assignments"] == 48 * (number - 1)
            assert [source["week"] for source in plan["sources"]] == list(range(1, number))
            schedule = ok(client.get(f"{BASE}/schedules/{run['schedule_id']}", headers=admin))
            rows = [dict(row, slot_id=row["key"]) for row in schedule["snapshot"]["assignments"]]
            assert len(rows) == 48 and max(Counter(row["key"] for row in rows).values()) == 2
            assert not baseline.validate(baseline.encode(rows))
            after.append(rows)

        people = week.people
        report(people, before, after)
        old, new = frequencies(before), frequencies(after)
        assert repeated_workers(before) == [48, 48, 48]
        assert sum(repeated_workers(after)) < sum(repeated_workers(before))
        assert pvariance(new[person] for person in people) < pvariance(old[person] for person in people)
        assert len(new) == 98
        assert {row["santri_id"] for row in before[0]} == {row["santri_id"] for row in after[0]}
        assert ok(client.get(f"{BASE}/executions?semester_id={TARGET}", headers=admin))["items"] == []

        # A newer malformed draft with the right stamp cannot displace the valid one.
        with store.transaction() as db:
            malformed = uuid4()
            run_id = uuid4()
            db.execute("""INSERT INTO optimization_runs(id,semester_id,week,kind,status,subject,input_stamp,
                          config,created_at) SELECT %s,semester_id,week,kind,status,subject,input_stamp,config,
                          created_at+interval '1 second' FROM optimization_runs WHERE id=%s""",
                       (run_id, runs[0]["id"]))
            db.execute("""INSERT INTO schedules(id,semester_id,week,kind,run_id,input_stamp,workflow)
                          SELECT %s,semester_id,week,kind,%s,input_stamp,workflow FROM schedules WHERE id=%s""",
                       (malformed, run_id, runs[0]["schedule_id"]))
            version = f"{malformed}:v0"
            bad_snapshot = {"schedule_id": str(malformed), "revision_id": version, "semester_id": TARGET,
                            "minggu": 1, "jenis_piket": REGULAR, "assignments": [], "published_at": demo.clock,
                            "status": "DRAF"}
            db.execute("INSERT INTO schedule_versions(id,schedule_id,version,snapshot) VALUES (%s,%s,0,%s)",
                       (version, malformed, document(bad_snapshot)))
        initial = f"{BASE}/schedules/{runs[1]['schedule_id']}"
        assert ok(client.get(initial, headers=admin))["publication"]["allowed"]
        assert ok(client.get(root + "/weeks/2/feasibility", headers=admin))["regular"]["planning"]["ignored_draft_weeks"] == [1]

        demo.clock += timedelta(seconds=2)
        newer = ok(optimize(client, admin, 1))
        assert newer["schedule_id"] != runs[0]["schedule_id"]
        old_week_2 = f"{BASE}/schedules/{runs[1]['schedule_id']}"
        old_detail = ok(client.get(old_week_2, headers=admin))
        assert not old_detail["publication"]["allowed"] and "proyeksi" in old_detail["publication"]["reason"]
        assert client.post(old_week_2 + "/publish", headers=admin, json=REASON).json()["error"]["code"] == "STALE_DRAFT"
        broken = ok(client.get(root + "/weeks/4/feasibility", headers=admin))["regular"]["planning"]
        assert broken["unavailable_weeks"] == [2, 3] and broken["ignored_draft_weeks"] == [2, 3]
        next_run = ok(optimize(client, admin, 2, key="rotation-week-two"))
        new_week_2 = f"{BASE}/schedules/{next_run['schedule_id']}"
        published = f"{BASE}/schedules/{newer['schedule_id']}"
        snapshot = ok(client.post(published + "/publish", headers=admin, json=REASON))
        assert ok(client.get(new_week_2, headers=admin))["publication"]["allowed"]
        assert ok(optimize(client, admin, 2, key="rotation-week-two"))["id"] == next_run["id"]
        assert optimize(client, admin, 1).json()["error"]["code"] == "ALREADY_PUBLISHED"

        with store.transaction() as db:
            first, _, _ = context(db, TARGET, 1)
        assigned = {row["santri_id"] for row in snapshot["assignments"]}
        item, worker = next((row, person) for row in snapshot["assignments"]
                            for person in sorted(first.people.keys() - assigned)
                            if first.regular_eligible(row["key"], person, row["posisi"]))
        demo.clock = datetime.fromisoformat(f"{item['tanggal']}T{item['jam']}").replace(tzinfo=WIB) + timedelta(minutes=30)
        event_path = f"{published}/executions/{item['assignment_id']}/confirm"
        ok(client.post(event_path, headers=admin, json={"status": "DIGANTIKAN", "actual_worker": worker}))
        assert optimize(client, admin, 2, key="rotation-week-two").json()["error"]["code"] == "STALE_INPUT"
        with store.transaction() as db:
            second, ledger, stamp = context(db, TARGET, 2)
            _, state, plan = regular_planning(db, second, ledger, stamp, demo.clock)
            assert plan["actual_assignments"] == 1 and plan["projected_assignments"] == 47
            assert plan["sources"] == [{"week": 1, "published": True, "version": 1, "projected_assignments": 47}]
            assert state[worker].frequency == 1 and state[worker].previous_regular
            assert state[item["santri_id"]].frequency == 0 and not state[item["santri_id"]].previous_regular
            assert ledger.state(first, True)[worker].current_regular == first.config["bobot_reguler"]
            assert sum(item.current_regular for item in ledger.state(first, True).values()) == first.config["bobot_reguler"]
            assert sum(item.workload for item in state.values()) == first.config["bobot_reguler"]
        roan = ok(client.post(BASE + "/optimization/roan", headers=admin,
                              json={"semester_id": TARGET, "week": 1, "seed": SEED, "provisional_reason": REASON["reason"]}))
        assert roan["status"] == "COMPLETED" and "planning" not in roan["diagnostics"]
        assert len(ok(client.get(f"{BASE}/executions?semester_id={TARGET}", headers=admin))["items"]) == 1
