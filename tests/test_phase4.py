"""Uji operator, pengukuran, dan protokol Phase 4."""

from collections import Counter
from dataclasses import asdict, replace
from random import Random

import numpy as np
import pytest

from piketopt.config import GAConfig, InfeasibleProblem
from piketopt.data_loader import load_dataset
from piketopt.experiments.benchmark import budget, measure
from piketopt.experiments.metrics import describe, fairness, gap, holm, improvement, paired
from piketopt.experiments.operators import ExperimentalRoan, Operators, cycle_crossover, multi_swap, uniform_crossover
from piketopt.experiments.runner import Batch, Checkpoint, protocol, summarize
from piketopt.experiments.study import ablation, multiweek
from piketopt.experiments.tuning import study
from piketopt.ga import Candidate, run_ga, tournament
from piketopt.history import Ledger
from piketopt.regular import RegularProblem
from piketopt.roan import RoanProblem


SMALL = GAConfig(population_size=8, generations=3, tournament_size=2, elite_size=1)


@pytest.fixture(scope="module")
def contexts():
    dataset = load_dataset()
    week = dataset.week(5)
    state = Ledger.before_week(dataset, week).state(week)
    return dataset, week, RegularProblem(week, state), RoanProblem(week, state)


@pytest.fixture
def cfg():
    return dict(mode="test", development_seeds=[11, 22], evaluation_seeds=[101, 202],
                robustness_seeds=[101], multiweek_seeds=[101], ablation_execution_seeds=[2026],
                execution_seed=2026, horizon=2, workers=1, screen_generations=2,
                population_sizes=[30, 50], generation_counts=[2], rates=[[.8,.2]], selection=[[2,1],[3,2]],
                shortlist=1)


@pytest.fixture
def checkpoint(tmp_path, cfg):
    return Checkpoint(tmp_path, {"protocol": cfg, "dataset_sha256": "a", "source_sha256": "b"})


def test_operator_capacities_and_affinity(contexts):
    problem = contexts[-1]
    a, b = (problem.initialize(Random(seed)) for seed in (1, 2))
    for seed in range(12):
        cycle = cycle_crossover(a, b, Random(seed))
        uniform = uniform_crossover(problem, a, b, Random(seed))
        assert all(gene in (a[i], b[i]) for i, gene in enumerate(cycle))
        assert not problem.validate(cycle)
        assert not problem.validate(uniform)
        assert Counter(multi_swap(a, Random(seed), 3)) == Counter(a)
    assert a == problem.initialize(Random(1)) and b == problem.initialize(Random(2))


def test_balanced_cycle_toy_and_multiswap():
    a = (0, 1, 0, 1, 2, 2)
    b = (1, 0, 0, 2, 1, 2)
    child = cycle_crossover(a, b, Random(7))
    assert Counter(child) == Counter(a)
    assert child[2] == 0 and child[5] == 2
    changed = multi_swap(tuple(range(9)), Random(7), 3)
    assert sum(i != n for i, n in enumerate(changed)) == 6


def test_eligibility_is_preserved_or_repaired(contexts):
    _, week, _, base = contexts
    task = base.tasks[0]
    area = next(iter(week.people.values()))["kompleks"]
    restricted_week = replace(week, config=week.config | {"roan_eligibility": {task: [area]}})
    restricted = RoanProblem(restricted_week, Ledger().state(week))
    for kind in ("uniform", "cycle"):
        operator = ExperimentalRoan(restricted, Operators(kind, "multi", "mixed"))
        result = run_ga(operator, SMALL)
        assert not restricted.validate(result.best.chromosome)
        assert result.evaluations == budget(SMALL)
        assert all(row["feasibility_rate"] == 1 for row in result.convergence)


def test_mixed_initialization_and_adaptive_mutation(contexts):
    problem = contexts[-1]
    adapter = ExperimentalRoan(problem, Operators(initialization="mixed"))
    mixed = adapter.initialize_population(Random(13), 30)
    random = problem.initialize_population(Random(13), 30)
    assert len(mixed) == 30 and all(not problem.validate(ch) for ch in mixed)
    assert mixed != random and min(map(problem.evaluate, mixed[:3])) < min(map(problem.evaluate, random))
    assert adapter.cost_matrix_cells == problem.count * len(problem.tasks)
    assert adapter.heuristic_pair_checks > 0
    policy = Operators(mutation="adaptive", patience=4)
    assert policy.rate(.2, 3) == .2 and policy.rate(.2, 4) == .5 and policy.rate(.6, 4) == 1


