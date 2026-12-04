"""Representasi kapasitas dan objektif Roan mingguan."""

from collections import Counter
from itertools import repeat

import numpy as np

from scripts.dataset import COMPLEX_GROUP, LOCATIONS, assignment_id, maximum_matching, preference_kind

from .config import InfeasibleProblem, objective_weights

DEFAULT_WEIGHTS = {"B": 0.40, "R": 0.25, "C": 0.25, "K": 0.10}
PLACEMENTS = ("sendiri", "bersama", "pasangan", "lainnya")


class RoanProblem:
    def __init__(self, week, state, weights=None, include_workload=True, include_priority=True, *, allowed_tasks=None):
        self.week = week
        self.students = tuple(sorted(week.participants))
        if len(set(self.students)) != len(self.students) or set(self.students) - set(week.people):
            raise ValueError("Peserta Roan duplikat atau di luar roster aktif.")
        self.tasks = tuple(sorted(task for task, row in week.jobs.items() if row["status_tugas"] == "AKTIF"))
        self.task_code = {key: i for i, key in enumerate(self.tasks)}
        self.capacities = tuple(week.jobs[key]["kapasitas_aktual"] for key in self.tasks)
        self.gene_pool = tuple(gene for gene, count in enumerate(self.capacities) for _ in repeat(None, count))
        if len(self.students) != len(self.gene_pool):
            raise InfeasibleProblem(f"Roan M{week.number}: {len(self.students)} peserta dan {len(self.gene_pool)} posisi.")
        self.count = len(self.students)
        shape = (self.count, len(self.tasks))
        self.eligible = np.ones(shape, dtype=bool)
        restrictions = week.config.get("roan_eligibility", {})
        if set(restrictions) - set(week.jobs) or any(
            not isinstance(areas, list) or any(area not in COMPLEX_GROUP for area in areas)
            for areas in restrictions.values()
        ):
            raise ValueError("Kelayakan tambahan harus memetakan tugas Roan dikenal ke daftar kompleks.")
        self.placement = np.empty(shape, dtype=int)
        max_cost = max(week.config["preferensi_kompleks"].values(), default=0)
        self.costs = np.array([week.config["preferensi_kompleks"][key] for key in PLACEMENTS], dtype=float)
        category = [week.jobs[key]["kategori_pekerjaan"] for key in self.tasks]
        self.task_weight = np.array([week.jobs[key]["bobot_beban_aktual"] for key in self.tasks], dtype=float)
        self.ndalem = np.array([week.jobs[key]["lokasi"] in LOCATIONS for key in self.tasks], dtype=bool)
        self.indices = np.arange(self.count)
        for i, person in enumerate(self.students):
            area = week.people[person]["kompleks"]
            for j, key in enumerate(self.tasks):
                self.placement[i, j] = PLACEMENTS.index(preference_kind(area, week.jobs[key]["lokasi"]))
                if key in restrictions:
                    self.eligible[i, j] = area in restrictions[key]
                if allowed_tasks is not None and person in allowed_tasks:
                    self.eligible[i, j] &= key in allowed_tasks[person]
        prior_categories = [state[person].last_roan for person in self.students]
        self.repeat = (np.array(prior_categories, dtype=object)[:, None] == np.array(category, dtype=object)[None, :])
        self.repeat_denom = sum(bool(key) for key in prior_categories)
        self.priority = np.array([state[person].priority and include_priority for person in self.students], dtype=bool)
        self.priority &= np.any(self.eligible & self.ndalem, axis=1)
        self.priority_denom = int(self.priority.sum())
        self.base = np.array([state[person].workload + (state[person].current_regular if include_workload else 0)
                              for person in self.students], dtype=float)
        self.all_base = {person: state[person].workload + (state[person].current_regular if include_workload else 0)
                         for person in week.people}
        self.bound = float((self.base.max() - self.base.min() + self.task_weight.max() - self.task_weight.min())**2 / 4
                           if self.count else 0.0)
        self.cost_bound = float(max_cost)
        active = {"B", "C"} | ({"R"} if self.repeat_denom else set()) | ({"K"} if self.priority_denom else set())
        self.weights = objective_weights(DEFAULT_WEIGHTS if weights is None else weights, DEFAULT_WEIGHTS, active, True)
        self.restricted = not bool(self.eligible.all())
        self.witness = self.match() if self.restricted else self.gene_pool
        if self.witness is None:
            raise InfeasibleProblem(f"Roan M{week.number}: pembatasan paket menghalangi pencocokan semua peserta.")

    def match(self, rng=None, preferred=None):
        candidates = {}
        seats = Counter()
        for gene in self.gene_pool:
            seats[gene] += 1
            pool = np.flatnonzero(self.eligible[:, gene]).tolist()
            if rng is not None:
                rng.shuffle(pool)
            if preferred is not None:
                pool.sort(key=lambda person: preferred[person] != gene)
            candidates[gene, seats[gene]] = pool
        matched = maximum_matching(candidates, dict.fromkeys(range(self.count), 1))
        if len(matched) != self.count:
            return None
        chromosome = [0] * self.count
        for (gene, _), person in matched.items():
            chromosome[person] = gene
        return tuple(chromosome)

    def validate(self, chromosome):
        if len(chromosome) != self.count:
            return ("panjang",)
        if any(type(gene) is not int or not 0 <= gene < len(self.tasks) for gene in chromosome):
            return ("kode_tugas",)
        if Counter(chromosome) != Counter(self.gene_pool):
            return ("kapasitas",)
        if self.restricted and not self.eligible[self.indices, np.asarray(chromosome, dtype=int)].all():
            return ("kelayakan_tugas",)
        return ()

    def encode(self, rows):
        tasks = {row["santri_id"]: row["tugas_id"] for row in rows}
        if len(tasks) != len(rows) or set(tasks) != set(self.students):
            raise ValueError("Daftar peserta Roan tidak lengkap atau duplikat.")
        try:
            chromosome = tuple(self.task_code[tasks[person]] for person in self.students)
        except KeyError as error:
            raise ValueError(f"ID tugas tidak aktif atau tidak dikenal: {error.args[0]}") from error
        if self.validate(chromosome):
            raise ValueError("Jadwal Roan melanggar kapasitas atau kelayakan.")
        return chromosome

    def decode(self, chromosome):
        if self.validate(chromosome):
            raise ValueError("Kromosom Roan tidak layak.")
        seats = Counter()
        rows = []
        day = self.week.sunday.isoformat()
        for person, gene in zip(self.students, chromosome):
            task = self.tasks[gene]
            seats[task] += 1
            job = self.week.jobs[task]
            rows.append({"semester_id": self.week.semester, "minggu": self.week.number, "tanggal": day,
                         "santri_id": person, "tugas_id": task, "posisi": seats[task],
                         "kategori_pekerjaan": job["kategori_pekerjaan"], "lokasi": job["lokasi"],
                         "bobot_beban_aktual": job["bobot_beban_aktual"],
                         "status_jadwal": "TERBIT", "versi_jadwal": 1,
                         "assignment_id": assignment_id(self.week.semester, day, "T", task, seats[task])})
        return rows

    def canonical(self, chromosome):
        return chromosome

    def evaluate(self, chromosome, detailed=False):
        genes = np.asarray(chromosome, dtype=int)
        projected = self.base + self.task_weight[genes]
        placements = self.placement[self.indices, genes]
        raw = {"B": float(np.var(projected)) if self.count else 0.0,
               "R": float(np.count_nonzero(self.repeat[self.indices, genes])),
               "C": float(self.costs[placements].sum()),
               "K": float(np.count_nonzero(self.priority & ~self.ndalem[genes]))}
        denominators = {"B": self.bound, "R": self.repeat_denom, "C": self.count * self.cost_bound,
                        "K": self.priority_denom}
        normalized = {key: value / denominators[key] if denominators[key] else 0.0 for key, value in raw.items()}
        score = sum(self.weights[key] * normalized[key] for key in self.weights)
        if not detailed:
            return score
        all_projected = self.all_base | dict(zip(self.students, projected.tolist()))
        return {"fitness": score, "raw": raw, "normalized": normalized, "weights": self.weights,
                "denominators": denominators, "variance_before": float(np.var(self.base)) if self.count else 0.0,
                "std_projected": raw["B"] ** 0.5, "variance_all_active": float(np.var(list(all_projected.values()))),
                "priority_fulfillment": 1 - normalized["K"] if self.priority_denom else None,
                "placement": dict(zip(PLACEMENTS, np.bincount(placements, minlength=len(PLACEMENTS)).tolist())),
                "workload_before": self.base.tolist(), "workload_projected": projected.tolist()}

    def linear_costs(self):
        """Biaya per pasangan yang ekuivalen dengan fitness hingga konstanta tetap."""
        costs = np.zeros(self.eligible.shape)
        if self.count and self.bound:
            costs += self.weights["B"] * (self.base[:, None] + self.task_weight[None, :])**2 / (self.count * self.bound)
        if self.repeat_denom:
            costs += self.weights["R"] * self.repeat / self.repeat_denom
        if self.count and self.cost_bound:
            costs += self.weights["C"] * self.costs[self.placement] / (self.count * self.cost_bound)
        if self.priority_denom:
            costs += self.weights["K"] * (self.priority[:, None] & ~self.ndalem[None, :]) / self.priority_denom
        return np.where(self.eligible, costs, np.inf)

    def initialize(self, rng):
        if self.restricted:
            return self.match(rng)
        return tuple(rng.sample(self.gene_pool, len(self.gene_pool)))

    def initialize_population(self, rng, size):
        return [self.initialize(rng) for _ in range(size)]

    def crossover(self, parent_a, parent_b, rng):
        if self.count < 2:
            return parent_a
        cut = rng.randrange(1, self.count)
        child = list(parent_a[:cut])
        remaining = list(self.capacities)
        for gene in child:
            remaining[gene] -= 1
        for gene in parent_b:
            if remaining[gene]:
                child.append(gene)
                remaining[gene] -= 1
        return tuple(child)

    def mutate(self, chromosome, rng):
        if self.count < 2:
            return chromosome
        left, right = rng.sample(range(self.count), 2)
        child = list(chromosome)
        child[left], child[right] = child[right], child[left]
        return tuple(child)

    def repair(self, chromosome, rng):
        return self.match(rng, preferred=chromosome)
