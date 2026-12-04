"""Representasi, kelayakan, objektif dan operator GA reguler."""

from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from scripts.dataset import assignment_id, maximum_matching

from .config import InfeasibleProblem, objective_weights

DEFAULT_WEIGHTS = {"F": 0.8, "G": 0.2, "E": 0.1}


@dataclass(frozen=True)
class WorkerPosition:
    slot: str
    number: int
    day: str
    time: str


class RegularProblem:
    def __init__(self, week, state, weights=None, *, candidate_pools=None):
        self.week = week
        self.students = tuple(sorted(week.people))
        self.student_code = {person: index for index, person in enumerate(self.students)}
        self.positions = []
        self.blocks = {}
        self.pool = []
        for slot, row in sorted(week.demand.items()):
            block = []
            for number in range(1, row["kebutuhan_petugas"] + 1):
                block.append(len(self.positions))
                self.positions.append(WorkerPosition(slot, number, row["tanggal"], week.slots[slot]["jam"]))
                if candidate_pools is None:
                    lock = week.locks.get((slot, number))
                    eligible = (person for person in self.students if (lock is None or lock == person)
                                and week.regular_eligible(slot, person, number))
                else:
                    eligible = candidate_pools[slot, number]
                self.pool.append(tuple(self.student_code[person] for person in eligible))
            if block:
                self.blocks[slot] = tuple(block)
        self.allowed = tuple(map(frozenset, self.pool))
        self.times = {slot: (week.demand[slot]["tanggal"], week.slots[slot]["jam"]) for slot in self.blocks}
        self.time_by_position = tuple(self.times[position.slot] for position in self.positions)
        self.mutable = tuple(block for block in self.blocks.values() if
                             any(len(self.pool[index]) > len(block) for index in block)
                             or any(self.allowed[index] != self.allowed[block[0]] for index in block))
        self.count = len(self.positions)
        if not self.students:
            raise ValueError("Roster reguler kosong.")
        self.history = np.array([state[person].frequency for person in self.students], dtype=float)
        self.previous = np.array([state[person].previous_regular for person in self.students], dtype=bool)
        self.groups = defaultdict(list)
        for index, person in enumerate(self.students):
            home = week.commitments.get(person, f"Tanpa komitmen {week.people[person]['kelompok_piket']}")
            self.groups[home].append(index)
        group_index = {key: number for number, key in enumerate(self.groups)}
        self.group_by_person = np.zeros(len(self.students), dtype=int)
        self.group_sizes = np.array([len(members) for members in self.groups.values()])
        for key, members in self.groups.items():
            self.group_by_person[members] = group_index[key]
        opportunities = [set() for _ in self.students]
        eligible_slots = [set() for _ in self.students]
        for index, pool in enumerate(self.pool):
            slot = self.positions[index].slot
            for person in pool:
                opportunities[person].add(self.time_by_position[index])
                eligible_slots[person].add(slot)
        self.opportunities = np.array([len(times) for times in opportunities])
        self.separable = all(len(slots) <= 1 and all(
            week.commitments.get(self.students[index]) == slot for slot in slots
        ) for index, slots in enumerate(eligible_slots))
        self.bound = float(sum(
            len(members) * (max(self.history[members] + self.opportunities[members]) - min(self.history[members])) ** 2 / 4
            for members in self.groups.values()
        ) / len(self.students))
        active = {"F", "G"} | ({"E"} if max(self.opportunities, default=0) > 1 else set())
        self.weights = objective_weights(DEFAULT_WEIGHTS if weights is None else weights, DEFAULT_WEIGHTS, active)
        self.witness = self.match()
        if self.witness is None:
            empty = [(p.slot, p.number) for p, pool in zip(self.positions, self.pool) if not pool]
            raise InfeasibleProblem(f"Reguler {week.semester}/M{week.number}: {self.count} posisi tidak dapat dicocokkan; "
                                    f"posisi tanpa kandidat {empty}.")

    def match(self, rng=None, preferred=None):
        candidates = {}
        for index, (position, pool) in enumerate(zip(self.positions, self.pool)):
            order = list(pool)
            if rng is not None:
                rng.shuffle(order)
            if preferred is not None and preferred[index] in order:
                order.remove(preferred[index])
                order.insert(0, preferred[index])
            candidates[position.slot, position.number] = order
        result = maximum_matching(candidates, dict.fromkeys(range(len(self.students)), len(self.times)), self.times)
        if len(result) != self.count:
            return None
        return tuple(result[position.slot, position.number] for position in self.positions)

    def validate(self, chromosome):
        if len(chromosome) != self.count:
            return ("panjang",)
        if any(type(gene) is not int or gene not in options for gene, options in zip(chromosome, self.allowed)):
            return ("kelayakan_gene",)
        if len(set(zip(self.time_by_position, chromosome))) != len(chromosome):
            return ("benturan_atau_duplikat_slot",)
        return ()

    def encode(self, rows):
        mapped = {(row["slot_id"], row["posisi"]): row["santri_id"] for row in rows}
        if len(mapped) != len(rows) or set(mapped) != {(pos.slot, pos.number) for pos in self.positions}:
            raise ValueError("Daftar posisi reguler tidak lengkap atau duplikat.")
        try:
            chromosome = tuple(self.student_code[mapped[pos.slot, pos.number]] for pos in self.positions)
        except KeyError as error:
            raise ValueError(f"ID reguler tidak dikenal: {error.args[0]}") from error
        if self.validate(chromosome):
            raise ValueError("Jadwal reguler melanggar batas kandidat atau waktu.")
        return chromosome

    def decode(self, chromosome):
        if self.validate(chromosome):
            raise ValueError("Kromosom reguler tidak layak.")
        return [
            {"semester_id": self.week.semester, "minggu": self.week.number, "tanggal": pos.day,
             "slot_id": pos.slot, "posisi": pos.number, "santri_id": self.students[gene],
             "hari": self.week.slots[pos.slot]["hari"], "lokasi": self.week.slots[pos.slot]["lokasi"],
             "shift": self.week.slots[pos.slot]["shift"], "jam": pos.time, "status_jadwal": "TERBIT",
             "versi_jadwal": 1, "assignment_id": assignment_id(self.week.semester, pos.day, "R", pos.slot, pos.number)}
            for pos, gene in zip(self.positions, chromosome)
        ]

    def canonical(self, chromosome):
        return tuple(tuple(sorted(chromosome[i] for i in block)) for block in self.blocks.values())

    def evaluate(self, chromosome, detailed=False):
        genes = np.asarray(chromosome, dtype=int)
        current = np.bincount(genes, minlength=len(self.students))
        projected = self.history + current
        sums = np.bincount(self.group_by_person, weights=projected, minlength=len(self.groups))
        squares = np.bincount(self.group_by_person, weights=projected**2, minlength=len(self.groups))
        variance = np.maximum(squares / self.group_sizes - (sums / self.group_sizes)**2, 0)
        raw = {"F": float(np.dot(variance, self.group_sizes) / len(self.students)),
               "G": float(np.count_nonzero(self.previous[genes])), "E": float(np.maximum(current - 1, 0).sum())}
        normalized = {"F": raw["F"] / self.bound if self.bound else 0.0,
                      "G": raw["G"] / self.count if self.count else 0.0,
                      "E": raw["E"] / self.count if self.count else 0.0}
        score = sum(self.weights[key] * normalized[key] for key in self.weights)
        if not detailed:
            return score
        groups = [
            {"kelompok": group, "anggota": len(members), "rata_proyeksi": float(np.mean(projected[members])),
             "varian_populasi": float(variance[i]), "frekuensi_min": int(min(projected[members])),
             "frekuensi_maks": int(max(projected[members])),
             "batas_varian": float((max(self.history[members] + self.opportunities[members])
                                    - min(self.history[members])) ** 2 / 4),
             "kandidat_dengan_peluang": int(np.count_nonzero(self.opportunities[members]))}
            for i, (group, members) in enumerate(self.groups.items())
        ]
        return {"fitness": score, "raw": raw, "normalized": normalized, "weights": self.weights,
                "groups": groups, "frequency_before": self.history.astype(int).tolist(),
                "frequency_projected": projected.astype(int).tolist(), "bound_F": self.bound}

    def resample_block(self, block, rng):
        pool = self.pool[block[0]]
        if all(self.pool[index] == pool for index in block):
            return rng.sample(pool, len(block))
        # Posisi yang dikunci mempersempit blok. Coba urutan kandidat secara lokal.
        candidates = {}
        for index in block:
            pos = self.positions[index]
            order = list(self.pool[index])
            rng.shuffle(order)
            candidates[pos.slot, pos.number] = order
        result = maximum_matching(candidates, dict.fromkeys(range(len(self.students)), 1))
        return [result[self.positions[index].slot, self.positions[index].number] for index in block]

    def initialize(self, rng):
        child = [0] * self.count
        for block in self.blocks.values():
            for index, worker in zip(block, self.resample_block(block, rng)):
                child[index] = worker
        candidate = tuple(child)
        return self.repair(candidate, rng) if self.validate(candidate) else candidate

    def initialize_population(self, rng, size):
        return [self.initialize(rng) for _ in range(size)]

    def crossover(self, parent_a, parent_b, rng):
        child = list(parent_a)
        for block in self.blocks.values():
            if rng.random() < 0.5:
                for index in block:
                    child[index] = parent_b[index]
        return tuple(child)

    def mutate(self, chromosome, rng):
        if not self.mutable:
            return chromosome
        block = rng.choice(self.mutable)
        child = list(chromosome)
        for index, worker in zip(block, self.resample_block(block, rng)):
            child[index] = worker
        return tuple(child)

    def repair(self, chromosome, rng):
        return self.match(rng, preferred=chromosome)
