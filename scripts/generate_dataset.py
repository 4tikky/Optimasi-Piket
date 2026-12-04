"""Buat eksperimen sintetis Phase 1.1 dari seed dan keputusan pengurus yang disimulasikan."""

import argparse
import json
import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.dataset import (
    COMPLEX_GROUP, DAYS, LOCATIONS, REGULAR_CATEGORY, ROOT, SCHEMA, SHIFTS, assignment_id,
    completed_before, initial_state, latest_rows, leave_deadline, load_config, maximum_matching, preference_cost,
    read_csv, record, regular_candidates, regular_demand_rule, replacement_candidates, schedule_week, slot_date,
    week_start, write_tables,
)


def add(tables, name, *values):
    row = record(name, *values)
    tables[name].append(row)
    return row


def generate_population(tables, config, rng, archive):
    areas = [area for area, count in config["distribusi_kompleks"].items() for _ in range(count)]
    people = {}
    for index, area in enumerate(rng.permutation(areas).tolist(), 1):
        key = f"S{index:03}"
        people[key] = add(tables, "santri", key, area, COMPLEX_GROUP[area], 1)
    rosters = {config["semester_aktif"]: people}
    if archive:
        newcomer = next(reversed(people))
        former = f"S{len(people) + 1:03}"
        area = people[newcomer]["kompleks"]
        archived = {key: data for key, data in people.items() if key != newcomer}
        archived[former] = add(tables, "santri", former, area, COMPLEX_GROUP[area], 0)
        rosters[config["semester_arsip"]] = archived
    for semester, roster in rosters.items():
        metadata = config["semester"][semester]
        status = "AKTIF" if semester == config["semester_aktif"] else "ARSIP"
        add(tables, "semester", semester, metadata["tanggal_mulai"], metadata["tanggal_selesai"], status)
        for person in roster:
            add(tables, "keanggotaan_semester", semester, person, status)
    return rosters


def generate_slots(tables, config):
    choices = [(day, location, shift) for day in DAYS for location in LOCATIONS for shift in SHIFTS]
    return {slot["slot_id"]: slot for slot in (
        add(tables, "slot_reguler", f"R{index:03}", day, location, LOCATIONS[location], shift, SHIFTS[shift],
            config["kapasitas_komitmen"])
        for index, (day, location, shift) in enumerate(choices, 1)
    )}


def generate_commitments(tables, config, semester, people, slots, rng, sequence):
    """Sintesiskan pilihan, penolakan, dan persetujuan atas pilihan revisi."""
    approved = defaultdict(list)
    final = {}
    application_day = week_start(config, semester, 1) - timedelta(days=7)
    minimum = config["kebutuhan_reguler_default"]
    cap = config["kapasitas_komitmen"]
    last = {}

    def submit(person, slot, status, revised=None, days=0):
        idx = len(tables["komitmen"]) + 1
        if revised is not None and revised["status_komitmen"] == "DISETUJUI":
            revised["status_komitmen"] = "DIREVISI"
        row = add(tables, "komitmen", f"K{idx:04}", semester, person, slot, status,
                  f"{application_day + timedelta(days=days)}T09:00", revised["komitmen_id"] if revised else "",
                  "DISETUJUI" if status == "DISETUJUI" else "",
                  week_start(config, semester, 1).isoformat() if status == "DISETUJUI" else "")
        if status == "DISETUJUI":
            approved[slot].append(person)
            final[person] = slot
        last[person] = row

    excluded = set(config["peserta_komitmen_opsional"])
    for person in rng.permutation(sorted(set(people) - excluded)).tolist():
        eligible = [slot for slot, meta in slots.items()
                    if people[person]["kelompok_piket"] == meta["kelompok_piket"]]
        preferences = rng.permutation(eligible).tolist()
        choice = preferences[0]
        if len(approved[choice]) < cap:
            submit(person, choice, "DISETUJUI")
            continue
        submit(person, choice, "DITOLAK_PENUH")
        alternative = next((slot for slot in preferences[1:] if len(approved[slot]) < cap), None)
        if alternative:
            submit(person, alternative, "DISETUJUI", last[person], 1)
    for slot in slots:
        while len(approved[slot]) < minimum:
            group = slots[slot]["kelompok_piket"]
            volunteers = [person for person, origin in final.items()
                          if slots[origin]["kelompok_piket"] == group and len(approved[origin]) > minimum]
            if not volunteers:
                raise ValueError(f"{sequence} {semester} {slot}: relawan komitmen belum cukup untuk kebutuhan default.")
            person = str(rng.choice(volunteers))
            approved[final[person]].remove(person)
            # Respons sukarela sintetis atas permintaan pengurus, disimpan sebagai pengajuan baru.
            submit(person, slot, "DISETUJUI", last[person], 2)
    return final


