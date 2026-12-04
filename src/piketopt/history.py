"""Ledger pelaksanaan dan keadaan yang menghubungkan dua modul."""

from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from random import Random

from scripts.dataset import OUTCOMES, REGULAR_CATEGORY, WORKED, assignment_id

PENDING = "MENUNGGU_KONFIRMASI"
MISS = "TIDAK_HADIR_TANPA_IZIN"
CONFIRMED = "DIKONFIRMASI"
FIXTURES = {
    "all_complete": {},
    "leave_and_miss": {"IZIN": 2, MISS: 3},
    "mixed": {"IZIN": 2, MISS: 3, PENDING: 1},
}


@dataclass(frozen=True)
class StudentState:
    frequency: int = 0
    previous_regular: bool = False
    workload: int = 0
    last_roan: str = ""
    current_regular: int = 0
    priority: bool = False


class Ledger:
    def __init__(self, records=()):
        self._records = {}
        self._ids = set()
        self.append(records)

    @classmethod
    def before_week(cls, dataset, week):
        start = week.monday.isoformat()
        return cls(row for row in dataset.tables["riwayat_pelaksanaan"]
                   if row["semester_id"] == week.semester and row["minggu"] < week.number and row["tanggal"] < start)

    @property
    def records(self):
        return [dict(row) for row in self._records.values()]

    def append(self, records):
        additions, ids = {}, set()
        for row in records:
            key = (row["semester_id"], row["assignment_id"])
            event, status = row["pelaksanaan_id"], row["status_pelaksanaan"]
            if key in self._records or key in additions or event in self._ids or event in ids:
                raise ValueError("Pelaksanaan duplikat untuk satu penugasan.")
            person = row["santri_pelaksana"]
            expected = "MENUNGGU" if status == PENDING else CONFIRMED
            if (not event or not key[1] or status not in OUTCOMES or row["jenis_piket"] not in {"REGULER", "ROAN"}
                    or row["status_konfirmasi_pengurus"] != expected
                    or not row["santri_terjadwal"] or row["bobot_beban_aktual"] < 0
                    or (status in WORKED and (not person or not row["bobot_beban_aktual"]
                        or (status == "SELESAI") != (person == row["santri_terjadwal"])))
                    or (status not in WORKED and (person or row["bobot_beban_aktual"]))):
                raise ValueError(f"Status/konfirmasi pelaksanaan tidak valid: {key[1]}")
            additions[key] = dict(row)
            ids.add(event)
        self._records.update(additions)
        self._ids.update(ids)

    def confirm_pending(self, row):
        """Ganti proyeksi menunggu dengan satu hasil terminal, secara atomik."""
        key = row["semester_id"], row["assignment_id"]
        old = self._records.get(key)
        if old is None:
            self.append([row])
            return
        if (old["status_pelaksanaan"] != PENDING or row["status_pelaksanaan"] == PENDING
                or any(row[field] != old[field] for field in ("minggu", "jenis_piket", "tanggal", "santri_terjadwal"))):
            raise ValueError("Pelaksanaan sudah final atau konfirmasi tidak cocok dengan kejadian menunggu.")
        checked = Ledger([value for identity,value in self._records.items() if identity != key])
        checked.append([row])
        self._records, self._ids = checked._records, checked._ids

    def state(self, week, include_current_regular=False):
        count, prior_load, current_load = Counter(), Counter(), Counter()
        previous_regular, priority, category = set(), set(), {}
        start = week.monday
        for row in sorted(self._records.values(), key=lambda item: (item["tanggal"], item["assignment_id"])):
            if row["semester_id"] != week.semester or row["status_konfirmasi_pengurus"] != CONFIRMED:
                continue
            day = date.fromisoformat(row["tanggal"])
            regular, status = row["jenis_piket"] == "REGULER", row["status_pelaksanaan"]
            person = row["santri_pelaksana"]
            before = row["minggu"] < week.number and day < start
            current = (include_current_regular and regular and row["minggu"] == week.number
                       and start <= day < week.sunday)
            if before and status in WORKED:
                prior_load[person] += row["bobot_beban_aktual"]
                if regular:
                    count[person] += 1
                    if start - timedelta(days=7) <= day:
                        previous_regular.add(person)
                else:
                    category[person] = row["kategori_pekerjaan"]
            elif current:
                if status in WORKED:
                    current_load[person] += row["bobot_beban_aktual"]
                    if status == "DIGANTIKAN" and row.get("ketidakhadiran_asal_tanpa_izin") is True:
                        priority.add(row["santri_terjadwal"])
                elif status == MISS:
                    priority.add(row["santri_terjadwal"])
        return {person: StudentState(count[person], person in previous_regular, prior_load[person],
                                     category.get(person, ""), current_load[person], person in priority)
                for person in week.people}

    def totals(self, week):
        workload, frequency = Counter(), Counter()
        for row in self._records.values():
            if (row["semester_id"] == week.semester and row["minggu"] <= week.number
                    and row["tanggal"] <= week.sunday.isoformat() and row["status_pelaksanaan"] in WORKED
                    and row["status_konfirmasi_pengurus"] == CONFIRMED):
                person = row["santri_pelaksana"]
                workload[person] += row["bobot_beban_aktual"]
                frequency[person] += row["jenis_piket"] == "REGULER"
        return ({person: workload[person] for person in week.people},
                {person: frequency[person] for person in week.people})


