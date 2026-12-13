import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from uuid import NAMESPACE_URL, uuid5

import jwt
import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.context import context
from backend.app.db import Database, migrate
from backend.app.main import create_app
from piketopt.rescheduling.models import WIB, deadline
from scripts.import_demo_data import seed

SEMESTER = "2026-GENAP"
BASE = "/api/v1"
WEEK = f"{BASE}/semesters/{SEMESTER}/weeks/5"
EXPLANATION = {"reason": "Pengujian sintetis Phase 6.1"}
ISSUER = "https://test.piketopt.invalid/auth/v1"


@pytest.fixture(scope="module")
def database(tmp_path_factory):
    override = os.getenv("PIKETOPT_TEST_DSN")
    if override:
        with psycopg.connect(override) as db:
            assert db.execute("SELECT to_regnamespace('piketopt') IS NULL").fetchone()[0], (
                "Gunakan DB pengujian kosong."
            )
        yield override
        return
    pgserver = pytest.importorskip("pgserver")
    path = tmp_path_factory.mktemp("piketopt-pg")
    with pgserver.get_server(path, cleanup_mode="delete") as pg:
        yield pg.get_uri()


def auth_id(person):
    return uuid5(NAMESPACE_URL, f"piketopt.test/{person}")


class Harness:
    def __init__(self, dsn):
        self.settings = Settings(dsn, "https://test.piketopt.invalid", environment="test")
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.clock = datetime(2026, 1, 31, 9, tzinfo=WIB)

    def client(self):
        return TestClient(
            create_app(
                self.settings,
                test_clock=lambda: self.clock,
                test_key_resolver=lambda _: self.key.public_key(),
            )
        )

    def headers(self, person="admin", *, key=None, **claims):
        values = {
            "sub": str(auth_id(person)),
            "aud": "authenticated",
            "iss": ISSUER,
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        } | claims
        return {
            "Authorization": "Bearer "
            + jwt.encode(values, key or self.key, algorithm="RS256", headers={"kid": "test"})
        }


@pytest.fixture(scope="module")
def demo(database):
    migrate(database)
    migrate(database)
    with Database(database).transaction() as db:
        result = seed(db)
        assert result == seed(db) and result["students"] == 98 and result["historical_executions"] == 583
        assert db.execute("SELECT count(*) AS n FROM execution_events").fetchone()["n"] == 583
        assert db.execute("SELECT count(*) AS n FROM schedules").fetchone()["n"] == 0
        with db.cursor() as cur:
            cur.executemany(
                """INSERT INTO profiles(subject,role,student_id,synthetic)
                VALUES (%s,'STUDENT',%s,true)""",
                [(auth_id(f"S{i:03}"), f"S{i:03}") for i in range(1, 99)],
            )
        db.execute(
            "INSERT INTO profiles(subject,role,synthetic) VALUES (%s,'ADMIN',true)", (auth_id("admin"),)
        )
    return Harness(database)


def ok(response, code=200):
    assert response.status_code == code, response.text
    return response.json()


def test_authentication_and_access(demo):
    with demo.client() as client:
        assert client.get(f"{BASE}/me").status_code == 401
        for claims in (
            {"exp": 0},
            {"iss": "https://another.invalid/auth/v1"},
            {"aud": "another"},
            {"sub": "invalid"},
        ):
            assert client.get(f"{BASE}/me", headers=demo.headers(**claims)).status_code == 401
        other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        assert client.get(f"{BASE}/me", headers=demo.headers(key=other)).status_code == 401
        assert client.get(f"{BASE}/me", headers=demo.headers("unknown")).status_code == 403
        student = demo.headers("S001", role="ADMIN", user_metadata={"role": "ADMIN"})
        assert ok(client.get(f"{BASE}/me", headers=student))["role"] == "STUDENT"
        assert ok(client.get(f"{BASE}/me", headers=demo.headers()))["role"] == "ADMIN"
        assert client.get(f"{BASE}/students/S002", headers=student).status_code == 404
        assert client.get(f"{BASE}/students", headers=student).status_code == 403
        assert client.get(f"{BASE}/research", headers=student).status_code == 403
        assert client.get(f"{BASE}/executions", headers=student).status_code == 403
        assert (
            client.post(
                f"{BASE}/optimization/regular",
                headers=student,
                json={"semester_id": SEMESTER, "week": 5},
            ).status_code
            == 403
        )
        assert (
            client.patch(f"{BASE}/students/S002", headers=student, json={"active": False}).status_code
            == 403
        )
        assert ok(client.get("/ready")) == {"status": "ready"}
        assert len(ok(client.get("/openapi.json"))["paths"]) >= 50
    production = Settings(demo.settings.dsn, "https://project.supabase.co")
    with pytest.raises(ValueError, match="restricted"):
        create_app(production, test_key_resolver=lambda _: demo.key.public_key())


