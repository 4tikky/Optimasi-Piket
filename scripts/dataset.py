"""Skema, konfigurasi, dan pencocokan yang dipakai bersama pada Phase 1."""

import json
from collections import Counter, deque
from datetime import date, timedelta
from pathlib import Path
import re

import pandas as pd

SCENARIOS = ("cold_start", "with_history", "dynamic_rescheduling")
ROOT = Path(__file__).resolve().parents[1]
DAYS = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu")
SHIFTS = {"Pagi": "07:00", "Sore": "16:00"}
LOCATIONS = ("Ndalem Ibu", "Ndalem Umi")
COMPLEXES = ("AB Atas", "AB Bawah", "NI", "DS Atas", "DS Bawah")
ROAN_LOCATIONS = (*LOCATIONS, *COMPLEXES, "DN")
GROUPS = ("AB", "DS")
REGULAR_CATEGORY = "Piket ndalem"
REGULAR_WEIGHT = 3
CATEGORIES = (
    "Menyapu", "Mengepel", "Membersihkan kamar mandi", "Membersihkan tempat wudhu",
    "Membuang sampah", "Menata barang", "Piket ndalem", "Pekerjaan gabungan",
)
SCHEMA = {
    "santri": "santri_id nama_dummy kompleks kelompok_piket peserta_reguler status_aktif",
    "slot_reguler": "slot_id hari lokasi kelompok_piket shift jam kapasitas",
    "ketersediaan": "semester_id santri_id hari shift tersedia",
    "keanggotaan_semester": "semester_id santri_id",
    "pekerjaan_roan": (
        "tugas_id lokasi jenis_pekerjaan kategori_pekerjaan shift kapasitas estimasi_durasi_menit "
        "tingkat_kesulitan bobot_beban kelompok_diizinkan sumber_data"
    ),
    "riwayat_piket": "semester_id minggu santri_id jenis_piket slot_id tugas_id kategori_pekerjaan lokasi shift bobot_beban",
    "izin": "semester_id izin_id skenario_id santri_id tanggal_piket slot_id shift waktu_pengajuan status_izin",
    "jadwal_referensi": "semester_id minggu tanggal_piket slot_id posisi santri_id",
    "jadwal_roan_referensi": "semester_id minggu tanggal_piket tugas_id posisi santri_id",
    "perubahan_ketersediaan": "semester_id santri_id tanggal_piket shift tersedia",
    "kondisi_awal": (
        "semester_id santri_id frekuensi_reguler_historis akumulasi_beban_historis "
        "tugas_roan_terakhir kategori_roan_terakhir minggu_roan_terakhir"
    ),
}
INTEGER_COLUMNS = {
    "peserta_reguler", "status_aktif", "kapasitas", "tersedia", "estimasi_durasi_menit",
    "tingkat_kesulitan", "bobot_beban", "minggu", "posisi",
    "frekuensi_reguler_historis", "akumulasi_beban_historis",
}


