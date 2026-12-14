from datetime import date, time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

Id = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
WeekNumber = Annotated[int, Field(ge=1, le=60)]
Group = Literal["AB", "DS"]
Kind = Literal["regular", "roan"]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ComplexInput(Body):
    id: Id
    duty_group: Group


class StudentInput(Body):
    id: Id
    complex_id: Id
    active: bool = True
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = None


class StudentPatch(Body):
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = None
    complex_id: Id | None = None
    active: bool | None = None
    reason: Reason | None = None


class SemesterInput(Body):
    id: Id
    starts: date
    ends: date
    active: bool = False


class MembershipInput(Body):
    student_id: Id
    active: bool = True
    reason: Reason | None = None


class MembershipSelection(Body):
    mode: Literal["all", "copy", "selected", "deactivate"]
    student_ids: list[Id] = Field(default_factory=list, max_length=5000)
    source_semester_id: Id | None = None
    reactivate: bool = False

    @model_validator(mode="after")
    def validate_selection(self):
        if (self.mode == "copy") != bool(self.source_semester_id):
            raise ValueError("Pilih satu semester sumber untuk penyalinan.")
        if (self.mode in ("selected", "deactivate")) != bool(self.student_ids):
            raise ValueError("Daftar santri wajib untuk tindakan berdasarkan pilihan.")
        if self.mode == "deactivate" and self.reactivate:
            raise ValueError("Penonaktifan tidak dapat mengaktifkan ulang anggota.")
        return self


class BulkMembershipInput(MembershipSelection):
    reason: Reason | None = None

    @model_validator(mode="after")
    def require_deactivation_reason(self):
        if self.mode == "deactivate" and not self.reason:
            raise ValueError("Isi alasan untuk menonaktifkan keanggotaan.")
        return self


class SlotInput(Body):
    slot_id: Id
    hari: Literal["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"]
    lokasi: Literal["Ndalem Ibu", "Ndalem Umi"]
    kelompok_piket: Group
    shift: Id
    jam: time


class CatalogInput(Body):
    tugas_id: Id
    lokasi: Id
    kategori_pekerjaan: Id
    jenis_pekerjaan: Reason
    estimasi_durasi: int = Field(ge=1, le=480)
    tingkat_kesulitan: int = Field(ge=1, le=5)
    bobot_beban: int = Field(ge=1, le=5)
    prioritas_pekerjaan: Literal["UTAMA", "BIASA"]
    kapasitas_default: int = Field(ge=1, le=200)


class MasterChange(Body):
    reason: Reason


class SemesterEdit(MasterChange):
    id: Id
    starts: date
    ends: date


class ComplexEdit(ComplexInput, MasterChange):
    pass


class SlotEdit(SlotInput, MasterChange):
    pass


class CatalogEdit(CatalogInput, MasterChange):
    pass


class PeriodInput(Body):
    open: bool
    opens_at: AwareDatetime | None = None
    closes_at: AwareDatetime | None = None


class ChooseSlot(Body):
    slot_id: Id
    confirmed: Literal[True]
    replace: bool = False


class ManualCommitment(Body):
    student_id: Id
    slot_id: Id | None = None
    reason: Reason


class CommitmentPlacement(Body):
    student_id: Id
    slot_id: Id


class CommitmentBatch(Body):
    source_semester_id: Id | None = None
    excluded_student_ids: list[Id] = Field(default_factory=list, max_length=5000)
    reserve_student_id: Id | None = None
    assignments: list[CommitmentPlacement] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def validate_batch(self):
        if self.source_semester_id:
            if self.assignments:
                raise ValueError("Gunakan satu cara penempatan.")
        elif not self.assignments or self.excluded_student_ids or self.reserve_student_id:
            raise ValueError("Isi penempatan manual atau pilih semester sumber.")
        return self


class ConfirmCommitmentBatch(CommitmentBatch):
    reason: Reason
    preview_token: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class GroupCapacity(Body):
    capacity: int = Field(ge=1, le=250)
    reason: Reason


class SlotSettings(Body):
    capacity: int | None = Field(default=None, ge=1, le=250)
    enrollment_open: bool
    operational_active: bool
    reason: Reason


class PlacementInput(Body):
    preferred_days: list[Literal["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"]] = Field(max_length=6)
    preferred_shifts: list[Literal["PAGI", "SORE"]] = Field(max_length=2)
    explanation: Reason


class PlacementDecision(Body):
    status: Literal["IN_PROGRESS", "RESOLVED", "CLOSED"]
    reason: Reason



class Review(Body):
    approve: bool
    reason: Reason


class Demand(Body):
    slot_id: Id
    workers: int = Field(ge=0, le=2)
    desired_workers: int | None = Field(default=None, ge=0, le=2)
    exception_reason: Reason | None = None


class InitializeWeek(Body):
    confirmed: Literal[True]
    copy_from: WeekNumber | None = None


class Availability(Body):
    student_id: Id
    slot_id: Id
    present: bool
    available: bool


class Participant(Body):
    student_id: Id
    status: Literal["TERSEDIA", "IZIN", "TIDAK_HADIR"]


class TaskInput(Body):
    task_id: Id
    capacity: int = Field(ge=0, le=200)
    status: Literal["AKTIF", "NONAKTIF", "DIGABUNG"]
    weight: int = Field(ge=1, le=5)
    reason: Reason


class MergeInput(Body):
    source: Id
    target: Id
    reason: Reason


class RoanWeeklyInput(Body):
    participants: list[Participant] = Field(max_length=250)
    tasks: list[TaskInput] = Field(max_length=120)
    merges: list[MergeInput] = Field(default_factory=list, max_length=120)


class WeeklyInput(RoanWeeklyInput):
    holiday: bool = False
    holiday_reason: Reason | None = None
    availability: list[Availability] = Field(max_length=30000)
    demand: list[Demand] = Field(max_length=120)


class PresenceInput(Body):
    rows: list[Availability] = Field(min_length=1, max_length=2000)


class Target(Body):
    semester_id: Id
    week: WeekNumber


class Optimize(Target):
    shortage_reason: Reason | None = None
    seed: int = Field(default=42, ge=0, le=4294967295)
    provisional_reason: Reason | None = None
    catalog_id: Id | None = None


class DecisionInput(Body):
    reason: Reason


class WithdrawalInput(DecisionInput):
    confirmed: Literal[True]


class LeaveInput(Body):
    schedule_id: UUID
    assignment_id: Id | None = None
    reason: Reason


class ScopeInput(DecisionInput):
    assignment_ids: list[Id] = Field(min_length=1, max_length=100)


class CrossInput(DecisionInput):
    leave_id: UUID
    replacement: Id


class CatalogApprovalInput(DecisionInput):
    tasks: list[TaskInput] = Field(min_length=1, max_length=120)
    merges: list[MergeInput] = Field(default_factory=list, max_length=120)


class PreviewInput(Body):
    method: Literal["local", "exact", "ga"] = "exact"
    scope_id: Id | None = None
    catalog_id: Id | None = None


class LockInput(DecisionInput):
    locked: bool = True
    executing: bool = False


class ExecutionInput(Body):
    actual_worker: Id | None = None
    status: Literal["SELESAI", "DIGANTIKAN", "IZIN", "TIDAK_HADIR_TANPA_IZIN", "MENUNGGU_KONFIRMASI"]
    original_missed: bool = False


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict | list | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