def test_jwks_http_issuer_and_key_validation(demo):
    public = jwks_public_key(demo.key)
    requests = []

    class JWKSHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            if self.path != "/auth/v1/.well-known/jwks.json":
                self.send_error(404)
                return
            body = json.dumps({"keys": [public]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), JWKSHandler) as issuer:
        base = f"http://127.0.0.1:{issuer.server_port}"
        thread = Thread(target=issuer.serve_forever, daemon=True)
        thread.start()
        try:
            app = create_app(Settings(demo.settings.dsn, base, environment="local"))
            with TestClient(app) as client:
                correct = demo.headers(iss=base + "/auth/v1")
                assert ok(client.get(f"{BASE}/me", headers=correct))["role"] == "ADMIN"
                assert ok(client.get(f"{BASE}/me", headers=correct))["role"] == "ADMIN"
                assert client.get(f"{BASE}/me", headers=demo.headers()).status_code == 401
                for claims in (
                    {"aud": "unexpected"},
                    {"exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
                ):
                    invalid = demo.headers(iss=base + "/auth/v1", **claims)
                    assert client.get(f"{BASE}/me", headers=invalid).status_code == 401
        finally:
            issuer.shutdown()
            thread.join()
    assert requests == ["/auth/v1/.well-known/jwks.json"]


def jwks_public_key(key):
    return jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True) | {
        "kid": "test",
        "alg": "RS256",
        "use": "sig",
    }


