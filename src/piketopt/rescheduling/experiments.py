"""Jalankan fixture Phase 5 dan ekspor audit, jadwal, serta pembanding."""

import json
from collections import defaultdict
from dataclasses import asdict, replace
from datetime import datetime, time, timedelta
from pathlib import Path
from statistics import median
from time import perf_counter

from scripts.dataset import ROOT

from ..config import GAConfig
from ..data_loader import load_dataset
from ..experiments.metrics import fairness
from ..experiments.operators import Operators
from ..ga import run_ga
from ..history import Ledger
from ..regular import RegularProblem
from ..reporting import code_version, write_csv, write_json
from .execution import generate_roan_from_actual_regular_history
from .fixtures import ADMIN, case_regular, fixture_roan, leave_for, regular_service
from .models import APPROVED, FEASIBLE, REGULAR, ROAN, WIB, Actor, DomainError, LeaveInput, Snapshot, Task, deadline
from .service import ScheduleService

REG_CASES = ("S1","S2","S3","S4","S5","S6","S6B","S7","S7B","S14","SB")
ROAN_CASES = ("S9","S10","S11","S12")
FIELDS = ("scenario","status","method")


def config_selected(kind, seed):
    selected = json.loads((ROOT/"configs"/f"selected_{kind}.json").read_text())
    ga = GAConfig(**(selected["ga"] | {"random_seed": seed}))
    return ga, Operators(**selected["ops"])


def scenario_rows(snapshot, case):
    return [{"scenario":case,"schedule_id":snapshot.schedule_id,"revision_id":snapshot.revision_id,
             "semester_id":snapshot.semester_id,"minggu":snapshot.minggu,"jenis_piket":snapshot.jenis_piket,
             "assignment_id":row.assignment_id,"slot_id":row.key if snapshot.jenis_piket==REGULAR else "",
             "tugas_id":row.key if snapshot.jenis_piket==ROAN else "", "posisi":row.posisi,
             "tanggal":row.tanggal,"jam":row.jam,"santri_id":row.santri_id,"status_jadwal":snapshot.status,
             "versi_jadwal":int(snapshot.revision_id.rsplit(":v",1)[1])} for row in snapshot.assignments]


