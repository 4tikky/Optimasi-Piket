"""Perbaikan Roan dengan kursi berkapasitas dan fungsi gangguan linear."""

from collections import Counter
from dataclasses import replace
from datetime import time
from time import perf_counter

import numpy as np
from scipy.optimize import linear_sum_assignment

from scripts.dataset import assignment_id, maximum_matching

from ..config import InfeasibleProblem, SearchFailure, objective_weights
from ..experiments.operators import ExperimentalRoan
from ..ga import run_ga
from ..roan import RoanProblem
from .models import FEASIBLE, INFEASIBLE, Assignment, Disruption, Preview, Unresolved

WEIGHTS = {"B": .25, "R": .15, "C": .15, "K": .10, "D": .35}
METHODS = ("greedy", "exact", "ga", "regenerate")


class RoanRepair:
    def __init__(self, week, snapshot, state, tasks, participants, merges, frozen, mutable, weights=None):
        self.week = replace(week, jobs={task.tugas_id: task.as_row() for task in tasks},
                            participants=tuple(sorted(participants)))
        self.snapshot, self.tasks, self.frozen, self.mutable = snapshot, tasks, frozen, mutable
        self.state_for_regeneration = state
        self.old = {row.santri_id: row for row in snapshot.assignments}
        self.merges = dict(merges)
        self.catalog = {task.tugas_id: task for task in tasks}
        restrictions = week.config.get("roan_eligibility", {})
        allowed = {self.old[p].santri_id: [self.old[p].key] for p in self.old
                   if self.old[p].assignment_id in frozen}
        raw_weights = WEIGHTS if weights is None else weights
        # Base tetap memakai rumus Phase 3. Bobot akhir dinormalisasi bersama D di adapter.
        self.base = RoanProblem(self.week, state, allowed_tasks=allowed)
        self.priority_denom, self.repeat_denom = self.base.priority_denom, self.base.repeat_denom
        self.normalized_targets = {}
        self.forced = set()
        self.overflow = {}
        for i, person in enumerate(self.base.students):
            old = self.old.get(person)
            if old is None:
                self.forced.add(person)
                continue
            target = self.merges.get(old.key, old.key)
            gene = self.base.task_code.get(target)
            if gene is None or not self.base.eligible[i, gene]:
                self.forced.add(person)
            elif old.assignment_id not in frozen:
                self.normalized_targets[i] = gene
        counts = Counter(self.normalized_targets.values())
        for i, person in enumerate(self.base.students):
            if person in allowed:
                gene = self.base.task_code.get(allowed[person][0])
                if gene is not None:
                    counts[gene] += 1
        for gene, count in counts.items():
            self.overflow[gene] = max(0, count - self.base.capacities[gene])
        self.mandatory_overflow = sum(self.overflow.values())
        self.denominator = len(self.normalized_targets) - self.mandatory_overflow
        active = {"B","C"} | ({"R"} if self.repeat_denom else set()) | ({"K"} if self.priority_denom else set())
        weights_active = active | ({"D"} if self.denominator > 0 else set())
        self.weights = objective_weights(raw_weights, WEIGHTS, weights_active, True)
        self.core_mass = 1 - self.weights["D"]
        if self.core_mass:
            self.base.weights = {k: self.weights[k] / self.core_mass for k in active}
            self.base.weights |= {k: 0. for k in {"B","R","C","K"} - active}
        self.target_rows = np.asarray(list(self.normalized_targets), dtype=int)
        self.target_genes = np.asarray(list(self.normalized_targets.values()), dtype=int)
        self.fixed_codes = {i: self.base.task_code[allowed[person][0]] for i,person in enumerate(self.base.students)
                            if person in allowed}
        self.mutable_rows = tuple(i for i in range(self.base.count) if i not in self.fixed_codes)

    def __getattr__(self, key):
        return getattr(self.base, key)

    def evaluate(self, chromosome, detailed=False):
        genes = np.asarray(chromosome, dtype=int)
        moved = int(np.count_nonzero(genes[self.target_rows] != self.target_genes))
        normalized = (moved - self.mandatory_overflow) / self.denominator if self.denominator > 0 else 0.
        core = self.base.evaluate(chromosome, detailed=detailed)
        score = self.core_mass * (core["fitness"] if detailed else core) + self.weights["D"] * normalized
        if detailed:
            return core | {"fitness": score, "D": normalized}
        return score

    def linear_costs(self):
        core = self.base.linear_costs()
        core = self.core_mass * np.where(self.base.eligible, core, 0.)
        if self.denominator > 0:
            coefficient = self.weights["D"] / self.denominator
            core[self.target_rows, :] += coefficient
            core[self.target_rows, self.target_genes] -= coefficient
        return np.where(self.base.eligible, core, np.inf)

    def exact(self):
        if not self.count:
            return ()
        pool = np.asarray(self.gene_pool, dtype=int)
        try:
            student, seats = linear_sum_assignment(self.linear_costs()[:, pool])
        except ValueError as error:
            raise InfeasibleProblem("Tidak ada pengisian kapasitas Roan di bawah kunci saat ini.") from error
        chromosome = np.empty(self.count, dtype=int)
        chromosome[student] = pool[seats]
        return tuple(chromosome.tolist())

    def match(self, rng=None, preferred=None):
        """Pisahkan kursi terkunci sebelum matching agar repair tidak mengulang kerja."""
        remaining = list(self.capacities)
        for gene in self.fixed_codes.values():
            remaining[gene] -= 1
        if min(remaining, default=0) < 0:
            return None
        candidates = {}
        for task, capacity in enumerate(remaining):
            pool = [i for i in self.mutable_rows if self.eligible[i, task]]
            if rng:
                rng.shuffle(pool)
            if preferred is not None:
                pool.sort(key=lambda person: preferred[person] != task)
            for seat in range(capacity):
                candidates[task, seat] = pool
        allocation = maximum_matching(candidates, dict.fromkeys(self.mutable_rows, 1))
        if len(allocation) != len(self.mutable_rows):
            return None
        chromosome = [None] * self.count
        for person, gene in self.fixed_codes.items():
            chromosome[person] = gene
        for (gene, _), person in allocation.items():
            chromosome[person] = gene
        return tuple(chromosome)

    def initialize(self, rng):
        return self.match(rng)

    def initialize_population(self, rng, size):
        return [self.initialize(rng) for _ in range(size)]

    def repair(self, chromosome, rng):
        return self.match(rng, chromosome)

    def decode(self, chromosome):
        assignments = []
        seats = defaultdict_positions(self.snapshot, self.frozen)
        for person, gene in zip(self.students, chromosome):
            task = self.base.tasks[gene]
            old = self.old.get(person)
            if old is not None and old.assignment_id in self.frozen:
                assignments.append(old)
                continue
            used = seats.setdefault(task, set())
            position = next(pos for pos in range(1, self.catalog[task].kapasitas + 1) if pos not in used)
            used.add(position)
            identity = (old.assignment_id if old else
                        assignment_id(self.week.semester, self.week.sunday.isoformat(), "T", task, position))
            # Identitas penugasan yang bertahan melewati perpindahan paket; untuk peserta baru cegah tabrakan.
            if old is None and identity in self.snapshot.by_id():
                identity += f":{person}"
            start = old.jam if old else next((row.jam for row in self.snapshot.assignments), time(7))
            assignments.append(Assignment(identity, task, position, person, self.week.sunday, start))
        return tuple(sorted(assignments, key=lambda row: (row.key, row.posisi)))

    def disruption(self, chromosome):
        old = self.old
        retained = set(self.students)
        lost = set(old) - retained
        moves = [(i, self.students[i]) for i, code in self.normalized_targets.items() if chromosome[i] != code]
        mandatory = len(lost) + len(self.forced) + self.mandatory_overflow
        avoidable = len(moves) - self.mandatory_overflow
        changed = mandatory + avoidable
        moved_people = {person for _, person in moves}
        migrations = sum(person in old and old[person].key != self.base.tasks[gene]
                         and self.merges.get(old[person].key) == self.base.tasks[gene]
                         for person, gene in zip(self.students, chromosome))
        original_count = len(old)
        preserved = original_count - (changed - len(retained - set(old)))
        return Disruption(mandatory, avoidable, changed, preserved, preserved/original_count if original_count else 1.,
                          len(lost | self.forced | moved_people), avoidable,
                          avoidable/self.denominator if self.denominator > 0 else 0., migrations)

    def greedy(self):
        costs = self.linear_costs()
        remaining = list(self.capacities)
        result = [-1] * self.count
        for person, gene in self.fixed_codes.items():
            remaining[gene] -= 1
            result[person] = gene
        order = sorted(self.mutable_rows, key=lambda i: int(self.eligible[i].sum()))
        for person in order:
            target = self.normalized_targets.get(person)
            feasible = [j for j, cap in enumerate(remaining) if cap and self.eligible[person,j]]
            if not feasible:
                return None
            gene = min(feasible, key=lambda j: (j != target, costs[person,j], j))
            result[person] = gene
            remaining[gene] -= 1
        return tuple(result)


