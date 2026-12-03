"""Tes dataset default, regenerasi, dan regresi validasi."""

import copy
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from dataset import ROOT, SCENARIOS, load_config, maximum_matching, read_tables, repair_week
from generate_dataset import generate
from validate_dataset import Report, validate


class DatasetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = ROOT / "data/dynamic_rescheduling"
        cls.config = load_config(cls.directory / "config.json")
        cls.tables = read_tables(cls.directory)

    def modified(self, name):
        return self.tables | {name: self.tables[name].copy(deep=True)}

    def test_all_scenarios_and_matching(self):
        for name in SCENARIOS:
            with self.subTest(scenario=name):
                directory = ROOT / "data" / name
                tables = read_tables(directory)
                config = load_config(directory / "config.json")
                report = validate(tables, config, Report())
                self.assertEqual(report["status"], "lulus", report["error"])
                self.assertEqual(len(tables["kondisi_awal"]), 98)
                self.assertEqual(len(tables["santri"].query("status_aktif == 1")), 98)
                self.assertEqual(len(tables["jadwal_referensi"]), 192)
                self.assertEqual(len(tables["jadwal_roan_referensi"]), 392)
                self.assertEqual(report["kelayakan"]["reguler"]["posisi_terisi"], 48)
                self.assertEqual(report["kelayakan"]["roan"]["posisi_terisi"], 98)
                cold = name == "cold_start"
                self.assertEqual(len(tables["riwayat_piket"]), 0 if cold else 584)
                self.assertEqual(len(tables["ketersediaan"]), 1176 if cold else 2352)
                self.assertEqual(len(tables["izin"]), 10 if name == "dynamic_rescheduling" else 0)

    def test_dynamic_repair_minimizes_changed_assignments(self):
        report = validate(self.tables, self.config, Report())
        for name, count in {"ringan": 1, "sedang": 3, "berat": 6}.items():
            scenario = report["kelayakan"]["izin"][name]
            self.assertTrue(scenario["feasible"])
            self.assertEqual(scenario["jumlah_izin"], count)
            result = scenario["minggu"][0]
            self.assertEqual(result["D"], count + 1)
            self.assertEqual(result["minggu"], 5)
            self.assertEqual(result["perubahan_ketersediaan"], 1)
            self.assertEqual(result["posisi_terisi"], 48)

    def test_cold_start_and_newcomer_have_empty_initial_state(self):
        cold = read_tables(ROOT / "data/cold_start")["kondisi_awal"]
        self.assertTrue(cold[["frekuensi_reguler_historis", "akumulasi_beban_historis"]].eq(0).all().all())
        self.assertTrue(cold[["tugas_roan_terakhir", "kategori_roan_terakhir", "minggu_roan_terakhir"]].eq("").all().all())
        state = self.tables["kondisi_awal"].set_index("santri_id")
        self.assertEqual(state.at["S098", "tugas_roan_terakhir"], "")
        self.assertEqual(state.at["S098", "akumulasi_beban_historis"], 0)
        self.assertGreater(state.at["S001", "akumulasi_beban_historis"], 0)
        self.assertIn("S098", set(self.tables["jadwal_referensi"].santri_id))
        self.assertIn("S098", set(self.tables["jadwal_roan_referensi"].santri_id))
        self.assertIn("S099", set(self.tables["riwayat_piket"].santri_id))
        self.assertNotIn("S099", set(self.tables["jadwal_referensi"].santri_id))

    def test_disabling_cross_semester_history_preserves_archive(self):
        config = self.config | {"gunakan_riwayat_lintas_semester": False}
        tables = generate(config)
        report = validate(tables, config, Report())
        self.assertEqual(report["status"], "lulus", report["error"])
        self.assertTrue(tables["kondisi_awal"].akumulasi_beban_historis.eq(0).all())
        self.assertTrue(tables["kondisi_awal"].tugas_roan_terakhir.eq("").all())
        self.assertEqual(len(tables["riwayat_piket"]), 584)
        self.assertEqual(set(tables["riwayat_piket"].semester_id), {config["semester_arsip"]})
        self.assertEqual(set(tables["jadwal_referensi"].semester_id), {config["semester_aktif"]})
        self.assertCountEqual(tables["riwayat_piket"].itertuples(index=False), self.tables["riwayat_piket"].itertuples(index=False))

    def test_active_and_archive_availability_are_distinct(self):
        availability = self.tables["ketersediaan"]
        index = ["santri_id", "hari", "shift"]
        active = availability.loc[availability.semester_id.eq(self.config["semester_aktif"])].set_index(index)
        archive = availability.loc[availability.semester_id.eq(self.config["semester_arsip"])].set_index(index)
        common = active.index.intersection(archive.index)
        self.assertTrue(active.loc[common, "tersedia"].ne(archive.loc[common, "tersedia"]).any())

    def test_regeneration_is_byte_identical_under_other_hash_seed(self):
        with tempfile.TemporaryDirectory() as path:
            subprocess.run([
                sys.executable, str(ROOT / "scripts/generate_dataset.py"), "--data-dir", path, "--scenario", "dynamic_rescheduling",
            ], check=True, capture_output=True, text=True, env=os.environ | {"PYTHONHASHSEED": "123"})
            for name in self.tables:
                filename = f"{name}.csv"
                self.assertEqual((Path(path) / "dynamic_rescheduling" / filename).read_bytes(), (self.directory / filename).read_bytes(), filename)
            regenerated = load_config(Path(path) / "dynamic_rescheduling/config.json")
            self.assertEqual(regenerated, self.config)

    def test_configurable_small_population_and_frequency(self):
        config = copy.deepcopy(self.config)
        config.update(jumlah_santri=50, maksimum_piket_reguler_per_minggu=2,
                      periode_optimasi_minggu=2, skenario_izin={"uji": 2})
        config["distribusi_kompleks"] = dict.fromkeys(config["distribusi_kompleks"], 10)
        tables = generate(config)
        report = validate(tables, config, Report())
        self.assertEqual(report["status"], "lulus", report["error"])
        self.assertEqual(report["kapasitas"], {"reguler_per_minggu": 48, "roan_per_minggu": 50})

    def test_reguler_insufficient_eligible_capacity(self):
        tables = self.modified("ketersediaan")
        tables["ketersediaan"]["tersedia"] = 0
        report = validate(tables, self.config, Report())
        self.assertEqual(report["status"], "gagal")
        self.assertEqual(report["kelayakan"]["reguler"]["posisi_terisi"], 0)
        self.assertFalse(report["pemeriksaan"]["riwayat_reguler_m1"])

    def test_roan_capacity_alone_is_insufficient(self):
        tables = self.modified("pekerjaan_roan")
        tables["pekerjaan_roan"]["kelompok_diizinkan"] = "AB"
        config = copy.deepcopy(self.config)
        config["aturan_kelompok_piket"]["per_lokasi_roan"] = {
            area: ["AB"] for area in tables["pekerjaan_roan"].lokasi.unique()
        }
        report = validate(tables, config, Report())
        self.assertTrue(report["pemeriksaan"]["kapasitas_roan"])
        self.assertEqual(report["kelayakan"]["roan"]["posisi_terisi"], 57)
        self.assertFalse(report["pemeriksaan"]["riwayat_roan_m1"])

    def test_missing_task_reference_and_duplicate_roan_assignment(self):
        tables = self.modified("riwayat_piket")
        history = tables["riwayat_piket"]
        rows = history.query("minggu == 1 and jenis_piket == 'Roan Akbar'").index[:2]
        history.loc[rows[1], "santri_id"] = history.at[rows[0], "santri_id"]
        history.loc[rows[0], "tugas_id"] = "T999"
        report = validate(tables, self.config, Report())
        self.assertFalse(report["pemeriksaan"]["riwayat_roan_m1"])

    def test_reference_date_is_validated(self):
        tables = self.modified("jadwal_referensi")
        tables["jadwal_referensi"].loc[0, "tanggal_piket"] = "2026-01-01"
        report = validate(tables, self.config, Report())
        self.assertFalse(report["pemeriksaan"]["referensi_m5"])

    def test_leave_deadline_inclusive_and_late_rejected(self):
        tables = self.modified("izin")
        leaves = tables["izin"]
        target = date.fromisoformat(leaves.at[0, "tanggal_piket"]) - timedelta(days=1)
        leaves.loc[0, "waktu_pengajuan"] = f"{target}T16:00"
        self.assertTrue(validate(tables, self.config, Report())["pemeriksaan"]["izin_ringan"])
        leaves.loc[0, "waktu_pengajuan"] = f"{target}T16:01"
        self.assertFalse(validate(tables, self.config, Report())["pemeriksaan"]["izin_ringan"])

    def test_leave_must_reference_assigned_person(self):
        tables = self.modified("izin")
        tables["izin"].loc[0, "santri_id"] = "S999"
        self.assertFalse(validate(tables, self.config, Report())["pemeriksaan"]["izin_ringan"])

    def test_leaves_cannot_target_another_semester(self):
        tables = self.modified("izin")
        tables["izin"].loc[0, "semester_id"] = self.config["semester_arsip"]
        self.assertFalse(validate(tables, self.config, Report())["pemeriksaan"]["izin_ringan"])

    def test_availability_override_must_change_baseline(self):
        tables = self.modified("perubahan_ketersediaan")
        tables["perubahan_ketersediaan"].loc[0, "tersedia"] = 1
        self.assertFalse(validate(tables, self.config, Report())["pemeriksaan"]["perubahan_ketersediaan"])

    def test_min_cost_matching_prefers_unchanged_slot_even_when_visited_last(self):
        options = {("A", 1): ["S2", "S1"], ("B", 1): ["S1", "S2"]}
        limits = {"S1": 1, "S2": 1}
        preferred = {("A", "S1"), ("B", "S2")}
        self.assertEqual(maximum_matching(options, limits, preferred=preferred),
                         {("A", 1): "S1", ("B", 1): "S2"})

    def test_matching_can_reassign_candidates(self):
        options = {("A", 1): ["S1", "S2"], ("B", 1): ["S1", "S3"], ("C", 1): ["S1", "S3"]}
        matched = maximum_matching(options, {"S1": 1, "S2": 1, "S3": 1})
        self.assertEqual(len(matched), 3)
        self.assertEqual(matched["A", 1], "S2")

    def test_reguler_prevents_same_shift_collision_with_higher_limit(self):
        options = {("A", 1): ["S1"], ("B", 1): ["S1"]}
        self.assertEqual(len(maximum_matching(options, {"S1": 2}, {"A": "pagi", "B": "pagi"})), 1)
        self.assertEqual(len(maximum_matching(options, {"S1": 2}, {"A": "pagi", "B": "sore"})), 2)

    def test_leave_repair_can_require_full_week_reassignment(self):
        slots = {("A", 1): "S1", ("B", 1): "S2"}
        options = {("A", 1): ["S1", "S2"], ("B", 1): ["S2", "S3"]}
        absence = SimpleNamespace(slot_id="A", santri_id="S1")
        mode, matched = repair_week(slots, [absence], options, 1)
        self.assertEqual(mode, "jadwal_ulang_mingguan")
        self.assertEqual(matched, {("A", 1): "S2", ("B", 1): "S3"})


if __name__ == "__main__":
    unittest.main()
