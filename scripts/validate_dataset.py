"""Validasi data dan buktikan kelayakan reguler, Roan Akbar, serta izin."""

import argparse
import json
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path

from dataset import (
    CATEGORIES, COMPLEXES, DAYS, LOCATIONS, REGULAR_CATEGORY, REGULAR_WEIGHT, ROAN_LOCATIONS,
    ROOT, SCENARIOS, SHIFTS, allowed_groups, assignment_date, initial_state, load_config, maximum_matching, read_tables,
    regular_candidates, regular_times, repair_week, roan_candidates, semester_view, weight,
)


class Report:
    def __init__(self):
        self.data = {"status": "gagal", "jumlah_baris": {}, "kapasitas": {}, "pemeriksaan": {}, "error": []}

    def check(self, name, condition, detail):
        self.data["pemeriksaan"][name] = bool(condition)
        if not condition:
            self.data["error"].append(f"{name}: {detail}")

    def finish(self):
        if not self.data["error"]:
            self.data["status"] = "lulus"
        return self.data


def validate_master(tables, config, report):
    people, slots, availability, jobs = (
        tables[name] for name in ("santri", "slot_reguler", "ketersediaan", "pekerjaan_roan")
    )
    expected = config["jumlah_santri"]
    active, archive = config["semester_aktif"], config["semester_arsip"]
    semesters = {active, archive} if config["periode_riwayat_minggu"] else {active}
    roster = tables["keanggotaan_semester"]
    current_ids = set(roster.query("semester_id == @active").santri_id)
    archived_ids = set(roster.query("semester_id == @archive").santri_id)
    newcomers = config["jumlah_santri_baru"] if len(semesters) > 1 else 0
    current = people.query("status_aktif == 1")
    report.check("jumlah_dan_id_santri", len(people) == expected + newcomers and not people.santri_id.duplicated().any()
                 and set(people.santri_id) == {f"S{i:03}" for i in range(1, expected + newcomers + 1)}
                 and len(current) == expected and set(current.santri_id) == current_ids,
                 f"Perlu {expected} santri aktif dengan ID unik serta identitas arsip yang lengkap.")
    report.check("keanggotaan_semester", set(roster.semester_id) == semesters
                 and set(roster.santri_id) == set(people.santri_id) and not roster.duplicated().any()
                 and roster.semester_id.value_counts().to_dict() == dict.fromkeys(semesters, expected)
                 and (len(semesters) == 1 or len(current_ids - archived_ids) == newcomers),
                 "Periksa roster, peserta baru, semester, dan referensi ID.")
    report.check("profil_santri", people.nama_dummy.eq("Santri " + people.santri_id.str[1:]).all()
                 and people[["peserta_reguler", "status_aktif"]].isin([0, 1]).all().all()
                 and people.kompleks.isin(COMPLEXES).all(), "Nama dummy, kompleks atau status tidak valid.")
    report.check("distribusi_santri", all(
        int(current.kompleks.eq(area).sum()) == count for area, count in config["distribusi_kompleks"].items()
    ), "Distribusi kompleks tidak sesuai config.")
    group_rules = config["aturan_kelompok_piket"]
    report.check("kelompok_santri", people.kelompok_piket.eq(people.kompleks.map(group_rules["per_kompleks"])).all(),
                 "Kelompok harus mengikuti pemetaan kompleks.")
    required = [(day, area, shift) for day in DAYS for area in LOCATIONS for shift in SHIFTS]
    slot_map = dict(zip(slots.slot_id, zip(slots.hari, slots.lokasi, slots["shift"])))
    report.check("struktur_slot", len(slots) == 24
                 and slot_map == {f"R{i:03}": key for i, key in enumerate(required, 1)}
                 and slots.jam.eq(slots["shift"].map(SHIFTS)).all()
                 and slots.kelompok_piket.eq(slots.lokasi.map(group_rules["per_lokasi_reguler"])).all(),
                 "Kombinasi hari/lokasi/shift, kode, jam, atau kelompok slot tidak valid.")
    report.check("kapasitas_reguler", slots.kapasitas.eq(2).all() and slots.kapasitas.sum() == 48,
                 "Perlu dua posisi per slot dan 48 per minggu.")
    expected_grid = {(row.semester_id, row.santri_id, day, shift)
                     for row in roster.itertuples(index=False) for day in DAYS for shift in SHIFTS}
    actual_grid = set(zip(availability.semester_id, availability.santri_id, availability.hari, availability["shift"]))
    report.check("grid_ketersediaan", len(availability) == len(expected_grid) and actual_grid == expected_grid
                 and availability.tersedia.isin([0, 1]).all(),
                 "Setiap kombinasi santri, hari, dan shift harus muncul sekali dengan nilai 0/1.")
    report.check("id_tugas", not jobs.empty and set(jobs.tugas_id) == {f"T{i:03}" for i in range(1, len(jobs) + 1)},
                 "ID tugas harus unik dan berurutan.")
    report.check("kapasitas_roan", jobs.kapasitas.between(1, 4).all() and jobs.kapasitas.sum() == expected,
                 f"Setiap kapasitas 1–4 dan totalnya {expected}.")
    report.check("metadata_roan", jobs.lokasi.isin(ROAN_LOCATIONS).all() and jobs["shift"].isin(SHIFTS).all()
                 and jobs.jenis_pekerjaan.str.strip().ne("").all() and jobs.kategori_pekerjaan.isin(CATEGORIES).all()
                 and jobs.tingkat_kesulitan.between(1, 3).all() and jobs.estimasi_durasi_menit.gt(0).all()
                 and jobs.sumber_data.isin(["referensi_jadwal;atribut_estimasi", "sintetis"]).all(),
                 "Lokasi, tugas, kategori, shift, durasi, kesulitan atau sumber tidak valid.")
    report.check("bobot_roan", jobs.bobot_beban.between(1, 5).all() and jobs.kapasitas.gt(0).all() and all(
        row.bobot_beban == weight(row.estimasi_durasi_menit, row.tingkat_kesulitan, row.kapasitas)
        for row in jobs.itertuples(index=False) if row.kapasitas > 0
    ), "Bobot estimasi harus sesuai rumus dan berada pada skala 1–5.")
    report.check("kelompok_roan", all(
        row.kelompok_diizinkan == "|".join(allowed_groups(config, row.lokasi)) for row in jobs.itertuples(index=False)
    ), "Kelompok yang diizinkan berbeda dari konfigurasi.")


