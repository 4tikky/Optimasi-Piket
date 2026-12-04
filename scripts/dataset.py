"""Kontrak CSV dan utilitas Phase 1.1."""

import csv
import json
from collections import Counter, deque
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAYS = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu")
LOCATIONS = {"Ndalem Ibu": "AB", "Ndalem Umi": "DS"}
SHIFTS = {"Pagi": "07:00", "Sore": "16:00"}
COMPLEX_GROUP = {"AB Atas": "AB", "AB Bawah": "AB", "NI": "AB", "DS Atas": "DS", "DS Bawah": "DS"}
SHARED = {"DN", *LOCATIONS}
REGULAR_CATEGORY = "Piket ndalem"
WORKED = {"SELESAI", "DIGANTIKAN"}
OUTCOMES = WORKED | {"IZIN", "TIDAK_HADIR_TANPA_IZIN", "MENUNGGU_KONFIRMASI"}
WEEK = "semester_id minggu tanggal"
SCHEDULE = "santri_id status_jadwal versi_jadwal posisi assignment_id"
APPROVAL = "persetujuan_pengurus"
SCHEMA = {
    "santri": "santri_id kompleks kelompok_piket status_aktif",
    "semester": "semester_id tanggal_mulai tanggal_selesai status",
    "keanggotaan_semester": "semester_id santri_id status_keanggotaan",
    "slot_reguler": "slot_id hari lokasi kelompok_piket shift jam kapasitas_komitmen",
    "komitmen": "komitmen_id semester_id santri_id slot_id status_komitmen waktu_pengajuan revisi_dari persetujuan_pengurus berlaku_mulai",
    "kebutuhan_reguler_mingguan": f"{WEEK} slot_id kebutuhan_petugas status_slot mode_penjadwalan {APPROVAL}",
    "ketersediaan_mingguan": f"{WEEK} santri_id slot_id tersedia hadir",
    "pekerjaan_roan": "tugas_id lokasi kategori_pekerjaan jenis_pekerjaan estimasi_durasi tingkat_kesulitan bobot_beban prioritas_pekerjaan kapasitas_default",
    "peserta_roan": f"{WEEK} santri_id status_ketersediaan",
    "kebutuhan_roan_mingguan": f"{WEEK} tugas_id kapasitas_aktual status_tugas kategori_pekerjaan bobot_beban_aktual {APPROVAL} lokasi",
    "penggabungan_tugas_roan": f"{WEEK} paket_id tugas_asal_id {APPROVAL}",
    "jadwal_reguler": f"{WEEK} slot_id {SCHEDULE}",
    "jadwal_roan": f"{WEEK} tugas_id {SCHEDULE}",
    "riwayat_pelaksanaan": (
        f"pelaksanaan_id {WEEK} jenis_piket assignment_id slot_id tugas_id santri_terjadwal santri_pelaksana "
        "status_pelaksanaan bobot_beban_aktual kategori_pekerjaan status_konfirmasi_pengurus"
    ),
    "izin": (
        "izin_id semester_id minggu santri_id jenis_piket assignment_id tanggal_piket waktu_pengajuan "
        "status_izin status_penanganan santri_pengganti"
    ),
    "persetujuan_pengganti": "persetujuan_id izin_id assignment_id semester_id santri_pengganti status_persetujuan",
    "kondisi_awal": (
        f"{WEEK} santri_id frekuensi_reguler_historis beban_historis kategori_roan_terakhir "
        "beban_menjelang_roan prioritas_ndalem_roan"
    ),
}
INTS = set(
    "minggu status_aktif kapasitas_komitmen kebutuhan_petugas tersedia hadir estimasi_durasi tingkat_kesulitan "
    "bobot_beban kapasitas_default kapasitas_aktual bobot_beban_aktual versi_jadwal posisi "
    "frekuensi_reguler_historis beban_historis beban_menjelang_roan prioritas_ndalem_roan".split()
)


def fields(name):
    return SCHEMA[name].split()


def record(name, *values):
    return dict(zip(fields(name), values, strict=True))


def read_csv(path, name):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != fields(name):
            raise ValueError(f"Kolom {path.name} tidak cocok dengan skema 1.1.")
        result = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Jumlah kolom {path.name} salah pada baris {reader.line_num}.")
            result.append({key: int(value) if key in INTS else value for key, value in row.items()})
        return result


def read_tables(directory):
    return {name: read_csv(directory / f"{name}.csv", name) for name in SCHEMA}


def write_tables(directory, tables):
    directory.mkdir(parents=True, exist_ok=True)
    for name in SCHEMA:
        with (directory / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fields(name), lineterminator="\n")
            writer.writeheader()
            writer.writerows(tables[name])