def defaultdict_positions(snapshot, frozen):
    occupied = {}
    for row in snapshot.assignments:
        if row.assignment_id in frozen:
            occupied.setdefault(row.key, set()).add(row.posisi)
    return occupied


class RoanOperators(ExperimentalRoan):
    def mutate(self, chromosome, rng):
        rows = self.problem.mutable_rows
        if len(rows) < 2:
            return chromosome
        for _ in range(8):
            a, b = rng.sample(rows, 2)
            if chromosome[a] != chromosome[b] and (self.problem.eligible[a, chromosome[b]]
                                                   and self.problem.eligible[b, chromosome[a]]):
                child = list(chromosome)
                child[a], child[b] = child[b], child[a]
                return tuple(child)
        return chromosome


def solve_roan(problem, method, config, operators, policy="TERBATAS"):
    start = perf_counter()
    base = dict(method=method, base_revision=problem.snapshot.revision_id,
                mutable_ids=tuple(sorted(problem.mutable)), policy=policy,
                seed=config.random_seed if method in {"ga","regenerate"} else None)
    optimum, count = None, 0
    if method == "exact":
        chromosome = problem.exact()
        optimum = problem.evaluate(chromosome)
        count += 1
    elif method == "greedy":
        chromosome = problem.greedy()
    else:
        experimental = RoanOperators(problem, operators)
        if method == "regenerate":
            # Keluaran awal tanpa D dari optimizer Phase 4, pada cakupan eksperimen yang sama.
            source = RoanProblem(problem.week, problem.state_for_regeneration, allowed_tasks={
                problem.students[i]: [problem.tasks[gene]] for i, gene in problem.fixed_codes.items()
            })
            experimental = ExperimentalRoan(source, operators)
        try:
            result = run_ga(experimental, config, mutation_policy=operators.rate)
        except SearchFailure as error:
            return Preview(status="PENCARIAN_GAGAL", explanation=str(error), runtime_sec=perf_counter()-start, **base)
        chromosome = result.best.chromosome
        count = result.evaluations
    if chromosome is None or problem.validate(chromosome):
        return Preview(status="PENCARIAN_GAGAL", explanation="Greedy atau GA tidak menghasilkan jadwal penuh.",
                       runtime_sec=perf_counter()-start, **base)
    details = problem.evaluate(chromosome, detailed=True)
    delta = problem.disruption(chromosome) if problem.old else Disruption(0,0,0,0,1.,0,0,0.)
    metrics = tuple((f"{key}_{scale}", value) for scale in ("raw", "normalized") for key,value in details[scale].items())
    metrics += (("priority_fulfillment", details["priority_fulfillment"]), ("C_max", problem.cost_bound),
                ("eligible_participants", problem.count), ("workload_variance_before", details["variance_before"]),
                ("workload_variance_all_active", details["variance_all_active"]))
    before = None
    try:
        initial = problem.base.encode([{"santri_id": row.santri_id, "tugas_id":row.key}
                                       for row in problem.snapshot.assignments])
        before = problem.evaluate(initial)
    except ValueError:
        pass
    return Preview(status=FEASIBLE, assignments=problem.decode(chromosome), tasks=problem.tasks,
                   disruption=delta, fitness=details["fitness"], before_diagnostic=before,
                   metrics=metrics, evaluation_count=count+1, exact_fitness=optimum,
                   runtime_sec=perf_counter()-start,
                   explanation="Kapasitas dan peserta berasal dari katalog keputusan pengurus.", **base)
