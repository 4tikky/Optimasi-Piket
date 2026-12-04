"""Protokol penelitian dengan pemisahan tuning dan evaluasi."""

from dataclasses import asdict, replace
from time import perf_counter

from ..config import GAConfig, InfeasibleProblem
from ..data_loader import load_dataset
from ..history import Ledger, simulate
from ..regular import RegularProblem, DEFAULT_WEIGHTS as REGULAR_WEIGHTS
from ..roan import RoanProblem, DEFAULT_WEIGHTS as ROAN_WEIGHTS
from .benchmark import budget, components, exact_metrics
from .metrics import fairness, holm, improvement, paired
from .operators import Operators
from .runner import atomic_json, digest, save, summarize
from .tuning import specs, study

ORIGINAL = GAConfig()
DEFAULT_OPS = Operators()
MODULES = ("regular", "roan")
SCENARIOS = {
    "a_cold_start": (1,), "b_with_history": (5,), "c_reguler_ringan": (1,), "c_reguler_buntu": (1,),
    "c_reguler_disetujui": (1,), "c_roan_3": (1,), "c_roan_10": (1,), "d_transisi_libur": (1, 2),
}
ROAN_PROFILES = {
    "default": (.40,.25,.25,.10), "balanced": (.25,.25,.25,.25), "workload": (.55,.20,.15,.10),
    "rotation": (.25,.45,.20,.10), "complex": (.25,.20,.45,.10), "priority": (.30,.15,.15,.40),
}


def selected_config(selected):
    return GAConfig(**selected["ga"]), Operators(**selected["ops"])


def execute(batch, problem, requests, optimum=None):
    results = batch.run(problem, [spec for _, spec in requests])
    return [(exact_metrics(row, trace, optimum) | {"method": label}, ch, trace)
            for (label, _), (row, ch, trace) in zip(requests, results)]


def requests_ga(label, config, ops, seeds, context, execution_seed=None):
    return [(label, spec) for spec in specs(config, ops, seeds, context, execution_seed)]


def anchors(batch, data, cfg):
    week = data.week(5)
    ledger = Ledger.before_week(data, week)
    regular = RegularProblem(week, ledger.state(week))
    (anchor, chromosome, _), = execute(batch, regular, requests_ga("original_ga", ORIGINAL, DEFAULT_OPS, [42], "reg_b5"))
    if chromosome is None:
        raise RuntimeError("GA jangkar gagal membentuk konteks Roan.")
    schedule = regular.decode(chromosome)
    ledger.append(simulate(week, schedule, cfg["execution_seed"], "leave_and_miss"))
    roan = RoanProblem(week, ledger.state(week, True))
    return week, schedule, anchor, {"regular": regular, "roan": roan}


def get_exact(batch, p, context, execution_seed):
    return execute(batch, p, [("exact", {"solver": "exact", "context": context,
                                       "execution_seed": execution_seed})])[0][0]["fitness"]


def baseline_benchmark(batch, p, picked, test, context, execution_seed, optimum):
    config, ops = selected_config(picked)
    methods = [(method, {"solver": method, "context": context, "execution_seed": execution_seed})
               for method in ("reference", "greedy", "exact")]
    methods += [(method, {"solver": method, "context": context, "execution_seed": execution_seed,
                          "seed": seed, "budget": count})
                for method, count in (("random", 1), ("random_search", budget(config))) for seed in test]
    methods += requests_ga("original_ga", ORIGINAL, DEFAULT_OPS, test, context, execution_seed)
    baseline = [row for row, _, _ in execute(batch, p, methods, optimum)]
    tuned = [row for row, _, _ in execute(
        batch, p, requests_ga("tuned_ga", config, ops, test, context, execution_seed), optimum)]
    by_method = {(row["method"], row["ga_seed"]): row["fitness"] for row in baseline}
    for row in baseline + tuned:
        row["split"] = "held_out"
        for label in ("random", "random_search", "original_ga", "reference", "greedy", "exact"):
            prior = by_method.get((label, row["ga_seed"]), by_method.get((label, None)))
            row[f"improvement_vs_{label}_pct"] = improvement(prior, row["fitness"])
    return baseline, baseline + tuned


