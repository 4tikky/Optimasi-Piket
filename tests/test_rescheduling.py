"""Regresi domain, operator, kapasitas, revisi, dan pelaksanaan Phase 5."""

from dataclasses import FrozenInstanceError, replace
from datetime import timedelta, timezone
from itertools import product
from random import Random

import numpy as np
import pytest

from piketopt.config import GAConfig
from piketopt.data_loader import load_dataset
from piketopt.experiments.operators import Operators
from piketopt.history import Ledger
from piketopt.rescheduling import Actor, DomainError, LeaveInput
from piketopt.rescheduling.execution import generate_roan_from_actual_regular_history
from piketopt.rescheduling.fixtures import ADMIN, case_regular, fixture_roan, leave_for, overlapping, regular_service
from piketopt.rescheduling.models import APPROVED, FEASIBLE, INFEASIBLE, NEEDS_APPROVAL, NEEDS_DECISION, PENDING, deadline
from piketopt.rescheduling.regular import RegularRepair, disruption
from piketopt.rescheduling.roan import RoanRepair

SMALL = GAConfig(population_size=8, generations=4, elite_size=1)
OPS = Operators("cycle", "adaptive", "mixed")


def on_time_fixture():
    _, s = regular_service("c_reguler_ringan")
    target = next(row for row in s.snapshot.assignments if row.tanggal > s.week.monday)
    return s, target, deadline(target.tanggal)


def request_for(s, target, at, identifier="TEST"):
    return LeaveInput(identifier, target.santri_id, s.week.semester, s.week.number,
                      target.assignment_id, target.tanggal, "REGULER", at, "Fixture tes")


@pytest.mark.parametrize(("seconds","late"), [(-1,False),(0,False),(1,True)])
def test_inclusive_deadline_and_offset(seconds,late):
    s,row,at=on_time_fixture()
    utc=(at+timedelta(seconds=seconds)).astimezone(timezone.utc)
    leave=s.submit_leave_request(request_for(s,row,utc),Actor(row.santri_id,"SANTRI"))
    assert leave.terlambat is late and leave.status_izin==PENDING
    assert leave.request.waktu_pengajuan.hour in (15,16)
    assert not s.update_student_state()[row.santri_id].priority


def test_ownership_duplicate_and_timezone():
    s,row,at=on_time_fixture()
    actor=Actor(row.santri_id,"SANTRI")
    with pytest.raises(DomainError,match="KEPEMILIKAN"):
        s.submit_leave_request(replace(request_for(s,row,at),santri_id="S999") if "S999" in s.week.people else
                               replace(request_for(s,row,at),santri_id=next(p for p in s.week.people if p!=row.santri_id)),ADMIN)
    with pytest.raises(DomainError,match="TIMESTAMP"):
        s.submit_leave_request(request_for(s,row,at.replace(tzinfo=None)),actor)
    s.submit_leave_request(request_for(s,row,at),actor)
    with pytest.raises(DomainError,match="IZIN_DUPLIKAT"):
        s.submit_leave_request(request_for(s,row,at,"SECOND"),actor)


def test_admin_decisions_and_cancellation():
    s,row,at=on_time_fixture()
    actor=Actor(row.santri_id,"SANTRI")
    req=s.submit_leave_request(request_for(s,row,at),actor)
    with pytest.raises(DomainError,match="TIDAK_BERWENANG"):
        s.approve_leave_request(req.request.izin_id,actor,at,"Tidak berwenang")
    rejected=s.reject_leave_request("TEST",ADMIN,at,"Bukti tidak lengkap.")
    assert rejected.status_izin=="DITOLAK" and rejected.decisions[-1].actor_id==ADMIN.actor_id
    with pytest.raises(DomainError,match="TRANSISI_IZIN"):
        s.approve_leave_request("TEST",ADMIN,at,"Final.")
    s.submit_leave_request(request_for(s,row,at,"NEW"),actor)
    assert s.cancel_leave_request("NEW",actor,at,"Tidak jadi.").status_izin=="DIBATALKAN"
    s.submit_leave_request(request_for(s,row,at,"ADMIN"),actor)
    assert s.approve_leave_request("ADMIN",ADMIN,at,"Sah.").status_izin==APPROVED
    with pytest.raises(DomainError,match="TIDAK_BERWENANG"):
        s.cancel_leave_request("ADMIN",actor,at,"Tidak boleh.")
    assert len(s.cancel_leave_request("ADMIN",ADMIN,at,"Sebelum revisi.").decisions)==2


def test_late_approval_requires_manual_handling_and_never_auto_miss():
    _,s,at,_=case_regular("S7")
    leave=s.leaves[0]
    assert leave.terlambat and not leave.tangani_terlambat
    assert s.preview_regular_repair(at).status==NEEDS_DECISION
    assert not s.update_student_state()[leave.request.santri_id].priority
    s.authorize_late_handling(leave.request.izin_id,ADMIN,at,"Keputusan darurat eksplisit.")
    assert s.preview_regular_repair(at,"local").status==FEASIBLE