def test_end_to_end_persisted(demo):
    with demo.client() as client:
        admin = demo.headers()
        target = {"semester_id": SEMESTER, "week": 5, "seed": 42}
        assert ok(client.get(f"{BASE}/me", headers=admin))["role"] == "ADMIN"
        assert ok(client.get(f"{BASE}/me", headers=demo.headers("S001")))["student_id"] == "S001"
        assert (
            ok(client.get(f"{BASE}/semesters/{SEMESTER}/commitments/me", headers=demo.headers("S001")))[
                0
            ]["status"]
            == "APPROVED"
        )
        feasible = ok(client.get(f"{WEEK}/feasibility", headers=admin))
        assert feasible["regular"]["feasible"] and feasible["roan"]["feasible"]
        regular = ok(
            client.post(
                f"{BASE}/optimization/regular",
                json=target,
                headers=admin | {"Idempotency-Key": "smoke-regular"},
            )
        )
        assert regular["status"] == "COMPLETED" and regular["metrics"]["fitness"] >= 0
        assert regular["config"]["ga"]["generations"] == 23
        assert (
            ok(
                client.post(
                    f"{BASE}/optimization/regular",
                    json=target,
                    headers=admin | {"Idempotency-Key": "smoke-regular"},
                )
            )["id"]
            == regular["id"]
        )
        assert (
            len(ok(client.get(f"{BASE}/optimization/runs/{regular['id']}/convergence", headers=admin)))
            == 24
        )
        schedule = f"{BASE}/schedules/{regular['schedule_id']}"
        draft = ok(client.get(schedule, headers=admin))
        assert draft["version"] == 0 and not draft["published"]
        assert client.get(schedule, headers=demo.headers("S001")).status_code == 404
        assert (
            client.post(
                f"{schedule}/publish", json=EXPLANATION, headers=demo.headers("S001")
            ).status_code
            == 403
        )

        original = ok(client.post(f"{schedule}/publish", json=EXPLANATION, headers=admin))
        assignment = next(x for x in original["assignments"] if x["tanggal"] == "2026-02-03")
        assignment_id = assignment["assignment_id"]
        student = assignment["santri_id"]
        other = next(p for p in ("S001", "S002") if p != student)
        owner = demo.headers(student)
        own = ok(client.get(schedule, headers=owner))["snapshot"]["assignments"]
        assert own and all(x["santri_id"] == student for x in own)
        assert (
            ok(client.get(f"{schedule}/assignments/{assignment_id}", headers=owner))["santri_id"]
            == student
        )
        assert (
            client.get(
                f"{schedule}/assignments/{assignment_id}", headers=demo.headers(other)
            ).status_code
            == 404
        )
        assert student in client.get(f"{schedule}/export", headers=owner).text
        leave_body = {
            "schedule_id": regular["schedule_id"],
            "assignment_id": assignment_id,
            "reason": "Sakit (uji)",
        }
        assert (
            client.post(
                f"{BASE}/leave-requests", json=leave_body, headers=demo.headers(other)
            ).status_code
            == 404
        )
        assert (
            client.post(
                f"{BASE}/leave-requests", json=leave_body | {"requested_at": "2026-01-01"}, headers=owner
            ).status_code
            == 422
        )
        demo.clock = deadline(datetime.fromisoformat(assignment["tanggal"]).date())
        leave = ok(client.post(f"{BASE}/leave-requests", json=leave_body, headers=owner), 201)
        assert leave["terlambat"] is False
        leave_id = leave["request"]["izin_id"]
        assert (
            client.get(f"{BASE}/leave-requests/{leave_id}", headers=demo.headers(other)).status_code
            == 404
        )
        assert (
            client.post(
                f"{BASE}/leave-requests/{leave_id}/approve", json=EXPLANATION, headers=owner
            ).status_code
            == 403
        )
        assert (
            ok(
                client.post(f"{BASE}/leave-requests/{leave_id}/approve", json=EXPLANATION, headers=admin)
            )["status_izin"]
            == "DISETUJUI"
        )
        repair = f"{BASE}/rescheduling/{regular['schedule_id']}"
        pool = ok(
            client.get(f"{repair}/candidates", params={"assignment_id": assignment_id}, headers=admin)
        )
        assert any(x["status"] == "ELIGIBEL" for x in pool), pool
        preview = ok(client.post(f"{repair}/regular/preview", json={"method": "local"}, headers=admin))
        assert preview["status"] == "LAYAK" and preview["disruption"]["avoidable"] == 0

        def apply():
            with demo.client() as independent:
                return independent.post(
                    f"{BASE}/rescheduling/previews/{preview['preview_id']}/apply",
                    json=EXPLANATION,
                    headers=admin,
                )

        with ThreadPoolExecutor(max_workers=2) as pool_threads:
            outcomes = list(pool_threads.map(lambda _: apply(), range(2)))
        assert sorted(r.status_code for r in outcomes) == [200, 409], [r.text for r in outcomes]
        revision = next(r.json() for r in outcomes if r.status_code == 200)
        assert len(revision["changed"]) == 1 and revision["changed"][0]["assignment_id"] == assignment_id
        latest = ok(client.get(schedule, headers=admin))
        assert latest["version"] == 2
        assert len(ok(client.get(f"{schedule}/versions", headers=admin))) == 3
        assert "Sakit (uji)" not in client.get(schedule, headers=owner).text

        demo.clock = datetime(2026, 2, 7, 23, tzinfo=WIB)
        roan = client.post(f"{BASE}/optimization/roan", json=target, headers=admin)
        assert roan.status_code == 409 and roan.json()["error"]["code"] == "REGULAR_PENDING"
        baseline_workload = ok(
            client.get(
                f"{BASE}/analytics/fairness", params={"semester_id": SEMESTER, "week": 5}, headers=admin
            )
        )
        baseline_workload = {r["student_id"]: r["workload"] for r in baseline_workload["students"]}
        replacement = revision["changed"][0]["replacement_worker"]
        skipped = next(
            row
            for row in latest["snapshot"]["assignments"]
            if row["santri_id"] not in {student, replacement}
        )
        for item in latest["snapshot"]["assignments"]:
            current_assignment = item["assignment_id"]
            changed = current_assignment == assignment_id
            worker = item["santri_id"]
            payload = {"status": "DIGANTIKAN" if changed else "SELESAI", "actual_worker": worker}
            if current_assignment == skipped["assignment_id"]:
                payload = {"status": "TIDAK_HADIR_TANPA_IZIN"}
            url = f"{schedule}/executions/{current_assignment}/confirm"
            if changed:
                replacement = worker
                pending = ok(client.post(url, json={"status": "MENUNGGU_KONFIRMASI"}, headers=admin))
                assert pending["bobot_beban_aktual"] == 0
            event = ok(client.post(url, json=payload, headers=admin))
            if current_assignment == skipped["assignment_id"]:
                assert event["bobot_beban_aktual"] == 0 and not event["santri_pelaksana"]
            else:
                assert event["bobot_beban_aktual"] == 3 and event["santri_pelaksana"] == worker
            if changed:
                duplicate = ok(client.post(url, json=payload, headers=admin))
                assert duplicate == event
                assert (
                    client.post(
                        url, json={"status": "TIDAK_HADIR_TANPA_IZIN"}, headers=admin
                    ).status_code
                    == 409
                )
        after_regular = ok(
            client.get(
                f"{BASE}/analytics/fairness", params={"semester_id": SEMESTER, "week": 5}, headers=admin
            )
        )
        totals = {r["student_id"]: r["workload"] for r in after_regular["students"]}
        assert totals[replacement] == baseline_workload[replacement] + 3
        assert totals[student] == baseline_workload[student]
        with Database(demo.settings.dsn).transaction() as db:
            week, ledger, _ = context(db, SEMESTER, 5)
            state = ledger.state(week, True)
            assert state[skipped["santri_id"]].priority and not state[student].priority
            with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
                with db.transaction():
                    db.execute("UPDATE schedule_versions SET snapshot='{}' WHERE version=1")
        roan = ok(client.post(f"{BASE}/optimization/roan", json=target, headers=admin))
        assert roan["status"] == "COMPLETED" and roan["diagnostics"]["pending_regular"] == 0
        assert (
            roan["config"]["ga"]["generations"] == 300
            and roan["config"]["operators"]["mutation"] == "adaptive"
        )
        assert (
            len(ok(client.get(f"{BASE}/optimization/runs/{roan['id']}/convergence", headers=admin)))
            == 301
        )
        assert sorted(roan["metrics"]["workload_before"]) == sorted(totals.values())
        roan_path = f"{BASE}/schedules/{roan['schedule_id']}"
        roan_pub = ok(client.post(f"{roan_path}/publish", json=EXPLANATION, headers=admin))
        demo.clock = datetime(2026, 2, 8, 10, tzinfo=WIB)
        work = next(r for r in roan_pub["assignments"] if r["santri_id"] == replacement)
        roan_execution = ok(
            client.post(
                f"{roan_path}/executions/{work['assignment_id']}/confirm",
                json={"status": "SELESAI", "actual_worker": replacement},
                headers=admin,
            )
        )
        assert roan_execution["bobot_beban_aktual"] > 0
        personal = ok(client.get(f"{BASE}/students/me/history", headers=demo.headers(replacement)))
        assert personal["items"][0]["payload"]["actual_worker"]
        assert "santri_terjadwal" not in personal["items"][0]["payload"]
        assert len(ok(client.get(f"{BASE}/analytics/optimization", headers=admin))["items"]) == 2
        preserved = ok(client.get(f"{BASE}/analytics/schedule-preservation", headers=admin))
        assert preserved["items"][0]["disruption"]["changed"] == 1
        assert ok(client.get(f"{BASE}/dashboard/admin", headers=admin))["revision_count"] == 1
        assert ok(client.get(f"{BASE}/dashboard/student", headers=owner))["changes"]
    with demo.client() as restarted:
        assert ok(restarted.get(schedule, headers=admin))["version"] == 2
        assert ok(restarted.get(roan_path, headers=admin))["published"]
        assert (
            ok(restarted.get(f"{BASE}/leave-requests/{leave_id}", headers=owner))["state"] == "DISETUJUI"
        )
        assert (
            ok(restarted.get(f"{BASE}/students/me/history", headers=demo.headers(replacement)))["items"]
            == personal["items"]
        )


