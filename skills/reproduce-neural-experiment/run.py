#!/usr/bin/env python3
"""reproduce-neural-experiment — run EXP-REPRO-DEMO, compare to expected, report.

Runs the self-contained OBRI reproducible demo (synthetic validation: output
equivalence != internal equivalence) and checks the headline numbers land in the
expected envelope and that every falsifiable check the demo encodes passes. NO
downloaded data, NO connectome, NO GPU — numpy + scipy only. ~45-60 s (fast) or
~3-4 min (--full).

This is SYNTHETIC validation; it is NOT a reconstruction of any real brain.

Usage:
    python skills/reproduce-neural-experiment/run.py
    python skills/reproduce-neural-experiment/run.py --full --json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from _common import obri_cli  # noqa: E402


def run(full: bool = False, seed: int = 0) -> dict:
    return obri_cli().cmd_experiment_reproduce(full=full, seed=seed)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="run EXP-REPRO-DEMO + compare to expected")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = run(full=args.full, seed=args.seed)
    if args.json:
        res_print = {k: v for k, v in res.items() if k != "demo_stdout"}
        print(json.dumps(res_print, indent=2, default=str))
    else:
        obri_cli().render_experiment_reproduce(res)
    return 0 if res.get("reproduced") else 1


if __name__ == "__main__":
    raise SystemExit(main())
