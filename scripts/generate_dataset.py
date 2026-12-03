"""Buat dataset sintetis PiketOpt dari konfigurasi dan seed."""

import argparse
import json
from collections import Counter
from datetime import datetime, time, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from dataset import (
    CATEGORIES, COMPLEXES, DAYS, LOCATIONS, REGULAR_CATEGORY, REGULAR_WEIGHT, ROOT, SCENARIOS, SHIFTS,
    allowed_groups, assignment_date, load_config, make_table, maximum_matching, regular_candidates,
    initial_state, regular_times, repair_week, roan_candidates, selected_history, semester_view, weight,
)

# Lokasi → (pekerjaan, indeks kategori, shift, kapasitas, menit, kesulitan).
CATALOG = {
    "Ndalem Ibu": [
        ("Piket ndalem pagi dan mengelap kaca", 6, "Pagi", 2, 55, 3),
        ("Piket ndalem sore", 6, "Sore", 2, 45, 2),
    ],
    "Ndalem Umi": [
        ("Piket ndalem pagi", 6, "Pagi", 2, 45, 2),
        ("Piket ndalem sore dan mengelap kaca", 6, "Sore", 2, 55, 3),
    ],
    "DS Atas": [
        ("Menyapu lorong", 0, "Pagi", 2, 25, 1),
        ("Membersihkan kamar mandi 1", 2, "Pagi", 2, 45, 3),
        ("Membersihkan kamar mandi 2", 2, "Pagi", 2, 45, 3),
        ("Menyikat area depan kamar mandi dan jemuran", 7, "Pagi", 4, 65, 3),
        ("Membersihkan tempat wudhu", 3, "Pagi", 2, 35, 2),
    ],
    "DS Bawah": [
        ("Menyapu dan mengepel lorong", 7, "Pagi", 3, 50, 2),
        ("Membersihkan kamar mandi 1", 2, "Pagi", 2, 50, 3),
        ("Membersihkan kamar mandi 2", 2, "Pagi", 2, 50, 3),
        ("Membersihkan tempat wudhu dan menata ember", 3, "Pagi", 2, 40, 2),
        ("Membersihkan lorong belakang Ndalem Umi", 7, "Pagi", 2, 40, 2),
        ("Menyikat jemuran NI dan menata ember", 7, "Pagi", 3, 55, 3),
    ],
    "DN": [
        ("Menyapu halaman ndalem dan lorong", 0, "Pagi", 3, 45, 2),
        ("Menyapu dan mengepel aula DN", 7, "Pagi", 4, 75, 3),
    ],
    "AB Atas": [
        ("Menyapu dan mengepel lorong", 7, "Pagi", 2, 45, 2),
        ("Menurunkan galon", 5, "Pagi", 2, 30, 3),
        ("Membersihkan kamar mandi 1", 2, "Pagi", 2, 45, 3),
        ("Membersihkan kamar mandi 2", 2, "Pagi", 2, 45, 3),
        ("Membersihkan kamar mandi 3", 2, "Pagi", 2, 45, 3),
        ("Menyikat area depan kamar mandi", 7, "Pagi", 2, 50, 3),
        ("Menata rak sandal", 5, "Pagi", 1, 25, 1),
        ("Menyikat jemuran", 7, "Pagi", 3, 55, 3),
    ],
    "AB Bawah": [
        ("Membuang sampah pagi dan mencuci tempat sampah", 4, "Pagi", 3, 50, 3),
        ("Membuang sampah sore", 4, "Sore", 1, 30, 2),
        ("Menyapu dan mengepel lorong pagi", 7, "Pagi", 2, 45, 2),
        ("Mengepel lorong sore", 1, "Sore", 2, 35, 2),
        ("Membersihkan kamar mandi 1", 2, "Pagi", 2, 50, 3),
        ("Membersihkan kamar mandi 2", 2, "Pagi", 2, 50, 3),
        ("Membersihkan kamar mandi 3", 2, "Pagi", 2, 50, 3),
        ("Membersihkan kamar mandi 4", 2, "Pagi", 2, 50, 3),
        ("Membersihkan lantai hitam", 1, "Pagi", 2, 55, 3),
        ("Menyikat area depan kamar mandi", 7, "Pagi", 2, 55, 3),
        ("Menyikat jemuran", 7, "Pagi", 2, 55, 3),
    ],
    "NI": [
        ("Menyapu dan mengepel aula kecil dan besar", 7, "Pagi", 4, 80, 3),
        ("Menyapu dan mengepel lorong", 7, "Pagi", 2, 45, 2),
        ("Membuang sampah dan mencuci tempat sampah", 4, "Pagi", 2, 45, 3),
        ("Membersihkan tempat wudhu", 3, "Pagi", 2, 35, 2),
        ("Menata sandal dan sepatu", 5, "Pagi", 1, 30, 1),
        ("Membersihkan kamar mandi 6", 2, "Pagi", 2, 50, 3),
        ("Membersihkan kamar mandi 7", 2, "Pagi", 2, 50, 3),
        ("Membersihkan kamar mandi 8", 2, "Pagi", 2, 50, 3),
    ],
}