def test_database_integrity_rollback_and_commitment_concurrency(demo):
    from scripts.validate_database import inspect

    store = Database(demo.settings.dsn)
    with store.transaction() as db:
        checks = inspect(db, SEMESTER, 5)
        assert checks["row_level_security"] and checks["tables"] >= 20
        assert not checks["client_schema_privilege_leaks"]
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with store.transaction() as db:
            db.execute("INSERT INTO students(id,complex_id) VALUES ('ROLLBACK_TEST','AB Atas')")
            db.execute("INSERT INTO students(id,complex_id) VALUES ('INVALID','INVALID')")
    with store.transaction() as db:
        assert not db.execute("SELECT 1 FROM students WHERE id='ROLLBACK_TEST'").fetchone()
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            with db.transaction():
                db.execute("UPDATE execution_events SET payload='{}' WHERE historical_import")
        selected = db.execute(
            """SELECT c.slot_id FROM commitments c JOIN slots s ON s.id=c.slot_id
            WHERE c.semester_id=%s AND c.status='APPROVED' AND s.payload->>'kelompok_piket'='AB'
            GROUP BY c.slot_id HAVING count(*)=4 ORDER BY c.slot_id LIMIT 1""",
            (SEMESTER,),
        ).fetchone()
        assert selected
        slot = selected["slot_id"]
        candidates = db.execute(
            """SELECT m.student_id FROM memberships m JOIN students s ON s.id=m.student_id
            JOIN complexes c ON c.id=s.complex_id WHERE m.semester_id=%s AND c.duty_group='AB'
            AND NOT EXISTS (SELECT 1 FROM commitments k WHERE k.semester_id=m.semester_id AND k.student_id=m.student_id
            AND k.slot_id=%s AND k.status='APPROVED') ORDER BY m.student_id LIMIT 2""",
            (SEMESTER, slot),
        ).fetchall()
    admin = demo.headers()
    prefix = f"{BASE}/semesters/{SEMESTER}"
    demo.clock = datetime(2026, 2, 8, 9, tzinfo=WIB)
    with demo.client() as client:
        assert ok(client.put(f"{prefix}/commitment-period", json={"open": True}, headers=admin))[
            "commitment_open"
        ]

    def enroll(candidate):
        with demo.client() as client:
            return client.post(
                f"{prefix}/commitments",
                json={"slot_id": slot, "confirmed": True, "replace": True},
                headers=demo.headers(candidate["student_id"]),
            )

    with ThreadPoolExecutor(2) as workers:
        results = list(workers.map(enroll, candidates))
    assert sorted(result.status_code for result in results) == [201, 409], [r.text for r in results]
    winning = next(item.json() for item in results if item.status_code == 201)
    assert winning["status"] == "APPROVED"
    winner = next(candidate for candidate in candidates if candidate["student_id"] == winning["student_id"])
    assert ok(enroll(winner), 201)["id"] == winning["id"]
    with store.transaction() as db:
        assert (
            db.execute(
                "SELECT count(*) AS n FROM commitments WHERE semester_id=%s AND slot_id=%s AND status='APPROVED'",
                (SEMESTER, slot),
            ).fetchone()["n"]
            == 5
        )
        losing = next(item["student_id"] for item in candidates if item["student_id"] != winning["student_id"])
        original = db.execute(
            "SELECT slot_id FROM commitments WHERE semester_id=%s AND student_id=%s AND status='APPROVED'",
            (SEMESTER, losing),
        ).fetchone()
        assert original["slot_id"] != slot
        db.execute(
            """INSERT INTO commitments(id,semester_id,student_id,slot_id,status,submitted_at)
               VALUES ('legacy-pending',%s,%s,%s,'PENDING',now())""", (SEMESTER, losing, slot),
        )
        with pytest.raises(psycopg.errors.UniqueViolation), db.transaction():
            db.execute(
                """INSERT INTO commitments(id,semester_id,student_id,slot_id,status,submitted_at)
                   VALUES ('duplicate',%s,%s,%s,'PENDING',now())""", (SEMESTER, losing, slot),
            )


