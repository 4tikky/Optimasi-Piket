"""Objek immutable untuk persetujuan, publikasi, dan pratinjau Phase 5."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

WIB = ZoneInfo("Asia/Jakarta")
REGULAR, ROAN = "REGULER", "ROAN"
PENDING, APPROVED, REJECTED, CANCELLED = "MENUNGGU_PERSETUJUAN", "DISETUJUI", "DITOLAK", "DIBATALKAN"
FEASIBLE, INFEASIBLE = "LAYAK", "TIDAK_LAYAK"
NEEDS_APPROVAL, NEEDS_DECISION = "BUTUH_PERSETUJUAN", "MENUNGGU_KEPUTUSAN_PENGURUS"


class DomainError(ValueError):
    def __init__(self, code, detail):
        self.code, self.detail = code, detail
        super().__init__(f"{code}: {detail}")


def wib(moment):
    if not isinstance(moment, datetime) or moment.utcoffset() is None:
        raise DomainError("TIMESTAMP", "Waktu layanan memerlukan offset/zona eksplisit.")
    return moment.astimezone(WIB)


def fixture_timestamp(value):
    parsed = datetime.fromisoformat(value)
    return parsed.replace(tzinfo=WIB) if parsed.tzinfo is None else wib(parsed)


def deadline(day):
    return datetime.combine(day - timedelta(days=1), time(16), WIB)


@dataclass(frozen=True)
class Actor:
    actor_id: str
    role: str

    def admin(self):
        if self.role != "PENGURUS" or not self.actor_id:
            raise DomainError("TIDAK_BERWENANG", "Tindakan ini hanya untuk pengurus.")


@dataclass(frozen=True)
class Assignment:
    assignment_id: str
    key: str
    posisi: int
    santri_id: str
    tanggal: date
    jam: time

    @property
    def starts(self):
        return datetime.combine(self.tanggal, self.jam, WIB)


@dataclass(frozen=True)
class Task:
    tugas_id: str
    kapasitas: int
    status: str
    lokasi: str
    kategori: str
    bobot: int
    approval: str = ""

    @classmethod
    def from_row(cls, row):
        return cls(row["tugas_id"], row["kapasitas_aktual"], row["status_tugas"], row["lokasi"],
                   row["kategori_pekerjaan"], row["bobot_beban_aktual"], row["persetujuan_pengurus"])

    def as_row(self):
        return {"tugas_id": self.tugas_id, "kapasitas_aktual": self.kapasitas, "status_tugas": self.status,
                "lokasi": self.lokasi, "kategori_pekerjaan": self.kategori, "bobot_beban_aktual": self.bobot,
                "persetujuan_pengurus": self.approval}


@dataclass(frozen=True)
class CatalogApproval:
    decision_id: str
    base_revision: str
    tasks: tuple[Task, ...]
    merges: tuple[tuple[str, str], ...]
    decided_by: str
    decided_at: datetime
    reason: str


@dataclass(frozen=True)
class Snapshot:
    schedule_id: str
    revision_id: str
    semester_id: str
    minggu: int
    jenis_piket: str
    assignments: tuple[Assignment, ...]
    published_at: datetime
    status: str = "TERBIT"
    previous_revision_id: str | None = None
    tasks: tuple[Task, ...] = ()

    def __post_init__(self):
        if (not isinstance(self.assignments, tuple) or any(not isinstance(row, Assignment) for row in self.assignments)
                or not isinstance(self.tasks, tuple) or any(not isinstance(task, Task) for task in self.tasks)):
            raise DomainError("SNAPSHOT", "Jadwal memerlukan tuple immutable penugasan dan tugas.")
        if len(self.by_id()) != len(self.assignments) or self.jenis_piket not in {REGULAR, ROAN}:
            raise DomainError("SNAPSHOT", "Penugasan duplikat atau jenis jadwal tidak sah.")
        wib(self.published_at)

    @classmethod
    def from_rows(cls, week, kind, rows, published_at, *, draft=False, roan_time=time(7)):
        assignments = tuple(sorted((
            Assignment(row["assignment_id"], row["slot_id"] if kind == REGULAR else row["tugas_id"],
                       int(row["posisi"]), row["santri_id"], date.fromisoformat(row["tanggal"]),
                       time.fromisoformat(week.slots[row["slot_id"]]["jam"]) if kind == REGULAR else roan_time)
            for row in rows
        ), key=lambda item: (item.tanggal, item.jam, item.key, item.posisi)))
        name = f"{week.semester}:M{week.number}:{kind}"
        tasks = tuple(Task.from_row(row) for _, row in sorted(week.jobs.items())) if kind == ROAN else ()
        return cls(name, f"{name}:v1", week.semester, week.number, kind, assignments, wib(published_at),
                   "DRAF" if draft else "TERBIT", tasks=tasks)

    def by_id(self):
        return {row.assignment_id: row for row in self.assignments}


@dataclass(frozen=True)
class LeaveInput:
    izin_id: str
    santri_id: str
    semester_id: str
    minggu: int
    assignment_id: str | None
    tanggal_piket: date
    jenis_piket: str
    waktu_pengajuan: datetime
    alasan: str


@dataclass(frozen=True)
class Decision:
    actor_id: str
    decided_at: datetime
    status: str
    reason: str


@dataclass(frozen=True)
class Leave:
    request: LeaveInput
    terlambat: bool
    status_izin: str = PENDING
    decisions: tuple[Decision, ...] = ()
    tangani_terlambat: bool = False


@dataclass(frozen=True)
class CrossSlotProposal:
    izin_id: str
    assignment_id: str
    santri_pengganti: str
    semester_id: str
    minggu: int
    tanggal_piket: date
    revision_id: str


@dataclass(frozen=True)
class Approval:
    persetujuan_id: str
    izin_id: str | None
    assignment_id: str
    santri_pengganti: str
    semester_id: str
    minggu: int
    tanggal_piket: date
    revision_id: str
    decision: Decision


@dataclass(frozen=True)
class ScopeApproval:
    approval_id: str
    revision_id: str
    assignment_ids: frozenset[str]
    decision: Decision


@dataclass(frozen=True)
class CandidateInfo:
    assignment_id: str
    santri_id: str
    status: str
    reasons: tuple[str, ...]
    rank: tuple
    completed_this_week: int
    historical_frequency: int


@dataclass(frozen=True)
class Unresolved:
    assignment_id: str
    target: str
    required_workers: int
    eligible_candidates: int
    missing_positions: int
    reason: str
    actions: tuple[str, ...]


@dataclass(frozen=True)
class Disruption:
    mandatory: int
    avoidable: int
    changed: int
    preserved: int
    preservation_rate: float
    changed_students: int
    additional_affected_students: int
    normalized: float
    migrations: int = 0


@dataclass(frozen=True)
class Change:
    assignment_id: str
    previous_worker: str | None
    replacement_worker: str | None
    previous_key: str | None
    replacement_key: str | None


@dataclass(frozen=True)
class Preview:
    method: str
    status: str
    base_revision: str
    mutable_ids: tuple[str, ...]
    assignments: tuple[Assignment, ...] = ()
    unresolved: tuple[Unresolved, ...] = ()
    candidates: tuple[CandidateInfo, ...] = ()
    disruption: Disruption | None = None
    fitness: float | None = None
    before_diagnostic: float | None = None
    metrics: tuple[tuple[str, float | int | None], ...] = ()
    evaluation_count: int = 0
    runtime_sec: float = 0.
    exact_fitness: float | None = None
    approvals: tuple[str, ...] = ()
    tasks: tuple[Task, ...] = ()
    policy: str = "TERBATAS"
    seed: int | None = None
    preview_id: str = ""
    created_at: datetime | None = None
    explanation: str = ""


@dataclass(frozen=True)
class Revision:
    snapshot: Snapshot
    changed: tuple[Change, ...]
    decision: Decision
    approvals: tuple[str, ...]
    preview_id: str


def diff(before, after):
    left, right = before.by_id(), {row.assignment_id: row for row in after}
    changes = []
    for key in sorted(left.keys() | right.keys()):
        old, new = left.get(key), right.get(key)
        # Nomor kursi semata tidak mengubah pekerja atau paket.
        a = (old.santri_id, old.key) if old else (None, None)
        b = (new.santri_id, new.key) if new else (None, None)
        if a != b:
            changes.append(Change(key, a[0], b[0], a[1], b[1]))
    return tuple(changes)