def generate_santri(config, rng):
    complexes = [area for area in COMPLEXES for _ in range(config["distribusi_kompleks"][area])]
    groups = config["aturan_kelompok_piket"]["per_kompleks"]
    return make_table("santri", [
        (f"S{i:03}", f"Santri {i:03}", area, groups[area], 1, 1)
        for i, area in enumerate(rng.permutation(complexes), 1)
    ])


def generate_slots(config):
    groups = config["aturan_kelompok_piket"]["per_lokasi_reguler"]
    capacity = config["aturan_kapasitas"]["reguler_per_slot"]
    combinations = [(day, area, shift) for day in DAYS for area in LOCATIONS for shift in SHIFTS]
    return make_table("slot_reguler", [
        (f"R{i:03}", day, area, groups[area], shift, SHIFTS[shift], capacity)
        for i, (day, area, shift) in enumerate(combinations, 1)
    ])


def generate_availability(people, semester, config, rng):
    settings = config["konfigurasi_ketersediaan"]
    offsets = rng.normal(0, settings["simpangan_individu_per_shift"], (len(people), len(SHIFTS)))
    base = np.array([list(settings["probabilitas"][day][shift] for shift in SHIFTS) for day in DAYS])
    if semester != config["semester_aktif"]:
        base += np.array([config["selisih_probabilitas_semester_arsip"][shift] for shift in SHIFTS])
    probabilities = np.clip(base + offsets[:, None, :], 0, 1)
    available = (rng.random(probabilities.shape) < probabilities).astype(int)
    return make_table("ketersediaan", [
        (semester, person, day, shift, available[i, j, k])
        for i, person in enumerate(people) for j, day in enumerate(DAYS) for k, shift in enumerate(SHIFTS)
    ])


def generate_roan(config):
    tasks = [(area, *task) for area, catalog in CATALOG.items() for task in catalog]
    minimum, maximum = (config["aturan_kapasitas"][k] for k in ("roan_min_per_tugas", "roan_maks_per_tugas"))
    total = config["jumlah_santri"]
    if not minimum * len(tasks) <= total <= maximum * len(tasks):
        raise ValueError(f"Katalog {len(tasks)} pekerjaan tidak dapat menampung {total} santri.")
    capacities = [task[4] for task in tasks]
    difference = total - sum(capacities)
    if difference:
        direction = 1 if difference > 0 else -1
        priority = sorted(range(len(tasks)), key=lambda index: direction * -tasks[index][5] * tasks[index][6])
        while difference:
            for index in priority:
                revised = capacities[index] + direction
                if minimum <= revised <= maximum:
                    capacities[index] = revised
                    difference -= direction
                    if not difference:
                        break
    return make_table("pekerjaan_roan", [
        (f"T{i:03}", area, name, CATEGORIES[category], shift, capacity, minutes, difficulty,
         weight(minutes, difficulty, capacity), "|".join(allowed_groups(config, area)),
         "referensi_jadwal;atribut_estimasi")
        for i, ((area, name, category, shift, _, minutes, difficulty), capacity) in
        enumerate(zip(tasks, capacities), 1)
    ])