def test_week_fencing_late_approval_cross_slot_and_frozen(demo):
    store = Database(demo.settings.dsn)
    with store.transaction() as db:
        db.execute("INSERT INTO weeks(semester_id,number) VALUES (%s,6)", (SEMESTER,))
        for relation, cols in (
            ("availability", "student_id,slot_id,present,available"),
            ("regular_demand", "slot_id,workers"),
            ("roan_participants", "student_id,status"),
            ("weekly_tasks", "task_id,capacity,status,weight,reason"),
            ("merges", "source,target,reason"),
        ):
            db.execute(
                f"INSERT INTO {relation} SELECT semester_id,6,{cols} FROM {relation} WHERE semester_id=%s AND week=5",
                (SEMESTER,),
            )
    demo.clock = datetime(2026, 2, 8, 9, tzinfo=WIB)
    admin = demo.headers()
    target = {"semester_id": SEMESTER, "week": 6}
    week6 = f"{BASE}/semesters/{SEMESTER}/weeks/6"
    with demo.client() as client:
        first = ok(client.post(f"{BASE}/optimization/regular", json=target, headers=admin))
        assert first["status"] == "COMPLETED"
        update = {
            "rows": [{"student_id": "S001", "slot_id": "R001", "present": True, "available": True}]
        }
        ok(client.patch(f"{week6}/presence", json=update, headers=admin))
        path = f"{BASE}/schedules/{first['schedule_id']}"
        stale = client.post(f"{path}/publish", json=EXPLANATION, headers=admin)
        assert stale.status_code == 409 and stale.json()["error"]["code"] == "STALE_DRAFT"
        second = ok(client.post(f"{BASE}/optimization/regular", json=target, headers=admin))
        assert second["status"] == "COMPLETED"
        path = f"{BASE}/schedules/{second['schedule_id']}"
        snap = ok(client.post(f"{path}/publish", json=EXPLANATION, headers=admin))
        assignment = next(a for a in snap["assignments"] if a["tanggal"] == "2026-02-10")
        key = assignment["assignment_id"]
        demo.clock = deadline(datetime.fromisoformat(assignment["tanggal"]).date()) + timedelta(
            minutes=1
        )
        request = {
            "schedule_id": second["schedule_id"],
            "assignment_id": key,
            "reason": "Izin terlambat uji",
        }
        owner = demo.headers(assignment["santri_id"])
        late = ok(client.post(f"{BASE}/leave-requests", json=request, headers=owner), 201)
        assert late["terlambat"]
        leave_url = f"{BASE}/leave-requests/{late['request']['izin_id']}"
        ok(client.post(f"{leave_url}/approve", json=EXPLANATION, headers=admin))
        rep = f"{BASE}/rescheduling/{second['schedule_id']}"
        assert (
            ok(client.post(f"{rep}/regular/preview", json={}, headers=admin))["status"]
            == "MENUNGGU_KEPUTUSAN_PENGURUS"
        )
        assert ok(client.post(f"{leave_url}/authorize-late-handling", json=EXPLANATION, headers=admin))[
            "tangani_terlambat"
        ]
        proposals = ok(
            client.get(
                f"{rep}/cross-slot/proposals",
                params={"leave_id": late["request"]["izin_id"]},
                headers=admin,
            )
        )
        assert proposals
        picked = proposals[0]["santri_pengganti"]
        ok(
            client.post(
                f"{rep}/cross-slot/approve",
                json={"leave_id": late["request"]["izin_id"], "replacement": picked, **EXPLANATION},
                headers=admin,
            )
        )
        candidates = ok(client.get(f"{rep}/candidates", params={"assignment_id": key}, headers=admin))
        assert next(row for row in candidates if row["santri_id"] == picked)["status"] == "ELIGIBEL"
        another = next(a for a in snap["assignments"] if a["tanggal"] == "2026-02-11")
        rejected = ok(
            client.post(
                f"{BASE}/leave-requests",
                json=request | {"assignment_id": another["assignment_id"]},
                headers=demo.headers(another["santri_id"]),
            ),
            201,
        )
        reject_url = f"{BASE}/leave-requests/{rejected['request']['izin_id']}/reject"
        assert ok(client.post(reject_url, json=EXPLANATION, headers=admin))["status_izin"] == "DITOLAK"
        proposal = ok(client.post(f"{rep}/regular/preview", json={"method": "exact"}, headers=admin))
        assert proposal["status"] == "LAYAK"
        ok(client.patch(f"{week6}/presence", json=update, headers=admin))
        outcome = client.post(
            f"{BASE}/rescheduling/previews/{proposal['preview_id']}/apply",
            json=EXPLANATION,
            headers=admin,
        )
        assert outcome.status_code == 409 and outcome.json()["error"]["code"] == "STALE_PREVIEW"
        proposal = ok(client.post(f"{rep}/regular/preview", json={"method": "exact"}, headers=admin))
        demo.clock = datetime.fromisoformat(assignment["tanggal"] + "T" + assignment["jam"]).replace(
            tzinfo=WIB
        )
        outcome = client.post(
            f"{BASE}/rescheduling/previews/{proposal['preview_id']}/apply",
            json=EXPLANATION,
            headers=admin,
        )
        assert outcome.status_code == 409 and outcome.json()["error"]["code"] == "TERKUNCI"

        info = ok(client.get(week6, headers=admin))
        tasks = [
            {
                "task_id": r["tugas_id"],
                "status": r["status_tugas"],
                "capacity": r["kapasitas_aktual"],
                "weight": r["bobot_beban_aktual"],
                "reason": r["persetujuan_pengurus"],
            }
            for r in info["tasks"]
        ]
        approved_input = {"tasks": tasks, "participants": info["participants"], "merges": info["merges"]}
        assert ok(client.put(f"{week6}/roan", headers=admin, json=approved_input))["roan"]["feasible"]
        window = ok(client.post(f"{BASE}/schedules/roan/leave-window", headers=admin, json=target), 201)
        absent = next(r["student_id"] for r in info["participants"] if r["status"] == "TERSEDIA")
        absent_auth = demo.headers(absent)
        dashboard = ok(client.get(f"{BASE}/dashboard/student", headers=absent_auth))
        assert window["id"] in {r["id"] for r in dashboard["roan_leave_windows"]}
        preleave = ok(
            client.post(
                f"{BASE}/leave-requests",
                headers=absent_auth,
                json={"schedule_id": window["id"], **EXPLANATION},
            ),
            201,
        )
        preleave_id = preleave["request"]["izin_id"]
        ok(client.post(f"{BASE}/leave-requests/{preleave_id}/approve", headers=admin, json=EXPLANATION))
        provisional = target | {"provisional_reason": "Pemeriksaan jadwal prediksi setelah izin"}
        denied = client.post(f"{BASE}/optimization/roan", headers=admin, json=provisional)
        assert denied.status_code == 409 and denied.json()["error"]["code"] == "CATALOG_REQUIRED"
        removed = next(row for row in tasks if row["status"] == "AKTIF" and row["capacity"] > 1)
        removed["capacity"] -= 1
        approved_catalog = ok(
            client.post(
                f"{BASE}/rescheduling/{window['id']}/catalog/approve",
                headers=admin,
                json={"tasks": tasks, "merges": info["merges"], **EXPLANATION},
            )
        )
        roan = ok(
            client.post(
                f"{BASE}/optimization/roan",
                headers=admin,
                json=provisional | {"catalog_id": approved_catalog["decision_id"]},
            )
        )
        assert roan["status"] == "COMPLETED" and roan["diagnostics"]["pending_regular"] > 0
        assert roan["diagnostics"]["approved_roan_leaves"] == 1 and roan["diagnostics"]["provisional"]
        result = ok(
            client.post(
                f"{BASE}/schedules/{roan['schedule_id']}/publish", headers=admin, json=EXPLANATION
            )
        )
        assert len(result["assignments"]) == len(info["participants"]) - 1
        assert absent not in {r["santri_id"] for r in result["assignments"]}
        assert (
            ok(client.get(f"{BASE}/leave-requests/{preleave_id}", headers=absent_auth))["schedule_id"]
            == roan["schedule_id"]
        )


