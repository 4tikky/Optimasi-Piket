from datetime import datetime

import psycopg
import pytest

from backend.app.config import Settings
from backend.app.db import Database, migrate
from backend.app.main import create_app
from backend.tests.test_persisted_api import BASE, SEMESTER, Harness, auth_id, database, demo, ok
from piketopt.rescheduling.models import WIB

REASON = {"reason": "Audit fixture master data"}
SLOT = {"slot_id": "QA-R", "hari": "Senin", "lokasi": "Ndalem Ibu", "kelompok_piket": "AB",
        "shift": "Pagi", "jam": "07:00"}
TASK = {"tugas_id": "QA-T", "lokasi": "Ndalem Ibu", "kategori_pekerjaan": "Bersih",
        "jenis_pekerjaan": "Sapu halaman", "estimasi_durasi": 20, "tingkat_kesulitan": 2,
        "bobot_beban": 2, "prioritas_pekerjaan": "BIASA", "kapasitas_default": 2}


def remove(client, path, headers):
    return client.request("DELETE", BASE + path, headers=headers, json=REASON)


def test_student_edit_delete_authorization_and_history(demo):
    with demo.client() as client:
        admin, student = demo.headers(), demo.headers("S001")
        path = BASE + "/students/QA-HAPUS"
        ok(client.post(BASE + "/students", headers=admin,
                       json={"id": "QA-HAPUS", "complex_id": "AB Atas", "display_name": "Santri QA"}), 201)
        edited = ok(client.patch(path, headers=admin,
                                 json={"complex_id": "DS Atas", "display_name": "Nama baru", "active": False, **REASON}))
        assert (edited["complex_id"], edited["display_name"], edited["active"]) == ("DS Atas", "Nama baru", False)
        assert remove(client, "/students/QA-HAPUS", student).status_code == 403
        assert client.patch(path, headers=student, json={"active": True}).status_code == 403
        ok(remove(client, "/students/QA-HAPUS", admin))
        assert client.get(path, headers=admin).status_code == 404
        denied = remove(client, "/students/S001", admin)
        assert denied.status_code == 409 and "Nonaktifkan" in denied.json()["error"]["message"]
    with Database(demo.settings.dsn).transaction() as db:
        assert db.execute("SELECT count(*) AS n FROM execution_events").fetchone()["n"] == 583
        assert db.execute("SELECT count(*) AS n FROM profiles WHERE student_id='S001'").fetchone()["n"] == 1
        assert db.execute(
            "SELECT detail->>'reason' AS reason FROM audit_logs WHERE object_id='QA-HAPUS' AND action='STUDENT_DELETED'"
        ).fetchone()["reason"] == REASON["reason"]


def test_preparation_edit_delete_and_lifecycle(demo):
    admin = demo.headers()
    term = {"id": "QA-SEM", "starts": "2026-08-03", "ends": "2026-08-30"}
    with demo.client() as client:
        ok(client.post(BASE + "/semesters", headers=admin, json=term), 201)
        path = BASE + "/semesters/QA-SEM"
        edit = term | {"id": "QA SEM RENAMED", "starts": "2026-08-10", **REASON}
        assert client.patch(path, headers=admin, json=edit | {"starts": "2026-08-11"}).status_code == 422
        assert client.patch(path, headers=admin, json=edit | {"id": SEMESTER}).status_code == 409
        assert ok(client.patch(path, headers=admin, json=edit))["id"] == "QA SEM RENAMED"
        remote = BASE + "/semesters/QA%20SEM%20RENAMED"
        ok(client.put(remote + "/memberships", headers=admin, json={"student_id": "S001"}))
        assert client.patch(remote, headers=admin, json=edit | {"id": "QA-NEXT"}).status_code == 409
        assert remove(client, "/semesters/QA%20SEM%20RENAMED", admin).status_code == 409
        ok(client.post(BASE + "/semesters", headers=admin, json=term), 201)
        ok(remove(client, "/semesters/QA-SEM", admin))
        historical = edit | {"id": SEMESTER}
        previous = demo.clock
        try:
            demo.clock = datetime(2026, 7, 1, tzinfo=WIB)
            assert client.patch(BASE + "/semesters/" + SEMESTER, headers=admin, json=historical).status_code == 409
            assert remove(client, "/semesters/" + SEMESTER, admin).status_code == 409
        finally:
            demo.clock = previous


