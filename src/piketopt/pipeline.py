"""GA reguler → publikasi → pelaksanaan aktual → GA Roan → ledger minggu selanjutnya."""

from dataclasses import replace
from statistics import pvariance
from time import perf_counter

from .baselines import compare
from .ga import run_ga
from .history import Ledger, confirm_schedule, simulate, state_rows
from .regular import RegularProblem
from .reporting import export_result, run_metadata, write_csv, write_json
from .roan import RoanProblem


def regular_run(week, ledger, config, output):
    problem = RegularProblem(week, ledger.state(week))
    result = run_ga(problem, config)
    details = export_result(output, "reguler", problem, result, compare(problem, result, config.random_seed, True))
    return result, details


def roan_run(week, ledger, config, output):
    problem = RoanProblem(week, ledger.state(week, include_current_regular=True))
    result = run_ga(problem, config)
    details = export_result(output, "roan", problem, result, compare(problem, result, config.random_seed, False))
    return problem, result, details


def integration_ablation(week, state, full_problem, full_result, config, output):
    variants = [
        ("A_histori", False, False),
        ("B_beban_aktual", True, False),
        ("C_beban_dan_prioritas", True, True),
    ]
    rows = []
    for name, workload, priority in variants:
        problem = full_problem if priority else RoanProblem(week, state, include_workload=workload, include_priority=priority)
        result = full_result if priority else run_ga(problem, config)
        metrics = full_problem.evaluate(result.best.chromosome, detailed=True)
        rows.append({
            "varian": name, "fitness_konteks_penuh": metrics["fitness"], "varian_beban": metrics["raw"]["B"],
            "simpangan_baku": metrics["std_projected"], "varian_semua_santri": metrics["variance_all_active"],
            "pengulangan_kategori": metrics["normalized"]["R"], **metrics["placement"],
            "prioritas_terpenuhi": metrics["priority_fulfillment"], "prioritas_total": metrics["denominators"]["K"],
            "runtime_detik": result.runtime, "evaluasi": result.evaluations,
            "pelanggaran": len(full_problem.validate(result.best.chromosome)),
        })
        write_csv(output / f"jadwal_roan_{name}.csv", result.schedule)
    write_csv(output / "evaluasi_integrasi.csv", rows)
    return rows


def integrated_run(week, ledger, config, output, execution_seed=2026, fixture="leave_and_miss",
                   confirmations=None, complete_roan=True, ablation=True):
    start = perf_counter()
    # Buktikan dua input layak sebelum ada publikasi atau mutasi ledger.
    before = ledger.state(week)
    RoanProblem(week, before)
    regular, regular_details = regular_run(week, ledger, config, output)
    records = (confirm_schedule(week, regular.schedule, confirmations) if confirmations is not None
               else simulate(week, regular.schedule, execution_seed, fixture))
    # Transaksi in-memory. Jika GA Roan gagal, ledger pemanggil tetap utuh.
    working = Ledger(ledger.records)
    working.append(records)
    current = working.state(week, include_current_regular=True)
    write_csv(output / "pelaksanaan_reguler_simulasi.csv", records)
    write_csv(output / "kondisi_penghubung.csv", state_rows(current))
    problem, roan, roan_details = roan_run(week, working, config, output)
    rows = integration_ablation(week, current, problem, roan, config, output) if ablation else []
    roan_execution = simulate(week, roan.schedule, execution_seed, kind="ROAN") if complete_roan else []
    working.append(roan_execution)
    ledger.append(records + roan_execution)
    workload, frequency = working.totals(week)
    write_csv(output / "riwayat_simulasi.csv", working.records)
    write_csv(output / "kondisi_aktual_akhir.csv", [
        {"santri_id": person, "beban_aktual": value, "frekuensi_reguler": frequency[person]}
        for person, value in workload.items()
    ])
    write_json(output / "run_metadata.json", run_metadata(
        week, config, status="LAYAK", execution_seed=execution_seed, execution_profile=(
            "explicit" if confirmations is not None else fixture
        ), confirm_roan_simulation=complete_roan, regular_weights=regular_details["weights"],
        roan_weights=roan_details["weights"], regular_bound=regular_details["bound_F"],
        roan_denominators=roan_details["denominators"], regular_runtime_sec=regular.runtime,
        roan_runtime_sec=roan.runtime, runtime_sec=perf_counter() - start,
        regular_evaluations=regular.evaluations, roan_evaluations=roan.evaluations, ablation=bool(rows)
    ))
    return {
        "regular_genes": len(regular.best.chromosome), "roan_genes": len(roan.best.chromosome),
        "regular_fitness": regular.best.fitness, "roan_fitness": roan.best.fitness,
        "workload_before_roan_variance": roan_details["variance_before"],
        "projected_variance": roan_details["raw"]["B"], "actual_variance_all_active": pvariance(workload.values()),
        "regular_frequency_variance_all_active": pvariance(frequency.values()),
        "confirmed_regular": sum(bool(row["santri_pelaksana"]) for row in records),
        "confirmed_roan": len(roan_execution), "priority": sum(item.priority for item in current.values()),
    }


def multiweek_demo(dataset, first_week, horizon, config, output, execution_seed=2026, fixture="leave_and_miss",
                   semester=None):
    if horizon < 1:
        raise ValueError("Horizon demonstrasi harus positif.")
    started = perf_counter()
    dataset = dataset.extend_for_demo(first_week + horizon - 1)
    start = dataset.week(first_week, semester)
    ledger = Ledger.before_week(dataset, start)
    history_size = len(ledger.records)
    metrics, people = [], []
    for offset in range(horizon):
        week = dataset.week(first_week + offset, semester)
        if week.commitments != start.commitments:
            raise ValueError("Demo multiweek memerlukan komitmen yang sama selama horizon.")
        ga = replace(config, random_seed=config.random_seed + offset)
        execution = execution_seed + offset
        result = integrated_run(week, ledger, ga, output / f"minggu_{week.number:02}", execution,
                                fixture, ablation=False)
        metrics.append({"semester": week.semester, "minggu": week.number, **result,
                        "ga_seed": ga.random_seed, "execution_seed": execution})
        loads, frequencies = ledger.totals(week)
        people.extend({"minggu": week.number, "santri_id": person, "beban_aktual": load,
                       "frekuensi_reguler": frequencies[person]} for person, load in loads.items())
    write_csv(output / "evaluasi_multiweek.csv", metrics)
    write_csv(output / "distribusi_multiweek.csv", people)
    write_csv(output / "riwayat_simulasi.csv", ledger.records)
    write_json(output / "run_metadata.json", run_metadata(start, config, status="LAYAK", horizon=horizon,
               execution_seed=execution_seed, execution_profile=fixture, historical_records_at_start=history_size,
               runtime_sec=perf_counter() - started,
               weekly_seeds=[{"week": row["minggu"], "ga": row["ga_seed"], "execution": row["execution_seed"]}
                             for row in metrics]))
    return metrics
