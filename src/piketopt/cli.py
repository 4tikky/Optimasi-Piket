"""Antarmuka empat eksperimen PiketOpt untuk CLI dan notebook."""

import argparse
from pathlib import Path

from scripts.dataset import ROOT

from .config import GAConfig, InfeasibleProblem, SearchFailure
from .data_loader import DEFAULT_SCENARIO, load_dataset
from .history import FIXTURES, Ledger, confirm_schedule
from .pipeline import integrated_run, multiweek_demo, regular_run, roan_run
from .regular import RegularProblem
from .reporting import read_rows, run_metadata, write_json
from .visualization import plot_ablation, plot_multiweek, plot_regular, plot_roan


def parser_for(kind):
    parser = argparse.ArgumentParser(description=f"Eksperimen PiketOpt {kind}")
    parser.add_argument("--scenario", default=DEFAULT_SCENARIO)
    parser.add_argument("--semester")
    parser.add_argument("--week", type=int)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "results/phase2_3" / kind)
    defaults = GAConfig()
    for arg, arg_type in (("population_size", int), ("generations", int), ("crossover_rate", float),
                          ("mutation_rate", float), ("tournament_size", int), ("elite_size", int),
                          ("random_seed", int), ("early_stopping", int)):
        name = "seed" if arg == "random_seed" else arg.replace("_", "-")
        parser.add_argument(f"--{name}", type=arg_type, default=getattr(defaults, arg), dest=arg)
    if kind in {"integrated", "multiweek"}:
        parser.add_argument("--execution-seed", type=int, default=2026)
        parser.add_argument("--execution-profile", choices=FIXTURES, default="leave_and_miss")
    if kind in {"integrated", "roan"}:
        parser.add_argument("--confirmations", type=Path, help="CSV konfirmasi reguler dengan petugas asal dan aktual.")
    if kind == "roan":
        parser.add_argument("--regular-schedule", type=Path, help="CSV publikasi reguler yang cocok dengan konfirmasi.")
    if kind == "integrated":
        parser.add_argument("--no-roan-completion", action="store_true")
        parser.add_argument("--no-ablation", action="store_true")
    if kind == "multiweek":
        parser.add_argument("--horizon", type=int, default=4)
    return parser


def main(kind):
    parser = parser_for(kind)
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    week = None
    try:
        config = GAConfig(**{field: getattr(args, field) for field in GAConfig.__dataclass_fields__})
        dataset = load_dataset(args.scenario, args.data_dir)
        spec = dataset.config["skenario"][dataset.scenario]
        number = args.week if args.week is not None else min(spec["minggu"], spec["riwayat"] + 1)
        if kind == "multiweek":
            results = multiweek_demo(dataset, number, args.horizon, config, output, args.execution_seed,
                                     args.execution_profile, args.semester)
            plot_multiweek(output)
            print(f"{len(results)} minggu selesai. Luaran: {output}")
            return 0
        week = dataset.week(number, args.semester)
        ledger = Ledger.before_week(dataset, week)
        if kind == "regular":
            result, details = regular_run(week, ledger, config, output)
            write_json(output / "run_metadata.json", run_metadata(week, config, status="LAYAK",
                       weights=details["weights"], bound=details["bound_F"], runtime_sec=result.runtime,
                       evaluations=result.evaluations))
            plot_regular(output)
            print(f"Reguler: {len(result.schedule)} posisi, fitness={result.best.fitness:.8f}")
        elif kind == "roan":
            if bool(args.confirmations) != bool(args.regular_schedule):
                raise ValueError("Publikasi reguler dan konfirmasi harus diberikan bersama.")
            if args.confirmations:
                schedule = read_rows(args.regular_schedule)
                for row in schedule:
                    row["posisi"], row["minggu"] = int(row["posisi"]), int(row["minggu"])
                problem = RegularProblem(week, ledger.state(week))
                problem.encode(schedule)
                ledger.append(confirm_schedule(week, schedule, read_rows(args.confirmations)))
            _, result, details = roan_run(week, ledger, config, output)
            write_json(output / "run_metadata.json", run_metadata(week, config, status="LAYAK",
                       weights=details["weights"], denominators=details["denominators"], runtime_sec=result.runtime,
                       evaluations=result.evaluations, current_regular_confirmations=bool(args.confirmations)))
            plot_roan(output)
            print(f"Roan: {len(result.schedule)} peserta, fitness={result.best.fitness:.8f}")
        else:
            result = integrated_run(week, ledger, config, output, args.execution_seed, args.execution_profile,
                                    read_rows(args.confirmations) if args.confirmations else None,
                                    not args.no_roan_completion, not args.no_ablation)
            plot_regular(output)
            plot_roan(output)
            if not args.no_ablation:
                plot_ablation(output)
            print(f"Integrasi: {result['confirmed_regular']} reguler terkonfirmasi, {result['roan_genes']} peserta Roan.")
        print(f"Luaran: {output}")
        return 0
    except (InfeasibleProblem, SearchFailure, OSError, ValueError, KeyError, TypeError) as error:
        status = ("TIDAK_LAYAK" if isinstance(error, InfeasibleProblem) else
                  "PENCARIAN_GAGAL" if isinstance(error, SearchFailure) else "INPUT_TIDAK_VALID")
        metadata = {"scenario": args.scenario, "week": args.week, "status": status, "detail": str(error)}
        if week is not None:
            metadata = run_metadata(week, config, status=status, detail=str(error))
        write_json(output / "run_metadata.json", metadata)
        parser.exit(2 if status == "TIDAK_LAYAK" else 1, f"{status}: {error}\n")