def test_complex_and_roan_safe_edits_and_dependencies(demo):
    admin = demo.headers()
    with demo.client() as client:
        ok(client.post(BASE + "/complexes", headers=admin, json={"id": "QA AREA", "duty_group": "AB"}), 201)
        edited = {"id": "QA AREA NEW", "duty_group": "DS", **REASON}
        ok(client.patch(BASE + "/complexes/QA%20AREA", headers=admin, json=edited))
        wrong_group = client.patch(BASE + "/complexes/AB%20Atas", headers=admin,
                                   json={"id": "AB Atas", "duty_group": "DS", **REASON})
        assert wrong_group.status_code == 409
        assert remove(client, "/complexes/AB%20Atas", admin).status_code == 409
        ok(client.post(BASE + "/roan/tasks", headers=admin, json=TASK | {"lokasi": "QA AREA NEW"}), 201)
        # Location is a JSON-only catalog reference.
        blocked = remove(client, "/complexes/QA%20AREA%20NEW", admin)
        assert blocked.status_code == 409 and blocked.json()["error"]["details"]["source"] == "tasks"
        changed = TASK | {"tugas_id": "QA-T2", "estimasi_durasi": 35, "tingkat_kesulitan": 4, **REASON}
        assert ok(client.patch(BASE + "/roan/tasks/QA-T", headers=admin, json=changed))["payload"]["estimasi_durasi"] == 35
        ok(remove(client, "/complexes/QA%20AREA%20NEW", admin))
        # Approved repair/workflow JSON can mention a task even without a weekly_tasks FK.
        with Database(demo.settings.dsn).transaction() as db:
            db.execute("""INSERT INTO schedules(id,semester_id,week,kind,input_stamp,workflow)
                          VALUES (gen_random_uuid(),%s,5,'ROAN','[]','{"catalog":[{"tugas_id":"QA-T2"}]}')""", (SEMESTER,))
        assert remove(client, "/roan/tasks/QA-T2", admin).status_code == 409
        assert client.patch(BASE + "/roan/tasks/QA-T2", headers=admin, json=changed).status_code == 409
        assert client.patch(BASE + "/roan/tasks/T001", headers=admin, json=changed).status_code == 409
        ok(client.post(BASE + "/roan/tasks", headers=admin, json=TASK), 201)
        ok(remove(client, "/roan/tasks/QA-T", admin))


def test_slot_constraints_and_history(demo):
    admin = demo.headers()
    with demo.client() as client:
        assert client.post(BASE + "/regular-slots", headers=admin, json=SLOT).status_code == 409
        assert client.patch(BASE + "/regular-slots/R001", headers=admin, json=SLOT | REASON).status_code == 409
        assert remove(client, "/regular-slots/R001", admin).status_code == 409
        assert client.post(BASE + "/regular-slots", headers=admin,
                           json=SLOT | {"kelompok_piket": "DS"}).status_code == 422


def test_unused_slot_and_write_lock(tmp_path):
    pgserver = pytest.importorskip("pgserver")
    with pgserver.get_server(tmp_path / "db", cleanup_mode="delete") as pg:
        dsn = pg.get_uri()
        migrate(dsn)
        with Database(dsn).transaction() as db:
            db.execute("INSERT INTO profiles(subject,role) VALUES (%s,'ADMIN')", (auth_id("admin"),))
        harness = Harness(dsn)
        with harness.client() as client:
            admin = harness.headers()
            ok(client.post(BASE + "/regular-slots", headers=admin, json=SLOT), 201)
            morning_to_evening = SLOT | {"slot_id": "QA-R2", "hari": "Selasa", "shift": "Sore", "jam": "16:00", **REASON}
            ok(client.patch(BASE + "/regular-slots/QA-R", headers=admin, json=morning_to_evening))
            with psycopg.connect(dsn) as concurrent:
                concurrent.execute("LOCK TABLE piketopt.schedule_versions IN ROW EXCLUSIVE MODE")
                response = remove(client, "/regular-slots/QA-R2", admin)
                assert response.status_code == 409 and response.json()["error"]["code"] == "MASTER_BUSY"
            ok(remove(client, "/regular-slots/QA-R2", admin))


def test_enrollment_lifecycle_and_cors(demo):
    from fastapi.testclient import TestClient

    admin = demo.headers()
    path = BASE + "/semesters/" + SEMESTER
    origin = "https://piketopt.vercel.app"
    settings = Settings(demo.settings.dsn, demo.settings.supabase_url, environment="test", cors=(origin,))
    with TestClient(create_app(settings)) as client:
        response = client.options(BASE + "/students/example", headers={"Origin": origin,
            "Access-Control-Request-Method": "DELETE", "Access-Control-Request-Headers": "authorization,content-type"})
        assert response.status_code == 200 and response.headers["access-control-allow-origin"] == origin
    previous = demo.clock
    try:
        with demo.client() as client:
            with Database(demo.settings.dsn).transaction() as db:
                db.execute("UPDATE semesters SET commitment_open=true WHERE id=%s", (SEMESTER,))
            assert ok(client.get(path + "/commitments/matrix?group=AB", headers=admin))["open"]
            demo.clock = datetime(2026, 7, 1, tzinfo=WIB)
            for url, actor in (("/commitments/matrix?group=AB", admin), ("/commitments/eligible", demo.headers("S001"))):
                matrix = ok(client.get(path + url, headers=actor))
                assert matrix["status"] == "ENDED" and matrix["open"] is False
            ok(client.post(path + "/archive", headers=admin, json={"approve": True, **REASON}))
            matrix = ok(client.get(path + "/commitments/matrix?group=AB", headers=admin))
            assert matrix["status"] == "ARCHIVED" and matrix["open"] is False
            assert remove(client, "/semesters/" + SEMESTER, admin).status_code == 409
    finally:
        demo.clock = previous