def generate_weekly_regular(tables, config, spec, semester, week, people, slots, commitments, present, holiday, rng):
    monday = week_start(config, semester, week)
    overrides, default, approved = regular_demand_rule(config, spec, semester, week, holiday)
    if (holiday or overrides) and (not approved or not set(overrides) <= set(slots)
                                    or any(type(value) is not int or value < 0 for value in overrides.values())):
        raise ValueError("Keputusan kebutuhan reguler mingguan tidak lengkap atau tidak valid.")
    for slot, meta in slots.items():
        demand = overrides.get(slot, default)
        add(tables, "kebutuhan_reguler_mingguan", semester, week, slot_date(monday, meta), slot, demand,
            "AKTIF" if demand else "NONAKTIF", "LIBUR" if holiday else "NORMAL",
            approved if holiday or slot in overrides else "")
    demand = tables["kebutuhan_reguler_mingguan"][-len(slots):]
    state = initial_state(semester, week, monday, people, tables["riwayat_pelaksanaan"], config)
    frequency = {row["santri_id"]: row["frekuensi_reguler_historis"] for row in state}
    order = {person: index for index, person in enumerate(rng.permutation(list(people)).tolist())}
    settings = config["ketersediaan"]
    offset = settings["arsip_offset"] if semester == config["semester_arsip"] else 0
    for _ in range(settings["percobaan"]):
        availability = set()
        for person in people:
            if person not in present:
                continue
            for slot, meta in slots.items():
                probability = settings["komitmen"] if commitments.get(person) == slot else settings[meta["shift"].lower()]
                if rng.random() < min(1, max(0, probability + offset)):
                    availability.add((person, slot))
        candidates = regular_candidates(demand, slots, availability, commitments, people, config)
        total, matched = schedule_week(demand, slots, candidates, people, order, frequency)
        if len(matched) == total:
            break
    else:
        raise ValueError(f"{semester} minggu {week}: hanya {len(matched)}/{total} posisi reguler dapat diisi.")
    baseline = []
    for (slot, position), person in sorted(matched.items()):
        day = slot_date(monday, slots[slot])
        baseline.append(add(tables, "jadwal_reguler", semester, week, day, slot, person, "TERBIT", 1,
                            position, assignment_id(semester, day, "R", slot, position)))
    return baseline, availability


def execution(tables, schedule, kind, status, performer, weight, category):
    return add(tables, "riwayat_pelaksanaan", f"E{len(tables['riwayat_pelaksanaan']) + 1:04}",
               schedule["semester_id"], schedule["minggu"], schedule["tanggal"], kind, schedule["assignment_id"],
               schedule.get("slot_id", ""), schedule.get("tugas_id", ""), schedule["santri_id"], performer, status,
               weight, category, "MENUNGGU" if status == "MENUNGGU_KONFIRMASI" else "DIKONFIRMASI")


def approval(tables, leave, person):
    return add(tables, "persetujuan_pengganti", f"A{len(tables['persetujuan_pengganti']) + 1:04}",
               leave["izin_id"], leave["assignment_id"], leave["semester_id"], person, "DISETUJUI")


