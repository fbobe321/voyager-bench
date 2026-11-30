#!/usr/bin/env python3
"""run-reference-baseline — run a bundled AdEx/GLM reference baseline through the scorer.

Thin wrapper over `voyager-bench evaluate OBRI-BENCH-001 --model <adex|glm> ...`.
No scoring logic here; it shells out to the frozen-scorer-backed CLI and relays output.

Usage:
    python skills/run-reference-baseline/run.py --model glm --synthetic
    python skills/run-reference-baseline/run.py --model adex --max-cells 1
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import _voyager_bench as vb  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="run an AdEx/GLM reference baseline")
    ap.add_argument("--model", choices=["adex", "glm"], default="glm")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--max-cells", type=int, default=None, dest="max_cells")
    ap.add_argument("--benchmark", default="OBRI-BENCH-001")
    ap.add_argument("--python", default=None, help="interpreter for the CLI (default: pinned venv if present)")
    a = ap.parse_args(argv)

    args = ["evaluate", a.benchmark, "--model", a.model]
    if a.synthetic:
        args.append("--synthetic")
    if a.max_cells is not None:
        args += ["--max-cells", str(a.max_cells)]
    proc = vb.run_cli(args, python=a.python)
    sys.stdout.write(proc.stdout)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