class Exports:
    def __init__(self):
        self.data=defaultdict(list)

    def audit(self, service, case, chosen=None):
        kind = "reguler" if service.snapshot.jenis_piket==REGULAR else "roan"
        self.data[f"jadwal_{kind}_sebelum"].extend(scenario_rows(service.original_snapshot,case))
        if chosen is not None:
            self.data["replacement_candidates"].extend({"scenario":case,**asdict(row)} for row in chosen.candidates)
            self.data["unresolved_assignments"].extend({"scenario":case,"status":chosen.status,**asdict(row)}
                                                       for row in chosen.unresolved)
        if service.snapshot.revision_id != service.original_snapshot.revision_id:
            self.data[f"jadwal_{kind}_revisi"].extend(scenario_rows(service.snapshot,case))
        for leave in service.leaves:
            applied = any(change.assignment_id == leave.request.assignment_id for rev in service.get_schedule_revision_history()[1:]
                          for change in rev.changed)
            self.data["leave_requests"].append({"scenario":case,**asdict(leave.request),
                "terlambat":leave.terlambat,"status_izin":leave.status_izin,
                "status_penanganan":"DIGANTI" if applied else chosen.status if chosen else "",
                "tangani_terlambat":leave.tangani_terlambat,
                "decision_count":len(leave.decisions),
                "decisions":[{"aktor":d.actor_id,"waktu":d.decided_at.isoformat(),"status":d.status,
                              "alasan":d.reason} for d in leave.decisions]})
        for approval in service.cross_approvals:
            row = asdict(approval)
            decision=row.pop("decision")
            self.data["replacement_approvals"].append({"scenario":case,"jenis":"LINTAS_SLOT",**row,**decision})
        for scope in service.scope_approvals:
            self.data["replacement_approvals"].append({"scenario":case,"jenis":"CAKUPAN",
                "persetujuan_id":scope.approval_id,"revision_id":scope.revision_id,
                "assignment_ids":sorted(scope.assignment_ids),**asdict(scope.decision)})
        for catalog in service.catalog_approvals:
            self.data["replacement_approvals"].append({"scenario":case,"jenis":"KATALOG",**asdict(catalog)})
        original = service.original_snapshot
        self.data["schedule_revision_history"].append({"scenario":case,"schedule_id":original.schedule_id,
            "previous_revision_id":"","revision_id":original.revision_id,"timestamp":original.published_at,
            "status":original.status,"action":"SNAPSHOT","changed_assignments":[],"approvals":[]})
        for revision in service.get_schedule_revision_history()[1:]:
            for change in revision.changed:
                self.data["perubahan_jadwal"].append({"scenario":case,
                    "revision_id":revision.snapshot.revision_id,**asdict(change)})
            self.data["schedule_revision_history"].append({"scenario":case,"schedule_id":original.schedule_id,
                "previous_revision_id":revision.snapshot.previous_revision_id,"revision_id":revision.snapshot.revision_id,
                "timestamp":revision.decision.decided_at,"status":revision.snapshot.status,"action":"REVISI",
                "reason":revision.decision.reason,"actor":revision.decision.actor_id,
                "changed_assignments":[ch.assignment_id for ch in revision.changed],"approvals":revision.approvals})

    def write(self,out):
        by_kind={
            "jadwal_reguler_sebelum":"regular","jadwal_reguler_revisi":"regular",
            "regular_rescheduling_runs":"regular","regular_rescheduling_summary":"regular",
            "jadwal_roan_sebelum":"roan","jadwal_roan_revisi":"roan",
            "roan_rescheduling_runs":"roan","roan_rescheduling_summary":"roan",
            "execution_history_after_repair":"integration","kondisi_penghubung_setelah_reschedule":"integration",
            "integration_results":"integration"}
        for key,rows in sorted(self.data.items()):
            directory=out/by_kind[key] if key in by_kind else out
            directory.mkdir(parents=True,exist_ok=True)
            write_csv(directory/f"{key}.csv",[
                {k:json.dumps(v,default=str,ensure_ascii=False) if isinstance(v,(tuple,list,dict)) else v
                 for k,v in row.items()} for row in rows],FIELDS)


def run_row(case, service, preview, optimum=None):
    kind = service.snapshot.jenis_piket
    expected=(sum(r["kebutuhan_petugas"] for r in service.week.demand.values()) if kind==REGULAR
              else len(set(service.week.participants)-{item.request.santri_id for item in service.leaves
                                                       if item.status_izin==APPROVED}))
    delta=asdict(preview.disruption) if preview.disruption else {}
    absolute=preview.fitness-optimum if preview.fitness is not None and optimum is not None else None
    if absolute is not None and abs(absolute)<1e-12:
        absolute=0.
    if absolute is not None and absolute < 0:
        raise AssertionError(f"Fitness {case}/{preview.method} di bawah optimum konteks yang sama.")
    return {"scenario":case,"dataset":service.week.scenario,"module":kind,"semester_id":service.week.semester,
            "minggu":service.week.number,"method":preview.method,"policy":preview.policy,"seed":preview.seed,
            "status":preview.status,"hard_violations":0 if preview.status==FEASIBLE else None,
            "required":expected,"assigned":len(preview.assignments) if preview.status==FEASIBLE else None,
            "coverage":(len(preview.assignments)/expected if expected else 1.) if preview.status==FEASIBLE else None,
            "unresolved":len(preview.unresolved),"mutable_positions":len(preview.mutable_ids),
            "fitness_before_diagnostic":preview.before_diagnostic,"fitness_after":preview.fitness,"exact_fitness":optimum,
            "absolute_gap":absolute,"gap_pct":100*absolute/optimum if absolute is not None and optimum else None,
            "runtime_sec":preview.runtime_sec,"evaluations":preview.evaluation_count,"explanation":preview.explanation,
            **delta,**dict(preview.metrics)}


