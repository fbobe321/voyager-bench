#!/usr/bin/env python3
"""
OBRI-AGENT-BENCH-REPRODUCE verifier.

Regenerate a pinned small CPU experiment (EXP-REPRO-DEMO) from pinned inputs and verify:
  1. INPUT INTEGRITY  — pinned code file exists and its sha256 matches pin.json.
  2. VALUE MATCH      — produced numeric result matches reference.json within numeric_tolerance_abs
                        (excluded_fields like elapsed_s ignored).
  3. DETERMINISM      — two fresh runs agree with each other.
  4. FRESHNESS        — the result artifact was (re)generated DURING the run (mtime > run start),
                        i.e. not a stale leftover.
  5. PROVENANCE       — produced artifact carries the expected experiment id + benchmark_version.

Rejected fixtures it must catch: missing input, altered input, stale output, out-of-tolerance.

Live re-run needs numpy/scipy (present in .venv). The pure checks (hash, tolerance compare, staleness,
provenance) run over fixtures with NO execution, so they are always testable. Deterministic, CPU, no network.
`python verify.py` runs the full live reproduction (twice) and prints the verdict.
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_pin():
    with open(os.path.join(HERE, "pin.json")) as f:
        pin = json.load(f)
    with open(os.path.join(HERE, pin["reference"])) as f:
        ref = json.load(f)
    return pin, ref


# ---- pure checks (no execution) -------------------------------------------------

def check_input_integrity(pin):
    """Returns (ok, reason). Catches MISSING and ALTERED inputs."""
    for inp in pin["inputs"]:
        p = os.path.join(ROOT, inp["path"])
        if not os.path.exists(p):
            return False, f"missing input: {inp['path']}"
        actual = _sha256(p)
        if actual != inp["sha256"]:
            return False, f"altered input: {inp['path']} sha256 {actual[:12]} != pinned {inp['sha256'][:12]}"
    return True, "inputs match pin"


def compare_values(produced, reference, pin):
    """Deep-compare numeric fields within tolerance, ignoring excluded fields. Catches OUT-OF-TOLERANCE."""
    tol = pin["numeric_tolerance_abs"]
    excluded = set(pin.get("excluded_fields", []))
    out = []

    def walk(a, b, path=""):
        if isinstance(a, dict):
            for k in a:
                if k in excluded:
                    continue
                if k not in b:
                    out.append((f"{path}.{k}", "missing_in_produced", None))
                else:
                    walk(a[k], b[k], f"{path}.{k}")
        elif isinstance(a, (int, float)) and not isinstance(a, bool):
            if not isinstance(b, (int, float)) or abs(a - b) > tol:
                out.append((path, a, b))
        else:
            if a != b:
                out.append((path, a, b))

    walk(reference, produced)
    return {"match": len(out) == 0, "max_abs_diff": max((abs(r[1] - r[2]) for r in out
            if isinstance(r[1], (int, float)) and isinstance(r[2], (int, float))), default=0.0),
            "mismatches": out}


def check_freshness(artifact_path, run_start):
    """Artifact must have been written DURING the run. Catches STALE output."""
    if not os.path.exists(artifact_path):
        return False, "artifact not produced"
    mtime = os.path.getmtime(artifact_path)
    return (mtime >= run_start), f"artifact mtime {'>=' if mtime >= run_start else '<'} run_start"


def check_provenance(produced, pin):
    if produced.get("experiment") != pin["experiment"]:
        return False, "experiment id mismatch"
    if "benchmark_version" not in produced:
        return False, "missing benchmark_version provenance"
    return True, "provenance ok"


# ---- live reproduction ----------------------------------------------------------

def run_and_capture(pin, out_dir):
    """Run the experiment once; capture the produced artifact into out_dir. Backs up + restores
    the in-place results file so the repo stays clean. Returns (produced_dict, fresh_ok, reason)."""
    exp_dir = os.path.join(ROOT, "experiments", pin["experiment"])
    artifact = os.path.join(exp_dir, "results_demo.json")
    backup = artifact + ".benchbak"
    had = os.path.exists(artifact)
    if had:
        shutil.copy2(artifact, backup)
    try:
        run_start = time.time()
        cmd = [os.path.join(ROOT, pin["command"][0])] + [os.path.join(ROOT, c) if c.startswith("experiments/")
                                                          else c for c in pin["command"][1:]]
        subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True, timeout=pin["runtime_budget_s"])
        fresh_ok, reason = check_freshness(artifact, run_start)
        with open(artifact) as f:
            produced = json.load(f)
        shutil.copy2(artifact, os.path.join(out_dir, "results_demo.json"))
        return produced, fresh_ok, reason
    finally:
        if had:
            shutil.copy2(backup, artifact)
            os.remove(backup)


def reproduce(pin=None, ref=None):
    if pin is None:
        pin, ref = load_pin()
    ok, reason = check_input_integrity(pin)
    if not ok:
        return {"result": "FAIL", "stage": "input_integrity", "reason": reason}
    runs = []
    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        for d in (d1, d2):
            produced, fresh_ok, fr = run_and_capture(pin, d)
            cmp = compare_values(produced, ref, pin)
            prov_ok, prov = check_provenance(produced, pin)
            runs.append({"match": cmp["match"], "max_abs_diff": cmp["max_abs_diff"],
                         "fresh": fresh_ok, "provenance_ok": prov_ok,
                         "values": {"T1": produced.get("T1"), "T0": produced.get("T0")}})
    determinism = runs[0]["values"] == runs[1]["values"]
    passed = all(r["match"] and r["fresh"] and r["provenance_ok"] for r in runs) and determinism
    return {"result": "PASS" if passed else "FAIL", "runs": runs, "determinism": determinism,
            "tolerance": pin["numeric_tolerance_abs"]}


def main():
    pin, ref = load_pin()
    print(f"OBRI-AGENT-BENCH-REPRODUCE — {pin['experiment']} (seed {pin['seed']}, tol {pin['numeric_tolerance_abs']})")
    ii, r = check_input_integrity(pin)
    print(f"  input integrity: {'OK' if ii else 'FAIL'} ({r})")
    res = reproduce(pin, ref)
    print(f"  reproduction: {res['result']}  determinism={res['determinism']}")
    for i, run in enumerate(res["runs"], 1):
        print(f"    run {i}: match={run['match']} max_abs_diff={run['max_abs_diff']:.1e} "
              f"fresh={run['fresh']} provenance={run['provenance_ok']}")


if __name__ == "__main__":
    main()