def sensitivity(batch, week, data, schedule, selected, cfg):
    seed = cfg["execution_seed"]
    ledger = Ledger.before_week(data, week)
    history = ledger.state(week)
    ledger.append(simulate(week, schedule, seed, "leave_and_miss"))
    state = ledger.state(week, True)
    common = {"regular": RegularProblem(week, history), "roan": RoanProblem(week, state)}
    output = []
    for module in MODULES:
        config, ops = selected_config(selected[module])
        profiles = ({name: dict(zip(REGULAR_WEIGHTS, weights)) for name, weights in {
            "balanced": (.5,.5,.1), "default": (.8,.2,.1), "strong_fairness": (.9,.1,.1)}.items()}
            if module == "regular" else {key: dict(zip(ROAN_WEIGHTS, value)) for key, value in ROAN_PROFILES.items()})
        for name, weights in profiles.items():
            p = RegularProblem(week, history, weights) if module == "regular" else RoanProblem(week, state, weights)
            context = "reg_b5" if module == "regular" else "roan_full"
            requests = requests_ga("tuned_ga", config, ops, cfg["evaluation_seeds"], context,
                                   None if module == "regular" else seed)
            for row, chromosome, _ in execute(batch, p, requests):
                if chromosome is not None:
                    row["common_fitness"] = common[module].evaluate(chromosome)
                output.append(row | {"profile": name})
    return output


def robustness(batch, selected, cfg):
    output = []
    seed = cfg["execution_seed"]
    for scenario, weeks in SCENARIOS.items():
        dataset = load_dataset(scenario)
        for number in weeks:
            week = dataset.week(number)
            ledger = Ledger.before_week(dataset, week)
            history = ledger.state(week)
            config, ops = selected_config(selected["regular"])
            # G tidak informatif tanpa minggu sebelumnya di cold start.
            weights = {"F": 1., "G": 0., "E": .1} if scenario == "a_cold_start" else None
            started = perf_counter()
            try:
                reg = RegularProblem(week, history, weights)
            except InfeasibleProblem as error:
                for ga_seed in cfg["robustness_seeds"]:
                    key = batch.checkpoint.key(("robust_infeasible", scenario, number, ga_seed))
                    cached = batch.checkpoint.get(key)
                    if cached is not None:
                        output.append(cached[0])
                        continue
                    row = {"module": "regular", "method": "tuned_ga", "scenario": scenario, "run_id": key,
                                   "semester": week.semester, "week": number, "status": "TIDAK_LAYAK",
                                   "ga_seed": ga_seed, "execution_seed": seed, "fitness": None,
                                   "detail": str(error), "coverage": None, "evaluations": 0, "budget": budget(config),
                                   "ga_config": asdict(config) | {"random_seed": ga_seed},
                                   "objective_weights": weights or REGULAR_WEIGHTS,
                                   "runtime_sec": perf_counter() - started,
                                   "operator_configuration": {"crossover": "block", "mutation": "slot_resampling"}}
                    batch.checkpoint.put(key, (row, None, []))
                    output.append(row)
            else:
                context = "robust_regular"
                optimum = get_exact(batch, reg, context, None)
                req = requests_ga("tuned_ga", config, ops, cfg["robustness_seeds"], context)
                results = execute(batch, reg, req, optimum)
                output.extend(result[0] for result in results)
                # Satu publikasi yang sama menjadi lingkungan Roan bagi semua seed di skenario ini.
                chromosome = next((ch for _, ch, _ in results if ch is not None), None)
                if chromosome is not None:
                    ledger.append(simulate(week, reg.decode(chromosome), seed, "leave_and_miss"))
            config, ops = selected_config(selected["roan"])
            p = RoanProblem(week, ledger.state(week, True))
            context = "robust_roan_" + digest(ledger.records)[:12]
            optimum = get_exact(batch, p, context, seed)
            output.extend(row for row, _, _ in execute(batch, p, requests_ga(
                "tuned_ga", config, ops, cfg["robustness_seeds"], context, seed), optimum))
    return output


