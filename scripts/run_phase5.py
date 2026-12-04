"""Eksperimen Phase 5 untuk perbaikan jadwal reguler dan Roan."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"),str(ROOT)]

from piketopt.rescheduling.experiments import run


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"results/phase5")
    parser.add_argument("--seeds",nargs="+",type=int,default=[101,202,303,404,505,606,707,808,909,1010])
    args=parser.parse_args()
    if len(args.seeds)!=len(set(args.seeds)) or any(seed<0 for seed in args.seeds):
        parser.error("Seed harus unik dan nonnegatif.")
    if (args.output/"run_metadata.json").exists():
        parser.error("Pakai direktori versi baru untuk menjaga hasil eksperimen sebelumnya.")
    run(args.output,args.seeds)


if __name__=="__main__":
    main()
