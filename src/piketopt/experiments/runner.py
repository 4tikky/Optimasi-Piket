"""Checkpoint atomik, validasi protokol, dan ekspor eksperimen."""

import gzip
import hashlib
import json
import os
import platform
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from importlib.metadata import version
from pathlib import Path

from ..reporting import write_csv
from .benchmark import measure
from .metrics import describe


def json_text(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False)


def digest(data):
    return hashlib.sha256(json_text(data).encode()).hexdigest()


def fingerprint(root, files):
    h = hashlib.sha256()
    for path in sorted(files):
        h.update(path.relative_to(root).as_posix().encode())
        h.update(b"\0")
        h.update(path.read_bytes())
    return h.hexdigest()


def protocol(config):
    dev, test = config["development_seeds"], config["evaluation_seeds"]
    if not dev or not test or set(dev) & set(test) or len(set(dev)) != len(dev) or len(set(test)) != len(test):
        raise ValueError("Seed development dan held-out harus unik, terisi, dan tidak bertumpang tindih.")
    for key in ("robustness_seeds", "multiweek_seeds"):
        if (not config[key] or not set(config[key]) <= set(test) or len(set(config[key])) != len(config[key])):
            raise ValueError(f"{key} harus berupa subset unik seed held-out.")
    for key in ("development_seeds", "evaluation_seeds", "ablation_execution_seeds"):
        if any(type(seed) is not int or seed < 0 for seed in config[key]) or not config[key]:
            raise ValueError(f"{key} harus berisi seed integer nonnegatif.")
    if config["workers"] < 1 or config["horizon"] < 1 or config["screen_generations"] < 1 or config["shortlist"] < 1:
        raise ValueError("Jumlah worker, horizon, generasi, dan shortlist harus positif.")
    return config


def atomic_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


class Checkpoint:
    def __init__(self, output, manifest):
        self.output = Path(output)
        self.path = self.output / "manifests/checkpoints"
        self.path.mkdir(parents=True, exist_ok=True)
        self.manifest = manifest
        self.namespace = digest({key: manifest[key] for key in ("protocol", "dataset_sha256", "source_sha256")})
        metadata = self.output / "experiment_metadata.json"
        if metadata.exists() and json.loads(metadata.read_text())["namespace"] != self.namespace:
            raise ValueError("Konfigurasi atau fingerprint berbeda. Pakai direktori keluaran versi baru.")
        self.current = {}
        self.saved = 0
        self.reused = 0
        self.progress = self.output / "manifests/progress.json"
        if self.progress.exists():
            self.current = json.loads(self.progress.read_text())
        atomic_json(metadata, manifest | {"namespace": self.namespace})

    def key(self, spec):
        return digest((self.namespace, spec))[:32]

    def get(self, ID):
        path = self.path / f"{ID}.json.gz"
        if not path.exists():
            return None
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            self.reused += 1
            return json.load(stream)

    def put(self, ID, result):
        path = self.path / f"{ID}.json.gz"
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(json_text(result).encode(), mtime=0))
        tmp.replace(path)
        self.saved += 1

    def stage(self, label, rows):
        self.current[label] = {"rows": len(rows), "unique_checkpoints": len(list(self.path.glob("*.gz")))}
        atomic_json(self.progress, self.current)
        print(f"{label}: {len(rows)} baris, {self.current[label]['unique_checkpoints']} checkpoint.", flush=True)

    def finish(self):
        return { "physical_runs": len(list(self.path.glob("*.gz"))), "executed_this_invocation": self.saved,
                 "reused_requests_this_invocation": self.reused, "stages": self.current}


def runtime_metadata(config, root, commit):
    return {"protocol": config, "dataset_version": "1.1", "git_commit": commit,
            "dataset_sha256": fingerprint(root, (item for item in (root / "data").rglob("*") if item.is_file())),
            "source_sha256": fingerprint(root, list((root / "src").rglob("*.py")) +
                                         [root/"scripts/dataset.py", root/"scripts/generate_dataset.py"]),
            "python": sys.version, "platform": platform.platform(), "architecture": platform.machine(),
            "logical_cpus": os.cpu_count(), "packages": {key: version(key) for key in ("numpy", "scipy", "pandas", "matplotlib", "pytest")}}


class Batch:
    def __init__(self, checkpoint, workers):
        self.checkpoint = checkpoint
        self.workers = workers
        self.executor = None

    def __enter__(self):
        if self.workers > 1:
            self.executor = ProcessPoolExecutor(max_workers=self.workers)
        return self

    def __exit__(self, *exc_info):
        if self.executor:
            self.executor.shutdown()

    def run(self, problem, specs):
        jobs, ids = {}, []
        for spec in specs:
            key = self.checkpoint.key(spec | {"scenario": problem.week.scenario, "week": problem.week.number,
                                              "semester": problem.week.semester, "weights": problem.weights,
                                              "module": type(problem).__name__})
            ids.append(key)
            if key in jobs:
                continue
            cached = self.checkpoint.get(key)
            if cached is not None:
                jobs[key] = cached
            elif self.executor:
                jobs[key] = self.executor.submit(measure, problem, spec)
            else:
                jobs[key] = self.execute(key, measure(problem, spec))
        futures = {job: key for key, job in jobs.items() if hasattr(job, "result")}
        for job in as_completed(futures):
            key = futures[job]
            jobs[key] = self.execute(key, job.result())
        return [jobs[key] for key in ids]

    def execute(self, key, result):
        row, chromosome, trace = result
        result = row | {"run_id": key}, chromosome, trace
        self.checkpoint.put(key, result)
        return result


def save(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    write_csv(path, [{key: json_text(value) if isinstance(value, (dict, list)) else value
                      for key, value in row.items()} for row in rows])


def summarize(rows, *keys):
    groups = {}
    for row in rows:
        groups.setdefault(tuple(row[key] for key in keys), []).append(row)
    result = []
    for label, group in groups.items():
        feasible = [row for row in group if row["status"] == "LAYAK"]
        quality = describe([row.get("fitness") for row in feasible])
        result.append(dict(zip(keys, label)) | quality | {
            "runs": len(group), "feasible_runs": len(feasible), "feasible_rate": len(feasible) / len(group),
            "infeasible_inputs": sum(row["status"] == "TIDAK_LAYAK" for row in group),
            "search_failures": sum(row["status"] == "PENCARIAN_GAGAL" for row in group),
            "median_runtime_sec": describe([row.get("runtime_sec") for row in feasible])["median"],
            "median_evaluations": describe([row.get("evaluations") for row in feasible])["median"],
            "median_absolute_gap": describe([row.get("absolute_gap") for row in feasible])["median"],
            "median_relative_gap_pct": describe([row.get("relative_gap_pct") for row in feasible])["median"],
            "median_diversity": describe([row.get("final_diversity") for row in feasible])["median"],
            "median_evaluations_to_target": describe([row.get("evaluations_to_target") for row in feasible])["median"],
        })
    return result