def regular_plan(tables, people, config, rng, weeks, initial=None):
    """Utamakan petugas dengan frekuensi rendah ketika menyusun jadwal referensi."""
    limit = config["maksimum_piket_reguler_per_minggu"]
    times = regular_times(tables, limit)
    limits = dict.fromkeys(people, limit)
    counts = Counter()
    burdens = Counter()
    if initial is not None:
        counts.update(dict(zip(initial.santri_id, initial.frekuensi_reguler_historis)))
        burdens.update(dict(zip(initial.santri_id, initial.akumulasi_beban_historis)))
    reference = {}
    for week in weeks:
        order = sorted(rng.permutation(people).tolist(), key=lambda person: (counts[person], burdens[person]))
        candidates = regular_candidates(tables, order)
        plan = maximum_matching(candidates, limits, times)
        if len(plan) != len(candidates):
            raise ValueError(f"Reguler minggu {week} hanya mengisi {len(plan)}/{len(candidates)} posisi.")
        counts.update(plan.values())
        for person in plan.values():
            burdens[person] += REGULAR_WEIGHT
        reference[week] = plan
    return reference


def generate_history(tables, config, people, rng):
    semester = config["semester_arsip"]
    weeks = range(1, config["periode_riwayat_minggu"] + 1)
    regular = regular_plan(tables, people, config, rng, weeks)
    slots = tables["slot_reguler"].set_index("slot_id")
    jobs = tables["pekerjaan_roan"].set_index("tugas_id")
    limits = dict.fromkeys(people, 1)
    rows = []
    for week in weeks:
        for (slot, _), person in sorted(regular[week].items()):
            meta = slots.loc[slot]
            rows.append((semester, week, person, "Reguler", slot, "", REGULAR_CATEGORY, meta.lokasi,
                         meta["shift"], REGULAR_WEIGHT))
        candidates = roan_candidates(tables, rng.permutation(people).tolist())
        matching = maximum_matching(candidates, limits)
        if len(matching) != len(people):
            raise ValueError(f"Roan hanya menempatkan {len(matching)}/{len(people)} santri; cek aturan kelompok.")
        for (job, _), person in sorted(matching.items()):
            meta = jobs.loc[job]
            rows.append((semester, week, person, "Roan Akbar", "", job, meta.kategori_pekerjaan,
                         meta.lokasi, meta["shift"], meta.bobot_beban))
    return make_table("riwayat_piket", rows)


def generate_reference(tables, config, people, rng):
    first_week = config["periode_riwayat_minggu"] + 1
    weeks = range(first_week, first_week + config["periode_optimasi_minggu"])
    planner = regular_plan(tables, people, config, rng, weeks, tables["kondisi_awal"])
    days = tables["slot_reguler"].set_index("slot_id").hari
    return make_table("jadwal_referensi", [
        (config["semester_aktif"], week, assignment_date(config, week, days[slot]).isoformat(), slot, position, person)
        for week, plan in planner.items() for (slot, position), person in sorted(plan.items())
    ])


