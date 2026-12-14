from piketopt.rescheduling.models import REGULAR

from .errors import APIError


WITHDRAWN = "Publikasi jadwal ini sudah ditarik. Buat dan terbitkan draf baru."


def withdrawal_blocker(db, row, semester, latest, now):
    """Check with the semester lock held, before changing the publication pointer."""
    sid = row["id"]
    workflow = row["workflow"]
    if row["kind"] != REGULAR or not row["published"]:
        return APIError(409, "NOT_WITHDRAWABLE", "Hanya jadwal Reguler yang masih terbit dapat ditarik.")
    if not semester["active"] or semester["archived_at"]:
        return APIError(409, "SEMESTER_ARCHIVED", "Semester tidak aktif atau sudah diarsipkan.")
    first = db.execute(
        """SELECT min((a.work_date + a.work_time) AT TIME ZONE 'Asia/Jakarta') AS starts
           FROM assignments a JOIN schedule_versions v ON v.id=a.version_id
           WHERE a.schedule_id=%s AND v.version>0""",
        (sid,),
    ).fetchone()["starts"]
    if not first or first <= now:
        return APIError(409, "ASSIGNMENT_STARTED", "Publikasi hanya dapat ditarik sebelum tugas pertama dimulai.")
    if db.execute(
        """SELECT 1 FROM execution_events e WHERE e.schedule_id=%s
           OR (e.semester_id=%s AND e.historical_import AND EXISTS (
               SELECT 1 FROM assignments a WHERE a.schedule_id=%s AND a.id=e.assignment_id
           )) LIMIT 1""",
        (sid, row["semester_id"], sid),
    ).fetchone():
        return APIError(409, "WITHDRAWAL_EXECUTION", "Jadwal sudah memiliki catatan pelaksanaan.")
    if db.execute("SELECT 1 FROM leaves WHERE schedule_id=%s LIMIT 1", (sid,)).fetchone():
        return APIError(409, "WITHDRAWAL_LEAVE", "Jadwal sudah memiliki pengajuan izin. Gunakan alur reparasi.")
    if workflow.get("_locks") or workflow.get("_executing"):
        return APIError(409, "WITHDRAWAL_LOCKED", "Masih ada penugasan yang dikunci atau ditandai sedang berjalan.")
    if any(scope["revision_id"] == latest["id"] for scope in workflow.get("_scope", {}).values()) or db.execute(
        """SELECT 1 FROM repair_previews WHERE schedule_id=%s AND base_revision=%s AND epoch=%s LIMIT 1""",
        (sid, latest["id"], workflow.get("_epoch", 0)),
    ).fetchone():
        return APIError(409, "WITHDRAWAL_REPAIR", "Masih ada alur reparasi aktif. Selesaikan atau batalkan pratinjau terlebih dahulu.")
    if db.execute(
        """SELECT 1 FROM schedules WHERE semester_id=%s AND week=%s AND kind='ROAN' AND published""",
        (row["semester_id"], row["week"]),
    ).fetchone():
        return APIError(409, "WITHDRAWAL_PUBLISHED_ROAN", "Jadwal Roan minggu ini sudah terbit dan bergantung pada jadwal Reguler.")
    # Protect later publications even when their legacy input stamps lack projection provenance.
    later = db.execute(
        """SELECT week FROM schedules WHERE semester_id=%s AND week>%s AND kind='REGULER' AND published
           ORDER BY week DESC LIMIT 1""",
        (row["semester_id"], row["week"]),
    ).fetchone()
    if later:
        return APIError(409, "WITHDRAWAL_LATER_PUBLISHED",
                        f"Tarik publikasi Reguler minggu {later['week']} terlebih dahulu, lalu lanjutkan dari minggu terbaru.")
    return None
