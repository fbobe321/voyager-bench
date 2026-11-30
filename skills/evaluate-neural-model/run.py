#!/usr/bin/env python3
"""evaluate-neural-model — score an external NeuralModel through the frozen scorer.

Thin wrapper over `voyager-bench evaluate` (and `report` when --record is given).
No scoring/record logic here; the CLI owns the adapter, frozen scorer, and schema.

Usage:
    python skills/evaluate-neural-model/run.py --model path/to/model.py --synthetic
    python skills/evaluate-neural-model/run.py --model path/to/model.py --max-cells 1 --record rec.json
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import _voyager_bench as vb  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="evaluate an external NeuralModel")
    ap.add_argument("--model", required=True, help="path/to/model.py or path.py:Class or adex|glm")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--max-cells", type=int, default=None, dest="max_cells")
    ap.add_argument("--record", default=None, help="also emit the standard result record here")
    ap.add_argument("--benchmark", default="OBRI-BENCH-001")
    ap.add_argument("--python", default=None)
    a = ap.parse_args(argv)

    cmd = "report" if a.record else "evaluate"
    args = [cmd, a.benchmark, "--model", a.model]
    if a.synthetic:
        args.append("--synthetic")
    if a.max_cells is not None:
        args += ["--max-cells", str(a.max_cells)]
    if a.record:
        args += ["--out", a.record]
    proc = vb.run_cli(args, python=a.python)
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)  # report prints "schema validation: OK/FAIL" to stderr
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