def test_archive_isolation_and_new_student_without_history(demo):
    admin = demo.headers()
    with demo.client() as client:
        result = ok(
            client.post(
                f"{BASE}/semesters",
                json={"id": "2026-GANJIL", "starts": "2026-07-06", "ends": "2026-09-27", "active": True},
                headers=admin,
            ),
            201,
        )
        assert result["active"]
        ok(
            client.post(
                f"{BASE}/students", json={"id": "BARU-001", "complex_id": "AB Atas"}, headers=admin
            ),
            201,
        )
        ok(
            client.put(
                f"{BASE}/semesters/2026-GANJIL/memberships",
                json={"student_id": "BARU-001"},
                headers=admin,
            )
        )
        feedback = client.post(
            f"{BASE}/optimization/regular", json={"semester_id": SEMESTER, "week": 5}, headers=admin
        )
        assert feedback.status_code == 409 and feedback.json()["error"]["code"] == "SEMESTER_ARCHIVED"
        old = ok(
            client.get(
                f"{BASE}/analytics/fairness", params={"semester_id": SEMESTER, "week": 5}, headers=admin
            )
        )
        assert len(old["students"]) == 98 and all(r["student_id"] != "BARU-001" for r in old["students"])
    with Database(demo.settings.dsn).transaction() as db:
        db.execute("INSERT INTO weeks (semester_id,number) VALUES ('2026-GANJIL',1)")
        week, ledger, _ = context(db, "2026-GANJIL", 1)
        assert set(week.people) == {"BARU-001"} and not ledger.records
        state = ledger.state(week, True)["BARU-001"]
        assert (state.workload, state.frequency, state.last_roan) == (0, 0, "")