def generate_roan_reference(tables, config, people, rng):
    semester = config["semester_aktif"]
    jobs = tables["pekerjaan_roan"].set_index("tugas_id")
    limit = dict.fromkeys(people, 1)
    reference = tables["jadwal_referensi"]
    historic = selected_history(tables["riwayat_piket"], config).query("jenis_piket == 'Roan Akbar'")
    categories = {(row.santri_id, row.minggu): row.kategori_pekerjaan for row in historic.itertuples(index=False)}
    initial = tables["kondisi_awal"]
    burdens = Counter(dict(zip(initial.santri_id, initial.akumulasi_beban_historis)))
    window = config["aturan_rotasi"]["jendela_minggu"]
    rows = []
    for week in sorted(reference.minggu.unique()):
        for person in reference.query("minggu == @week").santri_id:
            burdens[person] += REGULAR_WEIGHT
        candidates = roan_candidates(tables, rng.permutation(people).tolist())
        for (task, position), eligible in candidates.items():
            category = jobs.at[task, "kategori_pekerjaan"]
            eligible.sort(key=lambda person: (
                any(categories.get((person, prior)) == category for prior in range(week-window, week)),
                burdens[person],
            ))
        plan = maximum_matching(candidates, limit)
        if len(plan) != len(people):
            raise ValueError(f"Roan minggu {week} hanya mengisi {len(plan)}/{len(people)} posisi.")
        sunday = assignment_date(config, week, "Sabtu") + timedelta(days=1)
        for (task, position), person in sorted(plan.items()):
            rows.append((semester, week, sunday.isoformat(), task, position, person))
            categories[person, week] = jobs.at[task, "kategori_pekerjaan"]
            burdens[person] += jobs.at[task, "bobot_beban"]
    return make_table("jadwal_roan_referensi", rows)


def generate_changes(tables, config, rng):
    first_week = config["periode_riwayat_minggu"] + 1
    reference = list(tables["jadwal_referensi"].query("minggu == @first_week").itertuples(index=False))
    shifts = tables["slot_reguler"].set_index("slot_id")["shift"]
    people = set()
    rows = []
    for index in rng.permutation(len(reference)):
        if len(rows) == config["jumlah_perubahan_ketersediaan"]:
            break
        row = reference[index]
        if row.santri_id in people:
            continue
        people.add(row.santri_id)
        rows.append((row.semester_id, row.santri_id, row.tanggal_piket, shifts[row.slot_id], 0))
    return make_table("perubahan_ketersediaan", sorted(rows))


def generate_leaves(tables, config, rng):
    first_week = config["periode_riwayat_minggu"] + 1
    reference = list(tables["jadwal_referensi"].query("minggu == @first_week").itertuples(index=False))
    slots = tables["slot_reguler"].set_index("slot_id")
    baseline = {(row.slot_id, row.posisi): row.santri_id for row in reference}
    changes = tables["perubahan_ketersediaan"]
    candidates = regular_candidates(tables, changes=changes.itertuples(index=False))
    limit = config["maksimum_piket_reguler_per_minggu"]
    times = regular_times(tables, limit)
    deadline = config["batas_waktu_izin"]
    rows = []
    changed_people = set(changes.santri_id)
    for scenario, count in config["skenario_izin"].items():
        selection = None
        for _ in range(config["konfigurasi_ketersediaan"]["maksimum_percobaan"]):
            chosen = {}
            for index in rng.permutation(len(reference)):
                row = reference[index]
                if row.santri_id in changed_people:
                    continue
                chosen.setdefault(row.santri_id, row)
                if len(chosen) == count:
                    break
            if len(chosen) < count:
                raise ValueError(f"Izin {scenario}: hanya ada {len(chosen)} petugas berbeda pada minggu referensi.")
            absences = [SimpleNamespace(slot_id=r.slot_id, santri_id=r.santri_id) for r in chosen.values()]
            method, plan = repair_week(baseline, absences, candidates, limit, times)
            if len(plan) == len(baseline):
                selection = chosen.values()
                if method == "langsung":
                    break
        if selection is None:
            raise ValueError(f"Izin {scenario}: tidak ditemukan kombinasi {count} izin yang bisa dijadwalkan ulang.")
        for row in sorted(selection, key=lambda item: (item.tanggal_piket, item.slot_id, item.posisi)):
            date = datetime.fromisoformat(row.tanggal_piket).date() - timedelta(days=deadline["hari_sebelum"])
            submitted = datetime.combine(date, time.fromisoformat(deadline["jam"])) - timedelta(
                minutes=int(rng.integers(0, 241))
            )
            rows.append((row.semester_id, f"I{len(rows) + 1:03}", scenario, row.santri_id, row.tanggal_piket,
                         row.slot_id, slots.at[row.slot_id, "shift"], submitted.isoformat(timespec="minutes"), "disetujui"))
    return make_table("izin", rows)


