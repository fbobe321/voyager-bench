"""
Build the agent-facing challenge CATALOG — a thin, machine-readable index over
`benchmarks/registry.json` + the toolkit, with exactly the fields an unfamiliar agent
needs to pick and run a challenge. It does NOT restate the registry; it projects the
registry into a flat, agent-oriented shape and adds the concrete `how_to_run` commands
that this toolkit exposes.

The registry stays the single source of truth; re-run this to regenerate `catalog.json`
after the registry changes:

    python benchmarks/toolkit/build_catalog.py           # writes catalog.json
    python benchmarks/toolkit/build_catalog.py --check    # verify catalog.json is in sync

No raw data, numpy-only-not-even-required (stdlib). Paths are repo-relative.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
REGISTRY = os.path.join(REPO, "benchmarks", "registry.json")
OUT = os.path.join(HERE, "catalog.json")

#: benchmarks wired into the architecture-neutral NeuralModel scorer in this toolkit.
WIRED = {"OBRI-BENCH-001"}
VENV = "experiments/EXP-MAMM-NEURON01/external/venv/bin/python"  # the pinned real-data venv


def _how_to_run(entry: dict) -> dict:
    """Concrete, copy-pasteable commands for THIS challenge."""
    bid = entry["id"]
    cli = "benchmarks/toolkit/cli.py"
    if bid in WIRED:
        return {
            "inspect": f"python {cli} inspect {bid}",
            "reference_baseline_synthetic": f"python {cli} evaluate {bid} --model glm --synthetic",
            "reference_baseline_real": f"{VENV} {cli} evaluate {bid} --model glm --max-cells 1",
            "evaluate_your_model": f"{VENV} {cli} evaluate {bid} --model path/to/your_model.py --max-cells 1",
            "emit_result_record": f"{VENV} {cli} report {bid} --model path/to/your_model.py --out record.json",
            "fetch_data": f"bash benchmarks/{os.path.basename(entry.get('_dir', 'obri-bench-001'))}/fetch_data.sh",
            "note": "list/inspect run on numpy-only; real-data evaluate/report need the pinned venv (see AGENTS.md friction #1).",
        }
    # not yet wired into the NeuralModel interface: point at its own dir + submission template.
    d = entry.get("_dir")
    base = {
        "inspect": f"python {cli} inspect {bid}" if entry.get("family") == "scientific" else None,
        "read_benchmark": f"benchmarks/{os.path.basename(d)}/BENCHMARK.md" if d else None,
        "submission_template": f"benchmarks/{os.path.basename(d)}/submission_template/" if d else None,
        "note": "scored by its own experiment evaluator; not yet wired into the toolkit's NeuralModel interface.",
    }
    return {k: v for k, v in base.items() if v is not None}


def _project(entry: dict, family: str) -> dict:
    data = entry.get("data", {})
    return {
        "id": entry["id"],
        "family": family,
        "title": entry.get("title"),
        "status": entry.get("status"),
        "maturity": entry.get("status"),  # registry status == maturity (proposed/build-ready/frozen/public)
        "task": entry.get("question"),
        "inputs": entry.get("_inputs"),
        "target": entry.get("_target"),
        "metric": entry.get("metric"),
        "baselines": entry.get("baselines") or entry.get("rejected_fixtures") or entry.get("fixtures"),
        "data": {
            "provider": data.get("provider"),
            "dataset": data.get("dataset"),
            "access": data.get("source_type"),
            "license_redistribution": data.get("redistribution"),
        } if data else None,
        "compute": entry.get("compute"),
        "wired_into_neuralmodel_scorer": entry["id"] in WIRED,
        "honest_scope": entry.get("honest_scope"),
        "how_to_run": _how_to_run(entry),
    }


# Per-benchmark input/target phrasing the registry does not carry verbatim (agent-facing gloss).
INPUTS_TARGETS = {
    "OBRI-BENCH-001": (
        "fit epoch = one noise-current clamp recording (injected current pA + recorded voltage mV + detected spikes)",
        "held-out Noise-2 spike timing for the SAME cell under a different injected-current waveform (never shown)",
    ),
}


def build() -> dict:
    with open(REGISTRY) as f:
        reg = json.load(f)
    catalog = {
        "catalog_version": "1.0.0",
        "generated_from": "benchmarks/registry.json",
        "registry_version": reg.get("registry_version"),
        "note": ("Thin agent-facing index over the registry. The registry is the source of truth; "
                 "regenerate with benchmarks/toolkit/build_catalog.py. 'wired_into_neuralmodel_scorer' "
                 "means the challenge is runnable through the architecture-neutral voyager-bench CLI "
                 "(flagship OBRI-BENCH-001). Data is link-not-mirror: never committed; fetch via each "
                 "benchmark's fetch_data.sh honoring its license."),
        "honesty": ("Scores are held-out input->output agreement, NOT biological reconstruction, identity, "
                    "or consciousness. fidelity != mechanism. self-reported != verified."),
        "challenges": [],
    }
    for e in reg.get("benchmarks", []):
        e = dict(e)
        e["_dir"] = e.get("dir", f"obri-bench-00{e.get('challenge','')}" if e["id"] == "OBRI-BENCH-001" else e.get("dir"))
        if e["id"] == "OBRI-BENCH-001":
            e["_dir"] = "obri-bench-001"
        it = INPUTS_TARGETS.get(e["id"])
        if it:
            e["_inputs"], e["_target"] = it
        catalog["challenges"].append(_project(e, "scientific"))
    for e in reg.get("agent_benchmarks", []):
        e = dict(e)
        e["_dir"] = e.get("dir")
        catalog["challenges"].append(_project(e, "agent"))
    return catalog


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="build/check the agent-facing Voyager Bench catalog")
    ap.add_argument("--check", action="store_true", help="exit nonzero if catalog.json is stale")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args(argv)
    cat = build()
    text = json.dumps(cat, indent=2) + "\n"
    if args.check:
        current = open(args.out).read() if os.path.exists(args.out) else ""
        if current != text:
            print("catalog.json is STALE — re-run: python benchmarks/toolkit/build_catalog.py", file=sys.stderr)
            return 1
        print("catalog.json in sync")
        return 0
    with open(args.out, "w") as f:
        f.write(text)
    print(f"wrote {os.path.relpath(args.out, REPO)} ({len(cat['challenges'])} challenges)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
