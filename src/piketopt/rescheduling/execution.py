"""Konfirmasi aktual dan jembatan dari revisi reguler ke publikasi Roan."""

from scripts.dataset import OUTCOMES, REGULAR_CATEGORY, WORKED

from ..experiments.operators import ExperimentalRoan, Operators
from ..ga import run_ga
from ..history import CONFIRMED, MISS, PENDING
from ..roan import RoanProblem
from .models import APPROVED, REGULAR, DomainError, Snapshot, wib


def confirm(service, assignment_id, worker, status, actor, at, original_missed):
    actor.admin()
    at = wib(at)
    published = service._in_context(assignment_id)
    original = service.original_snapshot.by_id().get(assignment_id, published)
    if at < max(published.starts, service.snapshot.published_at) or status not in OUTCOMES:
        raise DomainError("KONFIRMASI", "Status harus sah dan tugas telah mulai sesuai publikasi.")
    leaves = [item for item in service.leaves if item.request.assignment_id == assignment_id
              and item.request.santri_id == original.santri_id]
    approved = any(item.status_izin == APPROVED and item.decisions[-1].decided_at <= at for item in leaves)
    pending = any(item.status_izin == "MENUNGGU_PERSETUJUAN" for item in leaves)
    regular = service.snapshot.jenis_piket == REGULAR
    if (status == "IZIN" and not approved) or ((status == MISS or original_missed) and (approved or pending)):
        raise DomainError("STATUS_IZIN", "Status aktual bertentangan dengan keputusan izin.")
    if original_missed and (not regular or status != "DIGANTIKAN"):
        raise DomainError("STATUS_ABSENSI", "Ketidakhadiran petugas asal harus terkait penggantian reguler aktual.")
    if (status in WORKED) != bool(worker) or (status == "SELESAI" and worker != original.santri_id) or (
        status == "DIGANTIKAN" and worker == original.santri_id
    ):
        raise DomainError("PELAKSANA", "Status dan identitas pelaksana tidak cocok.")
    if worker and worker == original.santri_id and approved:
        raise DomainError("STATUS_IZIN", "Izin yang disetujui harus dibatalkan dahulu bila petugas asal melaksanakan.")
    if worker:
        if worker not in service.week.people:
            raise DomainError("PELAKSANA", "Pelaksana tidak aktif.")
        if worker != published.santri_id and (not regular or
            not service.week.regular_eligible(published.key, worker, published.posisi)
        ):
            raise DomainError("PELAKSANA", "Pelaksana berbeda publikasi memerlukan eligibilitas slot atau revisi sah.")
        if regular:
            slots = service.week.slots
            for row in service._ledger.records:
                if (row["assignment_id"] != assignment_id and row["semester_id"] == service.week.semester
                        and row["jenis_piket"] == REGULAR and row["santri_pelaksana"] == worker
                        and row["status_pelaksanaan"] in WORKED and row["tanggal"] == published.tanggal.isoformat()
                        and slots[row["slot_id"]]["jam"] == published.jam.isoformat(timespec="minutes")):
                    raise DomainError("BENTROK_AKTUAL", "Pelaksana sudah tercatat bekerja pada waktu yang sama.")
            if any(row.assignment_id != assignment_id and row.santri_id == worker and row.starts == published.starts
                   for row in service.snapshot.assignments):
                raise DomainError("BENTROK_AKTUAL", "Pelaksana terjadwal pada posisi lain pada waktu yang sama.")
            for item in service._active_leaves():
                other = service.snapshot.by_id().get(item.request.assignment_id)
                if (other and item.request.santri_id == worker and other.starts == published.starts
                        and item.decisions[-1].decided_at <= at):
                    raise DomainError("STATUS_IZIN", "Pelaksana memiliki izin aktif pada waktu yang sama.")
    task = next((task for task in service.snapshot.tasks if task.tugas_id == published.key),None)
    workload = service.week.config["bobot_reguler"] if regular else task.bobot
    if status == "SELESAI" and worker != published.santri_id:
        raise DomainError("PELAKSANA", "Pekerjaan selesai harus sesuai jadwal aktif.")
    record = {
        "pelaksanaan_id": f"PHASE5:{assignment_id}", "semester_id": service.week.semester,
        "minggu": service.week.number, "tanggal": published.tanggal.isoformat(),
        "jenis_piket": service.snapshot.jenis_piket, "assignment_id": assignment_id,
        "slot_id": published.key if regular else "", "tugas_id": published.key if not regular else "",
        "santri_terjadwal": original.santri_id, "santri_revisi": published.santri_id,
        "santri_pelaksana": worker or "", "status_pelaksanaan": status,
        "bobot_beban_aktual": workload if worker else 0,
        "kategori_pekerjaan": REGULAR_CATEGORY if regular else task.kategori,
        "status_konfirmasi_pengurus": "MENUNGGU" if status == PENDING else CONFIRMED,
        "ketidakhadiran_asal_tanpa_izin": bool(original_missed),
        "konfirmasi_oleh": actor.actor_id, "waktu_konfirmasi": at.isoformat(),
        "revision_id": service.snapshot.revision_id,
    }
    try:
        service._ledger.confirm_pending(record)
    except ValueError as error:
        raise DomainError("KONFIRMASI_GANDA",str(error)) from error
    return record.copy()


def generate_roan_from_actual_regular_history(regular_service, config, published_at,
                                              operators=Operators("cycle","adaptive","mixed")):
    """Gunakan ledger aktual untuk publikasi awal Roan dan teruskan sebagai salinan."""
    from .service import ScheduleService

    week = regular_service.week
    if regular_service.snapshot.jenis_piket != REGULAR:
        raise DomainError("JENIS_JADWAL", "Jembatan membutuhkan layanan reguler.")
    at = wib(published_at)
    if not week.monday <= at.date() < week.sunday:
        raise DomainError("WAKTU_ROAN", "Publikasi awal Roan berada dalam minggu target sebelum Minggu.")
    ledger = type(regular_service.ledger)(
        row for row in regular_service.ledger.records
        if row.get("waktu_konfirmasi") is None or wib(_confirmation_time(row["waktu_konfirmasi"])) <= at
    )
    state = ledger.state(week,True)
    problem = ExperimentalRoan(RoanProblem(week,state),operators)
    result = run_ga(problem,config,mutation_policy=operators.rate)
    snapshot = Snapshot.from_rows(week,"ROAN",result.schedule,at)
    return ScheduleService(week,snapshot,ledger),result


def _confirmation_time(value):
    from datetime import datetime
    return datetime.fromisoformat(value)
