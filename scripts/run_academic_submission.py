"""Reproduce the corrected week-5 submission without changing historical artifacts."""
import argparse
from collections import Counter
from dataclasses import asdict, replace
from datetime import datetime, time, timedelta
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from scripts.dataset import ROOT, read_csv
from scripts.audit_corrected_regular import DEMAND_FILE, checksum
from piketopt.data_loader import load_dataset
from piketopt.experiments.benchmark import budget, exact_metrics, measure
from piketopt.experiments.metrics import fairness
from piketopt.history import Ledger
from piketopt.regular import RegularProblem
from piketopt.reporting import code_version, write_csv, write_json
from piketopt.rescheduling.experiments import config_selected, run_row
from piketopt.rescheduling.fixtures import ADMIN, leave_for
from piketopt.rescheduling.models import FEASIBLE, REGULAR, WIB, Snapshot
from piketopt.rescheduling.service import ScheduleService
from piketopt.roan import RoanProblem

SEEDS = (42, 101, 202)
PRIMARY = SEEDS[0]
DEMAND = "kebutuhan_reguler_mingguan"


def corrected_week():
    dataset = load_dataset("b_with_history")
    source = ROOT / "data" / dataset.scenario / DEMAND_FILE
    version = ROOT / "results/phase6_3c_1_1/research_corrected_demand_v2" / DEMAND_FILE
    def by_key(path):
        return {(r["semester_id"], r["minggu"], r["slot_id"]): r for r in read_csv(path, DEMAND)}
    original, corrected = by_key(source), by_key(version)
    changed = ("2026-GENAP", 5, "R001")
    if (original.keys() != corrected.keys()
            or [key for key in original if original[key] != corrected[key]] != [changed]
            or original[changed]["kebutuhan_petugas"] != 3
            or original[changed] | {"kebutuhan_petugas": 2} != corrected[changed]):
        raise ValueError("Dataset terkoreksi tidak sesuai dengan perubahan terdokumentasi R001.")
    week = dataset.week(5, "2026-GENAP")
    week = replace(week, demand={slot: corrected[(week.semester, week.number, slot)] for slot in week.demand})
    return dataset, week, {"original_sha256": checksum(source), "corrected_sha256": checksum(version)}


def compare(problem, kind):
    results, traces, primary_schedule = [], [], None
    for method, seed in [("exact", None), ("greedy", None)] + [
        (method, seed) for seed in SEEDS for method in ("ga", "random_search")
    ]:
        ga, ops = config_selected(kind, seed if seed is not None else PRIMARY)
        row, chromosome, trace = measure(problem, {
            "solver": method, "seed": seed, "ga": asdict(ga), "ops": asdict(ops),
            "budget": budget(ga), "context": "corrected_week_5",
        })
        if row["status"] != "LAYAK" or row["violations"]:
            raise ValueError(f"{kind}/{method}/{seed}: {row}")
        results.append(exact_metrics(row, trace, results[0]["fitness"] if results else row["fitness"]))
        if method == "ga" and seed == PRIMARY:
            primary_schedule = problem.decode(chromosome)
        traces.extend({"module": kind, "solver": method, "seed": seed, **point} for point in trace)
        print(kind, method, seed, row["fitness"], round(row["runtime_sec"], 3), flush=True)
    return results, traces, primary_schedule


def bridge(week, ledger, schedule):
    published = datetime.combine(week.monday - timedelta(days=3), time(8), WIB)
    snapshot = Snapshot.from_rows(week, REGULAR, schedule, published)
    prior_entries = len(ledger.records)
    service = ScheduleService(week, snapshot, ledger)
    for target in snapshot.assignments:
        occupied = {row.santri_id for row in snapshot.assignments if row.starts == target.starts}
        if any(week.regular_eligible(target.key, person, target.posisi) for person in sorted(week.people.keys() - occupied)):
            break
    else:
        raise ValueError("Tidak ada kasus penggantian satu posisi yang representatif.")
    at = leave_for(service, target, "AKADEMIK-REG-01")
    exact = service.preview_regular_repair(at, "exact")
    ga = service.preview_regular_repair(at, "ga", config=config_selected("regular", PRIMARY)[0])
    results = [run_row("satu_izin", service, preview, exact.fitness) for preview in (exact, ga)]
    if any(row["status"] != FEASIBLE for row in results):
        raise ValueError("Perbaikan jadwal harus layak pada fixture.")
    service.apply_schedule_revision(exact.preview_id, ADMIN, at, "Penggantian lokal untuk eksperimen sintetis.")
    miss = next(row for row in reversed(service.snapshot.assignments) if row.assignment_id != target.assignment_id)
    events = []
    for row in service.snapshot.assignments:
        status, worker = ("DIGANTIKAN", row.santri_id) if row.assignment_id == target.assignment_id else (
            ("TIDAK_HADIR_TANPA_IZIN", None) if row == miss else ("SELESAI", row.santri_id)
        )
        events.append(service.confirm_actual_execution(
            row.assignment_id, worker, status, ADMIN, row.starts + timedelta(minutes=30)
        ))
    loads, frequencies = service.ledger.totals(week)
    summary = {
        "slot": target.key, "prior_history_entries": prior_entries, "ledger_after_regular": len(service.ledger.records),
        "replaced": sum(row["status_pelaksanaan"] == "DIGANTIKAN" for row in events),
        "confirmed_workers": sum(bool(row["santri_pelaksana"]) for row in events),
        "unexcused": sum(row["status_pelaksanaan"] == "TIDAK_HADIR_TANPA_IZIN" for row in events),
        "actual_load_before_roan": fairness(loads.values()), "actual_regular_frequency": fairness(frequencies.values()),
    }
    return service.update_student_state(), results, events, summary


