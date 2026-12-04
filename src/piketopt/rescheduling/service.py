"""Layanan aplikasi in-memory. Semua tindakan publik menggunakan aktor dan waktu eksplisit."""

from copy import deepcopy
from dataclasses import replace
from datetime import datetime, time
from uuid import uuid4

from ..config import GAConfig, InfeasibleProblem
from ..experiments.operators import Operators
from ..history import Ledger
from . import regular, roan
from .models import (
    APPROVED, CANCELLED, FEASIBLE, INFEASIBLE, NEEDS_DECISION, PENDING, REGULAR, REJECTED, ROAN,
    Approval, CatalogApproval, CrossSlotProposal, Decision, DomainError, WIB, Leave, Preview, Revision, ScopeApproval, Unresolved,
    deadline, diff, wib,
)


class ScheduleService:
    """Satu aggregate jadwal dan ledger. Pemanggil menyuplai identitas aktor yang dipercaya."""

    def __init__(self, week, snapshot, ledger=None):
        if (week.semester, week.number) != (snapshot.semester_id, snapshot.minggu):
            raise DomainError("KONTEKS", "Semester/minggu snapshot tidak cocok.")
        self.week = replace(deepcopy(week), locks={}, absences={}, approved_replacements={})
        self._snapshot = snapshot
        self._original = snapshot
        self._ledger = ledger if ledger is not None else Ledger()
        self._leaves = {}
        self._cross = {}
        self._scope = {}
        self._catalog = {}
        self._locks = set()
        self._executing = set()
        self._previews = {}
        self._revisions = []
        self._lock_audit = []
        self._execution_audit = []
        self._applied_leaves = set()
        self._epoch = 0
        self._check_snapshot(snapshot)

    def _check_snapshot(self, snapshot):
        roster = self.week.people
        if any(row.santri_id not in roster for row in snapshot.assignments):
            raise DomainError("SNAPSHOT", "Snapshot menunjuk santri di luar roster.")
        if snapshot.jenis_piket == REGULAR:
            expected = {(slot, i) for slot,row in self.week.demand.items()
                        for i in range(1,row["kebutuhan_petugas"]+1)}
            observed = {(row.key,row.posisi) for row in snapshot.assignments}
            simultaneous = {(row.santri_id,row.starts) for row in snapshot.assignments}
            if len(observed) != len(snapshot.assignments) or observed != expected or len(simultaneous) != len(observed):
                raise DomainError("SNAPSHOT", "Posisi reguler baseline tidak lengkap atau bentrok.")
            for row in snapshot.assignments:
                slot = self.week.slots[row.key]
                if row.tanggal.isoformat() != self.week.demand[row.key]["tanggal"] or row.jam.isoformat(timespec="minutes") != slot["jam"]:
                    raise DomainError("SNAPSHOT", "Tanggal/jam berbeda dari kebutuhan slot.")
                if ((row.santri_id, row.key) not in self.week.availability
                        or roster[row.santri_id]["kelompok_piket"] != slot["kelompok_piket"]):
                    raise DomainError("SNAPSHOT", "Petugas baseline melanggar ketersediaan atau kelompok.")
        elif any(row.tanggal != self.week.sunday for row in snapshot.assignments) or (
            len({row.santri_id for row in snapshot.assignments}) != len(snapshot.assignments)
        ):
            raise DomainError("SNAPSHOT", "Penugasan Roan harus unik dan berada pada hari Minggu.")

    @property
    def snapshot(self):
        return self._snapshot

    @property
    def original_snapshot(self):
        return self._original

    @property
    def leaves(self):
        return tuple(self._leaves.values())

    @property
    def ledger(self):
        return Ledger(self._ledger.records)

    @property
    def cross_approvals(self):
        return tuple(self._cross.values())

    @property
    def catalog_approvals(self):
        return tuple(self._catalog.values())

    @property
    def scope_approvals(self):
        return tuple(self._scope.values())

    def get_schedule_revision_history(self):
        return (self._original, *self._revisions)

    def get_lock_history(self):
        return tuple(self._lock_audit)

    def _active_leaves(self):
        return tuple(item for item in self.leaves if item.status_izin == APPROVED)

    def _confirmed_ids(self):
        return {row["assignment_id"] for row in self._ledger.records
                if row["semester_id"] == self.week.semester and row["minggu"] == self.week.number
                and row["jenis_piket"] == self.snapshot.jenis_piket
                and row["status_konfirmasi_pengurus"] == "DIKONFIRMASI"}

    def _frozen(self, at):
        return self._locks | self._executing | self._confirmed_ids() | {
            row.assignment_id for row in self.snapshot.assignments if row.starts <= at
        }

    def _in_context(self, assignment_id):
        item = self.snapshot.by_id().get(assignment_id)
        if item is None:
            raise DomainError("ASSIGNMENT_TIDAK_ADA", "Posisi tidak terdaftar pada revisi aktif.")
        return item

    def _get_leave(self, izin_id):
        if izin_id not in self._leaves:
            raise DomainError("IZIN_TIDAK_ADA", "ID izin tidak ditemukan.")
        return self._leaves[izin_id]

    def _advance(self):
        self._epoch += 1

    def _decision(self, actor, at, status, reason):
        if not actor.actor_id or not reason.strip():
            raise DomainError("KEPUTUSAN", "Identitas aktor dan alasan keputusan wajib.")
        return Decision(actor.actor_id, wib(at), status, reason.strip())

    def _roan_start(self):
        return min((row.starts for row in self.snapshot.assignments),
                   default=datetime.combine(self.week.sunday, time(7), WIB))

    def validate_leave_request(self, request, actor):
        when = wib(request.waktu_pengajuan)
        if actor.role == "PENGURUS":
            actor.admin()
        elif actor.role != "SANTRI" or actor.actor_id != request.santri_id:
            raise DomainError("TIDAK_BERWENANG", "Santri hanya mengajukan izin sendiri.")
        if (request.semester_id, request.minggu, request.jenis_piket) != (
            self.week.semester,self.week.number,self.snapshot.jenis_piket
        ) or request.santri_id not in self.week.people:
            raise DomainError("KONTEKS", "Izin harus untuk santri, semester, dan minggu aktif.")
        if not request.izin_id.strip() or not request.alasan.strip():
            raise DomainError("INPUT", "ID dan alasan izin wajib.")
        if request.izin_id in self._leaves or any(
            item.request.santri_id == request.santri_id and item.request.assignment_id == request.assignment_id
            and item.request.tanggal_piket == request.tanggal_piket and item.status_izin in {PENDING, APPROVED}
            for item in self.leaves
        ):
            raise DomainError("IZIN_DUPLIKAT", "Izin aktif sudah ada untuk penugasan/peserta ini.")
        if request.assignment_id:
            if self.snapshot.status == "DRAF" or when < self.snapshot.published_at:
                raise DomainError("WAKTU_PENGAJUAN", "Izin posisi memerlukan publikasi yang sudah terbit.")
            row = self._in_context(request.assignment_id)
            if row.santri_id != request.santri_id or row.tanggal != request.tanggal_piket:
                raise DomainError("KEPEMILIKAN", "Posisi atau tanggal bukan milik pemohon.")
            if request.assignment_id in self._confirmed_ids():
                raise DomainError("SUDAH_DIKONFIRMASI", "Izin tidak dapat mengubah pelaksanaan terkonfirmasi.")
            if when >= row.starts:
                raise DomainError("WAKTU_PENGAJUAN", "Pengajuan posisi harus sebelum tugas dimulai.")
        elif not (request.jenis_piket == ROAN and self.snapshot.status == "DRAF"
                  and request.tanggal_piket == self.week.sunday and request.santri_id in self.week.participants
                  and when < self._roan_start()):
            raise DomainError("ASSIGNMENT_WAJIB", "ID hanya boleh kosong untuk izin Roan sebelum publikasi.")
        return request.jenis_piket == REGULAR and when > deadline(request.tanggal_piket)

    def submit_leave_request(self, request, actor):
        late = self.validate_leave_request(request, actor)
        item = Leave(replace(request, waktu_pengajuan=wib(request.waktu_pengajuan)), late)
        self._leaves[request.izin_id] = item
        self._advance()
        return item

    def _transition(self, izin_id, status, actor, at, reason, *, handle_late=False):
        item = self._get_leave(izin_id)
        at = wib(at)
        own_pending_cancel = (status == CANCELLED and item.status_izin == PENDING
                              and actor.role == "SANTRI" and actor.actor_id == item.request.santri_id)
        if not own_pending_cancel:
            actor.admin()
        latest = item.decisions[-1].decided_at if item.decisions else item.request.waktu_pengajuan
        allowed = item.status_izin == PENDING or (status == CANCELLED and item.status_izin == APPROVED
                  and izin_id not in self._applied_leaves)
        if not allowed or at < latest:
            raise DomainError("TRANSISI_IZIN", "Status sudah final, telah diterapkan, atau waktu keputusan tidak berurutan.")
        if item.request.assignment_id:
            row = self._in_context(item.request.assignment_id)
            if status in {APPROVED, CANCELLED} and (row.assignment_id in self._confirmed_ids()
                    or row.santri_id != item.request.santri_id or at >= row.starts):
                raise DomainError("TRANSISI_IZIN", "Posisi telah berubah, berjalan, atau selesai.")
        elif status in {APPROVED, CANCELLED} and (self.snapshot.status != "DRAF" or at >= self._roan_start()):
            raise DomainError("TRANSISI_IZIN", "Keputusan prapublikasi memerlukan draf Roan sebelum hari tugas.")
        decision = self._decision(actor, at, status, reason)
        updated = replace(item, status_izin=status, decisions=(*item.decisions, decision),
                          tangani_terlambat=bool(handle_late and item.terlambat and status == APPROVED))
        self._leaves[izin_id] = updated
        self._advance()
        return updated

    def approve_leave_request(self, izin_id, actor, at, reason, *, handle_late=False):
        return self._transition(izin_id, APPROVED, actor, at, reason, handle_late=handle_late)

    def reject_leave_request(self, izin_id, actor, at, reason):
        return self._transition(izin_id, REJECTED, actor, at, reason)

    def cancel_leave_request(self, izin_id, actor, at, reason):
        return self._transition(izin_id, CANCELLED, actor, at, reason)

    def authorize_late_handling(self, izin_id, actor, at, reason):
        actor.admin()
        item = self._get_leave(izin_id)
        if not item.terlambat or item.status_izin != APPROVED or item.tangani_terlambat:
            raise DomainError("IZIN_TERLAMBAT", "Izin harus terlambat, disetujui, dan belum ditangani.")
        row = self._in_context(item.request.assignment_id)
        decision = self._decision(actor, at, "TANGANI_TERLAMBAT", reason)
        if decision.decided_at < item.decisions[-1].decided_at or row.assignment_id in self._frozen(decision.decided_at):
            raise DomainError("WAKTU_KEPUTUSAN", "Keputusan tidak berurutan atau tugas telah dikunci.")
        item = replace(item, tangani_terlambat=True, decisions=(*item.decisions, decision))
        self._leaves[izin_id] = item
        self._advance()
        return item

    def set_lock(self, assignment_id, actor, at, reason, *, locked=True, executing=False):
        actor.admin()
        self._in_context(assignment_id)
        if assignment_id in self._confirmed_ids():
            raise DomainError("SUDAH_DIKONFIRMASI", "Pelaksanaan terkonfirmasi selalu terkunci.")
        decision = self._decision(actor, at, "KUNCI" if locked else "BUKA_KUNCI", reason)
        target = self._executing if executing else self._locks
        (target.add if locked else target.discard)(assignment_id)
        self._lock_audit.append((assignment_id, executing, decision))
        self._advance()
        return decision

    def approve_broader_repair(self, approval_id, assignment_ids, actor, at, reason):
        actor.admin()
        assignments = frozenset(assignment_ids)
        decision = self._decision(actor, at, APPROVED, reason)
        if (not approval_id or approval_id in self._scope or not assignments
                or decision.decided_at < self.snapshot.published_at
                or not assignments <= self.snapshot.by_id().keys() or assignments & self._frozen(decision.decided_at)):
            raise DomainError("CAKUPAN", "Cakupan harus eksplisit, hanya mencakup posisi masa depan, dan ID unik.")
        approval = ScopeApproval(approval_id, self.snapshot.revision_id, assignments, decision)
        self._scope[approval_id] = approval
        self._advance()
        return approval

    def _scope_ids(self, scope_id, at):
        if scope_id is None:
            return frozenset()
        scope = self._scope.get(scope_id)
        if not scope or scope.revision_id != self.snapshot.revision_id or scope.decision.decided_at > at:
            raise DomainError("CAKUPAN_TIDAK_SAH", "Perbaikan lebih luas memerlukan keputusan untuk revisi ini.")
        return scope.assignment_ids

    def _permits(self, at):
        scoped = {}
        for approval in self._cross.values():
            leave = self._leaves.get(approval.izin_id)
            if (approval.decision.decided_at <= at and approval.revision_id == self.snapshot.revision_id
                    and leave and leave.status_izin == APPROVED):
                scoped[approval.assignment_id,approval.santri_pengganti] = approval
        return scoped

    def _regular_context(self, at, scope_id=None, *, analytical_full=False):
        if self.snapshot.jenis_piket != REGULAR:
            raise DomainError("JENIS_JADWAL", "Layanan ini memerlukan jadwal reguler.")
        current = self.snapshot.by_id()
        active = [leave for leave in self._active_leaves() if leave.decisions[-1].decided_at <= at]
        affected = {item.request.assignment_id for item in active if
                    item.request.assignment_id in current and
                    current[item.request.assignment_id].santri_id == item.request.santri_id}
        hold = {item.request.assignment_id for item in active if item.terlambat and not item.tangani_terlambat}
        frozen = self._frozen(at)
        blocked = affected & (hold | frozen)
        extra = self._scope_ids(scope_id, at)
        if analytical_full:
            extra = current.keys() - frozen
        mutable = (affected | extra) - frozen - hold
        return active, affected, blocked, mutable

    def find_replacement_candidates(self, assignment_id, at, *, scope_id=None):
        at = wib(at)
        active, affected, _, mutable = self._regular_context(at,scope_id)
        if assignment_id not in mutable:
            raise DomainError("BUKAN_TARGET_MUTABEL", "Posisi masih menunggu izin atau terkunci.")
        problem = regular.RegularRepair(self.week, self.snapshot, self._ledger.state(self.week, True),
                                        mutable,affected,active,self._permits(at))
        return tuple(row for row in problem.info if row.assignment_id == assignment_id)

    def propose_cross_slot_approval(self, izin_id, at):
        """Bentuk draf persetujuan tanpa mengubah eligibilitas atau jadwal."""
        leave = self._get_leave(izin_id)
        key = leave.request.assignment_id
        if leave.status_izin != APPROVED or key is None:
            raise DomainError("PERSETUJUAN_LINTAS_SLOT", "Draf memerlukan posisi reguler dengan izin disetujui.")
        target = self._in_context(key)
        candidates = self.find_replacement_candidates(key, at)
        return tuple(CrossSlotProposal(izin_id, key, row.santri_id, self.week.semester, self.week.number,
                                       target.tanggal, self.snapshot.revision_id)
                     for row in candidates if row.status == "BUTUH_PERSETUJUAN")

    def approve_cross_slot_replacement(self, approval_id, izin_id, replacement, actor, at, reason):
        actor.admin()
        at = wib(at)
        leave = self._get_leave(izin_id)
        if (not approval_id or approval_id in self._cross or leave.status_izin != APPROVED
                or (leave.terlambat and not leave.tangani_terlambat) or at < leave.decisions[-1].decided_at
                or not leave.request.assignment_id):
            raise DomainError("PERSETUJUAN_LINTAS_SLOT", "Persetujuan harus menunjuk izin yang dapat ditangani.")
        target = self._in_context(leave.request.assignment_id)
        candidate = next((row for row in self.find_replacement_candidates(target.assignment_id, at)
                          if row.santri_id == replacement and row.status == "BUTUH_PERSETUJUAN"),None)
        if candidate is None:
            raise DomainError("PENGGANTI_TIDAK_ELIGIBEL", "Kandidat bukan calon lintas slot yang tersedia.")
        approval = Approval(approval_id, izin_id, target.assignment_id, replacement, self.week.semester,
                            self.week.number, target.tanggal, self.snapshot.revision_id,
                            self._decision(actor,at,APPROVED,reason))
        self._cross[approval_id] = approval
        self._advance()
        return approval

    def _remember(self, preview, at, *, can_apply=True):
        record = replace(preview, preview_id=uuid4().hex, created_at=at)
        self._previews[record.preview_id] = (record, self._epoch, can_apply)
        return record

    def preview_regular_repair(self, at, method="exact", *, config=GAConfig(), scope_id=None,
                               weights=None, enumeration_limit=20000, analytical_full=False):
        at = wib(at)
        if at < self.snapshot.published_at:
            raise DomainError("WAKTU", "Pratinjau harus setelah jadwal terbit.")
        if method not in regular.METHODS or (method == "regenerate" and not analytical_full):
            raise DomainError("METODE", "Regenerasi hanya untuk eksperimen cakupan luas.")
        active, affected, blocked, mutable = self._regular_context(at,scope_id,analytical_full=analytical_full)
        if blocked:
            unresolved = tuple(Unresolved(key,self._in_context(key).key,
                                          self.week.demand[self._in_context(key).key]["kebutuhan_petugas"],0,1,
                                          "TERKUNCI_ATAU_IZIN_TERLAMBAT",("KEPUTUSAN_MANUAL_PENGURUS",))
                               for key in sorted(blocked))
            return self._remember(Preview(method,NEEDS_DECISION,self.snapshot.revision_id,tuple(sorted(mutable)),
                                          unresolved=unresolved),at, can_apply=False)
        problem = regular.RegularRepair(self.week,self.snapshot,self._ledger.state(self.week,True),
                                        mutable,affected,active,self._permits(at),weights)
        policy = "REGENERASI_ANALITIS" if analytical_full else "CAKUPAN_DISETUJUI" if scope_id else "TERBATAS"
        preview = problem.solve(method,config,enumeration_limit=enumeration_limit,policy=policy)
        if scope_id:
            preview = replace(preview, approvals=(*preview.approvals,scope_id))
        return self._remember(preview,at,can_apply=not analytical_full)

    def approve_roan_catalog(self, decision_id, tasks, merges, actor, at, reason):
        actor.admin()
        decision = self._decision(actor,at,APPROVED,reason)
        if (self.snapshot.jenis_piket != ROAN or not decision_id or decision_id in self._catalog
                or decision.decided_at < self.snapshot.published_at or decision.decided_at >= self._roan_start()):
            raise DomainError("KATALOG", "ID keputusan katalog atau waktu tidak sah.")
        tasks = tuple(tasks)
        incoming = {task.tugas_id: task for task in tasks}
        previous = {task.tugas_id for task in self.snapshot.tasks}
        if (len(tasks) != len(incoming) or not previous <= incoming.keys() or any(
            not task.tugas_id or not task.lokasi or not task.kategori or task.bobot <= 0
            or task.status not in {"AKTIF","NONAKTIF","DIGABUNG"} or type(task.kapasitas) is not int
            or task.kapasitas < 0 or (task.status == "AKTIF") != (task.kapasitas > 0) for task in tasks
        ) or set(merges) != {task.tugas_id for task in tasks if task.status == "DIGABUNG"} or any(
            origin not in previous or destination not in incoming or incoming[destination].status != "AKTIF"
            for origin,destination in merges.items()
        )):
            raise DomainError("KATALOG", "Katalog/merge harus eksplisit dengan sumber nonaktif dan tujuan aktif.")
        approved = CatalogApproval(decision_id,self.snapshot.revision_id,
                                   tuple(replace(task, approval=decision_id) for task in tasks),
                                   tuple(sorted(merges.items())),actor.actor_id,decision.decided_at,decision.reason)
        self._catalog[decision_id] = approved
        self._advance()
        return approved

    def preview_roan_repair(self, at, method="exact", *, config=GAConfig(), operators=Operators("cycle","adaptive","mixed"),
                            catalog_id=None,scope_id=None, weights=None, analytical_full=False):
        from collections import Counter

        at = wib(at)
        if self.snapshot.jenis_piket != ROAN or method not in roan.METHODS or at < self.snapshot.published_at:
            raise DomainError("JENIS_JADWAL", "Pratinjau Roan memerlukan jadwal/metode dan waktu yang sah.")
        draft = self.snapshot.status == "DRAF"
        if method == "regenerate" and not analytical_full:
            raise DomainError("METODE", "Regenerasi hanya boleh untuk eksperimen cakupan luas.")
        active = [item for item in self._active_leaves() if item.decisions[-1].decided_at <= at]
        absent = {item.request.santri_id for item in active}
        participants = set(self.week.participants) - absent
        decision = self._catalog.get(catalog_id) if catalog_id else None
        if catalog_id and (not decision or decision.base_revision != self.snapshot.revision_id or decision.decided_at > at):
            raise DomainError("KATALOG_TIDAK_DISETUJUI", "Keputusan katalog belum berlaku pada revisi ini.")
        if absent and not decision:
            raise DomainError("KATALOG_TIDAK_DISETUJUI", "Perubahan peserta memerlukan keputusan katalog pengurus.")
        if draft and at >= self._roan_start():
            raise DomainError("WAKTU", "Publikasi draf Roan harus sebelum hari tugas.")
        tasks = decision.tasks if decision else self.snapshot.tasks
        merges = decision.merges if decision else ()
        size = sum(task.kapasitas for task in tasks)
        base = dict(method=method,base_revision=self.snapshot.revision_id,mutable_ids=())
        if size != len(participants):
            issue = Unresolved("KATALOG","ROAN",len(participants),size,abs(len(participants)-size),
                               "KAPASITAS_ROAN_TIDAK_COCOK",("TINJAU_KATALOG_PENGURUS",))
            return self._remember(Preview(status=INFEASIBLE,unresolved=(issue,),**base),at,can_apply=False)
        locked = self._frozen(at)
        old_tasks = {task.tugas_id: task for task in self.snapshot.tasks}
        new_tasks = {task.tugas_id: task for task in tasks}
        counts = Counter(row.key for row in self.snapshot.assignments if row.santri_id in participants)
        affected_groups = {key for key,item in new_tasks.items()
                           if item.kapasitas != counts[key] or key not in old_tasks
                           or item.kategori != old_tasks[key].kategori or item.lokasi != old_tasks[key].lokasi}
        affected_groups |= {row.key for row in self.snapshot.assignments if row.santri_id not in participants}
        scope = self._scope_ids(scope_id,at)
        mutable = {row.assignment_id for row in self.snapshot.assignments if row.key in affected_groups} | scope
        if analytical_full:
            mutable = self.snapshot.by_id().keys() - locked
        mutable -= locked
        frozen = self.snapshot.by_id().keys() - mutable
        by_task_frozen = Counter(row.key for row in self.snapshot.assignments if row.assignment_id in frozen)
        restriction = self.week.config.get("roan_eligibility",{})
        for row in self.snapshot.assignments:
            if row.assignment_id not in frozen:
                continue
            task = new_tasks.get(row.key)
            allowed = restriction.get(row.key)
            if (row.santri_id not in participants or not task or task.status != "AKTIF"
                    or by_task_frozen[row.key] > task.kapasitas or row.posisi > task.kapasitas
                    or (task.lokasi,task.kategori,task.bobot) != (
                        old_tasks[row.key].lokasi,old_tasks[row.key].kategori,old_tasks[row.key].bobot)
                    or (allowed is not None and self.week.people[row.santri_id]["kompleks"] not in allowed)):
                issue = Unresolved(row.assignment_id,row.key,1,0,1,"TUGAS_ROAN_BEKU_TIDAK_KOMPATIBEL",
                                   ("TINJAU_KUNCI_DAN_KATALOG",))
                return self._remember(Preview(status=INFEASIBLE,unresolved=(issue,),**base),at,can_apply=False)
        policy = "PRAJADWAL" if draft else "REGENERASI_ANALITIS" if analytical_full else (
                 "CAKUPAN_DISETUJUI" if scope_id else "TERBATAS")
        if draft:
            method, weights = "ga", {"B":.40,"R":.25,"C":.25,"K":.10,"D":0.}
        try:
            problem = roan.RoanRepair(self.week,self.snapshot,self._ledger.state(self.week,True),tasks,participants,
                                      merges,frozen,mutable,weights)
            preview = roan.solve_roan(problem,method,config,operators,policy)
        except InfeasibleProblem as error:
            issue = Unresolved("MATCHING","ROAN",len(participants),0,1,"KECOCOKAN_ROAN",("TINJAU_CAKUPAN",))
            preview = Preview(status=INFEASIBLE,unresolved=(issue,),explanation=str(error),**base)
        approvals = tuple(key for key in (catalog_id,scope_id) if key)
        return self._remember(replace(preview,approvals=approvals),at,can_apply=not analytical_full)

    def apply_schedule_revision(self, preview_id, actor, at, reason):
        actor.admin()
        content = self._previews.get(preview_id)
        decision = self._decision(actor,at,"TERBIT",reason)
        if content is None:
            raise DomainError("PREVIEW_TIDAK_ADA", "Pratinjau tidak ditemukan atau telah dibatalkan.")
        preview, epoch, can_apply = content
        if epoch != self._epoch or preview.base_revision != self.snapshot.revision_id:
            raise DomainError("PREVIEW_KADALUWARSA", "Konteks berubah. Buat pratinjau baru.")
        if not can_apply or preview.status != FEASIBLE or decision.decided_at < preview.created_at:
            raise DomainError("PREVIEW_TIDAK_DAPAT_DITERAPKAN", "Hanya usulan layak yang sah dapat diterbitkan.")
        changes = diff(self.snapshot,preview.assignments)
        if (any(change.assignment_id in self._frozen(decision.decided_at) for change in changes)
                or any(row.starts <= decision.decided_at for row in preview.assignments
                       if row.assignment_id in {change.assignment_id for change in changes})):
            raise DomainError("TERKUNCI", "Posisi yang berubah sudah dimulai atau dikunci.")
        proposed_tasks = preview.tasks or self.snapshot.tasks
        if not changes and proposed_tasks == self.snapshot.tasks and self.snapshot.status != "DRAF":
            raise DomainError("TANPA_PERUBAHAN", "Tidak ada perubahan yang perlu diterbitkan.")
        version = len(self._revisions)+2
        updated = replace(self.snapshot,revision_id=f"{self.snapshot.schedule_id}:v{version}",
                          previous_revision_id=self.snapshot.revision_id,assignments=preview.assignments,
                          published_at=decision.decided_at,status="TERBIT" if self.snapshot.status=="DRAF" else "REVISI",
                          tasks=proposed_tasks)
        revision = Revision(updated,changes,decision,preview.approvals,preview_id)
        changed_ids = {ch.assignment_id for ch in changes}
        self._applied_leaves.update(item.request.izin_id for item in self._active_leaves()
                                   if item.request.assignment_id in changed_ids or item.request.assignment_id is None)
        self._snapshot = updated
        self._revisions.append(revision)
        self._advance()
        return revision

    def cancel_pending_revision(self, preview_id, actor):
        actor.admin()
        if preview_id not in self._previews:
            raise DomainError("PREVIEW_TIDAK_ADA", "Pratinjau tidak ditemukan.")
        del self._previews[preview_id]

    def confirm_actual_execution(self, assignment_id, actual_worker, status, actor, at, *, original_missed=False):
        from .execution import confirm

        result = confirm(self,assignment_id,actual_worker,status,actor,at,original_missed)
        self._execution_audit.append(result.copy())
        self._advance()
        return result

    def get_execution_history(self):
        return tuple(item.copy() for item in self._execution_audit)

    def update_student_state(self):
        return self._ledger.state(self.week,True)