def test_upcoming_semester_commitments_and_placement(demo):
    demo.clock = datetime(2026, 3, 16, 15, tzinfo=WIB)
    path = f"{BASE}/semesters/NEXT"
    admin = demo.headers()
    with demo.client() as client:
        ok(client.post(f"{BASE}/semesters", headers=admin, json={
            "id": "NEXT", "starts": "2026-03-23", "ends": "2026-04-19",
        }), 201)
        with Database(demo.settings.dsn).transaction() as db:
            students = db.execute(
                """SELECT DISTINCT ON (c.duty_group) s.id,c.duty_group
                   FROM students s JOIN complexes c ON c.id=s.complex_id WHERE s.synthetic
                   ORDER BY c.duty_group,s.id"""
            ).fetchall()
            slots = db.execute(
                """SELECT DISTINCT ON (payload->>'kelompok_piket') id,payload->>'kelompok_piket' AS duty_group
                   FROM slots ORDER BY payload->>'kelompok_piket',id"""
            ).fetchall()
        people = {row["duty_group"]: row["id"] for row in students}
        selected = {row["duty_group"]: row["id"] for row in slots}
        for student in people.values():
            ok(client.put(f"{path}/memberships", headers=admin, json={"student_id": student}))
        ab, ds = demo.headers(people["AB"]), demo.headers(people["DS"])
        payload = {"confirmed": True, "slot_id": selected["AB"]}
        assert client.post(f"{path}/commitments", headers=ab, json=payload).status_code == 409
        ok(client.put(f"{path}/commitment-period", headers=admin, json={"open": True}))
        ok(client.put(f"{path}/commitments/capacity/AB", headers=admin, json={"capacity": 7, **EXPLANATION}))
        assert client.post(f"{path}/commitments", headers=ds, json=payload).status_code == 422
        assert client.post(f"{path}/commitments", headers=ab, json={"slot_id": selected["AB"]}).status_code == 422
        accepted = ok(client.post(f"{path}/commitments", headers=ab, json=payload), 201)
        assert (accepted["status"], accepted["effective_from"]) == ("APPROVED", "2026-03-23")
        matrix = ok(client.get(f"{path}/commitments/eligible", headers=ab))
        assert all(slot["payload"]["kelompok_piket"] == "AB" for slot in matrix["items"])
        assert matrix["items"][0]["members"] == [people["AB"]]
        assert matrix["items"][0]["capacity"] == 7
        assert client.get(f"{path}/commitments/matrix?group=DS", headers=ab).status_code == 403
        request = ok(client.post(f"{path}/placement-requests", headers=ds, json={
            "preferred_days": ["Sabtu"], "preferred_shifts": ["SORE"], "explanation": "Jadwal kuliah",
        }), 201)
        assert ok(client.get(f"{path}/placement-requests", headers=ab))["items"] == []
        ok(client.put(f"{path}/commitments/manual", headers=admin, json={
            "student_id": people["DS"], "slot_id": selected["DS"], **EXPLANATION,
        }))
        ok(client.patch(f"{path}/placement-requests/{request['id']}", headers=admin, json={
            "status": "RESOLVED", **EXPLANATION,
        }))
        demo.clock = datetime(2026, 4, 20, 0, tzinfo=WIB)
        assert client.post(f"{path}/commitments", headers=ab, json=payload).status_code == 409
        assert ok(client.post(f"{path}/archive", headers=admin, json={"approve": True, **EXPLANATION}))[
            "status"
        ] == "ARCHIVED"


def test_week_initialization_confirmation_copy_and_reset(demo):
    demo.clock = datetime(2026, 5, 3, 9, tzinfo=WIB)
    prefix = f"{BASE}/semesters/INIT"
    admin = demo.headers()
    with demo.client() as client:
        ok(client.post(f"{BASE}/semesters", headers=admin, json={
            "id": "INIT", "starts": "2026-05-04", "ends": "2026-05-31", "active": True,
        }), 201)
        ok(client.put(f"{prefix}/memberships", headers=admin, json={"student_id": "S001"}))
        week = f"{prefix}/weeks/1"
        assert ok(client.get(f"{prefix}/weeks", headers=admin))["default_week"] == 1
        assert client.get(week, headers=admin).status_code == 404
        ok(client.post(f"{week}/initialize", headers=admin, json={"confirmed": True}), 201)
        assert client.post(f"{week}/initialize", headers=admin, json={"confirmed": True}).status_code == 409
        data = ok(client.get(week, headers=admin))
        assert not data["attendance_confirmed"]
        assert len(data["availability"]) == 24
        assert client.post(f"{BASE}/optimization/regular", headers=admin,
                           json={"semester_id": "INIT", "week": 1}).json()["error"]["code"] == "ATTENDANCE_UNCONFIRMED"
        payload = {
            "demand": [{"slot_id": row["slot_id"], "workers": row["kebutuhan_petugas"]} for row in data["demand"]],
            "availability": data["availability"], "participants": data["participants"],
            "tasks": [{"task_id": row["tugas_id"], "capacity": row["kapasitas_aktual"], "status": row["status_tugas"],
                       "weight": row["bobot_beban_aktual"], "reason": row["persetujuan_pengurus"]} for row in data["tasks"]],
            "merges": data["merges"],
        }
        payload["demand"][0]["workers"] = 3
        assert client.put(week, headers=admin, json=payload).status_code == 422
        payload["demand"][0]["workers"] = 0
        assert client.put(week, headers=admin, json=payload).status_code == 422
        payload["demand"][0]["workers"] = 2
        assert ok(client.put(week, headers=admin, json=payload))["attendance_confirmed"]
        second = f"{prefix}/weeks/2"
        ok(client.post(f"{second}/initialize", headers=admin, json={"confirmed": True, "copy_from": 1}), 201)
        copied = ok(client.get(second, headers=admin))
        assert not copied["attendance_confirmed"] and copied["tasks"] != []
        assert copied["demand"][0]["kebutuhan_petugas"] == 2
        ok(client.request("DELETE", second, headers=admin, json=EXPLANATION))
        assert client.get(second, headers=admin).status_code == 404
        with Database(demo.settings.dsn).transaction() as db:
            assert db.execute("SELECT count(*) AS n FROM execution_events WHERE semester_id='INIT'").fetchone()["n"] == 0
        demo.clock = datetime(2026, 6, 1, 0, tzinfo=WIB)
        assert client.put(week, headers=admin, json=payload).status_code == 409
        assert ok(client.get(week, headers=admin))["attendance_confirmed"]