def summarize(rows):
    sets=defaultdict(list)
    for row in rows:
        sets[row["scenario"],row["method"],row["policy"]].append(row)
    output=[]
    for (case,method,policy), values in sets.items():
        good=[r for r in values if r["status"]==FEASIBLE]
        stats={}
        for key in ("fitness_after","runtime_sec","changed","avoidable","mandatory","preservation_rate",
                    "evaluations","gap_pct","coverage"):
            numbers=[r[key] for r in good if r.get(key) is not None]
            stats[f"{key}_median"]=median(numbers) if numbers else None
        output.append({"scenario":case,"method":method,"policy":policy,"runs":len(values),"feasible_runs":len(good),
                       "feasible_rate":len(good)/len(values),"statuses":"|".join(sorted({r["status"] for r in values})),
                       **stats})
    return output


def regular_runs(out,seeds):
    data=out.data["regular_rescheduling_runs"]
    for case in REG_CASES:
        _,service,at,_=case_regular(case)
        scope=None
        if case=="S6B":
            first=max(item.request.tanggal_piket for item in service.leaves)
            extra=next(row for row in service.snapshot.assignments if row.tanggal>first)
            scope=service.approve_broader_repair("SCOPE-SIM",(extra.assignment_id,),ADMIN,at,
                                                "Uji satu posisi tambahan yang disetujui.").approval_id
        baseline=service.preview_regular_repair(at,"exact",scope_id=scope)
        previews=[baseline,*[service.preview_regular_repair(at,method,scope_id=scope) for method in ("local","greedy")]]
        if baseline.status==FEASIBLE and case in {"S1","S5","S6","S6B","S14","SB"}:
            for seed in seeds:
                cfg,_=config_selected("regular",seed)
                previews.append(service.preview_regular_repair(at,"ga",config=cfg,scope_id=scope))
                if case in {"S1","S6"}:
                    previews.append(service.preview_regular_repair(at,"regenerate",config=cfg,analytical_full=True))
        for preview in previews:
            optimum=baseline.exact_fitness if preview.policy==baseline.policy else None
            data.append(run_row(case,service,preview,optimum))
        if baseline.status==FEASIBLE:
            service.apply_schedule_revision(baseline.preview_id,ADMIN,at,"Terapkan pembanding eksak yang layak.")
        out.audit(service,case,baseline)
        print(f"{case} reguler {baseline.status} · {len(previews)} run",flush=True)


def roan_runs(out,seeds):
    rows=out.data["roan_rescheduling_runs"]
    for case in ROAN_CASES:
        service,at,catalog_id=fixture_roan(case)
        previews=[]
        if case in {"S9","S10"}:
            for seed in seeds:
                cfg,ops=config_selected("roan",seed)
                previews.append(service.preview_roan_repair(at,"ga",catalog_id=catalog_id,config=cfg,operators=ops))
            baseline=previews[0]
        else:
            baseline=service.preview_roan_repair(at,"exact",catalog_id=catalog_id)
            previews=[baseline,service.preview_roan_repair(at,"greedy",catalog_id=catalog_id)]
            if baseline.status==FEASIBLE:
                analytical_exact=service.preview_roan_repair(at,"exact",catalog_id=catalog_id,analytical_full=True)
                previews.append(analytical_exact)
                for seed in seeds:
                    cfg,ops=config_selected("roan",seed)
                    previews.append(service.preview_roan_repair(at,"ga",catalog_id=catalog_id,config=cfg,operators=ops))
                    previews.append(service.preview_roan_repair(at,"regenerate",catalog_id=catalog_id,config=cfg,
                                                               operators=ops,analytical_full=True))
        for item in previews:
            optimum=baseline.exact_fitness if item.policy==baseline.policy else analytical_exact.exact_fitness
            rows.append(run_row(case,service,item,optimum))
        if baseline.status==FEASIBLE:
            service.apply_schedule_revision(baseline.preview_id,ADMIN,at,"Publikasi katalog disetujui.")
        out.audit(service,case,baseline)
        print(f"{case} Roan {baseline.status} · {len(previews)} run",flush=True)