def sample_availability(tables, semester, config, rng):
    view = semester_view(tables, semester)
    people = view["santri"].santri_id.tolist()
    limit = config["maksimum_piket_reguler_per_minggu"]
    times = regular_times(tables, limit)
    for _ in range(config["konfigurasi_ketersediaan"]["maksimum_percobaan"]):
        availability = generate_availability(people, semester, config, rng)
        candidates = regular_candidates(view | {"ketersediaan": availability})
        match = maximum_matching(candidates, dict.fromkeys(people, limit), times)
        if len(match) == len(candidates):
            return availability
    raise ValueError(f"Ketersediaan {semester}: hanya {len(match)}/48 posisi terisi pada percobaan terakhir.")


def generate(config):
    rng = np.random.default_rng(config["random_seed"])
    scenario = config["skenario_dataset"]
    active, archive = config["semester_aktif"], config["semester_arsip"]
    create_history = config["periode_riwayat_minggu"] > 0
    tables = {
        "santri": generate_santri(config, rng),
        "slot_reguler": generate_slots(config),
        "pekerjaan_roan": generate_roan(config),
        "ketersediaan": make_table("ketersediaan", []),
    }
    people = tables["santri"].santri_id.tolist()
    membership = [(active, person) for person in people]
    if create_history and archive != active:
        count = config["jumlah_santri_baru"]
        archived_people = people.copy()
        if count:
            former = tables["santri"].tail(count).copy()
            former_ids = [f"S{index:03}" for index in range(len(people)+1, len(people)+count+1)]
            former["santri_id"] = former_ids
            former["nama_dummy"] = [f"Santri {person[1:]}" for person in former_ids]
            former["status_aktif"] = 0
            tables["santri"] = pd.concat([tables["santri"], former], ignore_index=True)
            archived_people = people[:-count] + former_ids
        membership.extend((archive, person) for person in archived_people)
    tables["keanggotaan_semester"] = make_table("keanggotaan_semester", membership)
    semesters = tables["keanggotaan_semester"].semester_id.unique()
    tables["ketersediaan"] = pd.concat(
        [sample_availability(tables, semester, config, rng) for semester in semesters], ignore_index=True
    )
    tables["riwayat_piket"] = make_table("riwayat_piket", [])
    if create_history:
        past = semester_view(tables, archive)
        tables["riwayat_piket"] = generate_history(past, config, past["santri"].santri_id.tolist(), rng)
    tables["kondisi_awal"] = initial_state(tables, config)
    current = semester_view(tables, active)
    tables["jadwal_referensi"] = generate_reference(current, config, people, rng)
    tables["jadwal_roan_referensi"] = generate_roan_reference(tables, config, people, rng)
    tables["perubahan_ketersediaan"] = make_table("perubahan_ketersediaan", [])
    tables["izin"] = make_table("izin", [])
    if scenario == "dynamic_rescheduling":
        tables["perubahan_ketersediaan"] = generate_changes(tables, config, rng)
        tables["izin"] = generate_leaves(semester_view(tables, active), config, rng)
    return tables


def scenario_config(config, scenario):
    return config | {"skenario_dataset": scenario, "periode_riwayat_minggu": 0 if scenario == "cold_start" else 4}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "data/config.json")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data",
                        help="Folder induk keluaran, dengan subfolder per skenario.")
    parser.add_argument("--scenario", choices=SCENARIOS)
    args = parser.parse_args()
    try:
        base = load_config(args.config)
        for scenario in (args.scenario,) if args.scenario else SCENARIOS:
            config = scenario_config(base, scenario)
            output = args.data_dir / scenario
            tables = generate(config)
            output.mkdir(parents=True, exist_ok=True)
            for name, table in tables.items():
                table.to_csv(output / f"{name}.csv", index=False, lineterminator="\n")
            (output / "config.json").write_text(
                json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(f"{scenario}: {len(tables)} CSV dibuat di {output}")
    except (ValueError, KeyError, OSError, TypeError) as error:
        parser.exit(1, f"Gagal membuat dataset: {error}\n")


if __name__ == "__main__":
    main()