def test_four_week_drafts_keep_shortages_separate_from_actual_history(demo):
    demo.clock = datetime(2026, 6, 1, 9, tzinfo=WIB)
    prefix = f"{BASE}/semesters/BATCH"
    admin = demo.headers()
    store = Database(demo.settings.dsn)
    with demo.client() as client:
        ok(client.post(f"{BASE}/semesters", headers=admin, json={
            "id": "BATCH", "starts": "2026-06-08", "ends": "2026-07-05", "active": True,
        }), 201)
        ok(client.put(f"{prefix}/memberships", headers=admin, json={"student_id": "S001"}))
        with store.transaction() as db:
            slot = db.execute(
                """SELECT t.id FROM slots t JOIN students s ON s.id='S001'
                   JOIN complexes c ON c.id=s.complex_id AND c.duty_group=t.payload->>'kelompok_piket'
                   ORDER BY t.id LIMIT 1"""
            ).fetchone()["id"]
        ok(client.put(f"{prefix}/commitments/manual", headers=admin, json={
            "student_id": "S001", "slot_id": slot, **EXPLANATION,
        }))
        drafts = {}
        base = f"{BASE}/optimization/regular"
        common = {"semester_id": "BATCH", "shortage_reason": "Gladi terbatas dengan satu santri"}
        for week in range(1, 5):
            path = f"{prefix}/weeks/{week}"
            ok(client.post(f"{path}/initialize", headers=admin, json={"confirmed": True}), 201)
            # The full-save path is separately tested. Confirm the synthetic fixture here.
            with store.transaction() as db:
                db.execute("UPDATE weeks SET attendance_confirmed=true WHERE semester_id='BATCH' AND number=%s", (week,))
            if week == 1:
                blocked = ok(client.post(base, headers=admin, json={"semester_id": "BATCH", "week": week}), 200)
                assert blocked["status"] == "INFEASIBLE"
            headers = admin | {"Idempotency-Key": f"batch-{week}"}
            draft = ok(client.post(base, headers=headers, json=common | {"week": week}), 200)
            assert draft["status"] == "COMPLETED"
            slots = {item["slot_id"]: item for item in draft["diagnostics"]["slots"]}
            assert slots[slot] == {"slot_id": slot, "required": 2, "effective": 1, "eligible": 1, "unfilled": 1}
            assert sum(row["unfilled"] == 2 for row in slots.values()) == 23
            assert not draft["diagnostics"]["fully_staffed"]
            assert ok(client.post(base, headers=headers, json=common | {"week": week}), 200)["id"] == draft["id"]
            drafts[week] = draft["schedule_id"]
        with store.transaction() as db:
            assert db.execute("SELECT count(*) AS n FROM execution_events WHERE semester_id='BATCH'").fetchone()["n"] == 0
            db.execute("UPDATE weeks SET input_version=input_version+1 WHERE semester_id='BATCH' AND number=4")
        stale = client.post(base, headers=admin | {"Idempotency-Key": "batch-4"}, json=common | {"week": 4})
        assert stale.status_code == 409 and stale.json()["error"]["code"] == "STALE_INPUT"
        first = ok(client.get(f"{BASE}/schedules/{drafts[1]}", headers=admin))
        assert first["publication"]["allowed"] and len(first["snapshot"]["assignments"]) == 1
        ok(client.post(f"{BASE}/schedules/{drafts[1]}/publish", headers=admin, json=EXPLANATION))
        other = ok(client.get(f"{BASE}/schedules/{drafts[2]}", headers=admin))
        assert not other["published"]
        assert client.get(f"{BASE}/schedules/{drafts[2]}", headers=demo.headers("S001")).status_code == 404
