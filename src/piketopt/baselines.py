"""Pembanding diagnostik. SciPy hanya dipakai pada baseline eksak Roan."""

from itertools import combinations, product
from random import Random
from time import perf_counter

import numpy as np
from scipy.optimize import linear_sum_assignment

from scripts.dataset import maximum_matching


def greedy_regular(problem):
    candidates = {(position.slot, position.number): sorted(pool, key=lambda gene: (
        problem.history[gene], problem.previous[gene], gene
    )) for position, pool in zip(problem.positions, problem.pool)}
    roster = dict.fromkeys(range(len(problem.students)), 1)
    matched = maximum_matching(candidates, roster, problem.times)
    if len(matched) != problem.count:
        matched = maximum_matching(candidates, dict.fromkeys(roster, len(problem.times)), problem.times)
    return tuple(matched[pos.slot, pos.number] for pos in problem.positions)


def exact_regular(problem, evaluate=None):
    if not problem.separable:
        return None
    evaluate = problem.evaluate if evaluate is None else evaluate
    best = list(problem.witness)
    for block in problem.blocks.values():
        if all(problem.pool[i] == problem.pool[block[0]] for i in block):
            choices = combinations(problem.pool[block[0]], len(block))
        else:
            choices = product(*(problem.pool[i] for i in block))
        current, block_score = tuple(best), evaluate(best)
        for workers in choices:
            if len(set(workers)) != len(workers):
                continue
            candidate = list(best)
            for index, worker in zip(block, workers):
                candidate[index] = worker
            score = evaluate(candidate)
            if score < block_score:
                current, block_score = tuple(candidate), score
        best = list(current)
    return tuple(best)


def greedy_roan(problem):
    costs = problem.linear_costs()
    remaining = list(problem.capacities)
    chromosome = [-1] * problem.count
    constrained_first = sorted(range(problem.count), key=lambda person: int(problem.eligible[person].sum()))
    for person in constrained_first:
        candidates = [task for task, count in enumerate(remaining) if count and problem.eligible[person, task]]
        if not candidates:
            return problem.match(preferred=chromosome)
        chosen = min(candidates, key=lambda task: (costs[person, task], task))
        chromosome[person] = chosen
        remaining[chosen] -= 1
    return tuple(chromosome)


def exact_roan(problem):
    if not problem.count:
        return ()
    pool = np.asarray(problem.gene_pool, dtype=int)
    students, seats = linear_sum_assignment(problem.linear_costs()[:, pool])
    chromosome = np.empty(problem.count, dtype=int)
    chromosome[students] = pool[seats]
    return tuple(chromosome.tolist())


def compare(problem, result, seed, regular):
    methods = {
        "Referensi": lambda: problem.encode(problem.week.regular_reference if regular else problem.week.roan_reference),
        "Random Feasible": lambda: problem.initialize(Random(seed)),
        "Greedy": lambda: greedy_regular(problem) if regular else greedy_roan(problem),
        "Eksak per slot" if regular else "Hungarian": lambda: exact_regular(problem) if regular else exact_roan(problem),
    }
    rows = [{"metode": "GA", "status": "LAYAK", "fitness": result.best.fitness, "runtime_detik": result.runtime,
             "pelanggaran": 0}]
    for name, method in methods.items():
        start = perf_counter()
        try:
            chromosome = method()
        except ValueError as error:
            rows.append({"metode": name, "status": "REFERENSI_TIDAK_LAYAK" if name == "Referensi" else "GAGAL",
                         "fitness": None, "runtime_detik": perf_counter() - start, "catatan": str(error)})
            continue
        status = "TIDAK_BERLAKU" if chromosome is None else "LAYAK"
        violations = problem.validate(chromosome) if chromosome is not None else ()
        rows.append({"metode": name, "status": "TIDAK_LAYAK" if violations else status,
                     "fitness": problem.evaluate(chromosome) if status == "LAYAK" and not violations else None,
                     "runtime_detik": perf_counter() - start, "pelanggaran": len(violations)})
    optimum = rows[-1]["fitness"]
    gap = None if optimum is None else max(0.0, result.best.fitness - optimum)
    rows[0]["gap_absolut"] = gap
    rows[0]["gap_persen"] = (None if gap is None or (not optimum and gap) else
                           100 * gap / abs(optimum) if optimum else 0.0)
    return rows