def validate_regular_week(rows, tables, config, candidates):
    slots = tables["slot_reguler"].set_index("slot_id")
    errors = []
    if rows.slot_id.value_counts().to_dict() != slots.kapasitas.to_dict():
        errors.append("kapasitas atau referensi slot")
    if rows.santri_id.value_counts().gt(config["maksimum_piket_reguler_per_minggu"]).any():
        errors.append("batas frekuensi reguler")
    if any(row.santri_id not in candidates.get((row.slot_id, 1), []) for row in rows.itertuples(index=False)):
        errors.append("kelompok, status, ketersediaan atau ID")
    if rows.assign(hari=rows.slot_id.map(slots.hari), jam=rows.slot_id.map(slots.jam)).duplicated(
        ["santri_id", "hari", "jam"]
    ).any():
        errors.append("benturan waktu")
    return errors


def validate_history(tables, config, candidates, report):
    people = tables["santri"].set_index("santri_id")
    slots = tables["slot_reguler"].set_index("slot_id")
    jobs = tables["pekerjaan_roan"].set_index("tugas_id")
    history = tables["riwayat_piket"]
    weeks = range(1, config["periode_riwayat_minggu"] + 1)
    report.check("periode_riwayat", set(history.minggu) == set(weeks)
                 and history.semester_id.eq(config["semester_arsip"]).all()
                 and history.jenis_piket.isin(["Reguler", "Roan Akbar"]).all(),
                 "Minggu historis atau jenis piket tidak valid.")
    for week in weeks:
        regular = history.query("minggu == @week and jenis_piket == 'Reguler'")
        roan = history.query("minggu == @week and jenis_piket == 'Roan Akbar'")
        regular_errors = validate_regular_week(regular, tables, config, candidates)
        if not (regular.tugas_id.eq("").all() and regular.kategori_pekerjaan.eq(REGULAR_CATEGORY).all()
                and regular.bobot_beban.eq(REGULAR_WEIGHT).all() and regular.lokasi.eq(regular.slot_id.map(slots.lokasi)).all()
                and regular["shift"].eq(regular.slot_id.map(slots["shift"])).all()):
            regular_errors.append("metadata reguler")
        report.check(f"riwayat_reguler_m{week}", not regular_errors, ", ".join(regular_errors))
        roan_ok = (
            len(roan) == len(people) and set(roan.santri_id) == set(people.index)
            and people.status_aktif.eq(1).all() and roan.tugas_id.value_counts().to_dict() == jobs.kapasitas.to_dict()
            and roan.slot_id.eq("").all()
            and all(roan[col].eq(roan.tugas_id.map(jobs[col])).all()
                    for col in ("kategori_pekerjaan", "lokasi", "shift", "bobot_beban"))
        )
        if roan_ok:
            roan_ok = all(
                people.at[row.santri_id, "kelompok_piket"] in jobs.at[row.tugas_id, "kelompok_diizinkan"].split("|")
                for row in roan.itertuples(index=False)
            )
        report.check(f"riwayat_roan_m{week}", roan_ok,
                     "Perlu satu tugas per santri, kapasitas tepat, kelompok dan metadata valid.")


