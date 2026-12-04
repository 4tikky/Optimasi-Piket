"""Screening dan pencarian bertahap, terbatas pada seed development."""

from dataclasses import asdict, replace

from ..config import GAConfig
from .benchmark import budget, exact_metrics
from .operators import Operators
from .runner import summarize


def specs(ga, ops, seeds, context, execution_seed=None):
    configuration = asdict(ga)
    configuration.pop("random_seed")
    return [{"solver": "ga", "ga": configuration, "ops": asdict(ops), "seed": seed,
             "context": context, "execution_seed": execution_seed} for seed in seeds]


def ranking(summary):
    return (-summary["feasible_rate"], *_fitness_rank(summary))


def _fitness_rank(summary):
    return (round(summary["median"], 10) if summary["median"] is not None else float("inf"),
            round(summary["std"] or 0, 10), summary["median_evaluations"] or float("inf"),
            summary["median_runtime_sec"] or float("inf"))


def evaluate_candidates(batch, problem, names, dev, context, optimum, stage, execution_seed):
    jobs = [spec for _, ga, ops in names for spec in specs(ga, ops, dev, context, execution_seed)]
    results = batch.run(problem, jobs)
    rows = []
    for i, (row, _, trace) in enumerate(results):
        label, _, _ = names[i // len(dev)]
        rows.append(exact_metrics(row, trace, optimum) | {"candidate": label, "stage": stage, "split": "development"})
    summary = summarize(rows, "module", "stage", "candidate")
    indexed = {row["candidate"]: row for row in summary}
    ordered = sorted(names, key=lambda candidate: ranking(indexed[candidate[0]]))
    return rows, summary, ordered


def study(batch, problem, protocol, context, optimum, execution_seed, regular=False):
    dev = protocol["development_seeds"]
    base = GAConfig(generations=protocol["screen_generations"])
    default = Operators()
    variants = [("original", base, default)]
    if not regular:
        variants += [
            ("uniform", base, replace(default, crossover="uniform")),
            ("cycle", base, replace(default, crossover="cycle")),
            ("multi", base, replace(default, mutation="multi")),
            ("adaptive", base, replace(default, mutation="adaptive")),
            ("mixed", base, replace(default, initialization="mixed")),
            ("uniform_multi_mixed", base, Operators("uniform", "multi", "mixed")),
            ("cycle_adaptive_mixed", base, Operators("cycle", "adaptive", "mixed")),
        ]
    def screen(candidates, stage):
        return evaluate_candidates(batch, problem, candidates, dev, context, optimum, stage, execution_seed)

    op_rows, op_summary, op_rank = screen(variants, "1_operators")
    op_label, _, operator = op_rank[0]
    target_budget = budget(base)
    sizes = [
        (f"pop_{size}", replace(base, population_size=size,
                                generations=max(1, (target_budget - size) // (size - base.elite_size))), operator)
        for size in protocol["population_sizes"]
    ]
    generations = [(f"gen_{count}", replace(base, generations=count), operator)
                   for count in protocol["generation_counts"]]
    rows2, summary2, pool = screen(sizes + generations, "2_population_budget")
    _, top, _ = pool[0]
    rate_options = [(f"cx_{cx}_mu_{mu}", replace(top, crossover_rate=cx, mutation_rate=mu), operator)
                    for cx, mu in protocol["rates"]]
    rows3, summary3, rate_rank = screen(rate_options, "3_rates")
    _, top_rates, _ = rate_rank[0]
    pressure = [(f"tour_{t}_elite_{e}", replace(top_rates, tournament_size=t, elite_size=e), operator)
                for t, e in protocol["selection"]]
    rows4, summary4, pressure_rank = screen(pressure, "4_selection")
    shortlist = [item for item in pressure_rank[:protocol["shortlist"]]]
    shortlist.extend([("anchor", base, operator), ("budget_winner", top, operator), ("original", base, default)])
    seen = set()
    finalists = []
    for label, ga, ops in shortlist:
        key = ga, ops
        if key not in seen:
            seen.add(key)
            finalists.append((label, ga, ops))
    rows5, summary5, final_rank = screen(finalists, "5_confirmation")
    selected, final, final_ops = final_rank[0]
    return {
        "operator_rows": op_rows, "operator_summary": op_summary,
        "tuning_rows": rows2 + rows3 + rows4 + rows5, "tuning_summary": summary2 + summary3 + summary4 + summary5,
        "selected": {"candidate": selected, "screening_winner": op_label, "ga": asdict(final),
                     "ops": asdict(final_ops), "selection_seeds": dev, "objective_budget": budget(final)},
    }
