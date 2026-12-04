"""Baca paket Phase 1.1 dan pisahkan snapshot semester/minggu."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from scripts.dataset import (
    COMPLEX_GROUP, ROOT, assignment_id, commitment_at, latest_rows, leave_deadline, load_config, read_tables,
    regular_demand_rule, slot_date, week_start,
)

DEFAULT_SCENARIO = "b_with_history"


def unique_index(rows, key):
    result = {row[key]: row for row in rows}
    if len(result) != len(rows) or "" in result:
        raise ValueError(f"ID {key} kosong atau duplikat.")
    return result


@dataclass(frozen=True)
class Week:
    scenario: str
    config: dict
    semester: str
    number: int
    monday: date
    people: dict
    slots: dict
    commitments: dict
    demand: dict
    availability: set
    participants: tuple
    jobs: dict
    approved_replacements: dict
    absences: dict
    locks: dict
    regular_reference: tuple
    roan_reference: tuple

    @property
    def sunday(self):
        return self.monday + timedelta(days=6)

    def regular_eligible(self, slot, person, position=None):
        meta = self.people.get(person)
        if (meta is None or slot not in self.demand or not self.demand[slot]["kebutuhan_petugas"]
                or (person, slot) not in self.availability
                or meta["kelompok_piket"] != self.slots[slot]["kelompok_piket"]):
            return False
        when = (self.demand[slot]["tanggal"], self.slots[slot]["jam"])
        if person in self.absences.get(when, ()):
            return False
        holiday = self.demand[slot]["mode_penjadwalan"] == "LIBUR"
        exception = holiday and self.config["aturan_libur"]["izin_di_luar_komitmen"]
        return self.commitments.get(person) == slot or exception or (
            self.approved_replacements.get((slot, position)) == person
        )


@dataclass(frozen=True)
class Dataset:
    scenario: str
    config: dict
    tables: dict

    def extend_for_demo(self, last_week):
        """Gunakan input sintetis tambahan untuk B, dengan komitmen awal tetap."""
        from scripts.generate_dataset import generate

        spec = self.config["skenario"][self.scenario]
        if last_week <= spec["minggu"]:
            return self
        if self.scenario != DEFAULT_SCENARIO:
            raise ValueError("Perpanjangan sintetis otomatis hanya tersedia untuk b_with_history.")
        config = self.config | {"skenario": self.config["skenario"] | {self.scenario: spec | {"minggu": last_week}}}
        templates = unique_index(self.tables["pekerjaan_roan"], "tugas_id")
        extra = generate(config, self.scenario, templates)
        semester = config["semester_aktif"]
        tables = dict(self.tables)
        for table in ("kebutuhan_reguler_mingguan", "ketersediaan_mingguan", "peserta_roan",
                      "kebutuhan_roan_mingguan", "penggabungan_tugas_roan", "jadwal_reguler", "jadwal_roan"):
            tables[table] = self.tables[table] + [
                row for row in extra[table] if row["semester_id"] == semester and row["minggu"] > spec["minggu"]
            ]
        if extra["komitmen"] != self.tables["komitmen"]:
            raise ValueError("Fixture tambahan mengubah komitmen, perpanjangan dibatalkan.")
        return Dataset(self.scenario, config, tables)

    def week(self, number, semester=None):
        config, tables = self.config, self.tables
        semester = config["semester_aktif"] if semester is None else semester
        if semester != config["semester_aktif"]:
            raise ValueError(f"{semester} bukan semester aktif.")
        if type(number) is not int or number < 1:
            raise ValueError("Minggu harus integer positif.")
        monday = week_start(config, semester, number)
        spec = config["skenario"][self.scenario]
        if (number > spec["minggu"] or monday + timedelta(days=6) >
                date.fromisoformat(config["semester"][semester]["tanggal_selesai"])):
            raise ValueError(f"Minggu {number} tidak tersedia dalam {self.scenario}.")

        def select(name):
            return [row for row in tables[name] if row["semester_id"] == semester and row["minggu"] == number]

        master = unique_index(tables["santri"], "santri_id")
        membership = unique_index(
            [row for row in tables["keanggotaan_semester"] if row["semester_id"] == semester], "santri_id"
        )
        people = {key: master[key] for key in sorted(membership)
                  if membership[key]["status_keanggotaan"] == "AKTIF" and master[key]["status_aktif"] == 1}
        if (not people or len(people) != len(membership)
                or any(COMPLEX_GROUP.get(row["kompleks"]) != row["kelompok_piket"] for row in people.values())):
            raise ValueError("Keanggotaan semester aktif tidak konsisten.")
        slots = unique_index(tables["slot_reguler"], "slot_id")
        submitted = [row for row in tables["komitmen"] if row["semester_id"] == semester]
        approved = [row for row in submitted if row["status_komitmen"] in {"DISETUJUI", "DIREVISI"}]
        unique_index(submitted, "komitmen_id")
        if any(row["santri_id"] not in people or row["slot_id"] not in slots
               or row["persetujuan_pengurus"] != "DISETUJUI" or not row["berlaku_mulai"]
               or people[row["santri_id"]]["kelompok_piket"] != slots[row["slot_id"]]["kelompok_piket"]
               for row in approved):
            raise ValueError("Komitmen aktif tanpa rujukan atau persetujuan yang sah.")
        commitments = commitment_at(approved, monday.isoformat())
        final = [row["santri_id"] for row in approved if row["status_komitmen"] == "DISETUJUI"]
        if len(final) != len(set(final)) or any(count > config["kapasitas_komitmen"]
                                              for count in Counter(commitments.values()).values()):
            raise ValueError("Komitmen ganda atau kapasitas komitmen terlampaui.")
        demand = unique_index(select("kebutuhan_reguler_mingguan"), "slot_id")
        holiday = number == spec.get("libur_minggu") and config["aturan_libur"]["aktif"]
        overrides, default, decision = regular_demand_rule(config, spec, semester, number, holiday)
        if set(demand) != set(slots) or not demand or any(
            row["tanggal"] != slot_date(monday, slots[key])
            or row["kebutuhan_petugas"] != overrides.get(key, default) or row["kebutuhan_petugas"] < 0
            or row["status_slot"] != ("AKTIF" if row["kebutuhan_petugas"] else "NONAKTIF")
            or row["mode_penjadwalan"] != ("LIBUR" if holiday else "NORMAL")
            or ((holiday or key in overrides) and (not decision or row["persetujuan_pengurus"] != decision))
            for key, row in demand.items()
        ):
            raise ValueError("Kebutuhan reguler atau persetujuan mode libur tidak cocok dengan konfigurasi.")
        available, availability_keys = set(), set()
        for row in select("ketersediaan_mingguan"):
            key = (row["santri_id"], row["slot_id"])
            if (key in availability_keys or key[0] not in people or key[1] not in slots
                    or not 0 <= row["tersedia"] <= row["hadir"] <= 1
                    or row["tanggal"] != demand[key[1]]["tanggal"]):
                raise ValueError("Grid ketersediaan mengandung duplikasi atau nilai di luar konteks.")
            availability_keys.add(key)
            if row["tersedia"] == row["hadir"] == 1:
                available.add(key)
        if len(availability_keys) != len(people) * len(slots):
            raise ValueError("Grid ketersediaan mingguan tidak lengkap.")
        sunday = (monday + timedelta(days=6)).isoformat()
        participant_rows = unique_index(select("peserta_roan"), "santri_id")
        if set(participant_rows) != set(people) or any(
            row["tanggal"] != sunday or row["status_ketersediaan"] not in {"TERSEDIA", "IZIN", "TIDAK_HADIR"}
            for row in participant_rows.values()
        ):
            raise ValueError("Roster atau tanggal peserta Roan tidak valid.")
        participants = tuple(sorted(person for person, row in participant_rows.items()
                                    if row["status_ketersediaan"] == "TERSEDIA"))
        jobs = unique_index(select("kebutuhan_roan_mingguan"), "tugas_id")
        if not jobs or any(
            row["tanggal"] != sunday or row["status_tugas"] not in {"AKTIF", "NONAKTIF", "DIGABUNG"}
            or (row["kapasitas_aktual"] > 0) != (row["status_tugas"] == "AKTIF")
            or row["kapasitas_aktual"] < 0 or not row["persetujuan_pengurus"]
            or not row["kategori_pekerjaan"] or not 1 <= row["bobot_beban_aktual"] <= 5
            for row in jobs.values()
        ):
            raise ValueError("Katalog mingguan atau persetujuan Roan tidak valid.")
        regular = select("jadwal_reguler")
        reference = latest_rows(regular)
        permits, absences, locks = published_exceptions(semester, slots, regular, reference, select("izin"),
                                                        tables["persetujuan_pengganti"], config)
        return Week(self.scenario, config, semester, number, monday, people, slots, commitments, demand,
                    available, participants, jobs, permits, absences, locks, tuple(reference.values()),
                    tuple(latest_rows(select("jadwal_roan")).values()))


def published_exceptions(semester, slots, schedule, reference, leaves, approvals, config):
    """Konsumsi keputusan terbit Phase 1.1 tanpa mencari penggantian baru."""
    from datetime import datetime

    baseline = {row["assignment_id"]: row for row in schedule if row["versi_jadwal"] == 1}
    permits, absences, locks = {}, {}, {}
    accepted = {}
    for leave in leaves:
        if leave["jenis_piket"] != "REGULER" or leave["status_izin"] != "DISETUJUI":
            continue
        key = leave["assignment_id"]
        row = baseline.get(key)
        if (row is None or row["tanggal"] != leave["tanggal_piket"] or row["santri_id"] != leave["santri_id"]
                or datetime.fromisoformat(leave["waktu_pengajuan"]) > leave_deadline(row["tanggal"], config)):
            raise ValueError("Izin reguler terbit tidak memiliki sumber atau tenggat yang sah.")
        if key in accepted:
            raise ValueError("Izin posisi reguler duplikat.")
        accepted[key] = leave
        absences.setdefault((row["tanggal"], slots[row["slot_id"]]["jam"]), set()).add(row["santri_id"])
    if accepted:
        for key, item in reference.items():
            leave = accepted.get(key)
            pos = (item["slot_id"], item["posisi"])
            if leave is None:
                locks[pos] = item["santri_id"]
            elif leave["status_penanganan"] == "DIGANTI":
                if item["santri_id"] != leave["santri_pengganti"] or item["versi_jadwal"] <= 1:
                    raise ValueError("Keputusan pengganti dan jadwal terbit berbeda.")
                locks[pos] = item["santri_id"]
            else:
                # Posisi terbit tanpa keputusan pengurus tidak diisi oleh modul mingguan.
                locks[pos] = ""
    for approval in approvals:
        key = approval["assignment_id"]
        if approval["semester_id"] != semester or key not in accepted:
            continue
        leave, row = accepted[key], baseline[key]
        person = approval["santri_pengganti"]
        pos = (row["slot_id"], row["posisi"])
        if (approval["status_persetujuan"] != "DISETUJUI" or approval["izin_id"] != leave["izin_id"]
                or person != leave["santri_pengganti"] or pos in permits
                or key != assignment_id(semester, row["tanggal"], "R", *pos)):
            raise ValueError("Persetujuan lintas slot tidak cocok dengan posisi dan izin.")
        permits[pos] = person
    return permits, absences, locks


def load_dataset(scenario=DEFAULT_SCENARIO, data_dir=None):
    if not scenario or Path(scenario).name != scenario:
        raise ValueError("Nama paket harus berupa satu nama direktori.")
    directory = (Path(data_dir) if data_dir else ROOT / "data") / scenario
    config = load_config(directory / "config.json")
    if config.get("paket") != scenario:
        raise ValueError(f"Identitas paket {scenario} tidak cocok.")
    return Dataset(scenario, config, read_tables(directory))