def validate_reference(tables, config, candidates, report):
    reference = tables["jadwal_referensi"]
    days = tables["slot_reguler"].set_index("slot_id").hari
    start = config["periode_riwayat_minggu"] + 1
    weeks = range(start, start + config["periode_optimasi_minggu"])
    period_ok = set(reference.minggu) == set(weeks) and reference.semester_id.eq(config["semester_aktif"]).all()
    report.check("periode_referensi", period_ok,
                 "Periode referensi harus mengikuti periode riwayat.")
    for week in weeks:
        rows = reference.query("minggu == @week")
        errors = validate_regular_week(rows, tables, config, candidates)
        if set(zip(rows.slot_id, rows.posisi)) != set(candidates):
            errors.append("nomor posisi slot")
        if not all(row.slot_id in days and row.tanggal_piket == assignment_date(
            config, week, days[row.slot_id]
        ).isoformat() for row in rows.itertuples(index=False)):
            errors.append("tanggal")
        report.check(f"referensi_m{week}", not errors, ", ".join(errors))
    return period_ok and all(report.data["pemeriksaan"][f"referensi_m{week}"] for week in weeks)


def validate_roan_reference(tables, config, candidates, report):
    reference = tables["jadwal_roan_referensi"]
    start = config["periode_riwayat_minggu"] + 1
    weeks = range(start, start + config["periode_optimasi_minggu"])
    report.check("periode_referensi_roan", set(reference.minggu) == set(weeks)
                 and reference.semester_id.eq(config["semester_aktif"]).all(),
                 "Semester dan periode Roan referensi harus sama dengan periode optimasi.")
    for week in weeks:
        rows = reference.query("minggu == @week")
        keys = set(zip(rows.tugas_id, rows.posisi))
        sunday = (assignment_date(config, week, "Sabtu") + timedelta(days=1)).isoformat()
        valid = (keys == set(candidates) and len(rows) == len(candidates)
                 and not rows.santri_id.duplicated().any() and rows.tanggal_piket.eq(sunday).all()
                 and all(row.santri_id in candidates.get((row.tugas_id, row.posisi), ())
                         for row in rows.itertuples(index=False)))
        report.check(f"referensi_roan_m{week}", valid, "Periksa tugas, posisi, santri, tanggal Minggu, dan kelompok.")


def validate_changes(tables, config, valid_reference, report):
    changes = tables["perubahan_ketersediaan"]
    dynamic = config["skenario_dataset"] == "dynamic_rescheduling"
    expected = config["jumlah_perubahan_ketersediaan"] if dynamic else 0
    base = tables["ketersediaan"].set_index(["santri_id", "hari", "shift"]).tersedia.to_dict()
    reference = tables["jadwal_referensi"]
    horizon = set(reference.tanggal_piket) if valid_reference else set()
    valid = (len(changes) == expected and changes.semester_id.eq(config["semester_aktif"]).all()
             and changes.tersedia.isin([0, 1]).all()
             and not changes.duplicated(["semester_id", "santri_id", "tanggal_piket", "shift"]).any())
    if valid:
        for row in changes.itertuples(index=False):
            if row.tanggal_piket not in horizon:
                valid = False
                break
            key = (row.santri_id, DAYS[date.fromisoformat(row.tanggal_piket).weekday()], row.shift)
            if key not in base or row.tersedia == base[key]:
                valid = False
                break
    report.check("perubahan_ketersediaan", valid, "Entri perubahan harus unik dan berbeda dari pola semester.")
    return valid