def submit_leave(tables, config, semester, week, person, kind, day, target=""):
    due = leave_deadline(day, config)
    return add(tables, "izin", f"I{len(tables['izin']) + 1:04}", semester, week, person, kind, target, day,
               (due - timedelta(minutes=30)).isoformat(timespec="minutes"), "DISETUJUI",
               "PRAJADWAL" if not target else "BUTUH_PENGURUS", "")


def revise_schedule(tables, target, person):
    revision = target | {"santri_id": person, "versi_jadwal": target["versi_jadwal"] + 1}
    tables["jadwal_reguler"].append(revision)
    return revision


def choose_targets(baseline, slots, people, availability, commitments, count):
    feasible = [row for row in baseline if DAYS.index(slots[row["slot_id"]]["hari"]) >= 2
                and replacement_candidates(row, baseline, slots, people, availability, commitments, {row["santri_id"]})]
    by_slot = {row["slot_id"]: row for row in feasible}
    if len(by_slot) < count:
        raise ValueError("Posisi izin sintetis dengan kandidat satu slot tidak cukup.")
    return list(by_slot.values())[:count]


def dynamic_regular(tables, config, spec, baseline, slots, people, availability, commitments):
    targets = choose_targets(baseline, slots, people, availability, commitments, spec["izin_reguler"])
    blocked = targets[-1] if spec.get("buntu") else None
    if blocked:
        keep = {row["santri_id"] for row in baseline if row["slot_id"] == blocked["slot_id"]}
        availability.difference_update({
            (person, blocked["slot_id"]) for person, slot in commitments.items()
            if slot == blocked["slot_id"] and person not in keep
        })
    absent = {row["santri_id"] for row in targets}
    current = latest_rows(baseline)
    # Hari Senin sudah selesai sebelum izin pada jadwal Rabu atau sesudahnya.
    if baseline:
        first = baseline[0]
        execution(tables, first, "REGULER", "SELESAI", first["santri_id"], config["bobot_reguler"], REGULAR_CATEGORY)
    for target in targets:
        key, slot = target["assignment_id"], target["slot_id"]
        leave = submit_leave(tables, config, target["semester_id"], target["minggu"], target["santri_id"],
                             "REGULER", target["tanggal"], key)
        permit = None
        if target is blocked and spec.get("lintas_slot_disetujui"):
            candidates = [person for person in people if commitments.get(person) not in (None, slot)
                          and person in replacement_candidates(target, current.values(), slots, people, availability,
                                                               commitments, absent, person)]
            if not candidates:
                raise ValueError("Kandidat untuk keputusan lintas slot sintetis tidak tersedia.")
            permit = candidates[0]
            approval(tables, leave, permit)
        worked = completed_before(tables["riwayat_pelaksanaan"], target, slots)
        options = replacement_candidates(target, current.values(), slots, people, availability, commitments, absent,
                                         permit, worked)
        if options:
            leave.update(status_penanganan="DIGANTI", santri_pengganti=options[0])
            current[key] = revise_schedule(tables, target, options[0])
        else:
            execution(tables, target, "REGULER", "IZIN", "", 0, REGULAR_CATEGORY)
    for target in targets:
        if current[target["assignment_id"]] is not target:
            execution(tables, target, "REGULER", "MENUNGGU_KONFIRMASI", "", 0, REGULAR_CATEGORY)


