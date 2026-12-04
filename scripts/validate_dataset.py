"""Validasi struktur, aturan bisnis, dan kelayakan eksperimen Phase 1.1."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from dataset import (
    COMPLEX_GROUP, DAYS, LOCATIONS, OUTCOMES, REGULAR_CATEGORY, ROOT, SHIFTS, SHARED, WORKED,
    assignment_id, commitment_at, completed_before, initial_state, leave_deadline, load_config, maximum_matching,
    read_tables, regular_candidates, regular_demand_rule, replacement_candidates, schedule_week, slot_date, week_start,
)


class Report:
    def __init__(self, scenario, expected):
        self.data = {"paket": scenario, "harapan": expected, "pemeriksaan": {}, "error": [], "minggu": []}

    def check(self, key, condition, reason):
        self.data["pemeriksaan"][key] = bool(condition)
        if not condition:
            self.data["error"].append(f"{key}: {reason}")

    def finish(self):
        data = self.data
        feasible = all(week["layak"] for week in data["minggu"])
        data["status"] = "DATA_TIDAK_VALID" if data["error"] else "LAYAK" if feasible else "TIDAK_LAYAK"
        data["sesuai_harapan"] = data["status"] == data["harapan"]
        return data


def index(rows, *keys):
    return {(row[keys[0]] if len(keys) == 1 else tuple(row[key] for key in keys)): row for row in rows}


def validate_master(tables, config, spec, report):
    people = index(tables["santri"], "santri_id")
    active = {person for person, row in people.items() if row["status_aktif"] == 1}
    total = config["jumlah_santri_aktif"]
    archives = bool(spec.get("arsip_minggu"))
    current, past = config["semester_aktif"], config["semester_arsip"]
    ordered = {f"S{number:03}" for number in range(1, total + 1)}
    expected = {current: active}
    if archives:
        expected[past] = (active - {f"S{total:03}"}) | {f"S{total + 1:03}"}
    report.check("santri", len(active) == total and active == ordered
                 and set(people) == set().union(*expected.values()) and len(people) == len(tables["santri"])
                 and all(row["status_aktif"] in (0, 1) and row["kompleks"] in COMPLEX_GROUP
                         and COMPLEX_GROUP[row["kompleks"]] == row["kelompok_piket"] for row in people.values())
                 and all(sum(people[person]["kompleks"] == area for person in active) == count
                         for area, count in config["distribusi_kompleks"].items()),
                 "ID, jumlah, distribusi, kelompok, atau aktivitas santri keliru.")
    semesters = index(tables["semester"], "semester_id")
    report.check("semester", set(semesters) == set(expected) and len(semesters) == len(tables["semester"])
                 and all(semesters[key] == config["semester"][key] | {
                     "semester_id": key, "status": "AKTIF" if key == current else "ARSIP"} for key in expected),
                 "Semester, tanggal, atau status tidak sesuai konfigurasi.")
    membership = index(tables["keanggotaan_semester"], "semester_id", "santri_id")
    report.check("roster", set(membership) == {(sid, person) for sid in expected for person in expected[sid]}
                 and len(membership) == len(tables["keanggotaan_semester"])
                 and all(row["status_keanggotaan"] == semesters[row["semester_id"]]["status"]
                         for row in membership.values() if row["semester_id"] in semesters),
                 "Keanggotaan harus unik dan merujuk semester serta roster yang tepat.")
    slots = index(tables["slot_reguler"], "slot_id")
    expected_slots = [(day, location, shift) for day in DAYS for location in LOCATIONS for shift in SHIFTS]
    report.check("slot_reguler", len(slots) == len(tables["slot_reguler"]) == 24 and all(
        slots.get(f"R{i:03}") == {"slot_id": f"R{i:03}", "hari": day, "lokasi": location, "shift": shift,
                                 "kelompok_piket": LOCATIONS[location], "jam": SHIFTS[shift], "kapasitas_komitmen": 5}
        for i, (day, location, shift) in enumerate(expected_slots, 1)), "Slot dan kapasitas komitmen tidak sesuai kasus.")
    tasks = index(tables["pekerjaan_roan"], "tugas_id")
    report.check("template_roan", bool(tasks) and set(config["bobot_roan_override"]) <= set(tasks) and len(tasks) == len(tables["pekerjaan_roan"])
                 and all(task.startswith("T") and task[1:].isdigit()
                         and row["lokasi"] in (set(COMPLEX_GROUP) | SHARED)
                         and row["kapasitas_default"] > 0 and row["estimasi_durasi"] > 0
                         and row["tingkat_kesulitan"] in (1, 2, 3) and 1 <= row["bobot_beban"] <= 5
                         and row["prioritas_pekerjaan"] in ("UTAMA", "BIASA")
                         and row["bobot_beban"] == config["bobot_roan_override"].get(task, row["bobot_beban"])
                         and row["kategori_pekerjaan"] and row["jenis_pekerjaan"] for task, row in tasks.items()),
                 "ID atau metadata katalog Roan tidak valid.")
    return people, expected, slots, tasks


def validate_commitments(rows, roster, slots, people, config, report):
    choices = index(rows, "komitmen_id")
    committed = defaultdict(dict)
    by_semester = defaultdict(list)
    approvals = Counter()
    predecessors = Counter()
    valid = len(choices) == len(rows)
    for row in rows:
        semester, person, slot = (row[key] for key in ("semester_id", "santri_id", "slot_id"))
        status = row["status_komitmen"]
        if (person not in roster.get(semester, ()) or slot not in slots
                or people[person]["kelompok_piket"] != slots[slot]["kelompok_piket"]
                or status not in {"DISETUJUI", "DIREVISI", "DITOLAK_PENUH"}
                or person in config["peserta_komitmen_opsional"]
                or datetime.fromisoformat(row["waktu_pengajuan"]).tzinfo is not None
                or (status != "DITOLAK_PENUH") != (row["persetujuan_pengurus"] == "DISETUJUI")):
            valid = False
            continue
        by_semester[semester].append(row)
        effective = row["berlaku_mulai"]
        if status == "DITOLAK_PENUH":
            valid &= not effective
        else:
            day = date.fromisoformat(effective)
            period = config["semester"][semester]
            valid &= (day.weekday() == 0 and period["tanggal_mulai"] <= effective <= period["tanggal_selesai"]
                      and row["waktu_pengajuan"][:10] <= effective)
        parent_id = row["revisi_dari"]
        if parent_id:
            parent = choices.get(parent_id)
            predecessors[parent_id] += 1
            valid &= bool(parent and parent["semester_id"] == semester and parent["santri_id"] == person
                          and parent["slot_id"] != slot and parent["status_komitmen"] != "DISETUJUI"
                          and parent["waktu_pengajuan"] < row["waktu_pengajuan"]
                          and parent["berlaku_mulai"] <= effective)
        if status == "DISETUJUI":
            valid &= person not in committed[semester]
            committed[semester][person] = slot
            approvals[semester, slot] += 1
    valid &= all(approvals[key] <= config["kapasitas_komitmen"] for key in approvals)
    for submissions in by_semester.values():
        for boundary in {row["berlaku_mulai"] for row in submissions if row["berlaku_mulai"]}:
            use = Counter(commitment_at(submissions, boundary).values())
            valid &= all(count <= config["kapasitas_komitmen"] for count in use.values())
    valid &= all(value == 1 for value in predecessors.values())
    valid &= all(predecessors[row["komitmen_id"]] == 1 for row in rows if row["status_komitmen"] == "DIREVISI")
    report.check("komitmen", valid, "Pengajuan, rantai revisi, kapasitas, atau kelayakan komitmen tidak valid.")
    return by_semester


def validate_versions(rows, key, slots_or_tasks, drive, report, prefix):
    records = index(rows, "assignment_id", "versi_jadwal")
    groups = defaultdict(list)
    for row in rows:
        groups[row["assignment_id"]].append(row)
    latest = {}
    baseline = {}
    good = len(records) == len(rows)
    for ident, versions in groups.items():
        versions.sort(key=lambda row: row["versi_jadwal"])
        first = versions[0]
        latest[ident], baseline[ident] = versions[-1], first
        reference = {k: v for k, v in first.items() if k not in ("versi_jadwal", "santri_id")}
        good &= (ident == assignment_id(first["semester_id"], first["tanggal"], drive, first[key], first["posisi"])
                 and first[key] in slots_or_tasks and first["posisi"] > 0
                 and first["status_jadwal"] == "TERBIT"
                 and [row["versi_jadwal"] for row in versions] == list(range(1, len(versions) + 1))
                 and all({k: v for k, v in row.items() if k not in ("versi_jadwal", "santri_id")} == reference
                         for row in versions))
    report.check(prefix, good, "Versi jadwal, ID posisi, atau referensi posisi tidak valid.")
    return baseline, latest


def validate_weekly_regular(data, context, report, label):
    semester, week, monday, people, slots, commitments, config, holiday, spec = context
    demand = index(data["kebutuhan_reguler_mingguan"], "slot_id")
    rules = config["aturan_libur"]
    overrides, default, approved = regular_demand_rule(config, spec, semester, week, holiday)
    report.check(label + "/kebutuhan_reguler", set(demand) == set(slots) and set(overrides) <= set(slots)
                 and (not (overrides or holiday) or bool(approved))
                 and len(demand) == len(data["kebutuhan_reguler_mingguan"]) and all(
        row["tanggal"] == slot_date(monday, slots[slot]) and row["kebutuhan_petugas"] >= 0
        and row["status_slot"] == ("AKTIF" if row["kebutuhan_petugas"] else "NONAKTIF")
        and row["mode_penjadwalan"] == ("LIBUR" if holiday else "NORMAL")
        and row["persetujuan_pengurus"] == (approved if holiday or slot in overrides else "")
        and row["kebutuhan_petugas"] == overrides.get(slot, default)
        for slot, row in demand.items() if slot in slots), "Tanggal, mode, atau kebutuhan mingguan tidak sah.")
    records = index(data["ketersediaan_mingguan"], "santri_id", "slot_id")
    present = defaultdict(set)
    good = set(records) == {(person, slot) for slot in slots for person in people}
    good &= len(records) == len(data["ketersediaan_mingguan"])
    for (person, slot), row in records.items():
        if slot not in slots:
            continue
        good &= (0 <= row["tersedia"] <= row["hadir"] <= 1 and row["tanggal"] == slot_date(monday, slots[slot]))
        present[person].add(row["hadir"])
    good &= all(len(values) == 1 for values in present.values())
    if holiday:
        good &= sum(values == {1} for values in present.values()) == rules["jumlah_hadir"]
    report.check(label + "/ketersediaan", good, "Grid ketersediaan, kehadiran, atau tanggal tidak konsisten.")
    if not (report.data["pemeriksaan"][label + "/kebutuhan_reguler"] and good):
        return None
    available = {key for key, row in records.items() if row["tersedia"] == 1}
    candidates = regular_candidates(demand.values(), slots, available, commitments, people, config)
    total, matched = schedule_week(demand.values(), slots, candidates, people, dict.fromkeys(people, 0), {})
    baseline, latest = validate_versions(data["jadwal_reguler"], "slot_id", slots, "R", report, label + "/versi_reguler")
    positions = {(slot, position) for slot, row in demand.items() for position in range(1, row["kebutuhan_petugas"] + 1)}
    position_matches = {(row["slot_id"], row["posisi"]) for row in baseline.values()}
    timeline = set()
    valid = positions == position_matches and len(baseline) == len(positions)
    for row in baseline.values():
        slot, person = row["slot_id"], row["santri_id"]
        if slot not in slots:
            valid = False
            continue
        when = (row["tanggal"], slots[slot]["shift"], person)
        valid &= (person in candidates[slot] and row["tanggal"] == demand[slot]["tanggal"] and when not in timeline)
        timeline.add(when)
    report.check(label + "/jadwal_awal_reguler", valid, "Baseline harus mengisi permintaan dan memenuhi kandidat/waktu.")
    return baseline, latest, available, present, total, len(matched), candidates


def validate_catalogue(data, templates, sunday, config, adjustment, report, label):
    jobs = index(data["kebutuhan_roan_mingguan"], "tugas_id")
    rule = config["penyesuaian_roan_disetujui"][adjustment] if adjustment else {}
    packages = rule.get("paket", {})
    approval_id = rule.get("keputusan_pengurus_id", "ROAN-SIM-DEFAULT")
    merged = {member for package in packages.values() for member in package["anggota"]}
    edges = {(row["paket_id"], row["tugas_asal_id"]) for row in data["penggabungan_tugas_roan"]}
    good = (set(jobs) == set(templates) | set(packages) and len(jobs) == len(data["kebutuhan_roan_mingguan"])
            and bool(approval_id) and edges == {(key, member) for key, item in packages.items() for member in item["anggota"]}
            and len(edges) == len(data["penggabungan_tugas_roan"]) == len(merged)
            and all(row["tanggal"] == sunday and row["persetujuan_pengurus"] == approval_id
                    for row in data["penggabungan_tugas_roan"]))
    for task, row in jobs.items():
        good &= row["tanggal"] == sunday and row["persetujuan_pengurus"] == approval_id
        if task in templates:
            base = templates[task]
            status = "DIGABUNG" if task in merged else "NONAKTIF" if task in rule.get("nonaktif", ()) else "AKTIF"
            capacity = rule.get("kapasitas", {}).get(task, base["kapasitas_default"]) if status == "AKTIF" else 0
            good &= (row["status_tugas"] == status and row["kapasitas_aktual"] == capacity
                     and row["bobot_beban_aktual"] == base["bobot_beban"] and row["lokasi"] == base["lokasi"]
                     and row["kategori_pekerjaan"] == base["kategori_pekerjaan"]
                     and (capacity > 0 if status == "AKTIF" else capacity == 0))
        elif task in packages:
            item = packages[task]
            good &= (len(item["anggota"]) >= 2 and set(item["anggota"]) <= set(templates)
                     and {templates[key]["lokasi"] for key in item["anggota"]} == {row["lokasi"]}
                     and row["status_tugas"] == "AKTIF" and row["kapasitas_aktual"] == item["kapasitas"] > 0
                     and row["kategori_pekerjaan"] == item["kategori"]
                     and 1 <= row["bobot_beban_aktual"] == item["bobot"] <= 5)
    report.check(label + "/katalog_roan", good, "Katalog aktif, paket, atau persetujuan tidak cocok keputusan pengurus.")
    return jobs


def validate_weekly_roan(data, people, present, sunday, templates, config, adjustment, report, label):
    participants = index(data["peserta_roan"], "santri_id")
    valid = set(participants) == set(people) and len(participants) == len(data["peserta_roan"]) and all(
        row["tanggal"] == sunday and row["status_ketersediaan"] in ("TERSEDIA", "IZIN", "TIDAK_HADIR")
        and (row["status_ketersediaan"] == "TIDAK_HADIR") == (present.get(person) == {0})
        for person, row in participants.items()
    )
    report.check(label + "/peserta_roan", valid, "Peserta, tanggal Minggu, atau status kehadiran Roan keliru.")
    active = {person for person, row in participants.items() if row["status_ketersediaan"] == "TERSEDIA"}
    excused = {person for person, row in participants.items() if row["status_ketersediaan"] == "IZIN"}
    jobs = validate_catalogue(data, templates, sunday, config, adjustment, report, label)
    keys = {(task, pos) for task, row in jobs.items() if row["status_tugas"] == "AKTIF"
            for pos in range(1, row["kapasitas_aktual"] + 1)}
    baseline, latest = validate_versions(data["jadwal_roan"], "tugas_id", jobs, "T", report, label + "/versi_roan")
    valid = (len(latest) == len(keys) and {(row["tugas_id"], row["posisi"]) for row in latest.values()} == keys
             and set(row["santri_id"] for row in latest.values()) == active and len(latest) == len(active)
             and all(row["tanggal"] == sunday for row in latest.values()))
    maximum = maximum_matching(dict.fromkeys(sorted(keys), sorted(active)), dict.fromkeys(active, 1))
    report.check(label + "/jadwal_roan", valid, "Setiap peserta tersedia harus mendapat tepat satu posisi tugas aktif.")
    return baseline, latest, excused, jobs, len(keys), len(active), len(maximum)


def validate_leaves(data, regular, roan, people, slots, commitments, config, dynamic, report, label):
    baseline, latest, available, *_ = regular
    roan_baseline, _, excused, *_ = roan
    leaves = data["izin"]
    permits = index(data["persetujuan_pengganti"], "izin_id")
    good = len(permits) == len(data["persetujuan_pengganti"])
    identified = index(leaves, "izin_id")
    regular_leaves = {}
    roan_excused = set()
    for leave in leaves:
        key, person, kind = leave["assignment_id"], leave["santri_id"], leave["jenis_piket"]
        when = datetime.fromisoformat(leave["waktu_pengajuan"])
        good &= person in people and leave["status_izin"] == "DISETUJUI" and when.tzinfo is None
        if kind == "REGULER":
            original = baseline.get(key)
            good &= (original is not None and key not in regular_leaves
                     and original["santri_id"] == person and original["tanggal"] == leave["tanggal_piket"]
                     and when.tzinfo is None and when <= leave_deadline(leave["tanggal_piket"], config))
            regular_leaves[key] = leave
        elif kind == "ROAN":
            original = roan_baseline.get(key)
            good &= (person not in roan_excused and person in excused and not leave["santri_pengganti"]
                     and date.fromisoformat(leave["tanggal_piket"]).weekday() == 6
                     and leave["tanggal_piket"] == (week_start(config, leave["semester_id"], leave["minggu"])
                                                   + timedelta(days=6)).isoformat()
                     and (bool(original and original["santri_id"] == person and original["tanggal"] == leave["tanggal_piket"])
                          if key else leave["status_penanganan"] == "PRAJADWAL"))
            roan_excused.add(person)
        else:
            good = False
    report.check(label + "/izin", good and len(identified) == len(leaves) and roan_excused == excused,
                 "Rujukan izin, status, peserta Roan, atau tenggat reguler salah.")
    absent_by_time = defaultdict(set)
    for key, leave in regular_leaves.items():
        if key in baseline and baseline[key]["slot_id"] in slots:
            when = (baseline[key]["tanggal"], slots[baseline[key]["slot_id"]]["shift"])
            absent_by_time[when].add(leave["santri_id"])
    current = dict(baseline)
    unresolved = []
    replacements = []
    valid = set(permits) <= set(identified) and all(
        identified[key]["jenis_piket"] == "REGULER" for key in permits if key in identified
    )
    for key, leave in regular_leaves.items():
        if key not in baseline or baseline[key]["slot_id"] not in slots:
            valid = False
            continue
        target, revised = baseline[key], latest[key]
        slot = target["slot_id"]
        when = (target["tanggal"], slots[slot]["shift"])
        permit = permits.get(leave["izin_id"])
        permitted = None
        if permit:
            permitted = permit["santri_pengganti"]
            valid &= (permit["status_persetujuan"] == "DISETUJUI" and permit["assignment_id"] == key
                      and permit["semester_id"] == target["semester_id"] and permitted in people
                      and commitments.get(permitted) != slot and permitted == leave["santri_pengganti"])
        worked = completed_before(data["riwayat_pelaksanaan"], target, slots)
        options = replacement_candidates(target, current.values(), slots, people, available, commitments,
                                         absent_by_time[when], permitted, worked)
        if leave["status_penanganan"] == "DIGANTI":
            selected = leave["santri_pengganti"]
            valid &= (bool(options) and selected == options[0] and revised["santri_id"] == selected
                      and selected != target["santri_id"] and revised["versi_jadwal"] == 2)
            replacements.append({"assignment_id": key, "santri_asal": target["santri_id"], "pengganti": selected,
                                 "lintas_slot": commitments.get(selected) != slot})
        else:
            valid &= (not leave["santri_pengganti"] and revised == target and not permit
                      and leave["status_penanganan"] == ("BUTUH_PENGURUS" if dynamic else "TIDAK_DIGANTI"))
            if dynamic:
                valid &= not options
                unresolved.append({"assignment_id": key, "slot_id": slot, "alasan": "BUTUH_PENGURUS"})
        current[key] = revised
    valid &= all(row == baseline[key] for key, row in latest.items() if key not in regular_leaves)
    report.check(label + "/penggantian", valid, "Penggantian, persetujuan lintas slot, atau pelestarian jadwal tidak sah.")
    return regular_leaves, unresolved, replacements


def validate_execution(data, regular, roan, jobs, config, people, leaves, historical, report, label):
    regular_base, regular_latest, *_ = regular
    roan_base, roan_latest, *_ = roan
    original = regular_base | roan_base
    latest = regular_latest | roan_latest
    rows = index(data["riwayat_pelaksanaan"], "assignment_id")
    valid = len(rows) == len(data["riwayat_pelaksanaan"])
    if historical:
        valid &= set(rows) == set(original)
    for key, row in rows.items():
        target = original.get(key)
        if not target:
            valid = False
            continue
        revised = latest[key]
        is_regular = key in regular_base
        kind = "REGULER" if is_regular else "ROAN"
        task = target.get("tugas_id", "")
        if not is_regular and task not in jobs:
            valid = False
            continue
        category = REGULAR_CATEGORY if is_regular else jobs[task]["kategori_pekerjaan"]
        weight = config["bobot_reguler"] if is_regular else jobs[task]["bobot_beban_aktual"]
        status, person = row["status_pelaksanaan"], row["santri_pelaksana"]
        valid &= (status in OUTCOMES and row["jenis_piket"] == kind and row["tanggal"] == target["tanggal"]
                  and row["slot_id"] == target.get("slot_id", "") and row["tugas_id"] == task
                  and row["santri_terjadwal"] == target["santri_id"] and row["kategori_pekerjaan"] == category
                  and row["status_konfirmasi_pengurus"] == ("MENUNGGU" if status == "MENUNGGU_KONFIRMASI"
                                                            else "DIKONFIRMASI"))
        if status in WORKED:
            valid &= (person in people and person == revised["santri_id"] and row["bobot_beban_aktual"] == weight)
            if status == "DIGANTIKAN":
                valid &= (target["santri_id"] != person and key in leaves
                          and leaves[key]["santri_pengganti"] == person)
            else:
                valid &= person == target["santri_id"] and key not in leaves
        else:
            valid &= not person and row["bobot_beban_aktual"] == 0
            if status == "IZIN":
                valid &= key in leaves and not leaves[key]["santri_pengganti"]
            elif status == "TIDAK_HADIR_TANPA_IZIN":
                valid &= key not in leaves
    report.check(label + "/pelaksanaan", valid, "Pekerjaan aktual, konfirmasi, izin, atau penghitungan ganda salah.")


def split_weeks(tables, roster, config, spec, report):
    active = config["semester_aktif"]
    weeks = {(sid, week) for sid in roster for week in range(
        1, 1 + (spec["minggu"] if sid == active else spec["arsip_minggu"])
    )}
    grouped = {key: defaultdict(list) for key in weeks}
    good = True
    for name, rows in tables.items():
        for row in rows:
            if "minggu" not in row:
                continue
            key = (row["semester_id"], row["minggu"])
            good &= key in weeks
            if key in weeks:
                grouped[key][name].append(row)
    report.check("cakupan_minggu", good and all(
        week_start(config, semester, week) + timedelta(days=6)
        <= date.fromisoformat(config["semester"][semester]["tanggal_selesai"]) for semester, week in weeks
    ), "Baris berada di luar semester atau minggu eksperimen.")
    for table in ("izin", "persetujuan_pengganti", "riwayat_pelaksanaan"):
        key = {"izin": "izin_id", "persetujuan_pengganti": "persetujuan_id", "riwayat_pelaksanaan": "pelaksanaan_id"}[table]
        identities = index(tables[table], key)
        report.check(f"id_{table}", len(identities) == len(tables[table]) and "" not in identities,
                     "ID kosong atau duplikat.")
    leave_index = index(tables["izin"], "izin_id")
    report.check("rujukan_persetujuan", all(
        row["izin_id"] in leave_index and row["semester_id"] == leave_index[row["izin_id"]]["semester_id"]
        for row in tables["persetujuan_pengganti"]), "Persetujuan harus merujuk izin pada semester yang sama.")
    for row in tables["persetujuan_pengganti"]:
        leave = leave_index.get(row["izin_id"])
        if leave and (row["semester_id"], leave["minggu"]) in grouped:
            grouped[row["semester_id"], leave["minggu"]]["persetujuan_pengganti"].append(row)
    return grouped


def validate(tables, config, scenario):
    spec = config["skenario"][scenario]
    report = Report(scenario, spec.get("harapan", "LAYAK"))
    report.data["jumlah_baris"] = {f"{name}.csv": len(rows) for name, rows in tables.items()}
    people, roster, slots, templates = validate_master(tables, config, spec, report)
    if report.data["error"]:
        return report.finish()
    commitments = validate_commitments(tables["komitmen"], roster, slots, people, config, report)
    weeks = split_weeks(tables, roster, config, spec, report)
    active = config["semester_aktif"]
    for (semester, week), data in sorted(weeks.items()):
        monday = week_start(config, semester, week)
        members = {person: people[person] for person in sorted(roster[semester])}
        holiday = semester == active and week == spec.get("libur_minggu") and config["aturan_libur"]["aktif"]
        effective = commitment_at(commitments[semester], monday.isoformat())
        context = (semester, week, monday, members, slots, effective, config, holiday, spec)
        label = f"{semester}/m{week}"
        regular = validate_weekly_regular(data, context, report, label)
        if regular is None:
            continue
        adjustment = config["aturan_libur"]["katalog_roan"] if holiday else spec.get("izin_roan")
        roan = validate_weekly_roan(data, members, regular[3], (monday + timedelta(days=6)).isoformat(),
                                   templates, config, adjustment, report, label)
        historical = semester != active or week <= spec["riwayat"]
        leaves, unresolved, replacements = validate_leaves(
            data, regular, roan, members, slots, effective, config, bool(spec.get("izin_reguler")), report, label
        )
        validate_execution(data, regular, roan, roan[3], config, members, leaves, historical, report, label)
        before = initial_state(semester, week, monday, members, tables["riwayat_pelaksanaan"], config)
        recorded = data["kondisi_awal"]
        report.check(label + "/reset_dan_beban_aktual",
                     len(recorded) == len(before) and index(before, "santri_id") == index(recorded, "santri_id"),
                     "Kondisi awal harus berasal dari pelaksanaan terkonfirmasi dalam semester yang sama.")
        total, matched, candidates = regular[4:]
        jobs, capacity, participants, assigned = roan[3:]
        active_slots = {row["slot_id"] for row in data["kebutuhan_reguler_mingguan"] if row["kebutuhan_petugas"]}
        unique_candidates = {person for slot, pool in candidates.items() if slot in active_slots for person in pool}
        report.data["minggu"].append({
            "semester_id": semester, "minggu": week, "mode": "LIBUR" if holiday else "NORMAL",
            "layak": matched == total and assigned == participants == capacity and not unresolved,
            "reguler": {"kebutuhan": total, "matching_baseline": matched, "terisi_setelah_izin": matched - len(unresolved),
                        "penggantian": replacements, "butuh_pengurus": unresolved,
                        "kandidat_unik": len(unique_candidates),
                        "kandidat_per_slot": {slot: len(values) for slot, values in candidates.items()}},
            "roan": {"peserta": participants, "kapasitas": capacity, "matching": assigned,
                     "paket_aktif": sum(key.startswith("P") and row["status_tugas"] == "AKTIF" for key, row in jobs.items())},
        })
    return report.finish()


def run(directory, report_file):
    config = load_config(directory / "config.json")
    scenario = config["paket"]
    try:
        result = validate(read_tables(directory), config, scenario)
    except (KeyError, ValueError, TypeError, OSError) as error:
        report = Report(scenario, config["skenario"][scenario].get("harapan", "LAYAK"))
        report.check("pembacaan_validasi", False, str(error))
        result = report.finish()
    report_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{scenario}: {result['status']} ({len(result['pemeriksaan'])} pemeriksaan)")
    for error in result["error"]:
        print(f"- {error}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    try:
        config = load_config(args.data_dir / "config.json")
        if "paket" in config:
            result = run(args.data_dir, args.results_dir / config["paket"] / "validation_report.json")
            return 0 if result["status"] == "LAYAK" else 2 if result["status"] == "TIDAK_LAYAK" else 1
        results = {key: run(args.data_dir / key, args.results_dir / key / "validation_report.json")
                   for key in config["skenario"]}
        (args.results_dir / "validation_report.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return int(not all(item["sesuai_harapan"] for item in results.values()))
    except (OSError, KeyError, ValueError, TypeError) as error:
        parser.exit(1, f"Gagal memvalidasi dataset: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