def leave_ok(row, references, shifts, config):
    if (row.semester_id, row.tanggal_piket, row.slot_id, row.santri_id) not in references:
        return False
    if row.shift != shifts.get(row.slot_id) or row.status_izin != "disetujui":
        return False
    rules = config["batas_waktu_izin"]
    try:
        target = date.fromisoformat(row.tanggal_piket)
        submitted = datetime.strptime(row.waktu_pengajuan, "%Y-%m-%dT%H:%M")
    except ValueError:
        return False
    deadline = datetime.combine(target - timedelta(days=rules["hari_sebelum"]), time.fromisoformat(rules["jam"]))
    return row.waktu_pengajuan == submitted.isoformat(timespec="minutes") and submitted <= deadline


def validate_leaves(tables, config, valid_reference, valid_changes, report):
    reference, leaves = tables["jadwal_referensi"], tables["izin"]
    references = set(zip(reference.semester_id, reference.tanggal_piket, reference.slot_id, reference.santri_id))
    shifts = tables["slot_reguler"].set_index("slot_id")["shift"].to_dict()
    scenarios = config["skenario_izin"] if config["skenario_dataset"] == "dynamic_rescheduling" else {}
    changes = list(tables["perubahan_ketersediaan"].itertuples(index=False))
    report.check("id_dan_jumlah_izin", set(leaves.izin_id) == {f"I{i:03}" for i in range(1, len(leaves) + 1)}
                 and leaves.skenario_id.value_counts().to_dict() == scenarios,
                 "ID izin harus unik dan jumlah per skenario harus sesuai konfigurasi.")
    results = report.data["kelayakan"]["izin"]
    limit = config["maksimum_piket_reguler_per_minggu"]
    times = regular_times(tables, limit)
    for scenario in scenarios:
        rows = list(leaves.query("skenario_id == @scenario").itertuples(index=False))
        validity = (len(rows) == scenarios[scenario] and len({row.santri_id for row in rows}) == len(rows)
                    and all(leave_ok(row, references, shifts, config) for row in rows))
        report.check(f"izin_{scenario}", validity, "Jumlah, rujukan, status, duplikasi atau tenggat izin tidak valid.")
        scenario_result = results[scenario] = {"jumlah_izin": len(rows), "feasible": False, "minggu": []}
        if not (validity and valid_reference and valid_changes):
            scenario_result["alasan"] = "Validasi izin atau jadwal referensi gagal."
            continue
        date_to_week = reference.drop_duplicates("tanggal_piket").set_index("tanggal_piket").minggu.to_dict()
        by_week = sorted({date_to_week[row.tanggal_piket] for row in [*rows, *changes]})
        for week in by_week:
            chosen = [row for row in rows if date_to_week[row.tanggal_piket] == week]
            original = {
                (row.slot_id, row.posisi): row.santri_id
                for row in reference.query("minggu == @week").itertuples(index=False)
            }
            vacancies = {(row.slot_id, row.santri_id) for row in chosen}
            applicable_changes = [row for row in changes if date_to_week[row.tanggal_piket] == week]
            options = regular_candidates(tables, changes=applicable_changes)
            method, repaired = repair_week(original, chosen, options, limit, times)
            feasible = len(repaired) == len(original)
            # Hitung perubahan sebagai selisih himpunan petugas per slot.
            original_assignments = {(slot, person) for (slot, _), person in original.items()}
            new_assignments = {(slot, person) for (slot, _), person in repaired.items()}
            removed = sorted(original_assignments - new_assignments)
            replacements = sorted(new_assignments - original_assignments)
            scenario_result["minggu"].append({
                "minggu": int(week), "metode": method, "feasible": feasible,
                "posisi_terisi": len(repaired), "posisi_dibutuhkan": len(original), "posisi_izin": len(vacancies),
                "perubahan_ketersediaan": len(applicable_changes),
                "D": len(removed) if feasible else None, "petugas_dilepas": removed, "petugas_ditambahkan": replacements,
                "posisi_tidak_terisi": sorted(set(original) - set(repaired)),
            })
        scenario_result["feasible"] = all(item["feasible"] for item in scenario_result["minggu"])
        report.check(f"kelayakan_izin_{scenario}", scenario_result["feasible"],
                     "Pencocokan maksimum menyisakan posisi kosong; lihat posisi_tidak_terisi.")