def load_config(path):
    config = json.loads(path.read_text(encoding="utf-8"))
    counts = config["distribusi_kompleks"]
    groups = config["aturan_kelompok_piket"]
    start = date.fromisoformat(config["tanggal_mulai_optimasi"])
    availability = config["konfigurasi_ketersediaan"]
    scenarios = config["skenario_izin"]
    positive_int = ("jumlah_santri", "periode_optimasi_minggu",
                    "maksimum_piket_reguler_per_minggu")
    if any(type(config[key]) is not int or config[key] < 1 for key in positive_int):
        raise ValueError("Jumlah santri, periode dan batas reguler harus berupa integer positif.")
    if type(config["random_seed"]) is not int or config["random_seed"] < 0:
        raise ValueError("random_seed harus berupa integer nonnegatif.")
    if (set(counts) != set(COMPLEXES) or any(type(n) is not int or n < 0 for n in counts.values())
            or sum(counts.values()) != config["jumlah_santri"]):
        raise ValueError("Distribusi harus memuat lima kompleks dan berjumlah sama dengan jumlah_santri.")
    if (set(groups["per_kompleks"]) != set(COMPLEXES)
            or set(groups["per_lokasi_reguler"]) != set(LOCATIONS)
            or not set(groups["per_kompleks"].values()) <= set(GROUPS)
            or not set(groups["per_lokasi_reguler"].values()) <= set(GROUPS)):
        raise ValueError("Pemetaan kelompok per kompleks dan lokasi reguler harus memakai AB atau DS.")
    for location, allowed in groups["per_lokasi_roan"].items():
        if (location not in ROAN_LOCATIONS or not isinstance(allowed, list) or not allowed
                or len(allowed) != len(set(allowed)) or not set(allowed) <= set(GROUPS)):
            raise ValueError(f"Daftar kelompok Roan tidak valid untuk {location}.")
    if config["aturan_kapasitas"] != {
        "reguler_per_slot": 2, "roan_min_per_tugas": 1, "roan_maks_per_tugas": 4,
    }:
        raise ValueError("Kapasitas harus mengikuti struktur kasus studi.")
    if config["batas_waktu_izin"] != {"hari_sebelum": 1, "jam": "16:00", "zona_waktu": "Asia/Jakarta"}:
        raise ValueError("Batas pengajuan harus pukul 16.00 WIB pada H-1.")
    rotation = config["aturan_rotasi"]
    if (rotation["atribut"] != "kategori_pekerjaan" or rotation["hard_constraint"] is not False
            or type(rotation["jendela_minggu"]) is not int or rotation["jendela_minggu"] < 1):
        raise ValueError("Rotasi harus berupa penalti kategori dengan jendela minggu positif.")
    if start.weekday() != 0:
        raise ValueError("tanggal_mulai_optimasi harus jatuh pada hari Senin.")
    probabilities = availability["probabilitas"]
    if (set(probabilities) != set(DAYS)
            or any(set(values) != set(SHIFTS) for values in probabilities.values())
            or any(not 0 <= p <= 1 for values in probabilities.values() for p in values.values())
            or not 0 <= availability["simpangan_individu_per_shift"] <= 1
            or type(availability["maksimum_percobaan"]) is not int
            or availability["maksimum_percobaan"] < 1):
        raise ValueError("Konfigurasi probabilitas ketersediaan tidak valid.")
    if not scenarios or any(type(n) is not int or not 1 <= n <= 48 for n in scenarios.values()):
        raise ValueError("Setiap skenario izin harus meminta 1 hingga 48 petugas.")
    scenario = config.get("skenario_dataset")
    if scenario not in (*SCENARIOS, None):
        raise ValueError("skenario_dataset tidak dikenal.")
    if config["periode_riwayat_minggu"] != (0 if scenario == "cold_start" else 4):
        raise ValueError("Cold Start memerlukan 0 minggu riwayat, konfigurasi lain memerlukan 4.")
    if scenario == "cold_start" and config["periode_optimasi_minggu"] != 4:
        raise ValueError("Cold Start memerlukan empat minggu optimasi.")
    semesters = (config["semester_aktif"], config["semester_arsip"])
    if not all(re.fullmatch(r"[A-Za-z0-9_-]+", value) for value in semesters):
        raise ValueError("ID semester hanya boleh memuat huruf, angka, garis bawah, dan tanda hubung.")
    if type(config["gunakan_riwayat_lintas_semester"]) is not bool:
        raise ValueError("gunakan_riwayat_lintas_semester harus berupa boolean.")
    new = config["jumlah_santri_baru"]
    if type(new) is not int or not 0 <= new <= config["jumlah_santri"] or (new and semesters[0] == semesters[1]):
        raise ValueError("Santri baru harus berjumlah 0–jumlah_santri; pergantian roster memerlukan semester berbeda.")
    offsets = config["selisih_probabilitas_semester_arsip"]
    if set(offsets) != set(SHIFTS) or any(not -1 <= value <= 1 for value in offsets.values()):
        raise ValueError("Selisih probabilitas arsip harus berada pada rentang -1 hingga 1 untuk tiap shift.")
    changes = config["jumlah_perubahan_ketersediaan"]
    if type(changes) is not int or not 0 <= changes <= 6:
        raise ValueError("jumlah_perubahan_ketersediaan harus berupa integer 0–6.")
    return config


