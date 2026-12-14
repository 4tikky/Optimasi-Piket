"""Plan administrator placements without changing historical choices."""
from collections import Counter
from hashlib import sha256
import json

from .errors import APIError

ADMIN_PLACEMENT = "[Penempatan massal Pengurus] "


def plan_commitments(db, term, date, today, body):
    target = term["id"]
    source = body.source_semester_id
    excluded = set(body.excluded_student_ids)
    if body.reserve_student_id:
        excluded.add(body.reserve_student_id)
    choices = [(row.student_id, row.slot_id) for row in body.assignments]
    if source:
        source_term = db.execute("SELECT starts,ends FROM semesters WHERE id=%s", (source,)).fetchone()
        if source_term is None or source_term["starts"] >= term["starts"]:
            raise APIError(422, "INVALID_COMMITMENT_SOURCE", "Semester sumber harus dimulai sebelum semester tujuan.")
        choices = [
            (row["student_id"], row["slot_id"])
            for row in db.execute("SELECT student_id,slot_id FROM commitment_intervals(%s) WHERE span @> %s::date",
                                  (source, min(today, source_term["ends"])))
        ]
    students = {row["student_id"]: row["duty_group"] for row in db.execute(
        """SELECT m.student_id,c.duty_group FROM memberships m JOIN students s ON s.id=m.student_id
           JOIN complexes c ON c.id=s.complex_id WHERE m.semester_id=%s AND m.active AND s.active""", (target,)
    )}
    existing = {row["student_id"] for row in db.execute(
        """SELECT student_id FROM commitments WHERE semester_id=%s AND status IN ('APPROVED','PENDING')
           UNION SELECT student_id FROM commitment_intervals(%s) WHERE upper(span)>%s""", (target, target, date)
    )}
    slots = {row["id"]: row for row in db.execute(
        """SELECT s.id,s.payload->>'kelompok_piket' AS duty_group,commitment_capacity(%s,s.id) AS capacity,
                  coalesce(p.enrollment_open,true) AS enrollment_open,coalesce(p.operational_active,true) AS operational_active
           FROM slots s LEFT JOIN semester_slot_settings p ON p.semester_id=%s AND p.slot_id=s.id""", (target, target)
    )}
    published = db.execute(
        """SELECT 1 FROM schedules WHERE semester_id=%s AND kind='REGULER' AND published
           AND week >= %s LIMIT 1""", (target, (date - term["starts"]).days // 7 + 1)
    ).fetchone()
    duplicates = Counter(student for student, _ in choices)
    rows = []
    for student, slot_id in sorted(choices):
        slot = slots.get(slot_id)
        state, detail = "proposed", None
        if duplicates[student] > 1:
            state, detail = "conflict", "Santri memiliki lebih dari satu usulan."
        elif student in excluded:
            state, detail = "excluded", "Dikecualikan dari penempatan."
        elif student in existing:
            state, detail = "skipped", "Komitmen atau permintaan yang sudah ada dipertahankan."
        elif student not in students:
            state = "excluded" if source else "conflict"
            detail = "Santri atau keanggotaan tujuan tidak aktif."
        elif not slot or slot["duty_group"] != students[student]:
            state, detail = "conflict", "Slot tidak ditemukan atau kelompok AB/DS tidak sesuai."
        elif not slot["operational_active"]:
            state, detail = "conflict", "Slot operasional nonaktif."
        elif published:
            state, detail = "conflict", "Periode efektif sudah memiliki jadwal Reguler terbit."
        rows.append({"student_id": student, "slot_id": slot_id, "state": state, "detail": detail})

    additions = Counter(row["slot_id"] for row in rows if row["state"] == "proposed")
    reserved = None
    if body.reserve_student_id:
        student = body.reserve_student_id
        chosen = dict(choices).get(student)
        slot = slots.get(chosen)
        reserved = {"student_id": student, "slot_id": chosen, "detail": None}
        if (student not in students or student in existing or not slot or slot["duty_group"] != students[student]
                or not slot["enrollment_open"] or not slot["operational_active"] or published):
            reserved["detail"] = "Pilihan sumber tidak dapat disisakan untuk pendaftaran mandiri."
        else:
            additions[chosen] += 1
    peaks = {row["slot_id"]: row for row in db.execute(
        """SELECT DISTINCT ON (slot_id) slot_id,day,occupied::int AS occupied
           FROM commitment_occupancy(%s,%s,%s) ORDER BY slot_id,occupied DESC,day""",
        (target, list(additions), date),
    )}
    for slot_id, count in additions.items():
        peak = peaks.get(slot_id, {"day": date, "occupied": 0})
        capacity = slots[slot_id]["capacity"]
        if peak["occupied"] + count <= capacity:
            continue
        detail = (f"Kapasitas {capacity}; okupansi {peak['occupied']} pada {peak['day']} "
                  f"ditambah {count} tempat. Tinjau pengaturan kapasitas slot.")
        for row in rows:
            if row["state"] == "proposed" and row["slot_id"] == slot_id:
                row.update(state="conflict", detail=detail)
        if reserved and reserved["slot_id"] == slot_id:
            reserved["detail"] = detail

    counts = Counter(row["state"] for row in rows)
    plan = {
        "source": source, "target": target, "effective_from": date.isoformat(), "rows": rows, "reserved": reserved,
        "proposed": counts["proposed"], "skipped": counts["skipped"], "excluded": counts["excluded"],
        "conflicts": counts["conflict"] + int(bool(reserved and reserved["detail"])),
    }
    plan["preview_token"] = sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    return plan
