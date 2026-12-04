"""Filter kandidat, matching, dan GA kromosom parsial reguler."""

from collections import defaultdict
from copy import copy
from dataclasses import replace
from math import prod
from time import perf_counter

from scripts.dataset import maximum_matching

from ..config import SearchFailure
from ..ga import run_ga
from ..regular import RegularProblem
from .models import APPROVED, FEASIBLE, INFEASIBLE, NEEDS_APPROVAL, CandidateInfo, Disruption, Preview, Unresolved

WEIGHTS = {"F": .30, "G": .15, "E": .05, "D": .50}
METHODS = ("local", "greedy", "exact", "ga", "regenerate")


def counts_by_slot(assignments):
    groups = defaultdict(set)
    for item in assignments:
        groups[item.key].add(item.santri_id)
    return groups


def disruption(before, after, affected, mutable):
    now = counts_by_slot(after)
    old = counts_by_slot(before)
    forced, extra, touched, additional = 0, 0, set(), set()
    denominator = sum(item.assignment_id in mutable and item.assignment_id not in affected for item in before)
    for slot, original in old.items():
        lost = original - now[slot]
        gained = now[slot] - original
        forced_workers = {item.santri_id for item in before if item.key == slot and item.assignment_id in affected}
        mandatory, avoidable = lost & forced_workers, lost - forced_workers
        forced += len(mandatory)
        extra += len(avoidable)
        touched |= lost | gained
        if avoidable:
            additional |= avoidable | set(sorted(gained)[len(mandatory):])
    size, changed = len(before), forced + extra
    return Disruption(forced, extra, changed, size-changed, (size-changed)/size if size else 1.,
                      len(touched), len(additional), extra/denominator if denominator else 0.)


def candidate_rows(week, snapshot, target, state, frozen, absences, permits):
    simultaneous = {row.santri_id for row in snapshot.assignments
                    if row.assignment_id in frozen and row.starts == target.starts}
    holiday = (week.demand[target.key]["mode_penjadwalan"] == "LIBUR"
               and week.config["aturan_libur"]["izin_di_luar_komitmen"])
    result = []
    for person, meta in week.people.items():
        reasons = []
        same = week.commitments.get(person) == target.key
        if (person, target.key) not in week.availability:
            reasons.append("TIDAK_HADIR_ATAU_TIDAK_TERSEDIA")
        if meta["kelompok_piket"] != week.slots[target.key]["kelompok_piket"]:
            reasons.append("KELOMPOK_BERBEDA")
        if person in absences.get(target.starts, ()):
            reasons.append("IZIN_DI_WAKTU_YANG_SAMA")
        if person in simultaneous:
            reasons.append("BENTROK_JADWAL_BEKU")
        needs = not same and not holiday and (target.assignment_id, person) not in permits
        status = "DITOLAK" if reasons else NEEDS_APPROVAL if needs else "ELIGIBEL"
        if needs and not reasons:
            reasons.append("TANPA_PERSETUJUAN_LINTAS_SLOT")
        current = state[person]
        rank = (int(not same), int(current.current_regular > 0), current.frequency, int(current.previous_regular), person)
        result.append(CandidateInfo(target.assignment_id, person, status, tuple(reasons), rank,
                                    current.current_regular, current.frequency))
    return sorted(result, key=lambda row: ({"ELIGIBEL": 0, NEEDS_APPROVAL: 1, "DITOLAK": 2}[row.status], row.rank))


