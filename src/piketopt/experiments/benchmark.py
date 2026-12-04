"""Eksekusi satu pencarian dan pengukuran objektif tetap Phase 4."""

from dataclasses import asdict
from random import Random
from time import perf_counter

import numpy as np

from ..baselines import exact_regular, exact_roan, greedy_regular, greedy_roan
from ..config import GAConfig, InfeasibleProblem, SearchFailure
from ..ga import run_ga
from ..regular import RegularProblem
from .metrics import fairness, gap
from .operators import ExperimentalRoan, Operators

DETERMINISTIC = {"reference", "greedy", "exact"}


def budget(config):
    return config.population_size + config.generations * (config.population_size - config.elite_size)


def measure(problem, spec):
    module = "regular" if isinstance(problem, RegularProblem) else "roan"
    method = spec["solver"]
    seed = spec.get("seed")
    config = GAConfig(**(spec.get("ga", {}) | {"random_seed": 42 if seed is None else seed}))
    operators = Operators(**spec.get("ops", {}))
    limit = budget(config) if method == "ga" else spec.get("budget", 1) if method in {"random", "random_search"} else None
    context = spec.get("context", "")
    row = {"module": module, "scenario": problem.week.scenario, "semester": problem.week.semester,
           "week": problem.week.number, "ga_seed": seed, "execution_seed": spec.get("execution_seed"),
           "context": context, "solver": method, "budget": limit, "evaluations": 0,
           "operator_configuration": asdict(operators) if method == "ga" and module == "roan" else (
               {"crossover": "block", "mutation": "slot_resampling"} if method == "ga" else {}
           ),
           "objective_weights": problem.weights,
           "ga_config": asdict(config) if method == "ga" else None,
           **(asdict(config) if method == "ga" else {})}
    chromosome, convergence = None, []
    status, detail = "LAYAK", ""
    best = None
    counters = (0, 0)
    started = perf_counter()
    try:
        if method == "ga":
            experimental = ExperimentalRoan(problem, operators) if module == "roan" else problem
            search = run_ga(experimental, config, mutation_policy=operators.rate if module == "roan" else None)
            chromosome, convergence = search.best.chromosome, search.convergence
            best, row["evaluations"] = search.best.fitness, search.evaluations
            if module == "roan":
                counters = experimental.heuristic_pair_checks, experimental.cost_matrix_cells
        elif method == "reference":
            chromosome = problem.encode(problem.week.regular_reference if module == "regular" else
                                        problem.week.roan_reference)
        elif method == "greedy":
            chromosome = greedy_regular(problem) if module == "regular" else greedy_roan(problem)
        elif method == "exact":
            def counted_score(candidate):
                row["evaluations"] += 1
                return problem.evaluate(candidate)

            chromosome = exact_regular(problem, counted_score) if module == "regular" else exact_roan(problem)
            if chromosome is None:
                status, detail = "TIDAK_BERLAKU", "Slot bergantung atau kandidat lintas komitmen."
        elif method in {"random", "random_search"}:
            rng = Random(seed)
            for i in range(1, limit + 1):
                candidate = problem.initialize(rng)
                if problem.validate(candidate):
                    continue
                score = problem.evaluate(candidate)
                row["evaluations"] += 1
                if best is None or score < best - 1e-14:
                    best, chromosome = score, candidate
                    convergence.append({"generation": None, "evaluations": i, "best_so_far": score})
            if chromosome is None:
                raise SearchFailure("Tidak ditemukan sampel layak.")
        else:
            raise ValueError(f"Metode tidak dikenal: {method}")
        if chromosome is not None and best is None:
            best = problem.evaluate(chromosome)
            row["evaluations"] += 1
    except InfeasibleProblem as error:
        status, detail = "TIDAK_LAYAK", str(error)
    except SearchFailure as error:
        status, detail = "PENCARIAN_GAGAL", str(error)
    except ValueError as error:
        status, detail = ("REFERENSI_TIDAK_LAYAK" if method == "reference" else "INPUT_TIDAK_VALID"), str(error)
    elapsed = perf_counter() - started
    row.update(status=status, detail=detail, runtime_sec=elapsed, fitness=best,
               heuristic_pair_checks=counters[0], initialization_cost_cells=counters[1],
               coverage=1. if status == "LAYAK" and chromosome is not None else None)
    if chromosome is not None:
        violations = problem.validate(chromosome)
        row["violations"] = len(violations)
        if violations:
            row.update(status="PENCARIAN_GAGAL", fitness=None, coverage=None)
            return row, None, convergence
        row.update(components(problem, chromosome), reporting_evaluations=1)
    if convergence and "feasibility_rate" in convergence[-1]:
        row["population_feasibility"] = float(np.mean([point["feasibility_rate"] for point in convergence]))
        row["final_diversity"] = convergence[-1]["diversity"]
    if best is not None and convergence:
        first = next(point for point in convergence if point["best_so_far"] is not None and
                     abs(point["best_so_far"] - best) <= 1e-12)
        row["first_best_generation"], row["first_best_evaluations"] = first["generation"], first["evaluations"]
        start = next(point["best_so_far"] for point in convergence if point["best_so_far"] is not None)
        row["improvement_per_evaluation"] = (start - best) / row["evaluations"]
    return row, chromosome, convergence


def components(problem, chromosome):
    saved = problem.evaluate(chromosome, detailed=True)
    out = {f"{key}_{scale}": value for scale in ("raw", "normalized")
           for key, value in saved[scale].items()}
    is_reg = isinstance(problem, RegularProblem)
    if is_reg:
        counts = np.bincount(np.asarray(chromosome, dtype=int), minlength=len(problem.students))
        present = problem.opportunities > 0
        rates = counts[present] / problem.opportunities[present]
        holiday = any(row["mode_penjadwalan"] == "LIBUR" for row in problem.week.demand.values())
        out.update(group_stats=saved["groups"], frequency_completed_min=int(min(problem.history)),
                   frequency_completed_max=int(max(problem.history)), required_positions=problem.count,
                   assigned_positions=len(chromosome), opportunity_rate_mean=float(rates.mean()) if len(rates) else None,
                   opportunity_rate_variance=float(np.var(rates)) if len(rates) else None, holiday=holiday,
                   separable=problem.separable, F_normalization_bound=problem.bound)
    else:
        projected = saved["workload_projected"]
        all_active = problem.all_base | dict(zip(problem.students, projected))
        out.update({f"participant_{key}": value for key, value in fairness(projected).items()})
        out.update({f"all_active_{key}": value for key, value in fairness(all_active.values()).items()})
        out.update(priority_fulfillment=saved["priority_fulfillment"], priorities=problem.priority_denom,
                   repetition_opportunities=problem.repeat_denom, participants=problem.count,
                   capacity_fulfillment=1., **saved["placement"])
        for name, count in saved["placement"].items():
            out[f"{name}_rate"] = count / problem.count if problem.count else None
    return out


def exact_metrics(row, trace, optimum):
    row = row.copy()
    row["exact_fitness"] = optimum
    row["absolute_gap"], row["relative_gap_pct"] = gap(row.get("fitness"), optimum)
    if optimum is not None:
        threshold = optimum * 1.05 + 1e-12 if optimum > 0 else 1e-12
        match = next((point for point in trace if point["best_so_far"] is not None
                      and point["best_so_far"] <= threshold), None)
        row["evaluations_to_target"] = match["evaluations"] if match else None
    return row