def historical_regular(tables, config, week, baseline, slots, people, availability, commitments, varied):
    target = None
    if varied:
        target = choose_targets(baseline, slots, people, availability, commitments, 1)[0]
    for row in baseline:
        status, performer = "SELESAI", row["santri_id"]
        if row is target:
            if week in (1, 2):
                leave = submit_leave(tables, config, row["semester_id"], week, performer, "REGULER",
                                     row["tanggal"], row["assignment_id"])
                if week == 1:
                    worked = completed_before(tables["riwayat_pelaksanaan"], row, slots)
                    candidates = replacement_candidates(row, baseline, slots, people, availability, commitments,
                                                         {performer}, worked=worked)
                    performer, status = candidates[0], "DIGANTIKAN"
                    leave.update(status_penanganan="DIGANTI", santri_pengganti=performer)
                    revise_schedule(tables, row, performer)
                else:
                    leave["status_penanganan"] = "TIDAK_DIGANTI"
                    performer, status = "", "IZIN"
            elif week == 3:
                performer, status = "", "TIDAK_HADIR_TANPA_IZIN"
            elif week == 4:
                performer, status = "", "MENUNGGU_KONFIRMASI"
        execution(tables, row, "REGULER", status, performer, config["bobot_reguler"] if performer else 0,
                  REGULAR_CATEGORY)


def catalogue_week(tables, config, semester, week, sunday, templates, adjustment):
    rule = config["penyesuaian_roan_disetujui"][adjustment] if adjustment else {}
    approval_id = rule.get("keputusan_pengurus_id", "ROAN-SIM-DEFAULT")
    if not approval_id:
        raise ValueError("Katalog mingguan memerlukan persetujuan.")
    packages = rule.get("paket", {})
    merged = {key for package in packages.values() for key in package["anggota"]}
    jobs = {}
    for task, meta in templates.items():
        status = "DIGABUNG" if task in merged else "NONAKTIF" if task in rule.get("nonaktif", []) else "AKTIF"
        capacity = rule.get("kapasitas", {}).get(task, meta["kapasitas_default"]) if status == "AKTIF" else 0
        jobs[task] = add(tables, "kebutuhan_roan_mingguan", semester, week, sunday, task, capacity, status,
                         meta["kategori_pekerjaan"], meta["bobot_beban"], approval_id, meta["lokasi"])
    for task, package in packages.items():
        members = package["anggota"]
        locations = {templates[member]["lokasi"] for member in members}
        if len(locations) != 1:
            raise ValueError("Paket contoh harus terdiri dari pekerjaan dalam satu lokasi.")
        jobs[task] = add(tables, "kebutuhan_roan_mingguan", semester, week, sunday, task, package["kapasitas"],
                         "AKTIF", package["kategori"], package["bobot"], approval_id, locations.pop())
        for member in members:
            add(tables, "penggabungan_tugas_roan", semester, week, sunday, task, member, approval_id)
    return jobs


def generate_roan(tables, config, semester, week, people, present, templates, adjustment, holiday, historical, rng):
    monday = week_start(config, semester, week)
    sunday = (monday + timedelta(days=6)).isoformat()
    if adjustment and not holiday:
        size = config["penyesuaian_roan_disetujui"][adjustment]["jumlah_absen"]
        excused = set(rng.choice(sorted(present), size=size, replace=False).tolist())
    else:
        excused = set()
    available = present - excused
    for person in people:
        status = "IZIN" if person in excused else "TERSEDIA" if person in available else "TIDAK_HADIR"
        add(tables, "peserta_roan", semester, week, sunday, person, status)
        if status == "IZIN":
            submit_leave(tables, config, semester, week, person, "ROAN", sunday)
    jobs = catalogue_week(tables, config, semester, week, sunday, templates, adjustment)
    state = initial_state(semester, week, monday, people, tables["riwayat_pelaksanaan"], config)
    tables["kondisi_awal"].extend(state)
    indexed = {row["santri_id"]: row for row in state}
    order = rng.permutation(sorted(available)).tolist()
    candidates = {}
    for task, job in jobs.items():
        ranked = sorted(order, key=lambda person: (
            int(job["lokasi"] in LOCATIONS and not indexed[person]["prioritas_ndalem_roan"]),
            preference_cost(people[person]["kompleks"], job["lokasi"], config),
            int(indexed[person]["kategori_roan_terakhir"] == job["kategori_pekerjaan"]),
            indexed[person]["beban_menjelang_roan"],
        ))
        for position in range(1, job["kapasitas_aktual"] + 1):
            candidates[task, position] = ranked
    matched = maximum_matching(candidates, dict.fromkeys(available, 1))
    if len(matched) != len(available) or len(candidates) != len(available):
        raise ValueError(f"{semester} minggu {week}: katalog Roan belum menampung {len(available)} peserta.")
    for (task, position), person in sorted(matched.items()):
        row = add(tables, "jadwal_roan", semester, week, sunday, task, person, "TERBIT", 1, position,
                  assignment_id(semester, sunday, "T", task, position))
        if historical:
            job = jobs[task]
            execution(tables, row, "ROAN", "SELESAI", person, job["bobot_beban_aktual"], job["kategori_pekerjaan"])