def test_completed_and_executing_positions_protected():
    s,row,at=on_time_fixture()
    s.confirm_actual_execution(row.assignment_id,row.santri_id,"SELESAI",ADMIN,row.starts)
    with pytest.raises(DomainError,match="SUDAH_DIKONFIRMASI"):
        s.submit_leave_request(request_for(s,row,at),Actor(row.santri_id,"SANTRI"))
    _,fresh,check,_=case_regular("S1")
    key=fresh.leaves[0].request.assignment_id
    fresh.set_lock(key,ADMIN,check,"Pekerjaan dikunci.",executing=True)
    assert fresh.preview_regular_repair(check).status==NEEDS_DECISION
    assert fresh.get_lock_history()[0][0]==key


def test_local_candidates_audit_reasons_and_fairness_rank():
    _,s,at,_=case_regular("S1")
    position=s.leaves[0].request.assignment_id
    home=s.snapshot.by_id()[position]
    rows=s.find_replacement_candidates(position,at)
    reasons={reason for row in rows for reason in row.reasons}
    assert {"TIDAK_HADIR_ATAU_TIDAK_TERSEDIA","KELOMPOK_BERBEDA","BENTROK_JADWAL_BEKU","IZIN_DI_WAKTU_YANG_SAMA"}<=reasons
    assert rows[0].status=="ELIGIBEL" and s.week.commitments[rows[0].santri_id]==home.key
    assert s.preview_regular_repair(at,"local").assignments!=s.snapshot.assignments


def test_actual_completed_weekly_work_penalizes_ranking_without_hard_ban():
    _,s,at,_=case_regular("S1")
    key=s.leaves[0].request.assignment_id
    snapshot=s.snapshot
    _,affected,_,mutable=s._regular_context(at)
    first=next(row for row in s.find_replacement_candidates(key,at) if row.status=="ELIGIBEL")
    state=s.update_student_state()
    state[first.santri_id]=replace(state[first.santri_id],current_regular=1)
    problem=RegularRepair(s.week,snapshot,state,mutable,affected,s.leaves,{})
    candidate=next(row for row in problem.info if row.santri_id==first.santri_id)
    assert candidate.rank[1]==1 and candidate.status=="ELIGIBEL"


def test_cross_approval_specific_and_binding():
    _,blocked,at,_=case_regular("S4")
    preview=blocked.preview_regular_repair(at)
    assert preview.status==NEEDS_APPROVAL and not preview.assignments
    key=preview.unresolved[0].assignment_id
    potential=next(row for row in blocked.find_replacement_candidates(key,at) if row.status==NEEDS_APPROVAL)
    leave=next(item for item in blocked.leaves if item.request.assignment_id==key)
    proposals = blocked.propose_cross_slot_approval(leave.request.izin_id, at)
    assert any(draft.assignment_id == key and draft.santri_pengganti == potential.santri_id for draft in proposals)
    assert blocked.cross_approvals == () and blocked.preview_regular_repair(at).status == NEEDS_APPROVAL
    with pytest.raises(DomainError,match="TIDAK_BERWENANG"):
        blocked.approve_cross_slot_replacement("CROSS",leave.request.izin_id,potential.santri_id,
                                              Actor(potential.santri_id,"SANTRI"),at,"Tanpa pengurus.")
    approval=blocked.approve_cross_slot_replacement("CROSS",leave.request.izin_id,potential.santri_id,ADMIN,at,"Sah.")
    assert approval.assignment_id==key and approval.tanggal_piket==leave.request.tanggal_piket
    assert blocked.preview_regular_repair(at).status==FEASIBLE


def test_revision_is_immutable_and_preserves_unaffected():
    _,s,at,_=case_regular("S1")
    initial=s.snapshot
    p=s.preview_regular_repair(at,"local")
    assert s.snapshot is initial and len(s.get_schedule_revision_history())==1
    revision=s.apply_schedule_revision(p.preview_id,ADMIN,at,"Setujui.")
    assert revision.snapshot.previous_revision_id==initial.revision_id
    assert len(revision.changed)==1 and len(s.get_schedule_revision_history())==2
    changed=revision.changed[0].assignment_id
    assert all(s.snapshot.by_id()[k]==row for k,row in initial.by_id().items() if k!=changed)
    with pytest.raises(FrozenInstanceError):
        initial.assignments[0].santri_id="X"
    with pytest.raises(DomainError,match="TRANSISI_IZIN"):
        s.cancel_leave_request(s.leaves[0].request.izin_id,ADMIN,at,"Sudah diterapkan.")


