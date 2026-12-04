"""Loop GA bersama untuk problem dengan kromosom integer."""

from dataclasses import dataclass
from random import Random
from statistics import fmean
from time import perf_counter

from .config import SearchFailure


@dataclass(frozen=True)
class Candidate:
    chromosome: tuple
    fitness: float | None
    violations: tuple = ()

    @property
    def key(self):
        return (1, len(self.violations)) if self.violations else (0, self.fitness)


def tournament(population, size, rng):
    return min(rng.sample(population, size), key=lambda candidate: candidate.key)


@dataclass(frozen=True)
class GAResult:
    best: Candidate
    schedule: list
    convergence: list
    evaluations: int
    runtime: float


def run_ga(problem, config, *, mutation_policy=None):
    rng = Random(config.random_seed)
    start = perf_counter()
    evaluations = 0

    def score(chromosome):
        nonlocal evaluations
        if chromosome is None:
            return Candidate((), None, ("tidak_ada_kromosom",))
        chromosome = tuple(chromosome)
        violations = problem.validate(chromosome)
        if violations:
            return Candidate(chromosome, None, violations)
        evaluations += 1
        return Candidate(chromosome, problem.evaluate(chromosome))

    population = [score(item) for item in problem.initialize_population(rng, config.population_size)]
    if len(population) != config.population_size:
        raise SearchFailure("Ukuran populasi awal tidak sesuai konfigurasi.")
    best, best_generation = None, 0
    log = []
    for generation in range(config.generations + 1):
        population.sort(key=lambda candidate: candidate.key)
        feasible = [item for item in population if not item.violations]
        winner = feasible[0] if feasible else None
        if winner and (best is None or winner.fitness < best.fitness - 1e-14):
            best, best_generation = winner, generation
        elif winner and winner.fitness < best.fitness:
            best = winner
        log.append({
            "generation": generation, "best_so_far": best.fitness if best else None,
            "generation_best": winner.fitness if winner else None,
            "average_feasible": fmean(item.fitness for item in feasible) if feasible else None,
            "worst_feasible": feasible[-1].fitness if feasible else None,
            "feasibility_rate": len(feasible) / len(population),
            "diversity": len({problem.canonical(item.chromosome) for item in feasible}) / len(population),
            "evaluations": evaluations,
        })
        expired = config.early_stopping is not None and generation - best_generation >= config.early_stopping
        if generation == config.generations or expired:
            break
        mutation_rate = (mutation_policy(config.mutation_rate, generation - best_generation)
                         if mutation_policy else config.mutation_rate)
        next_population = population[:config.elite_size]
        while len(next_population) < config.population_size:
            parent_a = tournament(population, config.tournament_size, rng)
            parent_b = tournament(population, config.tournament_size, rng)
            if parent_a.violations or parent_b.violations:
                child = problem.initialize(rng)
            else:
                child = parent_a.chromosome
                if rng.random() < config.crossover_rate:
                    child = problem.crossover(child, parent_b.chromosome, rng)
                if rng.random() < mutation_rate:
                    child = problem.mutate(child, rng)
                if problem.validate(child):
                    child = problem.repair(child, rng)
            next_population.append(score(child))
        population = next_population
    if best is None:
        raise SearchFailure("GA berakhir tanpa kromosom layak.")
    return GAResult(best, problem.decode(best.chromosome), log, evaluations, perf_counter() - start)