class RegularRepair:
    def __init__(self, week, snapshot, state, mutable_ids, affected_ids, leaves, permits, weights=None):
        self.week, self.snapshot, self.state = week, snapshot, state
        self.before = snapshot.assignments
        self.mutable_ids, self.affected = frozenset(mutable_ids), frozenset(affected_ids)
        self.mutable = tuple(row for row in self.before if row.assignment_id in self.mutable_ids)
        self.frozen = frozenset(snapshot.by_id()) - self.mutable_ids
        absences = defaultdict(set)
        for leave in leaves:
            if leave.status_izin == APPROVED:
                assignment = snapshot.by_id().get(leave.request.assignment_id)
                if assignment:
                    absences[assignment.starts].add(leave.request.santri_id)
        self.info = tuple(row for target in self.mutable for row in
                          candidate_rows(week, snapshot, target, state, self.frozen, absences, permits))
        choices = defaultdict(list)
        for candidate in self.info:
            if candidate.status == "ELIGIBEL":
                choices[candidate.assignment_id].append(candidate.santri_id)
        self.names = tuple(sorted(week.people))
        self.codes = {person: i for i, person in enumerate(self.names)}
        self.pools = tuple(tuple(self.codes[p] for p in choices[target.assignment_id]) for target in self.mutable)
        self.blocks = defaultdict(list)
        for i, row in enumerate(self.mutable):
            self.blocks[row.key].append(i)
        self.pos = [(row.key, row.posisi) for row in self.mutable]
        self.times = {row.key: row.starts for row in self.mutable}
        self.weights = WEIGHTS.copy() if weights is None else dict(weights)
        from math import isfinite
        if set(self.weights) != set(WEIGHTS) or any(not isfinite(w) or w < 0 for w in self.weights.values()) or (
            sum(self.weights[key] for key in ("F", "G", "E")) <= 0
        ):
            raise ValueError("Bobot perbaikan reguler tidak valid.")
        self.permits = permits
        self.full = None
        self.mutable_before = {}
        self.avoidable_denominator = 0
        for slot, indices in self.blocks.items():
            unaffected = {self.codes[self.mutable[index].santri_id] for index in indices
                          if self.mutable[index].assignment_id not in self.affected}
            self.mutable_before[slot] = unaffected
            self.avoidable_denominator += len(unaffected)

    def match(self, rng=None, preferred=None):
        options = {}
        for i, pos in enumerate(self.pos):
            pool = list(self.pools[i])
            if rng:
                rng.shuffle(pool)
            if preferred is not None and preferred[i] in pool:
                pool.remove(preferred[i])
                pool.insert(0, preferred[i])
            options[pos] = pool
        result = maximum_matching(options, dict.fromkeys(range(len(self.names)), len(self.times)), self.times)
        return tuple(result.get(pos) for pos in self.pos)

    def attach_evaluator(self):
        pools = {(row.key, row.posisi): (row.santri_id,) for row in self.before if row.assignment_id in self.frozen}
        pools.update({pos: tuple(self.names[index] for index in pool) for pos, pool in zip(self.pos, self.pools)})
        self.full = RegularProblem(self.week, self.state, {key: self.weights[key] for key in ("F", "G", "E")},
                                   candidate_pools=pools)
        indices = {(p.slot, p.number): i for i, p in enumerate(self.full.positions)}
        self.mutable_indices = tuple(indices[pos] for pos in self.pos)
        self.full_before = [None] * len(self.full.positions)
        for row in self.before:
            self.full_before[indices[row.key, row.posisi]] = self.codes[row.santri_id]

    def _combined(self, chromosome):
        result = self.full_before.copy()
        for index, gene in zip(self.mutable_indices, chromosome):
            result[index] = gene
        return tuple(result)

    def validate(self, chromosome):
        if len(chromosome) != len(self.pools) or any(code not in p for code, p in zip(chromosome, self.pools)):
            return ("KANDIDAT",)
        return self.full.validate(self._combined(chromosome))

    def decode(self, chromosome):
        by_id = {row.assignment_id: self.names[gene] for row, gene in zip(self.mutable, chromosome)}
        return tuple(replace(row, santri_id=by_id[row.assignment_id]) if row.assignment_id in by_id else row
                     for row in self.before)

    def canonical(self, chromosome):
        return self.full.canonical(self._combined(chromosome))

    def evaluate(self, chromosome, detailed=False):
        full_ch = self._combined(chromosome)
        extra = sum(len(self.mutable_before[slot] - {chromosome[i] for i in indices})
                    for slot, indices in self.blocks.items())
        penalty = extra / self.avoidable_denominator if self.avoidable_denominator else 0.
        if detailed:
            result = self.full.evaluate(full_ch, detailed=True)
            result["fitness"] += self.weights["D"] * penalty
            result["D"] = penalty
            return result
        return self.full.evaluate(full_ch) + self.weights["D"] * penalty

    def initialize(self, rng):
        candidate = tuple(rng.choice(pool) for pool in self.pools)
        return self.repair(candidate, rng) if self.validate(candidate) else candidate

    def initialize_population(self, rng, size):
        return [self.initialize(rng) for _ in range(size)]

    def crossover(self, a, b, rng):
        child = list(a)
        for block in self.blocks.values():
            if rng.random() < .5:
                for i in block:
                    child[i] = b[i]
        return tuple(child)

    def mutate(self, chromosome, rng):
        if not self.blocks:
            return chromosome
        child = list(chromosome)
        for i in rng.choice(tuple(self.blocks.values())):
            child[i] = rng.choice(self.pools[i])
        return tuple(child)

    def repair(self, chromosome, rng):
        return self.match(rng, chromosome)

    def greedy(self):
        occupied, chromosome = set(), []
        for row, pool in zip(self.mutable, self.pools):
            pick = next((person for person in pool if (row.starts, person) not in occupied), None)
            if pick is not None:
                occupied.add((row.starts, pick))
            chromosome.append(pick)
        return tuple(chromosome)

    def exact(self, witness, limit):
        if prod(map(len, self.pools)) > limit:
            return witness, None, 0
        best, score, evaluations = witness, float("inf"), 0
        order = sorted(range(len(self.pools)), key=lambda i: len(self.pools[i]))
        occupied, trial = set(), [None] * len(self.pools)

        def search(depth):
            nonlocal best, score, evaluations
            if depth == len(order):
                value = self.evaluate(trial)
                evaluations += 1
                if value < score - 1e-12:
                    best, score = tuple(trial), value
                return
            index = order[depth]
            for gene in self.pools[index]:
                key = (self.mutable[index].starts, gene)
                if key not in occupied:
                    trial[index] = gene
                    occupied.add(key)
                    search(depth + 1)
                    occupied.remove(key)
        search(0)
        return best, score, evaluations

    def solve(self, method, config, *, enumeration_limit=20000, policy="TERBATAS"):
        start = perf_counter()
        base = dict(method=method, base_revision=self.snapshot.revision_id,
                    mutable_ids=tuple(row.assignment_id for row in self.mutable), candidates=self.info,
                    policy=policy, seed=config.random_seed if method in {"ga", "regenerate"} else None)
        witness = self.match()
        if None in witness:
            unresolved = self.unresolved(witness)
            status = NEEDS_APPROVAL if any(item.reason == NEEDS_APPROVAL for item in unresolved) else INFEASIBLE
            return Preview(status=status, unresolved=unresolved, runtime_sec=perf_counter()-start,
                           explanation="Matching tidak dapat mengisi seluruh posisi dengan izin saat ini.", **base)
        self.attach_evaluator()
        count, optimum = 0, None
        if method == "local" and (len(self.mutable) != 1 or len(self.affected) != 1):
            return Preview(status="TIDAK_BERLAKU", explanation="Metode lokal didefinisikan untuk satu posisi.",
                           runtime_sec=perf_counter()-start, **base)
        if method in {"local", "greedy"}:
            chromosome = self.greedy()
            if None in chromosome:
                return Preview(status="PENCARIAN_GAGAL", unresolved=self.unresolved(chromosome),
                               explanation="Matching membuktikan solusi ada, tetapi Greedy buntu.",
                               runtime_sec=perf_counter()-start, **base)
        elif method == "exact":
            chromosome, optimum, count = self.exact(witness, enumeration_limit)
        else:
            try:
                if method == "regenerate":
                    # Eksperimen F/G/E awal pada cakupan yang lebih luas, dinilai kembali dengan D.
                    initial = copy(self.full)
                    initial.weights = {"F": .8, "G": .2, "E": .1 if max(initial.opportunities, default=0) > 1 else 0.}
                    result = run_ga(initial, config)
                    chromosome = tuple(result.best.chromosome[index] for index in self.mutable_indices)
                else:
                    result = run_ga(self, config)
                    chromosome = result.best.chromosome
                count = result.evaluations
            except SearchFailure as error:
                return Preview(status="PENCARIAN_GAGAL", explanation=str(error), runtime_sec=perf_counter()-start, **base)
        if self.validate(chromosome):
            return Preview(status="PENCARIAN_GAGAL", explanation="Kromosom gagal validasi jadwal lengkap.",
                           runtime_sec=perf_counter()-start, **base)
        assignments = self.decode(chromosome)
        delta = disruption(self.before, assignments, self.affected, self.mutable_ids)
        details = self.evaluate(chromosome, detailed=True)
        before = self.full.evaluate(self.full_before, detailed=True)
        metrics = tuple((f"{key}_{scale}", value) for scale in ("raw", "normalized")
                        for key, value in details[scale].items())
        metrics += (("F_before_raw", before["raw"]["F"]), ("G_before_normalized", before["normalized"]["G"]),
                    ("E_before_normalized", before["normalized"]["E"]))
        permits = tuple(sorted(self.permits[row.assignment_id, row.santri_id].persetujuan_id for row in assignments
                               if (row.assignment_id, row.santri_id) in self.permits))
        explanation = ("Matching feasible. Batas enumerasi terlampaui sehingga optimum belum terbukti."
                       if method == "exact" and optimum is None else
                       "Peraturan dan jumlah petugas dipertahankan pada semua slot.")
        return Preview(status=FEASIBLE, assignments=assignments, disruption=delta, approvals=permits,
                       fitness=details["fitness"], before_diagnostic=before["fitness"], metrics=metrics,
                       exact_fitness=optimum, evaluation_count=count+1,
                       runtime_sec=perf_counter()-start, explanation=explanation, **base)

    def unresolved(self, chromosome):
        output = []
        for row, gene, pool in zip(self.mutable, chromosome, self.pools):
            if gene is not None:
                continue
            potential = any(c.assignment_id == row.assignment_id and c.status == NEEDS_APPROVAL for c in self.info)
            actions = ("PERTIMBANGKAN_PERSETUJUAN_LINTAS_SLOT", "KEPUTUSAN_MANUAL_PENGURUS") if potential else (
                "TINJAU_KETERSEDIAAN", "KEPUTUSAN_MANUAL_PENGURUS")
            reason = NEEDS_APPROVAL if potential else "KANDIDAT_HABIS_ATAU_BENTROK"
            output.append(Unresolved(row.assignment_id, row.key, self.week.demand[row.key]["kebutuhan_petugas"],
                                     len(pool), 1, reason, actions))
        return tuple(output)