def ablation(batch, week, data, schedule, selected, cfg):
    output = []
    _, improved = selected_config(selected["roan"])
    variants = ("A_histori", "B_beban", "C_beban_prioritas")
    fixed = replace(ORIGINAL, generations=cfg["screen_generations"])
    for execution_seed in cfg["ablation_execution_seeds"]:
        ledger = Ledger.before_week(data, week)
        ledger.append(simulate(week, schedule, execution_seed, "leave_and_miss"))
        state = ledger.state(week, True)
        full = RoanProblem(week, state)
        full_context = f"ablation_{execution_seed}_C"
        optimum = get_exact(batch, full, full_context, execution_seed)
        for variant in variants:
            p = full if variant.startswith("C") else RoanProblem(
                week, state, include_workload=variant.startswith("B"), include_priority=False)
            context = f"ablation_{execution_seed}_{variant[0]}"
            req = requests_ga("original_ops", fixed, DEFAULT_OPS, cfg["evaluation_seeds"], context, execution_seed)
            req += requests_ga("selected_ops", fixed, improved, cfg["evaluation_seeds"], context, execution_seed)
            for row, chromosome, _ in execute(batch, p, req):
                augmented = row | {"variant": variant, "training_fitness": row["fitness"],
                                   "common_objective_weights": full.weights}
                if chromosome is not None:
                    augmented.update(components(full, chromosome))
                    augmented["fitness"] = full.evaluate(chromosome)
                augmented = exact_metrics(augmented, [], optimum)
                output.append(augmented)
    return output


def multiweek(batch, data, selected, cfg):
    dataset = data.extend_for_demo(4 + cfg["horizon"])
    output = []
    for rep in cfg["multiweek_seeds"]:
        for strategy in ("random", "greedy", "original_ga", "tuned_ga", "tuned_integrated", "exact"):
            ledger = Ledger.before_week(dataset, dataset.week(5))
            for number in range(5, 5 + cfg["horizon"]):
                week = dataset.week(number)
                seed = rep + number - 5
                execution = cfg["execution_seed"] + rep + number - 5
                reg = RegularProblem(week, ledger.state(week))
                ctx = f"multi_{strategy}_{rep}_{digest(ledger.records)[:10]}"
                regular_row, regular_ch = multi_solver(batch, reg, strategy, seed, execution, ctx, selected["regular"])
                if regular_ch is None:
                    output.append(regular_row | {"replication": rep, "strategy": strategy, "module": "combined"})
                    break
                ledger.append(simulate(week, reg.decode(regular_ch), execution, "leave_and_miss"))
                integrated = strategy != "tuned_ga"
                roan = RoanProblem(week, ledger.state(week, True), include_workload=integrated, include_priority=integrated)
                roan_row, roan_ch = multi_solver(batch, roan, strategy, seed, execution, ctx, selected["roan"])
                if roan_ch is None:
                    output.append(roan_row | {"replication": rep, "strategy": strategy, "module": "combined"})
                    break
                full = RoanProblem(week, ledger.state(week, True))
                projected = components(full, roan_ch)
                completion = simulate(week, roan.decode(roan_ch), execution, kind="ROAN")
                ledger.append(completion)
                workload, frequencies = ledger.totals(week)
                output.append(roan_row | {
                    "replication": rep, "strategy": strategy, "regular_run_id": regular_row["run_id"],
                    "regular_operator_configuration": regular_row["operator_configuration"],
                    "regular_objective_weights": regular_row["objective_weights"],
                    "regular_budget": regular_row["budget"], "regular_evaluations": regular_row["evaluations"],
                    "regular_runtime_sec": regular_row["runtime_sec"], "regular_fitness": regular_row["fitness"],
                    "roan_runtime_sec": roan_row["runtime_sec"], "runtime_total_sec": regular_row["runtime_sec"] + roan_row["runtime_sec"],
                    "regular_coverage": regular_row["coverage"], "roan_coverage": roan_row["coverage"],
                    "regular_unfilled_execution": 5, "roan_unfilled_execution": len(roan_ch) - len(completion),
                    "priority_fulfillment": projected["priority_fulfillment"], "repetition_rate": projected["R_normalized"],
                    "history_records": len(ledger.records),
                    "total_completed_regular": sum(frequencies.values()),
                    "total_workload": sum(workload.values()),
                    **{f"actual_workload_{key}": value for key, value in fairness(workload.values()).items()},
                    **{f"actual_freq_{key}": value for key, value in fairness(frequencies.values()).items()},
                })
    return output


def multi_solver(batch, p, strategy, seed, execution_seed, context, picked):
    config, ops = selected_config(picked)
    if strategy in {"random", "greedy", "exact"}:
        spec = {"solver": strategy, "context": context, "execution_seed": execution_seed}
        if strategy == "random":
            spec["seed"] = seed
        request = [(strategy, spec)]
    elif strategy == "original_ga":
        request = requests_ga(strategy, ORIGINAL, DEFAULT_OPS, [seed], context, execution_seed)
    else:
        request = requests_ga(strategy, config, ops, [seed], context, execution_seed)
    optimum = get_exact(batch, p, context, execution_seed)
    (row, ch, _), = execute(batch, p, request, optimum)
    return row, ch


