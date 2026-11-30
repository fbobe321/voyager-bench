"""Shared bootstrap for the Voyager Bench agent skills.

These four skills (find-neural-benchmark, run-reference-baseline, evaluate-neural-model,
prepare-research-submission) are THIN wrappers over the single `voyager-bench` CLI in
`benchmarks/toolkit/cli.py`. No skill reimplements listing, scoring, the result-record
schema, or the frozen metric — each one shells out to that CLI (the source of truth) and
returns its JSON/text. Offline for list/inspect; the real-data paths need the pinned venv
(see benchmarks/AGENTS.md friction #1), which is why `--python` is selectable.
"""
from __future__ import annotations

import os
import subprocess
import sys

# skills/_voyager_bench.py -> repo root is one level up.
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CLI = os.path.join(REPO_ROOT, "benchmarks", "toolkit", "cli.py")
CATALOG_BUILDER = os.path.join(REPO_ROOT, "benchmarks", "toolkit", "build_catalog.py")
#: the pinned venv that carries scipy+allensdk for the real-data scoring path.
PINNED_VENV = os.path.join(REPO_ROOT, "experiments", "EXP-MAMM-NEURON01", "external", "venv", "bin", "python")


def pick_python(explicit: str | None = None) -> str:
    """Interpreter to run the CLI with. Explicit > pinned venv (if present) > current."""
    if explicit:
        return explicit
    if os.path.exists(PINNED_VENV):
        return PINNED_VENV
    return sys.executable


def run_cli(args: list[str], python: str | None = None, check: bool = False) -> subprocess.CompletedProcess:
    """Invoke `voyager-bench <args>` via the chosen interpreter; capture stdout/stderr."""
    cmd = [pick_python(python), CLI, *args]
    return subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=check)
