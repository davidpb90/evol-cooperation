"""Command line: ``uv run python -m evolcoop [--quick] [--out DIR] [--plots-only]``."""

from __future__ import annotations

import argparse
from pathlib import Path

from .experiments import Config, run_all


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m evolcoop", description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "results",
        help="output directory (default: python/results)",
    )
    parser.add_argument(
        "--quick", action="store_true", help="tiny sizes for a smoke test (seconds)"
    )
    parser.add_argument(
        "--plots-only",
        action="store_true",
        help="skip the (s, t) sweeps and redraw from the CSVs already in --out",
    )
    args = parser.parse_args()
    cfg = Config.quick() if args.quick else Config()
    print(f"writing to {args.out}")
    run_all(cfg, args.out, sweeps=not args.plots_only)


if __name__ == "__main__":
    main()