def load_config(path):
    config = json.loads(path.read_text(encoding="utf-8"))
    dist = config["distribusi_kompleks"]
    if (config["versi_skema"] != "1.1" or set(dist) != set(COMPLEX_GROUP)
            or any(type(n) is not int or n < 0 for n in dist.values())
            or sum(dist.values()) != config["jumlah_santri_aktif"]):
        raise ValueError("Periksa versi skema, distribusi, dan ukuran roster.")
    if (config["kapasitas_komitmen"] != 5 or config["reset_fairness_semester"] is not True
            or config["batas_izin_reguler"] != {"hari_sebelum": 1, "jam": "16:00", "zona": "Asia/Jakarta"}):
        raise ValueError("Kapasitas komitmen 5, reset semester, dan tenggat H-1 pukul 16 WIB wajib dipenuhi.")
    if type(config["kebutuhan_reguler_default"]) is not int or not 0 <= config["kebutuhan_reguler_default"] <= 5:
        raise ValueError("Kebutuhan default simulasi harus berupa integer 0–5.")
    if set(config["preferensi_kompleks"]) != {"sendiri", "bersama", "pasangan", "lainnya"} or any(
        type(cost) is not int or cost < 0 for cost in config["preferensi_kompleks"].values()
    ):
        raise ValueError("Biaya preferensi Roan harus berupa integer nonnegatif.")
    weights = [config["bobot_reguler"], *config["bobot_roan_override"].values()]
    if any(type(weight) is not int or not 1 <= weight <= 5 for weight in weights):
        raise ValueError("Bobot estimasi harus berupa integer 1–5.")
    active, archive = config["semester_aktif"], config["semester_arsip"]
    ranges = {}
    for sid in (active, archive):
        row = config["semester"][sid]
        begin, end = date.fromisoformat(row["tanggal_mulai"]), date.fromisoformat(row["tanggal_selesai"])
        if begin.weekday() or begin > end:
            raise ValueError(f"Semester {sid} harus dimulai Senin dan selesai setelah tanggal mulai.")
        ranges[sid] = begin, end
    if ranges[archive][1] >= ranges[active][0]:
        raise ValueError("Semester arsip harus selesai sebelum semester aktif.")
    probs = config["ketersediaan"]
    if (any(not 0 <= probs[key] <= 1 for key in ("komitmen", "pagi", "sore"))
            or not -1 <= probs["arsip_offset"] <= 1 or probs["percobaan"] < 1):
        raise ValueError("Konfigurasi ketersediaan di luar rentang.")
    return config


def week_start(config, semester, week):
    return date.fromisoformat(config["semester"][semester]["tanggal_mulai"]) + timedelta(weeks=week - 1)


def slot_date(monday, slot):
    return (monday + timedelta(days=DAYS.index(slot["hari"]))).isoformat()


def assignment_id(semester, day, kind, key, position):
    return f"{semester}:{day}:{kind}:{key}:{position:02}"


def leave_deadline(day, config):
    rules = config["batas_izin_reguler"]
    due = date.fromisoformat(day) - timedelta(days=rules["hari_sebelum"])
    return datetime.combine(due, time.fromisoformat(rules["jam"]))


def preference_kind(complex_name, location):
    if location in SHARED:
        category = "bersama"
    elif complex_name == location:
        category = "sendiri"
    elif {complex_name, location} in ({"AB Atas", "AB Bawah"}, {"DS Atas", "DS Bawah"}):
        category = "pasangan"
    else:
        category = "lainnya"
    return category


def preference_cost(complex_name, location, config):
    return config["preferensi_kompleks"][preference_kind(complex_name, location)]


def regular_demand_rule(config, spec, semester, week, holiday):
    if holiday:
        rules = config["aturan_libur"]
        return rules["slot_disetujui"], 0, rules["keputusan_pengurus_id"]
    overrides = spec.get("kebutuhan_reguler", {}).get(str(week), {}) if semester == config["semester_aktif"] else {}
    return overrides.get("slot", {}), config["kebutuhan_reguler_default"], overrides.get("keputusan_pengurus_id", "")


def commitment_at(records, day):
    applicable = sorted(
        (row for row in records if row["status_komitmen"] in {"DISETUJUI", "DIREVISI"} and row["berlaku_mulai"] <= day),
        key=lambda row: (row["berlaku_mulai"], row["waktu_pengajuan"], row["komitmen_id"]),
    )
    return {row["santri_id"]: row["slot_id"] for row in applicable}


