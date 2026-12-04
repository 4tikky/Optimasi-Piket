"""Skenario eksperimen Phase 5. Seluruh penyesuaian fixture bersifat sintetis."""

from dataclasses import replace
from datetime import datetime, time, timedelta

from ..config import GAConfig
from ..data_loader import load_dataset
from ..history import Ledger
from ..reporting import read_rows
from .execution import generate_roan_from_actual_regular_history
from .models import REGULAR, ROAN, WIB, Actor, LeaveInput, Snapshot, Task, deadline, fixture_timestamp
from .service import ScheduleService

ADMIN = Actor("PENGURUS-SIM", "PENGURUS")


def regular_service(scenario, number=1, alter=None):
    dataset = load_dataset(scenario)
    week = dataset.week(number)
    rows = [r for r in dataset.tables["jadwal_reguler"] if r["minggu"] == number
            and r["semester_id"] == week.semester and r["versi_jadwal"] == 1]
    before = Snapshot.from_rows(week,REGULAR,rows,datetime.combine(week.monday-timedelta(days=3),time(8),WIB))
    if alter:
        week = alter(week,before)
    return dataset,ScheduleService(week,before,Ledger.before_week(dataset,week))


def leave_for(service, target, id_, at=None, approve=True, *, handle_late=False):
    submitted = at if at is not None else deadline(target.tanggal)-timedelta(minutes=30)
    data = LeaveInput(id_,target.santri_id,service.week.semester,service.week.number,target.assignment_id,
                      target.tanggal,service.snapshot.jenis_piket,submitted,"Eksperimen sintetis")
    service.submit_leave_request(data,Actor(target.santri_id,"SANTRI"))
    if approve:
        service.approve_leave_request(id_,ADMIN,submitted,"Keputusan sintetis",handle_late=handle_late)
    return submitted


def import_regular_leaves(dataset, service, *, count=None):
    rows = [r for r in dataset.tables["izin"] if r["jenis_piket"]==REGULAR
            and r["minggu"]==service.week.number and r["semester_id"]==service.week.semester]
    if count is not None:
        rows = rows[:count]
    times = []
    for row in rows:
        target = service.snapshot.by_id()[row["assignment_id"]]
        times.append(leave_for(service,target,row["izin_id"],fixture_timestamp(row["waktu_pengajuan"])))
    return max(times)


def blocked_people(week, before, target_id, keep=()):
    row = before.by_id()[target_id]
    survivors = {a.santri_id for a in before.assignments if a.key == row.key}
    return replace(week,availability={item for item in week.availability
                                     if item[1]!=row.key or item[0] in survivors or item[0] in set(keep)})


def overlapping():
    """Dua izin satu slot, satu calon sekomitmen + satu kandidat silang untuk posisi pertama."""
    dataset, service = regular_service("c_reguler_ringan")
    source = dataset.tables["izin"][0]["assignment_id"]
    first = service.snapshot.by_id()[source]
    positions = [row for row in service.snapshot.assignments if row.key == first.key]
    options = set(service.week.people) - {row.santri_id for row in positions}
    same = next(person for person in sorted(options) if service.week.commitments.get(person)==first.key
                and (person, first.key) in service.week.availability)
    cross = next(person for person in sorted(options) if service.week.commitments.get(person)!=first.key
                 and service.week.people[person]["kelompok_piket"] == service.week.slots[first.key]["kelompok_piket"]
                 and (person,first.key) in service.week.availability)
    data,s = regular_service("c_reguler_ringan",alter=lambda w,a:blocked_people(w,a,source,(same,cross)))
    at = None
    for i,row in enumerate(positions,1):
        at = leave_for(s,row,f"OV{i}")
    s.approve_cross_slot_replacement("CROSS-SIM","OV1",cross,ADMIN,at,"Posisi awal memiliki kandidat silang yang disetujui.")
    return data,s,at


