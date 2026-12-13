"""Reproduce Phase 6.3C.1.1 research comparison without mutating its sources."""
import csv
import hashlib
import json
from dataclasses import replace
from pathlib import Path

from piketopt.baselines import compare
from piketopt.config import GAConfig
from piketopt.data_loader import load_dataset
from piketopt.ga import run_ga
from piketopt.history import Ledger
from piketopt.regular import RegularProblem


ROOT = Path(__file__).resolve().parents[1]
DEMAND_FILE = "kebutuhan_reguler_mingguan.csv"
SCENARIO = "b_with_history"
RESULTS = ROOT / "results/phase6_3c_1_1"


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    scenarios = {}
    for path in sorted((ROOT / "data").glob(f"*/{DEMAND_FILE}")):
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        scenarios[path.parent.name] = {
            "rows": len(rows),
            "source_sha256": checksum(path),
            "above_two": [{"semester": row["semester_id"], "week": int(row["minggu"]), "slot": row["slot_id"],
                           "workers": int(row["kebutuhan_petugas"])}
                          for row in rows if int(row["kebutuhan_petugas"]) > 2],
        }
    source_path = ROOT / "data" / SCENARIO / DEMAND_FILE
    corrected_dir = RESULTS / "research_corrected_demand_v2"
    corrected_dir.mkdir(parents=True, exist_ok=True)
    corrected_path = corrected_dir / DEMAND_FILE
    with source_path.open(encoding="utf-8", newline="") as source, corrected_path.open(
        "w", encoding="utf-8", newline=""
    ) as target:
        reader = csv.DictReader(source)
        writer = csv.DictWriter(target, fieldnames=reader.fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in reader:
            if (row["semester_id"], row["minggu"], row["slot_id"], row["kebutuhan_petugas"]) == (
                "2026-GENAP", "5", "R001", "3"
            ):
                row["kebutuhan_petugas"] = "2"
            writer.writerow(row)

    dataset = load_dataset(SCENARIO)
    original = dataset.week(5, "2026-GENAP")
    ledger = Ledger.before_week(dataset, original)
    revised = replace(original, demand=original.demand | {
        "R001": original.demand["R001"] | {"kebutuhan_petugas": 2}
    })
    config_path = ROOT / "configs/selected_regular.json"
    config = GAConfig(**json.loads(config_path.read_text())["ga"])
    runs = {}
    for key, week in (("original", original), ("corrected", revised)):
        problem = RegularProblem(week, ledger.state(week))
        result = run_ga(problem, config)
        runs[key] = {
            "assignments": len(result.schedule),
            "evaluations": result.evaluations,
            "baselines": compare(problem, result, config.random_seed, True),
        }
    report = {
        "scenario_inventory": scenarios,
        "targeted_experiment": {
            "config_sha256": checksum(config_path),
            "seed": config.random_seed,
            "corrected_demand_sha256": checksum(corrected_path),
            "change": {"semester": "2026-GENAP", "week": 5, "slot": "R001", "before": 3, "after": 2},
            "runs": runs,
        },
    }
    (RESULTS / "research_comparison.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
