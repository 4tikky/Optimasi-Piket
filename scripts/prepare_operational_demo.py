"""Create an isolated synthetic demo manifest. This command never opens a database."""
import argparse
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from piketopt.data_loader import load_dataset
from scripts.dataset import slot_date


def manifest(demo_date: date):
    monday = demo_date + timedelta(days=7 - demo_date.weekday())
    semester = f"UAS-SINTETIS-{monday:%Y%m%d}"
    source = load_dataset("b_with_history").week(5, "2026-GENAP")
    members = [
        {"id": f"UAS-{person}", "display_name": f"UAS-{person}", "complex_id": row["kompleks"]}
        for person, row in sorted(source.people.items())
    ]
    commitments = [
        {"student_id": f"UAS-{person}", "slot_id": slot}
        for person, slot in sorted(source.commitments.items())
    ]
    occupancy = Counter(row["slot_id"] for row in commitments)
    slots = {
        key: row | {"capacity": max(occupancy[key], 5 if row["kelompok_piket"] == "AB" else 4)}
        for key, row in source.slots.items()
    }
    tasks = [
        {"task_id": key, "capacity": row["kapasitas_aktual"], "status": row["status_tugas"],
         "weight": row["bobot_beban_aktual"], "reason": row["persetujuan_pengurus"] or "Katalog sintetis"}
        for key, row in source.jobs.items()
    ]
    weeks = []
    for index in range(4):
        first = monday + timedelta(weeks=index)
        weeks.append({
            "week": index + 1, "monday": first.isoformat(), "sunday": (first + timedelta(days=6)).isoformat(),
            "regular_demand": [
                {"slot_id": key, "date": slot_date(first, row), "desired_workers": 2,
                 "planned_workers": min(2, occupancy[key])}
                for key, row in slots.items()
            ],
        })
    return {
        "synthetic": True, "timezone": "Asia/Jakarta",
        "semester": {"id": semester, "starts": monday.isoformat(), "ends": weeks[-1]["sunday"], "active": False},
        "demo_date": demo_date.isoformat(), "membership_count": len(members), "commitment_count": len(commitments),
        "availability_per_week": len(members) * len(slots), "roan_capacity": sum(row["capacity"] for row in tasks),
        "members": members, "commitments": commitments, "slots": slots, "roan_tasks": tasks, "weeks": weeks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo-date", type=date.fromisoformat, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(manifest(args.demo_date), handle, indent=2, ensure_ascii=False)
        handle.write("\n")


if __name__ == "__main__":
    main()