def execution_examples(out):
    data,service,at,_=case_regular("S1")
    target=service.leaves[0].request.assignment_id
    baseline=service.preview_regular_repair(at,"local")
    service.apply_schedule_revision(baseline.preview_id,ADMIN,at,"Pengganti sekomitmen.")
    replacement=service.snapshot.by_id()[target]
    service.confirm_actual_execution(target,None,"MENUNGGU_KONFIRMASI",ADMIN,replacement.starts)
    service.confirm_actual_execution(target,replacement.santri_id,"DIGANTIKAN",ADMIN,replacement.starts+timedelta(hours=1))
    # Kasus kedua memakai pelaksana sekomitmen yang dikonfirmasi pengurus tanpa izin asal.
    _,missed=regular_service("c_reguler_ringan")
    position=missed.snapshot.by_id()[target]
    missed.confirm_actual_execution(target,replacement.santri_id,"DIGANTIKAN",ADMIN,
                                    position.starts+timedelta(hours=1),original_missed=True)
    # Mengajukan izin pada tugas yang sudah dikonfirmasi harus ditolak walau stempel pengajuan lama.
    completed=next(row for row in missed.snapshot.assignments if row.assignment_id!=target
                   and row.santri_id!=replacement.santri_id)
    missed.confirm_actual_execution(completed.assignment_id,completed.santri_id,"SELESAI",ADMIN,
                                    completed.starts+timedelta(minutes=30))
    try:
        leave_for(missed,completed,"LOCKED-TEST")
    except DomainError as error:
        out.data["integration_results"].append({"scenario":"S8","status":error.code,"completed_locked":True})
    else:
        raise AssertionError("Izin pada pekerjaan selesai harus ditolak.")
    for label, subject in (("S13_izin",service),("S13_tanpa_izin",missed)):
        state=subject.update_student_state()
        original=subject.original_snapshot.by_id()[target].santri_id
        out.data["integration_results"].append({"scenario":label,"status":FEASIBLE,
            "santri_asal":original,"pengganti":replacement.santri_id,"beban_asal":state[original].current_regular,
            "beban_pengganti":state[replacement.santri_id].current_regular,"prioritas_asal":state[original].priority})
        out.data["execution_history_after_repair"].extend({"scenario":label,**row} for row in subject.get_execution_history())
    out.audit(service,"S13_izin",baseline)