def matching_result(candidates, matched):
    missing = sorted(set(candidates) - set(matched))
    return {"feasible": not missing, "posisi_terisi": len(matched), "posisi_dibutuhkan": len(candidates),
            "posisi_tidak_terisi": missing,
            "posisi_tanpa_kandidat": [position for position in missing if not candidates[position]]}


def validate(tables, config, report):
    report.data["jumlah_baris"] = {f"{name}.csv": len(table) for name, table in tables.items()} | {"config.json": None}
    report.data["kapasitas"] = {
        "reguler_per_minggu": int(tables["slot_reguler"].kapasitas.sum()),
        "roan_per_minggu": int(tables["pekerjaan_roan"].kapasitas.sum()),
    }
    validate_master(tables, config, report)
    if report.data["error"]:
        return report.finish()
    active = config["semester_aktif"]
    current = semester_view(tables, active)
    people = current["santri"].santri_id.tolist()
    limit = config["maksimum_piket_reguler_per_minggu"]
    candidates = regular_candidates(current)
    regular = maximum_matching(candidates, dict.fromkeys(people, limit), regular_times(current, limit))
    roan_options = roan_candidates(current)
    roan = maximum_matching(roan_options, dict.fromkeys(people, 1))
    report.data["kelayakan"] = {
        "reguler": matching_result(candidates, regular), "roan": matching_result(roan_options, roan), "izin": {},
    }
    for name in ("reguler", "roan"):
        report.check(f"kelayakan_{name}", report.data["kelayakan"][name]["feasible"],
                     "Kandidat tidak cukup; periksa posisi yang tersisa dalam laporan.")
    has_history = bool(config["periode_riwayat_minggu"])
    past = semester_view(tables, config["semester_arsip"]) if has_history else current
    historic_options = regular_candidates(past) if has_history else candidates
    validate_history(past, config, historic_options, report)
    if has_history:
        prior_people = past["santri"].santri_id
        archive_matching = maximum_matching(historic_options, dict.fromkeys(prior_people, limit),
                                           regular_times(past, limit))
        report.data["kelayakan"]["reguler_arsip"] = matching_result(historic_options, archive_matching)
        report.check("kelayakan_reguler_arsip", len(archive_matching) == len(historic_options),
                     "Ketersediaan arsip tidak dapat mengisi seluruh posisi.")
    expected = initial_state(tables, config)
    state = tables["kondisi_awal"].sort_values("santri_id").reset_index(drop=True)
    expected = expected.sort_values("santri_id").reset_index(drop=True)
    report.check("kondisi_awal", state.equals(expected), "Kondisi awal harus dihitung dari riwayat yang dipilih.")
    reference_ok = validate_reference(current, config, candidates, report)
    validate_roan_reference(current, config, roan_options, report)
    changes_ok = validate_changes(current, config, reference_ok, report)
    validate_leaves(current, config, reference_ok, changes_ok, report)
    report.data["skenario_dataset"] = config["skenario_dataset"]
    report.data["semester_aktif"] = active
    report.data["semester_riwayat"] = config["semester_arsip"] if has_history else None
    report.data["gunakan_riwayat_lintas_semester"] = config["gunakan_riwayat_lintas_semester"]
    report.data["distribusi"] = {
        key: dict(Counter(current["santri"][key])) for key in ("kompleks", "kelompok_piket")
    }
    return report.finish()


def run_validation(data_dir, report_path):
    report = Report()
    try:
        config = load_config(data_dir / "config.json")
        result = validate(read_tables(data_dir), config, report)
    except (ValueError, KeyError, OSError, TypeError, OverflowError) as error:
        report.check("baca_dataset", False, str(error))
        result = report.finish()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{data_dir.name}: {result['status']}, {len(result['pemeriksaan'])} pemeriksaan.")
    for error in result["error"]:
        print(f"- {error}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if (args.data_dir / "santri.csv").is_file():
        destination = args.report or ROOT / "results" / args.data_dir.name / "validation_report.json"
        return int(run_validation(args.data_dir, destination)["status"] != "lulus")
    destination = args.report or ROOT / "results/validation_report.json"
    results = {
        scenario: run_validation(args.data_dir / scenario, destination.parent / scenario / destination.name)
        for scenario in SCENARIOS
    }
    destination.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return int(any(item["status"] != "lulus" for item in results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