def state_rows(state):
    return [{"santri_id": person, **asdict(snapshot)} for person, snapshot in state.items()]


def synthetic_confirmations(schedule, seed, fixture="all_complete"):
    changes = FIXTURES.get(fixture)
    if changes is None:
        raise ValueError(f"Profil pelaksanaan tidak dikenal: {fixture}")
    keys = sorted(row["assignment_id"] for row in schedule)
    required = sum(changes.values())
    if required > len(keys):
        raise ValueError(f"Profil {fixture} memerlukan {required} posisi, tersedia {len(keys)}.")
    positions = Random(seed).sample(keys, required)
    statuses = dict.fromkeys(keys, "SELESAI")
    index = 0
    for status, count in changes.items():
        statuses.update(dict.fromkeys(positions[index:index + count], status))
        index += count
    return [{"assignment_id": row["assignment_id"], "santri_terjadwal": row["santri_id"],
             "status_pelaksanaan": statuses[row["assignment_id"]],
             "santri_pelaksana": row["santri_id"] if statuses[row["assignment_id"]] == "SELESAI" else ""}
            for row in schedule]


def confirm_schedule(week, schedule, confirmations, kind="REGULER"):
    """Terima hanya konfirmasi yang mengikat ID posisi dan petugas yang dipublikasikan."""
    if kind not in {"REGULER", "ROAN"}:
        raise ValueError("Jenis pelaksanaan tidak dikenal.")
    rows = {row["assignment_id"]: row for row in schedule}
    supplied = {row["assignment_id"]: row for row in confirmations}
    if len(rows) != len(schedule) or len(supplied) != len(confirmations) or set(supplied) - set(rows):
        raise ValueError("Konfirmasi merujuk posisi yang salah atau duplikat.")
    output, occupied = [], set()
    regular = kind == "REGULER"
    for key, row in rows.items():
        original = row["santri_id"]
        day = date.fromisoformat(row["tanggal"])
        if (row["semester_id"] != week.semester or row["minggu"] != week.number
                or original not in week.people or (regular and not week.monday <= day < week.sunday)
                or (not regular and (day != week.sunday or original not in week.participants))):
            raise ValueError("Jadwal publikasi berada di luar konteks semester, minggu, atau roster.")
        slot, task = row.get("slot_id", ""), row.get("tugas_id", "")
        position = row["posisi"]
        if regular:
            valid = (slot in week.demand and week.demand[slot]["tanggal"] == row["tanggal"]
                     and 1 <= position <= week.demand[slot]["kebutuhan_petugas"]
                     and key == assignment_id(week.semester, row["tanggal"], "R", slot, position)
                     and week.regular_eligible(slot, original, position))
        else:
            valid = (task in week.jobs and week.jobs[task]["status_tugas"] == "AKTIF"
                     and 1 <= position <= week.jobs[task]["kapasitas_aktual"]
                     and key == assignment_id(week.semester, row["tanggal"], "T", task, position))
        if not valid:
            raise ValueError(f"Rujukan jadwal publikasi tidak sah: {key}")
        item = supplied.get(key)
        if item and item.get("santri_terjadwal") != original:
            raise ValueError(f"Konfirmasi berasal dari publikasi berbeda: {key}")
        status = item["status_pelaksanaan"] if item else PENDING
        person = item.get("santri_pelaksana", "") if item else ""
        if (status not in OUTCOMES or (status == "SELESAI" and person != original)
                or (status == "DIGANTIKAN" and (not regular or person == original
                    or not week.regular_eligible(row["slot_id"], person, row["posisi"])))
                or (status not in WORKED and person)):
            raise ValueError(f"Konfirmasi pelaksanaan atau pengganti tidak sah: {key}")
        if status in WORKED:
            time = week.slots[slot]["jam"] if regular else "Roan"
            simultaneous = (row["tanggal"], time, person)
            if simultaneous in occupied:
                raise ValueError(f"Pelaksana aktual bentrok: {person}.")
            occupied.add(simultaneous)
        output.append({
            "pelaksanaan_id": f"SIM:{key}", "semester_id": week.semester, "minggu": week.number,
            "tanggal": row["tanggal"], "jenis_piket": kind, "assignment_id": key, "slot_id": slot, "tugas_id": task,
            "santri_terjadwal": original, "santri_pelaksana": person, "status_pelaksanaan": status,
            "bobot_beban_aktual": (week.config["bobot_reguler"] if regular
                                  else week.jobs[task]["bobot_beban_aktual"]) if status in WORKED else 0,
            "kategori_pekerjaan": REGULAR_CATEGORY if regular else week.jobs[task]["kategori_pekerjaan"],
            "status_konfirmasi_pengurus": "MENUNGGU" if status == PENDING else CONFIRMED,
            "sumber_pelaksanaan": "EKSPLISIT" if item else "BELUM_DIKONFIRMASI",
        })
    return output


def simulate(week, schedule, seed, fixture="all_complete", kind="REGULER"):
    confirmations = synthetic_confirmations(schedule, seed, fixture)
    return [row | {"sumber_pelaksanaan": "SIMULASI"} for row in confirm_schedule(week, schedule, confirmations, kind)]