def integration(out,seed):
    dataset=load_dataset("b_with_history")
    week=dataset.week(5)
    prior=Ledger.before_week(dataset,week)
    prior_size=len(prior.records)
    ga_reg,_=config_selected("regular",seed)
    result=run_ga(RegularProblem(week,prior.state(week)),ga_reg)
    before=Snapshot.from_rows(week,REGULAR,result.schedule,datetime.combine(week.monday-timedelta(days=3),time(8),WIB))
    service=ScheduleService(week,before,prior)
    target=next(item for item in before.assignments if any(
        week.regular_eligible(item.key,person,item.posisi)
        and person not in {r.santri_id for r in before.assignments if r.starts==item.starts} for person in week.people))
    at=leave_for(service,target,"INTEGRATED-REG-01")
    preview=service.preview_regular_repair(at,"local")
    service.apply_schedule_revision(preview.preview_id,ADMIN,at,"Perbaiki satu penugasan reguler.")
    unavailable=next(row for row in reversed(service.snapshot.assignments) if row.assignment_id!=target.assignment_id)
    for row in service.snapshot.assignments:
        status,worker=("DIGANTIKAN",row.santri_id) if row.assignment_id==target.assignment_id else (
            ("TIDAK_HADIR_TANPA_IZIN",None) if row.assignment_id==unavailable.assignment_id else ("SELESAI",row.santri_id))
        service.confirm_actual_execution(row.assignment_id,worker,status,ADMIN,row.starts+timedelta(minutes=30))
    state=service.update_student_state()
    out.data["kondisi_penghubung_setelah_reschedule"].extend(
        {"santri_id":person,**asdict(value)} for person,value in state.items())
    saturday=week.sunday-timedelta(days=1)
    ga_roan,ops=config_selected("roan",seed)
    sunday_service,initial=generate_roan_from_actual_regular_history(service,ga_roan,datetime.combine(saturday,time(18),WIB),ops)
    calendar=load_dataset("c_roan_3")
    sunday_fixture=calendar.week(1)
    at=datetime.combine(saturday,time(20),WIB)
    absent=set(sunday_service.week.participants)-set(sunday_fixture.participants)
    for i,row in enumerate((x for x in sunday_service.snapshot.assignments if x.santri_id in absent),1):
        leave_for(sunday_service,row,f"INTEGRATED-ROAN-{i}",at)
    catalog=tuple(Task.from_row(row) for row in sunday_fixture.jobs.values())
    merges={row["tugas_asal_id"]:row["paket_id"] for row in calendar.tables["penggabungan_tugas_roan"]}
    approval=sunday_service.approve_roan_catalog("INTEGRATED-CATALOG",catalog,merges,ADMIN,at,"Katalog yang disetujui.")
    roan_preview=sunday_service.preview_roan_repair(at,"exact",catalog_id=approval.decision_id)
    sunday_service.apply_schedule_revision(roan_preview.preview_id,ADMIN,at,"Publikasi revisi Roan.")
    for row in sunday_service.snapshot.assignments:
        sunday_service.confirm_actual_execution(row.assignment_id,row.santri_id,"SELESAI",ADMIN,row.starts+timedelta(hours=1))
    workload,frequency=sunday_service.ledger.totals(week)
    actual=sum(value.current_regular>0 for value in state.values())
    rows=sunday_service.ledger.records
    scheduled=len(preview.assignments)
    out.data["integration_results"].append({
        "scenario":"S15","status":FEASIBLE,"initial_regular":len(result.schedule),"initial_roan":len(initial.schedule),
        "regular_published":scheduled,"regular_executions_completed":sum(
            row["jenis_piket"]==REGULAR and row["minggu"]==week.number and bool(row["santri_pelaksana"]) for row in rows),
        "regular_people_with_actual":actual,"regular_workload_credit":sum(value.current_regular for value in state.values()),
        "roan_executions_completed":len(sunday_service.get_execution_history()),
        "regular_preservation_rate":preview.disruption.preservation_rate,
        "roan_preservation_rate":roan_preview.disruption.preservation_rate,
        "priorities":sum(value.priority for value in state.values()),
        "roan_priority_fulfillment":dict(roan_preview.metrics)["priority_fulfillment"],
        "actual_workload_variance":fairness(workload.values())["variance"],
        "actual_frequency_gini":fairness(frequency.values())["gini"],
        "prior_records":prior_size,"final_ledger_records":len(rows),
    })
    out.data["execution_history_after_repair"].extend({"scenario":"S15",**row} for row in rows)
    out.audit(service,"S15_reguler",preview)
    out.audit(sunday_service,"S15_roan",roan_preview)
    print("S15 integrasi selesai",flush=True)


def run(out_dir,seeds):
    started=perf_counter()
    exports=Exports()
    regular_runs(exports,seeds)
    roan_runs(exports,seeds)
    execution_examples(exports)
    integration(exports,seeds[0])
    for module in ("regular","roan"):
        exports.data[f"{module}_rescheduling_summary"]=summarize(exports.data[f"{module}_rescheduling_runs"])
    exports.write(out_dir)
    write_json(out_dir/"run_metadata.json",{"seeds":seeds,"phase":"5","code_version":code_version(),
        "runtime_sec":perf_counter()-started,"reference_datasets_preserved":True,
        "counts":{key:len(value) for key,value in exports.data.items()},
        "weights_regular":regular_weights(),"weights_roan":{"B":.25,"R":.15,"C":.15,"K":.10,"D":.35},
        "normalization_regular_D":"unaffected mutable workers removed / unaffected mutable positions",
        "normalization_roan_D":"comparable changes over mandatory overflow / movable comparable after overflow",
        "baseline_scope":"regeneration is analytical only; compare fitness and gaps within matching scopes",
    })


def regular_weights():
    from .regular import WEIGHTS
    return WEIGHTS