def read_tables(data_dir):
    tables = {}
    for name, schema in SCHEMA.items():
        table = pd.read_csv(data_dir / f"{name}.csv", dtype=str, keep_default_na=False)
        if list(table.columns) != schema.split():
            raise ValueError(f"Kolom {name}.csv tidak sesuai skema.")
        for column in INTEGER_COLUMNS.intersection(table.columns):
            if not table[column].str.fullmatch(r"[0-9]+").all():
                raise ValueError(f"{name}.{column} harus berupa bilangan bulat nonnegatif.")
            table[column] = table[column].astype("int64")
        tables[name] = table
    return tables


def make_table(name, rows):
    return pd.DataFrame(rows, columns=SCHEMA[name].split())


def assignment_date(config, week, day):
    offset = 7 * (week - config["periode_riwayat_minggu"] - 1) + DAYS.index(day)
    return date.fromisoformat(config["tanggal_mulai_optimasi"]) + timedelta(days=int(offset))


def allowed_groups(config, location):
    return config["aturan_kelompok_piket"]["per_lokasi_roan"].get(location, list(GROUPS))


def weight(duration, difficulty, capacity):
    score = (duration * difficulty / 30) / capacity ** 0.5
    return int(max(1, min(5, score + 0.5)))


def semester_view(tables, semester):
    ids = tables["keanggotaan_semester"].query("semester_id == @semester").santri_id
    people = tables["santri"].loc[lambda frame: frame.santri_id.isin(ids)].copy()
    people["status_aktif"] = 1
    return tables | {
        "santri": people,
        "ketersediaan": tables["ketersediaan"].query("semester_id == @semester"),
    }


def selected_history(history, config):
    active = config["semester_aktif"]
    if config["gunakan_riwayat_lintas_semester"]:
        return history
    return history.query("semester_id == @active")


def initial_state(tables, config):
    semester = config["semester_aktif"]
    history = selected_history(tables["riwayat_piket"], config)
    frequency = history.query("jenis_piket == 'Reguler'").santri_id.value_counts().to_dict()
    burden = history.groupby("santri_id").bobot_beban.sum().to_dict()
    last_roan = (history.query("jenis_piket == 'Roan Akbar'").sort_values("minggu")
                 .drop_duplicates("santri_id", keep="last").set_index("santri_id").to_dict("index"))
    rows = []
    for person in semester_view(tables, semester)["santri"].santri_id:
        last = last_roan.get(person)
        tail = (last["tugas_id"], last["kategori_pekerjaan"], str(last["minggu"])) if last else ("", "", "")
        rows.append((semester, person, frequency.get(person, 0), burden.get(person, 0), *tail))
    return make_table("kondisi_awal", rows)


def maximum_matching(candidates, limits, times=None, preferred=None):
    """Cari aliran maksimum pada graf berkapasitas integer."""
    source, sink = ("awal",), ("akhir",)
    residual = {}
    costs = {}

    def add_edge(start, end, capacity, cost=0):
        residual.setdefault(start, {})[end] = capacity
        residual.setdefault(end, {})[start] = 0
        if preferred is not None:
            costs[start, end], costs[end, start] = cost, -cost

    for person, limit in limits.items():
        if limit > 0:
            add_edge(("santri", person), sink, limit)

    for position in sorted(candidates, key=lambda key: len(candidates[key])):
        node = ("posisi", position)
        add_edge(source, node, 1)
        for person in candidates[position]:
            if limits.get(person, 0) < 1:
                continue
            cost = int(preferred is not None and (position[0], person) not in preferred)
            if times is None:
                add_edge(node, ("santri", person), 1, cost)
            else:
                person_time = ("waktu_santri", person, times[position[0]])
                add_edge(node, person_time, 1, cost)
                if ("santri", person) not in residual[person_time]:
                    add_edge(person_time, ("santri", person), 1)

    while True:
        predecessor = {source: None}
        queue = deque([source])
        if preferred is None:
            while queue and sink not in predecessor:
                start = queue.popleft()
                for end, capacity in residual.get(start, {}).items():
                    if capacity and end not in predecessor:
                        predecessor[end] = start
                        queue.append(end)
        else:
            # Ada sisi residual berbiaya negatif ketika penugasan lama dibatalkan.
            distance = {source: 0}
            queued = {source}
            while queue:
                start = queue.popleft()
                queued.remove(start)
                for end, capacity in residual.get(start, {}).items():
                    new_cost = distance[start] + costs[start, end]
                    if capacity and (end not in distance or new_cost < distance[end]):
                        predecessor[end] = start
                        distance[end] = new_cost
                        if end not in queued:
                            queue.append(end)
                            queued.add(end)
        if sink not in predecessor:
            break
        end = sink
        while end != source:
            start = predecessor[end]
            residual[start][end] -= 1
            residual[end][start] += 1
            end = start

    return {
        node[1]: target[1]
        for node in residual.get(source, {})
        for target, capacity in residual[node].items()
        if target != source and capacity == 0
    }