def test_unchanged_original_reproducibility_and_count(contexts):
    problem = contexts[-1]
    direct = run_ga(problem, SMALL)
    adapter = ExperimentalRoan(problem, Operators())
    replay = run_ga(adapter, SMALL, mutation_policy=adapter.operators.rate)
    assert direct.best == replay.best and direct.convergence == replay.convergence
    assert direct.evaluations == budget(SMALL)
    spec = {"solver": "random_search", "seed": 11, "budget": 21}
    row, chromosome, trace = measure(problem, spec)
    assert row["evaluations"] == 21 and row["reporting_evaluations"] == 1
    assert chromosome is not None and row["fitness"] == trace[-1]["best_so_far"]
    assert tournament([Candidate((), None, ("invalid",)), Candidate((1,), .9)], 2, Random(1)).fitness == .9


def test_resume_reuses_identical_method_and_preserves_deterministic_n(contexts, checkpoint):
    spec = {"solver": "exact", "context": "same"}
    with Batch(checkpoint, 1) as batch:
        first, duplicate = batch.run(contexts[2], [spec, spec])
    assert first == duplicate and checkpoint.saved == 1
    assert first[0]["ga_seed"] is None and first[0]["evaluations"] > 1
    resumed = Checkpoint(checkpoint.output, checkpoint.manifest)
    with Batch(resumed, 1) as batch:
        again, = batch.run(contexts[2], [spec])
    assert tuple(again[1]) == first[1] and again[0] == first[0] and resumed.saved == 0
    assert summarize([again[0]], "solver")[0]["std"] is None
    with pytest.raises(ValueError, match="fingerprint"):
        Checkpoint(checkpoint.output, checkpoint.manifest | {"source_sha256": "changed"})


def test_stage_freezes_with_development_seeds_only(contexts, cfg, checkpoint):
    with pytest.raises(ValueError, match="bertumpang"):
        protocol(cfg | {"evaluation_seeds": [11, 101]})
    assert protocol(cfg) is cfg
    with Batch(checkpoint, 1) as batch:
        outcome = study(batch, contexts[2], cfg, "toy_study", None, None, regular=True)
    assert outcome["selected"]["selection_seeds"] == cfg["development_seeds"]
    assert {row["ga_seed"] for row in outcome["tuning_rows"]} == set(cfg["development_seeds"])
    assert not ({row["ga_seed"] for row in outcome["tuning_rows"]} & set(cfg["evaluation_seeds"]))


def test_metric_values_gaps_and_multiple_testing():
    value = fairness([0, 2])
    assert value["gini"] == .5 and value["cv"] == 1 and value["variance"] == 1
    assert fairness([0,0])["cv"] == fairness([0,0])["gini"] == 0
    assert gap(.4, .2) == (.2, 100)
    assert gap(.4, 0) == (.4, None) and gap(.4, None) == (None, None)
    assert improvement(.2, .4) == -100
    assert describe([4])["std"] is None
    row = paired("matched", {1: 1., 2: 2., 3: 3.}, {1: 2., 2: 3., 3: 4.})
    assert row["rank_biserial"] == -1 and row["pairs"] == 3
    assert [r["p_holm"] for r in holm([{"p": .01}, {"p": .04}, {"p": .03}])] == pytest.approx([.03,.06,.06])


def test_ablation_common_context_and_multiweek_separate_histories(contexts, cfg, checkpoint):
    dataset, week, regular, _ = contexts
    selected = {module: {"ga": asdict(SMALL), "ops": asdict(Operators(crossover="cycle"))}
                for module in ("regular", "roan")}
    schedule = regular.decode(regular.witness)
    with Batch(checkpoint, 1) as batch:
        ablations = ablation(batch, week, dataset, schedule, selected, cfg)
        weeks = multiweek(batch, dataset, selected, cfg)
    assert len(ablations) == 12
    assert len({tuple(row["common_objective_weights"].items()) for row in ablations}) == 1
    assert len({row["evaluations"] for row in ablations}) == 1
    assert {row["priorities"] for row in ablations} == {3}
    for variant in ablations:
        weights = variant["common_objective_weights"]
        assert variant["fitness"] == pytest.approx(sum(weights[k]*variant[f"{k}_normalized"] for k in weights))
    assert len(weeks) == 12
    assert {row["history_records"] for row in weeks if row["week"] == 5} == {584 + 46 + 98}
    assert {row["history_records"] for row in weeks if row["week"] == 6} == {584 + 46 + 98 + 48 + 98}
    assert len({row["execution_seed"] for row in weeks if row["week"] == 5}) == 1
    assert len({row["actual_workload_variance"] for row in weeks if row["week"] == 6}) > 1


def test_infeasible_context_and_hungarian_equivalence(contexts):
    blocked = load_dataset("c_reguler_buntu").week(1)
    with pytest.raises(InfeasibleProblem):
        RegularProblem(blocked, Ledger().state(blocked))
    problem = contexts[-1]
    matrix = problem.linear_costs()
    residual = [matrix[problem.indices, item].sum() - problem.evaluate(item)
                for item in problem.initialize_population(Random(42), 15)]
    assert np.ptp(residual) < 1e-12
