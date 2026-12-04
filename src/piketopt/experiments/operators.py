"""Operator Roan eksperimental, dengan jalur asli Phase 3 tetap tersedia."""

from collections import defaultdict
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Operators:
    crossover: str = "prefix"
    mutation: str = "single"
    initialization: str = "random"
    swaps: int = 3
    patience: int = 12
    adaptive_factor: float = 2.5

    def __post_init__(self):
        if (self.crossover not in {"prefix", "uniform", "cycle"}
                or self.mutation not in {"single", "multi", "adaptive"}
                or self.initialization not in {"random", "mixed"}
                or type(self.swaps) is not int or self.swaps < 2
                or type(self.patience) is not int or self.patience < 1
                or not isfinite(self.adaptive_factor) or self.adaptive_factor < 1):
            raise ValueError("Konfigurasi operator tidak sah.")

    def rate(self, initial, stagnation):
        if self.mutation == "adaptive" and stagnation >= self.patience:
            return min(1.0, self.adaptive_factor * initial)
        return initial


def uniform_crossover(problem, a, b, rng):
    order = list(range(problem.count))
    rng.shuffle(order)
    remaining = list(problem.capacities)
    child = [-1] * problem.count
    for i in order:
        first, second = (a[i], b[i]) if rng.random() < 0.5 else (b[i], a[i])
        for gene in (first, second):
            if remaining[gene] and problem.eligible[i, gene]:
                child[i] = gene
                remaining[gene] -= 1
                break
    available = [gene for gene, capacity in enumerate(remaining) for _ in range(capacity)]
    rng.shuffle(available)
    for i in order:
        if child[i] == -1:
            index = next((j for j, gene in enumerate(available) if problem.eligible[i, gene]), len(available) - 1)
            child[i] = available.pop(index)
    return tuple(child)


def cycle_crossover(a, b, rng):
    """Alihkan lintasan tertutup pada graf multisisian kode tugas."""
    indices = list(range(len(a)))
    rng.shuffle(indices)
    outgoing = defaultdict(list)
    for i in indices:
        if a[i] != b[i]:
            outgoing[a[i]].append(i)
    child = list(a)
    for source in outgoing:
        while outgoing[source]:
            walk = []
            current = source
            while True:
                i = outgoing[current].pop()
                walk.append(i)
                current = b[i]
                if current == source:
                    break
            if rng.random() < 0.5:
                for i in walk:
                    child[i] = b[i]
    return tuple(child)


def multi_swap(chromosome, rng, swaps):
    count = min(len(chromosome) // 2, swaps)
    child = list(chromosome)
    positions = rng.sample(range(len(child)), 2 * count)
    for left, right in zip(positions[::2], positions[1::2]):
        child[left], child[right] = child[right], child[left]
    return tuple(child)


class ExperimentalRoan:
    """Adapter operator yang tetap menggunakan evaluator dan repair Phase 3."""

    def __init__(self, problem, operators):
        self.problem = problem
        self.operators = operators
        self.heuristic_pair_checks = 0
        self.cost_matrix_cells = 0

    def __getattr__(self, key):
        return getattr(self.problem, key)

    def initialize_population(self, rng, size):
        if self.operators.initialization == "random":
            return self.problem.initialize_population(rng, size)
        n_greedy = min(3, max(1, size // 10), size - 1)
        costs = self.problem.linear_costs()
        self.cost_matrix_cells = int(costs.size)
        seeded = []
        for _ in range(n_greedy):
            remaining = list(self.problem.capacities)
            people = list(range(self.problem.count))
            rng.shuffle(people)
            people.sort(key=lambda person: int(self.problem.eligible[person].sum()))
            chromosome = [-1] * self.problem.count
            for person in people:
                self.heuristic_pair_checks += len(remaining)
                options = [task for task, limit in enumerate(remaining) if limit and self.problem.eligible[person, task]]
                if not options:
                    chromosome = self.problem.match(preferred=chromosome)
                    break
                task = min(options, key=lambda code: costs[person, code])
                chromosome[person] = task
                remaining[task] -= 1
            seeded.append(tuple(chromosome))
        return seeded + self.problem.initialize_population(rng, size - n_greedy)

    def crossover(self, a, b, rng):
        if self.operators.crossover == "prefix":
            return self.problem.crossover(a, b, rng)
        if self.operators.crossover == "cycle":
            return cycle_crossover(a, b, rng)
        return uniform_crossover(self.problem, a, b, rng)

    def mutate(self, chromosome, rng):
        if self.operators.mutation == "multi":
            return multi_swap(chromosome, rng, self.operators.swaps)
        return self.problem.mutate(chromosome, rng)