def generate(config, scenario, templates):
    rng = np.random.default_rng(config["random_seed"])
    spec = config["skenario"][scenario]
    tables = {name: [] for name in SCHEMA}
    overrides = config["bobot_roan_override"]
    if not set(overrides) <= set(templates):
        raise ValueError("Override bobot Roan merujuk tugas yang tidak ada.")
    templates = {
        task: row | {"bobot_beban": overrides.get(task, row["bobot_beban"])} for task, row in templates.items()
    }
    tables["pekerjaan_roan"] = list(templates.values())
    rosters = generate_population(tables, config, rng, spec.get("arsip_minggu", 0))
    slots = generate_slots(tables, config)
    for semester in reversed(rosters):
        people = rosters[semester]
        archived = semester == config["semester_arsip"]
        commitment = generate_commitments(tables, config, semester, people, slots, rng, scenario)
        count = spec.get("arsip_minggu", 0) if archived else spec["minggu"]
        for week in range(1, count + 1):
            holiday = not archived and week == spec.get("libur_minggu") and config["aturan_libur"]["aktif"]
            present = set(rng.choice(list(people), size=config["aturan_libur"]["jumlah_hadir"],
                                     replace=False).tolist()) if holiday else set(people)
            baseline, available = generate_weekly_regular(
                tables, config, spec, semester, week, people, slots, commitment, present, holiday, rng
            )
            historical = archived or week <= spec["riwayat"]
            if historical:
                historical_regular(tables, config, week, baseline, slots, people, available, commitment, not archived)
            if spec.get("izin_reguler"):
                dynamic_regular(tables, config, spec, baseline, slots, people, available, commitment)
            monday = week_start(config, semester, week)
            for person in people:
                for slot, meta in slots.items():
                    add(tables, "ketersediaan_mingguan", semester, week, slot_date(monday, meta), person, slot,
                        int((person, slot) in available), int(person in present))
            adjustment = config["aturan_libur"]["katalog_roan"] if holiday else spec.get("izin_roan")
            generate_roan(tables, config, semester, week, people, present, templates, adjustment, holiday, historical, rng)
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "data/config.json")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--scenario")
    parser.add_argument("--catalog", type=Path, default=ROOT / "data/katalog_roan_template.csv")
    args = parser.parse_args()
    try:
        config = load_config(args.config)
        templates = {row["tugas_id"]: row for row in read_csv(args.catalog, "pekerjaan_roan")}
        for scenario in [args.scenario] if args.scenario else config["skenario"]:
            directory = args.data_dir / scenario
            tables = generate(config, scenario, templates)
            write_tables(directory, tables)
            (directory / "config.json").write_text(
                json.dumps(config | {"paket": scenario}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )
            print(f"{scenario}: {len(tables)} CSV dan konfigurasi")
    except (ValueError, KeyError, OSError, TypeError) as error:
        parser.exit(1, f"Gagal menghasilkan dataset: {error}\n")


if __name__ == "__main__":
    main()
