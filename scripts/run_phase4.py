"""Jalankan Phase 4, opsional melanjutkan checkpoint versi yang sama."""

import argparse
import csv
import gzip
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from piketopt.experiments.runner import Batch, Checkpoint, atomic_json, protocol, runtime_metadata
from piketopt.experiments.study import run_all


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("quick", "standard", "extended"), default="standard")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    config = protocol(json.loads((args.config or ROOT/f"configs/experiments_{args.mode}.json").read_text()))
    output = args.output or ROOT/"results/phase4"/config["mode"]
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip() or None
    manifest = runtime_metadata(config, ROOT, commit)
    checkpoint = Checkpoint(output, manifest)
    with Batch(checkpoint, config["workers"]) as batch:
        run_all(batch, config, output)
    trace_fields = ["run_id", "generation", "evaluations", "best_so_far", "generation_best", "average_feasible",
                    "worst_feasible", "feasibility_rate", "diversity"]
    with gzip.open(output/"convergence_histories.csv.gz", "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, trace_fields, lineterminator="\n")
        writer.writeheader()
        for item in sorted(checkpoint.path.glob("*.gz")):
            with gzip.open(item, "rt", encoding="utf-8") as source:
                row, _, points = json.load(source)
            writer.writerows(row | {"run_id": item.name.split(".")[0]} for row in points)
    summary = checkpoint.finish()
    atomic_json(output/"experiment_metadata.json", manifest | {"namespace": checkpoint.namespace, **summary, "completed": True})
    print(f"Selesai: {summary['physical_runs']} checkpoint fisik di {output}.", flush=True)


if __name__ == "__main__":
    main()
