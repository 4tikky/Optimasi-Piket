"""Regresi representasi, aturan, operator, ledger, dan pipeline Phase 2–3."""

import csv
from dataclasses import replace
from itertools import product, permutations
from random import Random

import pytest

from piketopt.baselines import exact_regular, exact_roan
from piketopt.config import GAConfig, InfeasibleProblem, SearchFailure
from piketopt.data_loader import load_dataset
from piketopt.ga import Candidate, run_ga, tournament
from piketopt.history import Ledger, StudentState, confirm_schedule, synthetic_confirmations
from piketopt.pipeline import integrated_run, multiweek_demo
from piketopt.regular import RegularProblem
from piketopt.roan import RoanProblem


def state(week):
    return dict.fromkeys(week.people, StudentState())


@pytest.fixture(scope="module")
def data():
    return load_dataset()


@pytest.fixture()
def toy(data):
    source = data.week(5)
    students = {
        "S002": {"kompleks": "AB Atas", "kelompok_piket": "AB"},
        "S019": {"kompleks": "DS Atas", "kelompok_piket": "AB"},
        "S140": {"kompleks": "NI", "kelompok_piket": "AB"},
    }
    demand = {"R001": source.demand["R001"] | {"kebutuhan_petugas": 1}}
    jobs = {
        "T010": source.jobs["T001"] | {"kapasitas_aktual": 2, "bobot_beban_aktual": 1,
                                      "kategori_pekerjaan": "A", "lokasi": "AB Bawah"},
        "P005": source.jobs["T002"] | {"kapasitas_aktual": 1, "bobot_beban_aktual": 3,
                                      "kategori_pekerjaan": "Pekerjaan gabungan", "lokasi": "Ndalem Ibu"},
        "T099": source.jobs["T002"] | {"status_tugas": "NONAKTIF", "kapasitas_aktual": 0},
    }
    week = replace(source, people=students, commitments=dict.fromkeys(students, "R001"), demand=demand,
                   availability={(person, "R001") for person in students}, participants=tuple(students), jobs=jobs)
    return week


@pytest.fixture()
def short_config():
    return GAConfig(population_size=12, generations=6, random_seed=91)


@pytest.mark.parametrize(("scenario", "week_number", "regular", "roan"), [
    ("a_cold_start", 1, 48, 98), ("b_with_history", 5, 46, 98),
    ("c_reguler_ringan", 1, 48, 98), ("c_reguler_disetujui", 1, 48, 98),
    ("c_roan_3", 1, 48, 95), ("c_roan_10", 1, 48, 88), ("d_transisi_libur", 2, 8, 88),
])
def test_load_dynamic_lengths(scenario, week_number, regular, roan):
    dataset = load_dataset(scenario)
    week = dataset.week(week_number)
    snapshot = Ledger.before_week(dataset, week).state(week)
    assert RegularProblem(week, snapshot).count == regular
    assert RoanProblem(week, snapshot).count == roan


def test_archives_infeasibility_and_missing_data(data):
    archived = load_dataset("d_transisi_libur")
    week = archived.week(1)
    assert "S099" not in week.people and "S098" in week.people
    assert all(value == StudentState() for value in Ledger.before_week(archived, week).state(week).values())
    with pytest.raises(ValueError, match="bukan semester aktif"):
        archived.week(1, "2025-GANJIL")
    with pytest.raises(ValueError, match="tidak tersedia"):
        data.week(9)
    denied = load_dataset("c_reguler_buntu").week(1)
    with pytest.raises(InfeasibleProblem, match="tanpa kandidat"):
        RegularProblem(denied, state(denied))


def test_roundtrips_and_sparse_mapping(toy):
    initial = state(toy)
    reg, roan = RegularProblem(toy, initial), RoanProblem(toy, initial)
    assert reg.student_code == {"S002": 0, "S019": 1, "S140": 2}
    assert roan.task_code == {"P005": 0, "T010": 1}
    assert reg.encode(reg.decode((2,))) == (2,)
    assert roan.encode(roan.decode((1, 1, 0))) == (1, 1, 0)
    with pytest.raises(ValueError, match="ID reguler"):
        reg.encode([reg.decode((2,))[0] | {"santri_id": "S999"}])
    with pytest.raises(ValueError, match="tidak aktif"):
        roan.encode([roan.decode((1, 1, 0))[0] | {"tugas_id": "T099"}, *roan.decode((1, 1, 0))[1:]])
    with pytest.raises(ValueError, match="peserta"):
        roan.encode([roan.decode((1, 1, 0))[0] | {"santri_id": "S999"}, *roan.decode((1, 1, 0))[1:]])
    assert roan.validate((0, 0, 0)) == ("kapasitas",)
    assert roan.validate((0, 1, 88)) == ("kode_tugas",)