def charts(output, results, traces, integration):
    plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), layout="constrained")
    for axis, (kind, title) in zip(axes, (("regular", "Reguler"), ("roan", "Roan"))):
        for method, label, color in (("ga", "GA", "#183D3D"), ("random_search", "Acak", "#a45c2b")):
            rows = [r for r in traces if (r["module"], r["solver"], r["seed"]) == (kind, method, PRIMARY)]
            reached = next(row["evaluations"] for row in results
                           if (row["module"], row["solver"], row["ga_seed"]) == (kind, method, PRIMARY))
            counts = [row["evaluations"] for row in rows]
            scores = [row["best_so_far"] for row in rows]
            if counts[-1] < reached:
                counts.append(reached)
                scores.append(scores[-1])
            axis.step(counts, scores, where="post", color=color, label=f"{label} · seed {PRIMARY}", linewidth=2)
        optimum = next(r["fitness"] for r in results if (r["module"], r["solver"]) == (kind, "exact"))
        axis.axhline(optimum, linestyle="--", color="#536568", label="Eksak" if kind == "regular" else "Hungarian")
        axis.set(title=title, xlabel="Evaluasi objektif", ylabel="Penalti terbaik sejauh ini")
        axis.grid(axis="y", alpha=.2)
        axis.legend(fontsize=9)
    fig.suptitle("Konvergensi pada dataset terkoreksi · minggu 5", fontweight="bold")
    for extension in ("png", "svg"):
        fig.savefig(output / f"convergence.{extension}", dpi=200)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.6), layout="constrained")
    before, after = integration["actual_load_before_roan"], integration["projected_load_after_roan"]
    for axis, (key, label) in zip(axes, (("variance", "Varians populasi"), ("gini", "Gini beban"))):
        bars = axis.bar(["Aktual\nsebelum Roan", "Proyeksi\nsetelah Roan"], [before[key], after[key]],
                        color=["#93B1A6", "#183D3D"], width=.55)
        axis.bar_label(bars, fmt="%.4f", padding=4)
        axis.set(ylabel=label, ylim=(0, max(before[key], after[key]) * 1.22))
        axis.grid(axis="y", alpha=.18)
    fig.suptitle("Pemerataan beban · 98 santri sintetis", fontweight="bold")
    for extension in ("png", "svg"):
        fig.savefig(output / f"fairness.{extension}", dpi=200)
    plt.close(fig)
    for name in ("convergence.svg", "fairness.svg"):
        path = output / name
        svg = path.read_text(encoding="utf-8")
        path.write_text("\n".join(line.rstrip() for line in svg.splitlines()) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error("Gunakan direktori keluaran kosong.")
    start = perf_counter()
    dataset, week, hashes = corrected_week()
    ledger = Ledger.before_week(dataset, week)
    regular, regular_trace, schedule = compare(RegularProblem(week, ledger.state(week)), "regular")
    slot_counts = Counter(row["slot_id"] for row in schedule)
    if max(slot_counts.values()) > 2:
        raise ValueError("Jadwal Reguler melampaui dua pekerja.")
    state, repair, events, integration = bridge(week, ledger, schedule)
    problem = RoanProblem(week, state)
    roan, roan_trace, sunday = compare(problem, "roan")
    primary = next(row for row in roan if (row["solver"], row["ga_seed"]) == ("ga", PRIMARY))
    integration.update(
        people=len(week.people), regular_workers=len(schedule), slots=len(week.slots),
        max_workers_per_slot=max(slot_counts.values()), roan_assignments=len(sunday), roan_tasks=len(week.jobs),
        priorities=primary["priorities"], priority_fulfillment=primary["priority_fulfillment"],
        projected_load_after_roan={key.removeprefix("all_active_"): value for key, value in primary.items()
                                   if key.startswith("all_active_")},
    )
    write_json(output / "experiment.json", {
        "source_commit": code_version(), "dataset": hashes, "seeds": list(SEEDS), "primary_seed": PRIMARY,
        "regular": regular, "roan": roan, "integration": integration, "repair": repair,
        "runtime_sec": perf_counter() - start,
    })
    columns = ("module", "solver", "ga_seed", "status", "violations", "coverage", "budget",
               "evaluations", "fitness", "absolute_gap", "runtime_sec")
    write_csv(output / "comparison.csv", [{key: row.get(key) for key in columns} for row in regular + roan])
    write_csv(output / "convergence.csv", regular_trace + roan_trace)
    write_csv(output / "regular.csv", schedule)
    write_csv(output / "actual_regular_simulated.csv", events)
    write_csv(output / "roan.csv", sunday)
    charts(output, regular + roan, regular_trace + roan_trace, integration)


if __name__ == "__main__":
    main()
