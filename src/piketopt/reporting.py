"""Ekspor luaran mesin dan metadata reproduksi."""

import csv
import json
import subprocess
from dataclasses import asdict
from pathlib import Path

from . import __version__

REGULAR_FORMULA = {
    "F": "weighted mean population variance; F_max = sum(n_g*(max_i(h_i+q_i)-min_i(h_i))^2/4)/N",
    "G": "previous-week confirmed regular workers / required positions",
    "E": "sum(max(weekly_assignments_i-1,0)) / required positions; active only with repeat opportunity",
}
ROAN_FORMULA = {
    "B": "population variance; B_max = (max(base)-min(base)+max(weight)-min(weight))^2/4",
    "R": "repeated categories / participants with prior confirmed category",
    "C": "total complex cost / (participant count * maximum configured cost)",
    "K": "unfulfilled Ndalem priority / priority participants with eligible Ndalem",
}


def write_csv(path, rows, empty_fields=()):
    rows = list(rows)
    fields = list(dict.fromkeys(key for row in rows for key in row)) if rows else list(empty_fields)
    with path.open("w", encoding="utf-8", newline="") as stream:
        if fields:
            writer = csv.DictWriter(stream, fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def read_rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def code_version():
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        status = subprocess.check_output(["git", "diff", "HEAD", "--name-only", "--", "src", "scripts", "pyproject.toml"],
                                         text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return {"package": __version__, "git_commit": None}
    return {"package": __version__, "git_commit": commit, "tracked_code_dirty": bool(status)}


def run_metadata(week, config, **extra):
    return {"scenario": week.scenario, "semester": week.semester, "week": week.number,
            "monday": week.monday.isoformat(), "ga": asdict(config), "dataset_seed": week.config["random_seed"],
            "normalization": {"regular": REGULAR_FORMULA, "roan": ROAN_FORMULA},
            "complex_costs": week.config["preferensi_kompleks"], "code_version": code_version(), **extra}


def details_row(metrics):
    return {component + "_" + label: value for label in ("raw", "normalized", "weights")
            for component, value in metrics[label].items()}


def export_result(directory, kind, problem, result, baselines):
    directory.mkdir(parents=True, exist_ok=True)
    details = problem.evaluate(result.best.chromosome, detailed=True)
    baselines[0].update(details_row(details))
    schedule = result.schedule
    write_csv(directory / f"jadwal_{kind}.csv", schedule,
              ("semester_id", "minggu", "tanggal", "santri_id", "assignment_id"))
    write_csv(directory / f"evaluasi_{kind}.csv", baselines)
    write_csv(directory / f"konvergensi_{kind}.csv", result.convergence)
    task_mapping = list(problem.tasks) if kind == "roan" else None
    write_json(directory / f"detail_{kind}.json", details | {"chromosome": list(result.best.chromosome),
               "students": list(problem.students), "tasks": task_mapping, "evaluations": result.evaluations,
               "runtime_sec": result.runtime, "violations": list(problem.validate(result.best.chromosome))})
    if kind == "reguler":
        write_csv(directory / "frekuensi_per_kelompok.csv", details["groups"])
        groups = {index: group for group, members in problem.groups.items() for index in members}
        write_csv(directory / "frekuensi_reguler_individu.csv", [
            {"santri_id": person, "kelompok": groups[i], "sebelum": details["frequency_before"][i],
             "proyeksi": details["frequency_projected"][i]}
            for i, person in enumerate(problem.students)
        ])
    else:
        write_csv(directory / "beban_proyeksi_roan.csv", [
            {"santri_id": person, "beban_sebelum": before, "beban_proyeksi": projected}
            for person, before, projected in zip(problem.students, details["workload_before"], details["workload_projected"])
        ])
    return details