def test_regular_constraints_and_holiday(data):
    week = data.week(5)
    problem = RegularProblem(week, state(week))
    witness = problem.witness
    assert problem.validate(witness[:-1]) == ("panjang",)
    copy = list(witness)
    copy[1] = copy[0]
    assert problem.validate(copy) == ("benturan_atau_duplikat_slot",)
    for condition in (
        lambda p: week.people[p]["kelompok_piket"] != "AB",
        lambda p: week.commitments.get(p) != "R001" and (p, "R001") in week.availability,
        lambda p: week.commitments.get(p) == "R001",
    ):
        person = next(person for person in week.people if condition(person))
        if week.commitments.get(person) == "R001":
            assert not replace(week, availability=week.availability - {(person, "R001")}).regular_eligible("R001", person, 1)
        else:
            assert not week.regular_eligible("R001", person, 1)
    assert all(not week.regular_eligible("R024", person, 1) for person in week.people)
    holiday = load_dataset("d_transisi_libur").week(2)
    assert not RegularProblem(holiday, state(holiday)).separable
    assert exact_regular(RegularProblem(holiday, state(holiday))) is None


def test_cross_slot_requires_position_specific_approval():
    week = load_dataset("c_reguler_disetujui").week(1)
    ((slot, number), person), = week.approved_replacements.items()
    assert week.commitments[person] != slot
    assert week.regular_eligible(slot, person, number)
    assert not week.regular_eligible(slot, person, number - 1)
    with pytest.raises(InfeasibleProblem):
        RegularProblem(replace(week, approved_replacements={}), state(week))


def test_empty_and_malformed_problem(toy):
    with pytest.raises(ValueError, match="Roster"):
        RegularProblem(replace(toy, people={}), {})
    with pytest.raises(InfeasibleProblem, match="peserta"):
        RoanProblem(replace(toy, participants=toy.participants[:-1]), state(toy))
    empty = RegularProblem(replace(toy, demand={}), state(toy))
    assert empty.validate(()) == () and empty.evaluate(()) == 0
    unavailable = replace(toy, config=toy.config | {"roan_eligibility": {"P005": []}})
    with pytest.raises(InfeasibleProblem, match="pembatasan"):
        RoanProblem(unavailable, state(toy))


def test_manual_regular_variance_group_weighting_and_repetition(toy):
    initial = {"S002": StudentState(), "S019": StudentState(2, True), "S140": StudentState(1)}
    problem = RegularProblem(toy, initial)
    detail = problem.evaluate((0,), detailed=True)
    assert detail["raw"]["F"] == pytest.approx(2 / 9)
    assert detail["bound_F"] == 2.25
    assert detail["normalized"]["F"] == pytest.approx((2 / 9) / 2.25)
    repeat = problem.evaluate((1,), detailed=True)
    assert repeat["normalized"]["G"] == 1
    assert repeat["bound_F"] == detail["bound_F"]
    split = replace(toy, commitments=toy.commitments | {"S140": "R002"})
    metric = RegularProblem(split, initial).evaluate((0,), detailed=True)
    assert metric["raw"]["F"] == pytest.approx((2 / 3) * 0.25)
    assert sum(group["anggota"] for group in metric["groups"]) == 3