def regular_times(tables, limit):
    if limit == 1:
        return None
    return {row.slot_id: (row.hari, row.shift) for row in tables["slot_reguler"].itertuples(index=False)}


def regular_candidates(tables, ordered_people=None, changes=()):
    people = tables["santri"].set_index("santri_id")
    available = tables["ketersediaan"].query("tersedia == 1")
    available = set(zip(available.santri_id, available.hari, available["shift"]))
    for row in changes:
        key = (row.santri_id, DAYS[date.fromisoformat(row.tanggal_piket).weekday()], row.shift)
        if row.tersedia == 1:
            available.add(key)
        else:
            available.discard(key)
    order = list(people.index) if ordered_people is None else ordered_people
    return {
        (slot.slot_id, position): [
            person for person in order
            if people.at[person, "status_aktif"] == 1 and people.at[person, "peserta_reguler"] == 1
            and people.at[person, "kelompok_piket"] == slot.kelompok_piket
            and (person, slot.hari, slot.shift) in available
        ]
        for slot in tables["slot_reguler"].itertuples(index=False)
        for position in range(1, slot.kapasitas + 1)
    }


def roan_candidates(tables, ordered_people=None):
    people = tables["santri"].query("status_aktif == 1").set_index("santri_id")
    order = list(people.index) if ordered_people is None else ordered_people
    return {
        (task.tugas_id, position): [
            person for person in order
            if person in people.index and people.at[person, "kelompok_piket"] in task.kelompok_diizinkan.split("|")
        ]
        for task in tables["pekerjaan_roan"].itertuples(index=False)
        for position in range(1, task.kapasitas + 1)
    }


def repair_week(baseline, absences, candidates, limit, times=None):
    """Isi posisi kosong; jika perlu, cari jadwal ulang untuk seluruh minggu."""
    absent = {(row.slot_id, row.santri_id) for row in absences}
    fixed = {
        key: person for key, person in baseline.items()
        if (key[0], person) not in absent and person in candidates[key]
    }
    occupied_times = {(times[key[0]], person) for key, person in fixed.items()} if times else set()
    vacancies = {
        key: [
            person for person in candidates[key]
            if (key[0], person) not in absent and (not times or (times[key[0]], person) not in occupied_times)
        ]
        for key in baseline if key not in fixed
    }
    used = Counter(fixed.values())
    limits = {person: limit - used[person] for people in vacancies.values() for person in people}
    replacements = maximum_matching(vacancies, limits, times)
    if len(replacements) == len(vacancies):
        return "langsung", fixed | replacements
    feasible_candidates = {
        key: [person for person in people if (key[0], person) not in absent]
        for key, people in candidates.items()
    }
    limits = {person: limit for people in feasible_candidates.values() for person in people}
    preferred = {(slot, person) for (slot, _), person in baseline.items()}
    return "jadwal_ulang_mingguan", maximum_matching(feasible_candidates, limits, times, preferred)
