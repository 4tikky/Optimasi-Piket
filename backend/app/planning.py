"""Read-only Reguler planning inputs. Projections never enter the execution ledger."""
import json
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date, timedelta
from hashlib import sha256

from piketopt.history import CONFIRMED, WORKED
from piketopt.rescheduling.models import REGULAR, Snapshot
from piketopt.rescheduling.service import ScheduleService
from scripts.dataset import assignment_id

from .context import restore_baseline
from .workflow import decode, regular_limit_exceeded

PLAN_VERSION = "regular-projection-v1"
STALE_DRAFT = "Input atau proyeksi minggu sebelumnya berubah. Buat ulang draf Reguler dari minggu paling awal yang terdampak."


def planning_stamp(base_stamp, number, digest):
    # Week one has no dependencies; its existing valid drafts remain compatible.
    return [*base_stamp, {PLAN_VERSION: digest.hexdigest()}] if number > 1 else base_stamp


def usable_snapshot(row, week, number, now):
    try:
        snapshot = decode(Snapshot, row["snapshot"])
        monday = week.monday - timedelta(weeks=week.number - number)
        if (snapshot.schedule_id != str(row["id"]) or snapshot.semester_id != week.semester
                or snapshot.minggu != number or snapshot.jenis_piket != REGULAR
                or not snapshot.assignments or regular_limit_exceeded(snapshot)
                or any(not monday <= item.tanggal < monday + timedelta(days=6) for item in snapshot.assignments)):
            return None
        # Published revisions can legitimately differ from the original eligibility grid.
        if not row["published"]:
            if snapshot.status != "DRAF" or min(item.starts for item in snapshot.assignments) <= now:
                return None
            original = restore_baseline(replace(week, number=number, monday=monday), row["baseline"])
            ScheduleService(original, snapshot)
            if any(
                item.assignment_id != assignment_id(week.semester, item.tanggal.isoformat(), "R", item.key, item.posisi)
                or not original.regular_eligible(item.key, item.santri_id, item.posisi)
                for item in snapshot.assignments
            ):
                return None
        return snapshot
    except (ValueError, KeyError, TypeError):
        return None


def regular_planning(db, week, ledger, base_stamp, now):
    """Return the planning stamp, Regular-only state, and its visible provenance."""
    candidates = defaultdict(list)
    if week.number > 1:
        for row in db.execute(
            """SELECT s.week, s.id, s.published, s.input_stamp,
                      w.input_version, w.attendance_confirmed, v.version, v.snapshot,
                      CASE WHEN NOT s.published THEN s.workflow->'baseline' END AS baseline
               FROM schedules s JOIN weeks w ON (w.semester_id,w.number)=(s.semester_id,s.week)
               LEFT JOIN optimization_runs r ON r.id=s.run_id
               LEFT JOIN LATERAL (
                   SELECT version,snapshot FROM schedule_versions WHERE schedule_id=s.id
                   ORDER BY version DESC LIMIT 1
               ) v ON true
               WHERE s.semester_id=%s AND s.week<%s AND s.kind='REGULER'
                 AND (s.published OR (NOT s.anchor AND NOT (s.workflow ? 'withdrawal') AND r.status='COMPLETED'))
               ORDER BY s.week,s.published DESC,r.created_at DESC NULLS LAST,s.id DESC""",
            (week.semester, week.number),
        ):
            candidates[row["week"]].append(row)

    actual = {row["assignment_id"]: row for row in ledger.records
              if row["semester_id"] == week.semester and row["jenis_piket"] == REGULAR
              and row["minggu"] < week.number and date.fromisoformat(row["tanggal"]) < week.monday
              and row["status_konfirmasi_pengurus"] == CONFIRMED}
    digest = sha256()
    projected = Counter()
    previous = set()
    sources, missing, ignored = [], [], []
    for number in range(1, week.number):
        rows = candidates[number]
        if rows and rows[0]["published"]:
            rows = rows[:1]
        for row in rows:
            expected = planning_stamp([base_stamp[0], row["input_version"], base_stamp[2]], number, digest)
            if not row["published"] and (not row["attendance_confirmed"] or row["input_stamp"] != expected):
                if number not in ignored:
                    ignored.append(number)
                continue
            snapshot = usable_snapshot(row, week, number, now)
            if snapshot is None:
                if not row["published"] and number not in ignored:
                    ignored.append(number)
                continue
            # Promotion from draft to published preserves the dependency if people and positions are unchanged.
            assignments = sorted((item.assignment_id, item.santri_id, item.tanggal.isoformat(), item.key,
                                  item.posisi, item.jam.isoformat()) for item in snapshot.assignments)
            digest.update(json.dumps([number, str(row["id"]), assignments], separators=(",", ":")).encode())
            count = 0
            for item in snapshot.assignments:
                if item.assignment_id in actual:
                    continue
                projected[item.santri_id] += 1
                count += 1
                if number == week.number - 1:
                    previous.add(item.santri_id)
            sources.append({"week": number, "published": row["published"], "version": row["version"],
                            "projected_assignments": count})
            break
        else:
            missing.append(number)

    # Only Regular frequency and previous-week rotation consume projections.
    state = {person: replace(item, frequency=item.frequency + projected[person],
                             previous_regular=item.previous_regular or person in previous)
             for person, item in ledger.state(week).items()}
    details = {"actual_assignments": sum(item["status_pelaksanaan"] in WORKED for item in actual.values()),
               "projected_assignments": sum(projected.values()), "sources": sources,
               "unavailable_weeks": missing, "ignored_draft_weeks": ignored}
    return planning_stamp(base_stamp, week.number, digest), state, details
