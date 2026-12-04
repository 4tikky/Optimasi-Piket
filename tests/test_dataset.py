"""Tes eksperimen, batas bisnis, dan regresi skema Phase 1.1."""

import copy
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from dataset import ROOT, SCHEMA, commitment_at, latest_rows, load_config, preference_cost, read_tables, replacement_candidates
from validate_dataset import index, validate

A = "a_cold_start"
B = "b_with_history"
LIGHT = "c_reguler_ringan"
BLOCKED = "c_reguler_buntu"
PERMITTED = "c_reguler_disetujui"
ROAN3 = "c_roan_3"
ROAN10 = "c_roan_10"
D = "d_transisi_libur"


class DatasetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config(ROOT / "data/config.json")
        cls.tables = {name: read_tables(ROOT / "data" / name) for name in cls.config["skenario"]}

    def report(self, name, tables=None):
        return validate(self.tables[name] if tables is None else tables, self.config, name)

    def change(self, name, table):
        return self.tables[name] | {table: copy.deepcopy(self.tables[name][table])}

    def test_all_expected_feasibility_results(self):
        for name in self.tables:
            with self.subTest(package=name):
                result = self.report(name)
                self.assertEqual(result["status"], "TIDAK_LAYAK" if name == BLOCKED else "LAYAK", result["error"])
                self.assertTrue(result["sesuai_harapan"])

    def test_cold_start_has_no_history_and_two_feasible_weeks(self):
        tables = self.tables[A]
        self.assertEqual(tables["riwayat_pelaksanaan"], [])
        self.assertEqual(len(tables["jadwal_reguler"]), 96)
        self.assertEqual(len(tables["jadwal_roan"]), 196)
        self.assertTrue(all((row["frekuensi_reguler_historis"], row["beban_historis"], row["kategori_roan_terakhir"])
                            == (0, 0, "") for row in tables["kondisi_awal"]))

    def test_distribution_and_commitment_limits(self):
        tables = self.tables[A]
        self.assertEqual(Counter(row["kompleks"] for row in tables["santri"]), self.config["distribusi_kompleks"])
        approved = [row for row in tables["komitmen"] if row["status_komitmen"] == "DISETUJUI"]
        self.assertEqual(len({row["santri_id"] for row in approved}), len(approved))
        self.assertLessEqual(max(Counter(row["slot_id"] for row in approved).values()), 5)
        self.assertTrue(any(row["revisi_dari"] for row in approved))

    def test_effective_revision_keeps_previous_week(self):
        rows = [
            {"status_komitmen": "DIREVISI", "berlaku_mulai": "2026-01-05", "waktu_pengajuan": "2026-01-01T10:00",
             "komitmen_id": "K01", "santri_id": "S001", "slot_id": "R001"},
            {"status_komitmen": "DISETUJUI", "berlaku_mulai": "2026-01-12", "waktu_pengajuan": "2026-01-08T10:00",
             "komitmen_id": "K02", "santri_id": "S001", "slot_id": "R002"},
        ]
        self.assertEqual(commitment_at(rows, "2026-01-05")["S001"], "R001")
        self.assertEqual(commitment_at(rows, "2026-01-12")["S001"], "R002")

    def test_duplicate_approved_commitment_is_rejected(self):
        tables = self.change(A, "komitmen")
        source = next(row for row in tables["komitmen"] if row["status_komitmen"] == "DISETUJUI")
        tables["komitmen"].append(source | {"komitmen_id": "K9999", "revisi_dari": ""})
        self.assertFalse(self.report(A, tables)["pemeriksaan"]["komitmen"])

    def test_ineligible_regular_group_is_rejected(self):
        tables = self.change(A, "komitmen")
        row = next(row for row in tables["komitmen"] if row["slot_id"] == "R001")
        row["slot_id"] = "R003"
        self.assertFalse(self.report(A, tables)["pemeriksaan"]["komitmen"])

    def test_history_outcomes_and_approved_normal_demand_change(self):
        tables = self.tables[B]
        self.assertEqual(len(tables["riwayat_pelaksanaan"]), 584)
        self.assertEqual({row["status_pelaksanaan"] for row in tables["riwayat_pelaksanaan"]}, {
            "SELESAI", "IZIN", "TIDAK_HADIR_TANPA_IZIN", "DIGANTIKAN", "MENUNGGU_KONFIRMASI",
        })
        report = self.report(B)
        self.assertEqual([row["reguler"]["kebutuhan"] for row in report["minggu"]], [48, 48, 48, 48, 46])
        value = index(tables["kebutuhan_reguler_mingguan"], "minggu", "slot_id")[5, "R024"]
        self.assertEqual((value["status_slot"], value["mode_penjadwalan"]), ("NONAKTIF", "NORMAL"))

    def test_only_actual_replacement_gets_workload_credit(self):
        tables = self.tables[B]
        row = next(row for row in tables["riwayat_pelaksanaan"] if row["status_pelaksanaan"] == "DIGANTIKAN")
        state = index(tables["kondisi_awal"], "minggu", "santri_id")
        self.assertEqual(state[2, row["santri_terjadwal"]]["frekuensi_reguler_historis"], 0)
        self.assertEqual(state[2, row["santri_pelaksana"]]["frekuensi_reguler_historis"], 1)
        self.assertEqual(sum(item["assignment_id"] == row["assignment_id"] for item in tables["riwayat_pelaksanaan"]), 1)

    def test_duplicate_actual_credit_is_rejected(self):
        tables = self.change(B, "riwayat_pelaksanaan")
        row = next(row for row in tables["riwayat_pelaksanaan"] if row["status_pelaksanaan"] == "DIGANTIKAN")
        tables["riwayat_pelaksanaan"].append(row | {"pelaksanaan_id": "E9999"})
        self.assertFalse(self.report(B, tables)["pemeriksaan"]["2026-GENAP/m1/pelaksanaan"])

    def test_approved_leave_does_not_trigger_ndalem_priority(self):
        tables = self.tables[B]
        state = index(tables["kondisi_awal"], "minggu", "santri_id")
        excuse = next(row for row in tables["riwayat_pelaksanaan"] if row["status_pelaksanaan"] == "IZIN")
        absent = next(row for row in tables["riwayat_pelaksanaan"] if row["status_pelaksanaan"] == "TIDAK_HADIR_TANPA_IZIN")
        self.assertEqual(state[excuse["minggu"], excuse["santri_terjadwal"]]["prioritas_ndalem_roan"], 0)
        self.assertEqual(state[absent["minggu"], absent["santri_terjadwal"]]["prioritas_ndalem_roan"], 1)

    def test_approved_leave_cannot_become_unexcused_absence(self):
        tables = self.change(B, "riwayat_pelaksanaan")
        row = next(row for row in tables["riwayat_pelaksanaan"] if row["status_pelaksanaan"] == "IZIN")
        row["status_pelaksanaan"] = "TIDAK_HADIR_TANPA_IZIN"
        self.assertFalse(self.report(B, tables)["pemeriksaan"]["2026-GENAP/m2/pelaksanaan"])

    def test_deadline_inclusive_then_late_fails(self):
        tables = self.change(LIGHT, "izin")
        row = tables["izin"][0]
        row["waktu_pengajuan"] = row["waktu_pengajuan"][:10] + "T16:00"
        self.assertTrue(self.report(LIGHT, tables)["pemeriksaan"]["2026-GENAP/m1/izin"])
        row["waktu_pengajuan"] = row["waktu_pengajuan"][:10] + "T16:01"
        self.assertFalse(self.report(LIGHT, tables)["pemeriksaan"]["2026-GENAP/m1/izin"])

    def test_late_edit_to_completed_assignment_fails(self):
        tables = self.change(LIGHT, "jadwal_reguler")
        completed = next(row for row in tables["riwayat_pelaksanaan"] if row["status_pelaksanaan"] == "SELESAI")
        original = next(row for row in tables["jadwal_reguler"] if row["assignment_id"] == completed["assignment_id"])
        tables["jadwal_reguler"].append(original | {"santri_id": "S098", "versi_jadwal": 2})
        result = self.report(LIGHT, tables)
        self.assertFalse(result["pemeriksaan"]["2026-GENAP/m1/penggantian"])
        self.assertFalse(result["pemeriksaan"]["2026-GENAP/m1/pelaksanaan"])

    def test_dynamic_cases_preserve_unaffected_assignments(self):
        for name, replaced, open_slots in ((LIGHT, 1, 0), (BLOCKED, 2, 1), (PERMITTED, 3, 0)):
            with self.subTest(package=name):
                tables = self.tables[name]
                result = self.report(name)["minggu"][0]["reguler"]
                self.assertEqual(len(result["penggantian"]), replaced)
                self.assertEqual(len(result["butuh_pengurus"]), open_slots)
                rows = tables["jadwal_reguler"]
                old = {row["assignment_id"]: row for row in rows if row["versi_jadwal"] == 1}
                changed = {key for key, row in latest_rows(rows).items() if old[key] != row}
                self.assertLessEqual(changed, {row["assignment_id"] for row in tables["izin"]})
                self.assertEqual(len(changed), replaced)

    def test_cross_slot_requires_explicit_permission(self):
        tables = self.change(PERMITTED, "persetujuan_pengganti")
        self.assertEqual(len(tables["persetujuan_pengganti"]), 1)
        tables["persetujuan_pengganti"].clear()
        self.assertFalse(self.report(PERMITTED, tables)["pemeriksaan"]["2026-GENAP/m1/penggantian"])

    def test_same_slot_and_not_yet_worked_are_preferred(self):
        target = {"tanggal": "2026-01-05", "slot_id": "R001"}
        slots = {"R001": {"shift": "Pagi", "kelompok_piket": "AB"}}
        people = {person: {"kelompok_piket": "AB"} for person in ("S001", "S002", "S003")}
        committed = {"S001": "R001", "S002": "R001", "S003": "R002"}
        available = {(person, "R001") for person in people}
        self.assertEqual(replacement_candidates(target, [], slots, people, available, committed, set(),
                                                permit="S003", worked={"S001": 1}), ["S002", "S001", "S003"])

    def test_roan_leaves_and_approved_merge_capacities(self):
        for name, count in ((ROAN3, 95), (ROAN10, 88)):
            tables = self.tables[name]
            result = self.report(name)["minggu"][0]["roan"]
            self.assertEqual((result["peserta"], result["kapasitas"], result["matching"]), (count, count, count))
            self.assertEqual(result["paket_aktif"], 1)
            self.assertEqual(len(tables["penggabungan_tugas_roan"]), 2)
            self.assertTrue(all(not leave["assignment_id"] for leave in tables["izin"]))

    def test_roan_unapproved_catalogue_change_fails(self):
        tables = self.change(ROAN10, "kebutuhan_roan_mingguan")
        row = next(row for row in tables["kebutuhan_roan_mingguan"] if row["status_tugas"] == "NONAKTIF")
        row["persetujuan_pengurus"] = ""
        self.assertFalse(self.report(ROAN10, tables)["pemeriksaan"]["2026-GENAP/m1/katalog_roan"])

    def test_assignment_to_inactive_task_fails(self):
        tables = self.change(ROAN10, "jadwal_roan")
        row = next(row for row in tables["kebutuhan_roan_mingguan"] if row["status_tugas"] == "NONAKTIF")
        tables["jadwal_roan"][0]["tugas_id"] = row["tugas_id"]
        self.assertFalse(self.report(ROAN10, tables)["pemeriksaan"]["2026-GENAP/m1/jadwal_roan"])

    def test_roan_costs_are_preferences_and_common_areas_are_open(self):
        combinations = [("NI", "NI", 0), ("DS Atas", "Ndalem Ibu", 0), ("AB Bawah", "DN", 0),
                        ("AB Atas", "AB Bawah", 1), ("DS Atas", "DS Bawah", 1), ("NI", "DS Bawah", 3)]
        self.assertEqual([preference_cost(a, b, self.config) for a, b, _ in combinations],
                         [cost for _, _, cost in combinations])
        tables = self.tables[A]
        people = index(tables["santri"], "santri_id")
        jobs = index(tables["kebutuhan_roan_mingguan"], "minggu", "tugas_id")
        self.assertTrue(any(jobs[row["minggu"], row["tugas_id"]]["lokasi"] == "Ndalem Umi"
                            and people[row["santri_id"]]["kelompok_piket"] == "AB" for row in tables["jadwal_roan"]))

    def test_transition_resets_fairness_and_holiday_needs_are_approved(self):
        tables = self.tables[D]
        active = self.config["semester_aktif"]
        state = [row for row in tables["kondisi_awal"] if row["semester_id"] == active and row["minggu"] == 1]
        self.assertEqual(len(state), 98)
        self.assertTrue(all(row["beban_historis"] == row["frekuensi_reguler_historis"] == 0 for row in state))
        self.assertTrue(any(row["santri_id"] == "S099" and row["status_keanggotaan"] == "ARSIP"
                            for row in tables["keanggotaan_semester"]))
        holiday = next(item for item in self.report(D)["minggu"] if item["mode"] == "LIBUR")
        self.assertEqual((holiday["reguler"]["kebutuhan"], holiday["roan"]["peserta"]), (8, 88))

    def test_holiday_cannot_silently_relax_commitments(self):
        tables = self.change(D, "kebutuhan_reguler_mingguan")
        row = next(row for row in tables["kebutuhan_reguler_mingguan"] if row["mode_penjadwalan"] == "LIBUR")
        row["persetujuan_pengurus"] = ""
        self.assertFalse(self.report(D, tables)["pemeriksaan"]["2026-GENAP/m2/kebutuhan_reguler"])

    def test_generation_reproduces_bytes_with_different_hash_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run([sys.executable, str(ROOT / "scripts/generate_dataset.py"), "--data-dir", directory],
                           check=True, capture_output=True, text=True,
                           env=os.environ | {"PYTHONHASHSEED": "113", "PYTHONDONTWRITEBYTECODE": "1"})
            for name in self.tables:
                for table in SCHEMA:
                    relative = Path(name) / f"{table}.csv"
                    self.assertEqual((Path(directory) / relative).read_bytes(), (ROOT / "data" / relative).read_bytes(),
                                     str(relative))

    def test_explicit_infeasible_check_has_distinct_exit_code(self):
        with tempfile.TemporaryDirectory() as directory:
            run = subprocess.run([sys.executable, str(ROOT / "scripts/validate_dataset.py"), "--data-dir",
                                  str(ROOT / "data" / BLOCKED), "--results-dir", directory],
                                 check=False, capture_output=True, text=True)
            self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
            self.assertIn("TIDAK_LAYAK", run.stdout)


if __name__ == "__main__":
    unittest.main()