def test_stale_broad_and_preview_cancellation():
    _,s,at,_=case_regular("S1")
    existing=s.preview_regular_repair(at)
    extra=next(row for row in s.snapshot.assignments if row.starts>at and row.assignment_id not in existing.mutable_ids)
    with pytest.raises(DomainError,match="CAKUPAN_TIDAK_SAH"):
        s.preview_regular_repair(at,scope_id="FORGED")
    s.approve_broader_repair("AUTH",[extra.assignment_id],ADMIN,at,"Satu posisi.")
    with pytest.raises(DomainError,match="KADALUWARSA"):
        s.apply_schedule_revision(existing.preview_id,ADMIN,at,"Ditolak.")
    p=s.preview_regular_repair(at,"exact",scope_id="AUTH")
    assert extra.assignment_id in p.mutable_ids and "AUTH" in p.approvals
    s.cancel_pending_revision(p.preview_id,ADMIN)
    with pytest.raises(DomainError,match="TIDAK_ADA"):
        s.apply_schedule_revision(p.preview_id,ADMIN,at,"Sudah dibatalkan.")
    analytical=s.preview_regular_repair(at,analytical_full=True,enumeration_limit=1)
    with pytest.raises(DomainError,match="TIDAK_DAPAT_DITERAPKAN"):
        s.apply_schedule_revision(analytical.preview_id,ADMIN,at,"Analitis.")


def test_worker_permutation_does_not_count_as_disruption():
    _,s,_,_=case_regular("S1")
    before=s.snapshot.assignments
    a=before[0]
    b=next(row for row in before[1:] if row.key==a.key)
    after=tuple(replace(row,santri_id=b.santri_id) if row==a else replace(row,santri_id=a.santri_id)
                if row==b else row for row in before)
    result=disruption(before,after,set(),{a.assignment_id,b.assignment_id})
    assert result.changed==result.avoidable==0 and result.preservation_rate==1


def test_overlap_exact_ga_and_exhaustive_equivalence():
    _,s,at=overlapping()
    greedy=s.preview_regular_repair(at,"greedy")
    exact=s.preview_regular_repair(at,"exact")
    ga=s.preview_regular_repair(at,"ga",config=SMALL)
    assert greedy.status=="PENCARIAN_GAGAL" and exact.status==ga.status==FEASIBLE
    assert exact.fitness==pytest.approx(ga.fitness)
    assert exact.disruption.mandatory==2 and exact.disruption.avoidable==0
    active,affected,_,mutable=s._regular_context(at)
    p=RegularRepair(s.week,s.snapshot,s.update_student_state(),mutable,affected,active,s._permits(at))
    p.attach_evaluator()
    brute=min(p.evaluate(ch) for ch in product(*p.pools) if not p.validate(ch))
    assert brute==pytest.approx(exact.exact_fitness)
    rng=Random(42)
    candidates=p.initialize_population(rng,6)
    for a,b in zip(candidates,candidates[1:]):
        mutated=p.mutate(p.crossover(a,b,rng),rng)
        valid=p.repair(mutated,rng) if p.validate(mutated) else mutated
        assert not p.validate(valid)
        assert all(row==s.snapshot.by_id()[row.assignment_id] for row in p.decode(valid)
                   if row.assignment_id in p.frozen)


def test_missing_candidates_and_matching_limit():
    _,s,at,_=case_regular("S3")
    preview=s.preview_regular_repair(at)
    assert preview.status==INFEASIBLE and preview.unresolved[0].missing_positions==1
    assert not preview.assignments
    _,s,at=overlapping()
    limited=s.preview_regular_repair(at,enumeration_limit=1)
    assert limited.status==FEASIBLE and limited.exact_fitness is None


@pytest.mark.parametrize(("case","count"),[("S9",95),("S10",88)])
def test_roan_prepublish_and_catalog(case,count):
    s,at,catalog=fixture_roan(case)
    with pytest.raises(DomainError,match="KATALOG_TIDAK_DISETUJUI"):
        s.preview_roan_repair(at,config=SMALL)
    preview=s.preview_roan_repair(at,catalog_id=catalog,config=SMALL)
    removed={item.request.santri_id for item in s.leaves}
    active={task.tugas_id:task.kapasitas for task in preview.tasks if task.status=="AKTIF"}
    assert preview.status==FEASIBLE and len(preview.assignments)==count
    assert removed.isdisjoint({row.santri_id for row in preview.assignments})
    assert all(row.key in active for row in preview.assignments)
    assert sum(active.values())==count
    assert s.apply_schedule_revision(preview.preview_id,ADMIN,at,"Draf diterbitkan.").snapshot.status=="TERBIT"