def test_manual_roan_components_and_renormalization(toy):
    initial = {"S002": StudentState(workload=1, last_roan="A"), "S019": StudentState(workload=2, priority=True),
               "S140": StudentState(workload=3, last_roan="Pekerjaan gabungan")}
    problem = RoanProblem(toy, initial)
    metric = problem.evaluate((1, 1, 0), detailed=True)
    assert metric["raw"] == pytest.approx({"B": 26 / 9, "R": 2, "C": 4, "K": 1})
    assert metric["normalized"] == pytest.approx({"B": (26 / 9) / 4, "R": 1, "C": 4 / 9, "K": 1})
    assert metric["placement"] == {"sendiri": 0, "bersama": 1, "pasangan": 1, "lainnya": 1}
    assert metric["priority_fulfillment"] == 0
    no_history = RoanProblem(toy, state(toy)).evaluate((1, 1, 0), detailed=True)
    assert no_history["normalized"]["R"] == no_history["normalized"]["K"] == 0
    assert no_history["weights"] == pytest.approx({"B": .4/.65, "R": 0, "C": .25/.65, "K": 0})
    assert problem.evaluate((0, 1, 1), detailed=True)["denominators"] == metric["denominators"]


def test_exact_regular_and_ga_vs_exhaustive(toy, short_config):
    p = RegularProblem(toy, {"S002": StudentState(), "S019": StudentState(2, True), "S140": StudentState(1)})
    exhaustive = min(p.evaluate(chromosome) for chromosome in product(range(3), repeat=1))
    assert p.evaluate(exact_regular(p)) == pytest.approx(exhaustive)
    assert run_ga(p, short_config).best.fitness == pytest.approx(exhaustive)


def test_exact_roan_and_ga_vs_exhaustive(toy, short_config):
    initial = state(toy) | {"S019": StudentState(workload=1, priority=True), "S140": StudentState(workload=3)}
    p = RoanProblem(toy, initial)
    exhaustive = min(p.evaluate(chromosome) for chromosome in set(permutations(p.gene_pool)))
    assert p.evaluate(exact_roan(p)) == pytest.approx(exhaustive)
    assert run_ga(p, short_config).best.fitness == pytest.approx(exhaustive)
    allowed = replace(toy, config=toy.config | {"roan_eligibility": {"P005": ["NI"]}})
    restricted = RoanProblem(allowed, initial)
    assert restricted.initialize(Random(3)) == (1, 1, 0)
    assert exact_roan(restricted) == (1, 1, 0)


def test_operators_and_tournament(data):
    week = data.week(5)
    rng = Random(53)
    p = RegularProblem(week, state(week))
    a, b = p.initialize_population(rng, 2)
    child = p.crossover(a, b, rng)
    assert all(tuple(child[i] for i in block) in (tuple(a[i] for i in block), tuple(b[i] for i in block))
               for block in p.blocks.values())
    mutated = p.mutate(a, rng)
    assert not p.validate(mutated) and sum(any(a[i] != mutated[i] for i in block) for block in p.blocks.values()) <= 1
    block = next(block for block in p.blocks.values() if len(block) > 1)
    copy = list(a)
    copy[block[0]], copy[block[1]] = copy[block[1]], copy[block[0]]
    assert p.canonical(a) == p.canonical(copy)
    p = RoanProblem(week, state(week))
    a, b = p.initialize_population(rng, 2)
    old_a, old_b = tuple(list(a)), tuple(list(b))
    child = p.crossover(a, b, rng)
    assert not p.validate(child)
    assert not p.validate(p.mutate(child, rng))
    assert (a, b) == (old_a, old_b)
    assert tournament([Candidate((), None, ("invalid",)), Candidate(a, .9), Candidate(b, .1)], 3, rng).fitness == .1


def test_elitism_reproducibility_and_search_failure(toy, short_config, monkeypatch):
    p = RegularProblem(toy, state(toy))
    a, b = (run_ga(p, short_config) for _ in range(2))
    assert a.best == b.best and a.convergence == b.convergence
    assert a.evaluations == 12 + 6 * (12 - 2)
    assert all(right["generation_best"] <= left["generation_best"] + 1e-14
               for left, right in zip(a.convergence, a.convergence[1:]))
    early = run_ga(p, replace(short_config, early_stopping=1))
    assert len(early.convergence) < len(a.convergence)
    with pytest.raises(ValueError):
        GAConfig(tournament_size=100)
    monkeypatch.setattr(p, "initialize_population", lambda rng, size: [(100,)] * size)
    with pytest.raises(SearchFailure, match="tanpa kromosom"):
        run_ga(p, replace(short_config, generations=0))