def statistics(final, ablation_rows):
    comparisons = []
    for module in MODULES:
        by_method = {method: {r["ga_seed"]: r["fitness"] for r in final
                              if r["module"] == module and r["method"] == method and r["fitness"] is not None}
                     for method in ("tuned_ga", "original_ga")}
        comparisons.append(paired(f"{module}: tuned - original", by_method["tuned_ga"], by_method["original_ga"]))
    for method in ("selected_ops", "original_ops"):
        per_variant = {}
        for variant in ("A_histori", "B_beban", "C_beban_prioritas"):
            seed_values = {}
            for row in ablation_rows:
                if row["variant"] == variant and row["method"] == method and row["fitness"] is not None:
                    seed_values.setdefault(row["ga_seed"], []).append(row["fitness"])
            per_variant[variant] = {key: sum(values) / len(values) for key, values in seed_values.items()}
        for reference in ("A_histori", "B_beban"):
            comparisons.append(paired(f"ablation {method}: C - {reference[0]}",
                                      per_variant["C_beban_prioritas"], per_variant[reference]))
    return holm(comparisons)


def run_all(batch, cfg, output):
    dataset = load_dataset()
    week, schedule, _, contexts = anchors(batch, dataset, cfg)
    picked, op_rows, op_summary, tune_rows, tune_summary, optimal = {}, [], [], [], [], {}
    for module, p in contexts.items():
        label, seed = ("reg_b5", None) if module == "regular" else ("roan_full", cfg["execution_seed"])
        optimum = optimal[module] = get_exact(batch, p, label, seed)
        result = study(batch, p, cfg, label, optimum, seed, module == "regular")
        picked[module] = result["selected"]
        op_rows.extend(result["operator_rows"])
        op_summary.extend(result["operator_summary"])
        tune_rows.extend(result["tuning_rows"])
        tune_summary.extend(result["tuning_summary"])
    for folder, name, rows in (
        ("operators", "operator_runs", op_rows), ("operators", "operator_summary", op_summary),
        ("tuning", "tuning_runs", tune_rows), ("tuning", "tuning_summary", tune_summary),
    ):
        save(output / folder / f"{name}.csv", rows)
    atomic_json(output / "selected_configurations.json", picked)
    batch.checkpoint.stage("development_frozen", op_rows + tune_rows)
    baseline, final = [], []
    for module, p in contexts.items():
        label, seed = ("reg_b5", None) if module == "regular" else ("roan_full", cfg["execution_seed"])
        runs = baseline_benchmark(batch, p, picked[module], cfg["evaluation_seeds"], label, seed, optimal[module])
        baseline.extend(runs[0])
        final.extend(runs[1])
    for stage, rows in (("baseline", baseline), ("final_evaluation", final)):
        save(output / stage / f"{stage}_runs.csv", rows)
        save(output / stage / f"{stage}_summary.csv", summarize(rows, "module", "method"))
        batch.checkpoint.stage(stage, rows)
    sensitivity_rows = sensitivity(batch, week, dataset, schedule, picked, cfg)
    save(output / "sensitivity/weight_sensitivity.csv", sensitivity_rows)
    batch.checkpoint.stage("sensitivity", sensitivity_rows)
    robust = robustness(batch, picked, cfg)
    save(output / "robustness/robustness_results.csv", robust)
    batch.checkpoint.stage("robustness", robust)
    integrations = ablation(batch, week, dataset, schedule, picked, cfg)
    save(output / "ablation/integration_ablation_runs.csv", integrations)
    save(output / "ablation/integration_ablation_summary.csv", summarize(integrations, "method", "variant"))
    batch.checkpoint.stage("ablation", integrations)
    weeks = multiweek(batch, dataset, picked, cfg)
    save(output / "multiweek/multiweek_comparison.csv", weeks)
    batch.checkpoint.stage("multiweek", weeks)
    save(output / "statistical_analysis.csv", statistics(final, integrations))
    return {"selected": picked, "baseline": baseline, "final": final, "operators": op_rows, "tuning": tune_rows,
            "sensitivity": sensitivity_rows, "robustness": robust, "ablation": integrations, "multiweek": weeks}
