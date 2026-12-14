from fastapi.encoders import jsonable_encoder

from .context import audit
from .errors import APIError


def check_capacity(db, semester_id, boundary, limits):
    """The caller holds the semester write lock, including while updating slot settings."""
    if not limits:
        return
    peaks = db.execute(
        "SELECT slot_id,day,occupied::int AS occupied FROM commitment_occupancy(%s,%s,%s) ORDER BY day,slot_id",
        (semester_id, list(limits), boundary),
    )
    for row in peaks:
        slot = row["slot_id"]
        if row["occupied"] > limits[slot]:
            raise APIError(
                409, "CAPACITY_OCCUPIED",
                f"Slot {slot} masih memiliki {row['occupied']} komitmen efektif pada {row['day']}. "
                "Tinjau perpindahan terjadwal sebelum mengubah kapasitas atau penempatan.",
                jsonable_encoder(dict(row) | {"capacity": limits[slot]}),
            )


def preserve_historical_rosters(db, semesters, boundary):
    """Freeze complete past-week cohorts before changing live student or membership data."""
    db.execute(
        """UPDATE weeks w SET historical_roster=coalesce((
               SELECT jsonb_object_agg(s.id,jsonb_build_object(
                   'santri_id',s.id,'kompleks',s.complex_id,'kelompok_piket',c.duty_group,'status_aktif',1))
               FROM memberships m JOIN students s ON s.id=m.student_id JOIN complexes c ON c.id=s.complex_id
               WHERE m.semester_id=w.semester_id AND m.active AND s.active
           ),'{}'::jsonb)
           FROM semesters t WHERE t.id=w.semester_id AND t.id=ANY(%s)
               AND t.starts+(w.number-1)*7+6<%s AND w.historical_roster IS NULL""",
        (semesters, boundary),
    )


def recheck_weeks(db, semester_id, boundary):
    """Invalidate inputs whose week intersects the effective change; freeze published input grids."""
    db.execute(
        """UPDATE weeks w SET input_version=w.input_version+1,
               attendance_confirmed=CASE WHEN EXISTS (
                   SELECT 1 FROM schedules s WHERE s.semester_id=w.semester_id
                       AND s.week=w.number AND s.published
               ) THEN w.attendance_confirmed ELSE false END
           FROM semesters t WHERE w.semester_id=t.id AND t.id=%s
               AND t.starts+(w.number-1)*7+6 >= %s""",
        (semester_id, boundary),
    )


def require_published_resolution(db, student_id, semesters, boundary):
    require_published_resolution_for_students(db, [student_id], semesters, boundary)


def require_published_resolution_for_students(db, students, semesters, boundary):
    conflicts = db.execute(
        """SELECT s.semester_id,s.week,s.kind,s.id AS schedule_id,a.id AS assignment_id,a.work_date,a.student_id
           FROM schedules s
           JOIN LATERAL (
               SELECT id FROM schedule_versions WHERE schedule_id=s.id ORDER BY version DESC LIMIT 1
           ) v ON true JOIN assignments a ON a.version_id=v.id
           WHERE s.published AND s.semester_id=ANY(%s) AND a.student_id=ANY(%s) AND a.work_date >= %s
           AND NOT EXISTS (SELECT 1 FROM execution_events e WHERE e.schedule_id=s.id
                           AND e.assignment_id=a.id AND e.terminal)
           ORDER BY a.work_date,s.semester_id,s.kind LIMIT 25""",
        (semesters, students, boundary),
    ).fetchall()
    if conflicts:
        first = conflicts[0]
        raise APIError(
            409, "PUBLISHED_ASSIGNMENT_REPAIR_REQUIRED",
            f"Selesaikan penugasan terbit {first['kind']} pada {first['work_date']} "
            f"({first['semester_id']}, minggu {first['week']}) melalui alur penggantian sebelum menonaktifkan.",
            jsonable_encoder({"assignments": conflicts}),
        )


def end_commitment(db, semester_id, student_id, boundary, actor, now, reason):
    end_commitments(db, semester_id, [student_id], boundary, actor, now, reason)


def end_commitments(db, semester_id, students, boundary, actor, now, reason):
    rows = db.execute(
        """UPDATE commitments
           SET status=CASE WHEN effective_from<%s THEN 'SUPERSEDED' ELSE 'REVOKED' END,
               effective_until=CASE WHEN effective_from<%s THEN least(effective_until,%s::date-1) ELSE NULL END
           WHERE id IN (
               SELECT commitment_id FROM commitment_intervals(%s)
               WHERE student_id=ANY(%s) AND upper(span)>%s
           ) RETURNING id,status""",
        (boundary, boundary, boundary, semester_id, students, boundary),
    ).fetchall()
    for row in rows:
        audit(db, actor, now, row["id"], "COMMITMENT_ENDED",
              {"effective_date": boundary, "reason": reason, "status": row["status"]})