def case_regular(case):
    if case in {"S6","S6B"}:
        data,s,at = overlapping()
        return data,s,at,None
    if case in {"S2","S3","S4"}:
        data,s=regular_service("c_reguler_buntu")
        if case == "S3":
            target_id=data.tables["izin"][-1]["assignment_id"]
            data,s=regular_service("c_reguler_buntu",alter=lambda w,a:blocked_people(w,a,target_id))
            target=s.snapshot.by_id()[target_id]
            return data,s,leave_for(s,target,"NOSPARE"),None
        at=import_regular_leaves(data,s,count=2 if case=="S2" else None)
        return data,s,at,None
    if case == "S5":
        data,s=regular_service("c_reguler_disetujui")
        at=import_regular_leaves(data,s)
        row=data.tables["persetujuan_pengganti"][0]
        s.approve_cross_slot_replacement(row["persetujuan_id"],row["izin_id"],row["santri_pengganti"],
                                         ADMIN,at,"Keputusan lintas slot dari fixture Phase 1.1.")
        return data,s,at,None
    if case == "S14":
        data,s=regular_service("d_transisi_libur",2)
        target=s.snapshot.assignments[0]
        return data,s,leave_for(s,target,"LIBUR-01"),None
    if case == "SB":
        data,s=regular_service("b_with_history",5)
        # Cari slot aktif dengan cadangan pada data mingguan, tanpa mengubah roster.
        target=next(a for a in s.snapshot.assignments if any(
            p != a.santri_id and s.week.regular_eligible(a.key,p,a.posisi)
            and p not in {x.santri_id for x in s.snapshot.assignments if x.starts==a.starts}
            for p in s.week.people))
        return data,s,leave_for(s,target,"B-HIST-01"),None
    data,s=regular_service("c_reguler_ringan")
    row=data.tables["izin"][0]
    target=s.snapshot.by_id()[row["assignment_id"]]
    if case in {"S7","S7B"}:
        at=leave_for(s,target,"LATE-01",deadline(target.tanggal)+timedelta(seconds=1))
        if case=="S7B":
            s.authorize_late_handling("LATE-01",ADMIN,at,"Pengurus menangani secara eksplisit.")
    else:
        at=import_regular_leaves(data,s)
    return data,s,at,None


def fixture_roan(case, before_rows=None):
    """Import keputusan kapasitas Phase 1.1, gunakan roster sebelum pengurangan."""
    dataset=load_dataset("c_roan_10" if case=="S10" else "c_roan_3")
    source=dataset.week(1)
    baseline=load_dataset("a_cold_start").week(1)
    week=replace(source,participants=tuple(sorted(source.people)),jobs=baseline.jobs)
    original=before_rows if before_rows is not None else baseline.roan_reference
    at=datetime.combine(week.sunday-timedelta(days=1),time(15),WIB)
    draft=case in {"S9","S10"}
    snapshot=Snapshot.from_rows(week,ROAN,() if draft else original,at-timedelta(hours=2),draft=draft)
    s=ScheduleService(week,snapshot,Ledger.before_week(dataset,week))
    by_person={r.santri_id:r for r in snapshot.assignments}
    for n,person in enumerate(sorted(set(week.participants)-set(source.participants)),1):
        row=by_person.get(person)
        submission=LeaveInput(f"ROAN-{n}",person,week.semester,1,row.assignment_id if row else None,
                              week.sunday,ROAN,at,"Izin Roan sintetis dari fixture Phase 1.1")
        s.submit_leave_request(submission,Actor(person,"SANTRI"))
        s.approve_leave_request(submission.izin_id,ADMIN,at,"Keputusan Roan sintetis")
    approved=tuple(Task.from_row(row) for row in source.jobs.values())
    if case=="S12":
        approved=tuple(replace(task,kapasitas=task.kapasitas+1) if task.tugas_id=="T001" else task for task in approved)
    merges={row["tugas_asal_id"]:row["paket_id"] for row in dataset.tables["penggabungan_tugas_roan"]}
    catalog=s.approve_roan_catalog("KATALOG-SIM",approved,merges,ADMIN,at,"Kapasitas admin fixture.")
    return s,at,catalog.decision_id
