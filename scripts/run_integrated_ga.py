"""Jalankan eksperimen integrated PiketOpt."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from piketopt.cli import main


if __name__ == "__main__":
    raise SystemExit(main("integrated"))