def test_actual_replacements_leave_pending_and_timing(data):
    week = data.week(5)
    ledger = Ledger.before_week(data, week)
    before = ledger.state(week)
    p = RegularProblem(week, before)
    schedule = p.decode(p.witness)
    original = next(row for row in schedule if any(week.commitments[person] == row["slot_id"]
                    and person not in {item["santri_id"] for item in schedule}
                    and week.regular_eligible(row["slot_id"], person, row["posisi"]) for person in week.people))
    replacement = next(person for person in week.people if week.commitments[person] == original["slot_id"]
                       and person not in {item["santri_id"] for item in schedule}
                       and week.regular_eligible(original["slot_id"], person, original["posisi"]))
    eligible = [row for row in schedule if row is not original]
    leave, miss = eligible[:2]
    confirmations = [
        {"assignment_id": row["assignment_id"], "santri_terjadwal": row["santri_id"], "status_pelaksanaan": status,
         "santri_pelaksana": person}
        for row, status, person in ((original, "DIGANTIKAN", replacement), (leave, "IZIN", ""),
                                     (miss, "TIDAK_HADIR_TANPA_IZIN", ""))
    ]
    records = confirm_schedule(week, schedule, confirmations)
    ledger.append(records)
    own = ledger.state(week, include_current_regular=True)
    assert sum(item.current_regular for item in own.values()) == 3
    assert own[replacement].current_regular == 3 and own[original["santri_id"]].current_regular == 0
    assert {key for key, item in own.items() if item.priority} == {miss["santri_id"]}
    assert all(own[key].workload == old.workload for key, old in before.items())
    with pytest.raises(ValueError, match="duplikat"):
        ledger.append(records)
    with pytest.raises(ValueError, match="publikasi berbeda"):
        confirm_schedule(week, schedule, [confirmations[0] | {"santri_terjadwal": "S999"}])
    assert synthetic_confirmations(schedule, 4, "mixed") == synthetic_confirmations(schedule, 4, "mixed")
    assert RoanProblem(week, own).base.sum() == RoanProblem(week, before).base.sum() + 3


def test_prehistory_drops_reference_current_future_and_other_semesters(data):
    # B week 4 already contains reference execution. Its records must not flow into the new simulation.
    week = data.week(4)
    ledger = Ledger.before_week(data, week)
    assert {row["minggu"] for row in ledger.records} == {1, 2, 3}
    assert sum(person.current_regular for person in ledger.state(week, include_current_regular=True).values()) == 0
    before = ledger.state(week)
    start_other = replace(week, semester="2028-GENAP")
    assert all(person == StudentState() for person in ledger.state(start_other, True).values())
    assert any(item.workload for item in before.values())


def test_pipeline_ablation_and_multiweek_ledger(data, short_config, tmp_path):
    week = data.week(5)
    ledger = Ledger.before_week(data, week)
    history_count = len(ledger.records)
    summary = integrated_run(week, ledger, short_config, tmp_path)
    assert (summary["confirmed_regular"], summary["confirmed_roan"], summary["priority"]) == (41, 98, 3)
    assert len(ledger.records) == history_count + 46 + 98
    with (tmp_path / "evaluasi_integrasi.csv").open() as stream:
        table = list(csv.DictReader(stream))
    assert len(table) == 3 and len({row["evaluasi"] for row in table}) == 1
    assert all(row["pelanggaran"] == "0" for row in table)
    previous = Ledger.before_week(data, week)
    dry_summary = integrated_run(week, previous, short_config, tmp_path / "no_roan", fixture="all_complete",
                                 complete_roan=False, ablation=False)
    assert dry_summary["confirmed_roan"] == 0
    assert dry_summary["workload_before_roan_variance"] != summary["workload_before_roan_variance"]
    weeks = multiweek_demo(data, 5, 2, short_config, tmp_path / "demo")
    assert [item["regular_genes"] for item in weeks] == [46, 48]
    assert [item["confirmed_regular"] for item in weeks] == [41, 43]
    with (tmp_path / "demo" / "riwayat_simulasi.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == history_count + 46 + 98 + 48 + 98
    assert len({row["assignment_id"] for row in rows}) == len(rows)