def test_roan_postpublish_preserves_unaffected_exact_and_ga():
    s,at,catalog=fixture_roan("S11")
    original=s.snapshot
    exact=s.preview_roan_repair(at,catalog_id=catalog)
    ga=s.preview_roan_repair(at,"ga",catalog_id=catalog,config=SMALL,operators=OPS)
    assert exact.status==ga.status==FEASIBLE and exact.fitness <= ga.fitness+1e-12
    assert exact.disruption.changed==exact.disruption.mandatory+exact.disruption.avoidable
    assert exact.disruption.migrations>0 and exact.disruption.mandatory>=3
    revised=s.apply_schedule_revision(exact.preview_id,ADMIN,at,"Terapkan.").snapshot
    assert all(revised.by_id()[r.assignment_id]==r for r in original.assignments if r.assignment_id not in exact.mutable_ids)
    assert {r.assignment_id for r in revised.assignments} <= set(original.by_id())


def test_roan_exact_cost_equivalence_and_capacity_mismatch():
    s,at,catalog=fixture_roan("S11")
    p=s.preview_roan_repair(at,catalog_id=catalog)
    decision=s.catalog_approvals[0]
    roster=set(s.week.participants)-{item.request.santri_id for item in s.leaves}
    frozen=s.snapshot.by_id().keys()-set(p.mutable_ids)
    problem=RoanRepair(s.week,s.snapshot,s.update_student_state(),decision.tasks,roster,decision.merges,
                       frozen,set(p.mutable_ids))
    matrix=problem.linear_costs()
    errors=[]
    for seed in range(10):
        ch=problem.match(Random(seed))
        errors.append(matrix[problem.indices,ch].sum()-problem.evaluate(ch))
    assert np.ptp(errors)<1e-12
    assert problem.evaluate(problem.exact())==pytest.approx(p.exact_fitness)
    s,at,catalog=fixture_roan("S12")
    mismatch=s.preview_roan_repair(at,catalog_id=catalog)
    assert mismatch.status==INFEASIBLE and mismatch.unresolved[0].reason=="KAPASITAS_ROAN_TIDAK_COCOK"


def test_roan_locked_removed_or_merged_seat_refuses_revision():
    s,at,catalog=fixture_roan("S11")
    removed=s.leaves[0].request.assignment_id
    s.set_lock(removed,ADMIN,at,"Bekukan posisi.")
    p=s.preview_roan_repair(at,catalog_id=catalog)
    assert p.status==INFEASIBLE and p.unresolved[0].assignment_id==removed


def test_execution_credit_pending_and_roan_bridge():
    _,s,at,_=case_regular("S1")
    target=s.leaves[0].request.assignment_id
    old=s.snapshot.by_id()[target]
    p=s.preview_regular_repair(at,"local")
    s.apply_schedule_revision(p.preview_id,ADMIN,at,"Terapkan.")
    replacement=s.snapshot.by_id()[target]
    s.confirm_actual_execution(target,None,"MENUNGGU_KONFIRMASI",ADMIN,old.starts)
    assert s.update_student_state()[replacement.santri_id].current_regular==0
    s.confirm_actual_execution(target,replacement.santri_id,"DIGANTIKAN",ADMIN,old.starts+timedelta(hours=1))
    state=s.update_student_state()
    assert state[replacement.santri_id].current_regular==3
    assert state[old.santri_id].current_regular==0 and not state[old.santri_id].priority
    with pytest.raises(DomainError,match="KONFIRMASI_GANDA"):
        s.confirm_actual_execution(target,replacement.santri_id,"DIGANTIKAN",ADMIN,old.starts+timedelta(hours=2))
    assert len([r for r in s.ledger.records if r["assignment_id"]==target])==1
    assert len(s.get_execution_history())==2
    roan_service,result=generate_roan_from_actual_regular_history(s,SMALL,old.starts+timedelta(hours=2),OPS)
    assert roan_service.update_student_state()==state and len(result.schedule)==98
    assert len({row.assignment_id for row in roan_service.snapshot.assignments}) == 98


def test_unexcused_original_priority_with_authorized_actual_replacement():
    _,s,at,_=case_regular("S1")
    key=s.leaves[0].request.assignment_id
    eligible=s.find_replacement_candidates(key,at)[0].santri_id
    _,current=regular_service("c_reguler_ringan")
    row=current.snapshot.by_id()[key]
    current.confirm_actual_execution(key,eligible,"DIGANTIKAN",ADMIN,row.starts,original_missed=True)
    state=current.update_student_state()
    assert state[row.santri_id].priority and state[row.santri_id].current_regular==0
    assert state[eligible].current_regular==3


def test_semester_transition_keeps_archives_out_of_counters():
    _,s,at,_=case_regular("S14")
    assert all(state.frequency==0 and state.workload==0 for state in s.update_student_state().values())
    p=s.preview_regular_repair(at)
    assert p.status==FEASIBLE and len(p.assignments)==8
    assert p.disruption.changed==1
