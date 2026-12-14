"""Plan and apply membership changes while the target semester is locked."""
from piketopt.rescheduling.models import WIB

from .errors import APIError
from .integrity import (
    end_commitments, preserve_historical_rosters, recheck_weeks, require_published_resolution_for_students,
)


def membership_plan(db, semester, selection, *, write=False):
    target = semester["id"]
    source = selection.source_semester_id
    if source:
        source_row = db.execute("SELECT starts FROM semesters WHERE id=%s", (source,)).fetchone()
        if not source_row or source_row["starts"] >= semester["starts"]:
            raise APIError(422, "INVALID_MEMBERSHIP_SOURCE", "Pilih semester sumber yang dimulai sebelum semester tujuan.")

    rows = db.execute(
        """SELECT s.id, s.active AS eligible, dest.active AS target_active, src.active AS source_active
           FROM students s LEFT JOIN memberships dest ON dest.semester_id=%s AND dest.student_id=s.id
           LEFT JOIN memberships src ON src.semester_id=%s AND src.student_id=s.id
           WHERE (%s::text[] IS NULL OR s.id=ANY(%s::text[]))
             AND (%s::text IS NULL OR src.student_id IS NOT NULL)
           ORDER BY s.id""",
        (target, source, selection.student_ids or None, selection.student_ids or None, source),
    ).fetchall()
    rejected = sorted(set(selection.student_ids) - {item["id"] for item in rows})
    if write and rejected:
        raise APIError(422, "MEMBERSHIP_STUDENTS_UNKNOWN", "Ada ID santri yang tidak ditemukan. Tidak ada perubahan disimpan.",
                       {"rejected": rejected})
    result = {"source": source, "target": target, "eligible": 0, "existing": 0, "added": 0, "reactivated": 0,
              "deactivated": 0, "skipped": 0, "excluded": 0, "inactive_memberships": 0, "rejected": rejected}
    changes = []
    for item in rows:
        current = item["target_active"]
        result["existing"] += current is not None
        if selection.mode == "deactivate":
            result["eligible"] += current is True
            outcome = "deactivated" if current else "skipped"
        elif not item["eligible"] or (source and not item["source_active"]):
            outcome = "excluded"
        else:
            result["eligible"] += 1
            result["inactive_memberships"] += current is False
            if current is None:
                outcome = "added"
            elif current is False and selection.reactivate:
                outcome = "reactivated"
            else:
                outcome = "skipped"
        result[outcome] += 1
        if outcome in ("added", "reactivated", "deactivated"):
            changes.append(item["id"])
    return result, changes


def apply_memberships(db, semester_id, students, active, previous, actor, now, reason):
    """Apply one batch and invalidate affected weeks once, using the single-member safeguards."""
    if not students:
        return
    today = now.astimezone(WIB).date()
    if not active and previous:
        require_published_resolution_for_students(db, previous, [semester_id], today)
        end_commitments(db, semester_id, previous, today, actor, now, reason)
    preserve_historical_rosters(db, [semester_id], today)
    db.execute(
        """INSERT INTO memberships (semester_id,student_id,active)
           SELECT %s, student_id, %s FROM unnest(%s::text[]) AS chosen(student_id)
           ON CONFLICT (semester_id,student_id) DO UPDATE SET active=EXCLUDED.active""",
        (semester_id, active, students),
    )
    recheck_weeks(db, semester_id, today)
    db.execute(
        """INSERT INTO audit_logs(subject,at,object_id,action,detail)
           SELECT %s,%s,%s,'MEMBERSHIP_UPDATED',
                  jsonb_build_object('student_id',student_id,'active',%s::boolean,'effective_date',%s::date,'reason',%s::text)
           FROM unnest(%s::text[]) AS chosen(student_id)""",
        (actor, now, semester_id, active, today, reason, students),
    )