def initial_state(semester, week, monday, people, history, config):
    """Hitung kondisi awal dan kondisi menjelang Roan dari pekerjaan terkonfirmasi."""
    sunday = monday + timedelta(days=6)
    start, end = monday.isoformat(), sunday.isoformat()
    frequency, burden, before_roan = Counter(), Counter(), Counter()
    last_category, priority = {}, set()
    history = sorted((row for row in history if row["semester_id"] == semester and row["tanggal"] < end),
                     key=lambda row: (row["tanggal"], row["assignment_id"]))
    for row in history:
        if row["status_konfirmasi_pengurus"] != "DIKONFIRMASI":
            continue
        kind, status = row["jenis_piket"], row["status_pelaksanaan"]
        if kind == "REGULER" and status == "TIDAK_HADIR_TANPA_IZIN" and row["tanggal"] >= start:
            priority.add(row["santri_terjadwal"])
        if status not in WORKED:
            continue
        person, weight = row["santri_pelaksana"], row["bobot_beban_aktual"]
        before_roan[person] += weight
        if row["tanggal"] < start:
            burden[person] += weight
            if kind == "REGULER":
                frequency[person] += 1
            else:
                last_category[person] = row["kategori_pekerjaan"]
    return [record("kondisi_awal", semester, week, start, person, frequency[person], burden[person],
                   last_category.get(person, ""), before_roan[person], int(person in priority)) for person in people]


def regular_candidates(demand, slots, available, commitments, people, config):
    candidates = {}
    for row in demand:
        slot = row["slot_id"]
        matching = row["mode_penjadwalan"] == "NORMAL" or not config["aturan_libur"]["izin_di_luar_komitmen"]
        candidates[slot] = [
            person for person, meta in people.items()
            if meta["kelompok_piket"] == slots[slot]["kelompok_piket"] and (person, slot) in available
            and (not matching or commitments.get(person) == slot)
        ]
    return candidates


def schedule_week(demand, slots, candidates, people, order, frequencies):
    positions = {}
    times = {slot: (row["hari"], row["shift"]) for slot, row in slots.items()}
    for row in demand:
        slot = row["slot_id"]
        ranked = sorted(candidates[slot], key=lambda person: (frequencies.get(person, 0), order[person]))
        for position in range(1, row["kebutuhan_petugas"] + 1):
            positions[slot, position] = ranked
    assignment = maximum_matching(positions, dict.fromkeys(people, 1))
    if len(assignment) < len(positions):
        assignment = maximum_matching(positions, dict.fromkeys(people, len(times)), times)
    return len(positions), assignment


def completed_before(history, target, slots):
    cutoff = (target["tanggal"], slots[target["slot_id"]]["jam"])
    return Counter(
        row["santri_pelaksana"] for row in history
        if row["semester_id"] == target["semester_id"] and row["minggu"] == target["minggu"]
        and row["jenis_piket"] == "REGULER" and row["status_pelaksanaan"] in WORKED
        and row["status_konfirmasi_pengurus"] == "DIKONFIRMASI" and row["slot_id"] in slots
        and (row["tanggal"], slots[row["slot_id"]]["jam"]) < cutoff
    )


def replacement_candidates(target, rows, slots, people, available, commitments, absent, permit=None, worked=None):
    slot = target["slot_id"]
    when = (target["tanggal"], slots[slot]["shift"])
    concurrent = {
        row["santri_id"] for row in rows if (row["tanggal"], slots[row["slot_id"]]["shift"]) == when
    }
    loads = Counter(row["santri_id"] for row in rows)
    eligible = [
        person for person, meta in people.items()
        if person not in concurrent and person not in absent and (person, slot) in available
        and meta["kelompok_piket"] == slots[slot]["kelompok_piket"]
        and (commitments.get(person) == slot or person == permit)
    ]
    worked = worked or {}
    return sorted(eligible, key=lambda person: (commitments.get(person) != slot, worked.get(person, 0) > 0,
                                                 loads[person], person))


def latest_rows(rows):
    latest = {}
    for row in rows:
        key = row["assignment_id"]
        if key not in latest or row["versi_jadwal"] > latest[key]["versi_jadwal"]:
            latest[key] = row
    return latest


def maximum_matching(candidates, limits, times=None):
    """Cari aliran maksimum pada graf berkapasitas integer."""
    source, sink = ("awal",), ("akhir",)
    residual = {}

    def add_edge(start, end, capacity):
        residual.setdefault(start, {})[end] = capacity
        residual.setdefault(end, {})[start] = 0

    for person, limit in limits.items():
        if limit > 0:
            add_edge(("santri", person), sink, limit)

    for position in sorted(candidates, key=lambda key: len(candidates[key])):
        node = ("posisi", position)
        add_edge(source, node, 1)
        for person in candidates[position]:
            if limits.get(person, 0) < 1:
                continue
            if times is None:
                add_edge(node, ("santri", person), 1)
            else:
                person_time = ("waktu_santri", person, times[position[0]])
                add_edge(node, person_time, 1)
                if ("santri", person) not in residual[person_time]:
                    add_edge(person_time, ("santri", person), 1)

    while True:
        predecessor = {source: None}
        queue = deque([source])
        while queue and sink not in predecessor:
            start = queue.popleft()
            for end, capacity in residual.get(start, {}).items():
                if capacity and end not in predecessor:
                    predecessor[end] = start
                    queue.append(end)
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
