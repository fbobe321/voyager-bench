"""
`voyager-bench` CLI -- architecture-neutral evaluator front-end (stdlib argparse).

Commands (each one is implemented AND covered by `selftest`):
    list                         show benchmarks from the registry
    inspect <id>                 show a benchmark's spec / inputs / target / baselines
    evaluate <id> --model <m>    run a NeuralModel through the FROZEN scorer (data-absent -> clean skip)
    report   <id> --model <m>    emit the standard result record (JSON) for an evaluation
    selftest                     offline self-test of the whole toolkit (no raw data needed)

<m> is one of:  adex | glm            (bundled reference baselines)
                path/to/model.py      (a module exposing build() -> NeuralModel)
                path/to/model.py:Class (a NeuralModel subclass with a no-arg constructor)

Run as:  python -m benchmarks.toolkit.cli <command> ...
   or:   python benchmarks/toolkit/cli.py <command> ...
   or:   benchmarks/toolkit/voyager-bench <command> ...
"""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BENCHMARKS = os.path.join(REPO, "benchmarks")
REGISTRY = os.path.join(BENCHMARKS, "registry.json")
BENCH001_DIR = os.path.join(BENCHMARKS, "obri-bench-001")

# allow `python benchmarks/toolkit/cli.py ...` (script mode) to resolve the package
if __package__ in (None, ""):
    sys.path.insert(0, REPO)
    from benchmarks.toolkit import result_record as rr  # type: ignore
    from benchmarks.toolkit.neural_model import NeuralModel  # type: ignore
    from benchmarks.toolkit.scorer_adapter import as_submission, load_frozen_evaluator  # type: ignore
    from benchmarks.toolkit.baselines import REFERENCE_BASELINES  # type: ignore
else:
    from . import result_record as rr
    from .neural_model import NeuralModel
    from .scorer_adapter import as_submission, load_frozen_evaluator
    from .baselines import REFERENCE_BASELINES


def _synthetic_smoke():
    """Lazy import: synthetic_smoke pulls in the frozen `adex` (scipy); keep `list`/`inspect`
    usable in a bare (numpy-only) environment."""
    if __package__ in (None, ""):
        from benchmarks.toolkit import synthetic_smoke  # type: ignore
    else:
        from . import synthetic_smoke
    return synthetic_smoke

#: benchmarks whose scoring is wired into the NeuralModel interface in this toolkit version.
WIRED = {"OBRI-BENCH-001"}


# --------------------------------------------------------------------------- helpers
def load_registry() -> dict:
    with open(REGISTRY) as f:
        return json.load(f)


def find_entry(bench_id: str):
    reg = load_registry()
    bid = bench_id.upper()
    for e in reg.get("benchmarks", []) + reg.get("agent_benchmarks", []):
        if e["id"].upper() == bid:
            return e
    return None


def resolve_model(spec: str) -> NeuralModel:
    """Turn a --model spec into a NeuralModel instance."""
    if spec in REFERENCE_BASELINES:
        mod_name, cls_name, _ = REFERENCE_BASELINES[spec]
        mod = importlib.import_module(mod_name)
        return getattr(mod, cls_name)()
    path, _, cls_name = spec.partition(":")
    if not os.path.exists(path):
        raise SystemExit(f"error: model spec '{spec}' is not a reference baseline "
                         f"({', '.join(REFERENCE_BASELINES)}) nor an existing file")
    smod_spec = importlib.util.spec_from_file_location("voyager_user_model", path)
    smod = importlib.util.module_from_spec(smod_spec)
    smod_spec.loader.exec_module(smod)
    if cls_name:
        return getattr(smod, cls_name)()
    if hasattr(smod, "build"):
        return smod.build()
    raise SystemExit(f"error: {path} must expose build() or be given as path.py:ClassName")


def _dataset_meta(entry) -> dict:
    d = dict(entry.get("data", {}))
    try:
        man = json.load(open(os.path.join(REPO, "experiments", "EXP-NEURON-RECON",
                                          "frozen_manifest_full.json")))
        d["version"] = man.get("generated", "unknown")
    except Exception:
        d.setdefault("version", "unknown")
    return d


# --------------------------------------------------------------------------- commands
def cmd_list(_args) -> int:
    reg = load_registry()
    print(f"Voyager Bench registry (v{reg.get('registry_version')}, updated {reg.get('updated')})")
    print("\nSCIENTIFIC benchmarks:")
    for e in reg.get("benchmarks", []):
        wired = " [wired into NeuralModel scorer]" if e["id"].upper() in WIRED else ""
        print(f"  {e['id']:<16} {e.get('status','?'):<12} {e['title']}{wired}")
    print("\nAGENT benchmarks:")
    for e in reg.get("agent_benchmarks", []):
        print(f"  {e['id']:<22} {e.get('status','?'):<12} {e['title']}")
    print(f"\nflagship + NeuralModel-wired: {', '.join(sorted(WIRED))}")
    return 0


def cmd_inspect(args) -> int:
    entry = find_entry(args.id)
    if entry is None:
        print(f"unknown benchmark id: {args.id}")
        return 2
    print(json.dumps(entry, indent=2))
    if entry["id"].upper() == "OBRI-BENCH-001":
        print("\n--- NeuralModel I/O contract (single-neuron ephys) ---")
        print("  fit(training_data): training_data['noise1_sweeps'] -> list of sweeps with")
        print("     i_pA (injected current, pA), v_mV (recorded, mV), t_s/dt_s, spk_t_s/spk_t_ms, t_total_s")
        print("  predict(inputs, metadata): inputs = held-out injected current (pA); metadata has dt_ms/dt_s/t_total_s")
        print("     return {'spike_times_s':[...]} or {'spike_times_ms':[...]} or {'voltage_mV':[...], 'dt_ms':dt}")
        print("  TARGET: held-out spike timing (never shown to the model). METRIC: Gamma (Delta=3 ms) vs within-type template.")
        try:
            bl = json.load(open(os.path.join(BENCH001_DIR, "baselines.json")))
            print("\n--- reproduced baseline ladder (OBRI-re-run; see baselines.json) ---")
            for k, v in bl["baselines"].items():
                agg = v.get("aggregate_heldout_gamma")
                print(f"  {k:<22} role={v.get('role','')}  aggregate_gamma={agg}")
            print(f"  headline: {bl['headline']['statement'][:200]}...")
        except Exception as e:
            print(f"  (baselines.json unavailable: {e})")
        print("\n--- reference baselines implementing NeuralModel (two architecture classes) ---")
        for name, (_m, cls, arch) in REFERENCE_BASELINES.items():
            print(f"  --model {name:<5} -> {cls} (architecture class: {arch})")
    return 0


def available_primary_cells(ev) -> list:
    """Primary-eligible cells whose raw NWB is actually on disk in this container.
    (The frozen scorer's data_available() is True if ANY one exists; this returns the subset
    that can really be scored, so a partial corpus degrades cleanly instead of crashing.)"""
    try:
        man = ev.load_manifest()
        from loader import DATA_DIR  # provided by the frozen harness once allensdk imports
    except Exception:
        return []
    out = []
    for cid in man["primary_eligible_cells"]:
        if os.path.exists(os.path.join(DATA_DIR, f"{cid}_ephys.nwb")):
            out.append(cid)
    return out


def _run_eval(bench_id: str, spec: str, synthetic: bool, max_cells=None):
    """Shared by evaluate + report. Returns a dict with fidelity/efficiency/context."""
    entry = find_entry(bench_id)
    if entry is None:
        raise SystemExit(f"unknown benchmark id: {bench_id}")
    if entry["id"].upper() not in WIRED:
        raise SystemExit(f"{entry['id']} is not wired into the NeuralModel scorer in this "
                         f"toolkit version (flagship OBRI-BENCH-001 only).")
    model = resolve_model(spec)
    arch = getattr(model, "architecture", "unspecified")
    train = getattr(model, "training_method", "unspecified")
    model_name = type(model).__name__
    seeds = [getattr(model, "seed", 20261127)]

    ev = load_frozen_evaluator()
    t0 = time.perf_counter()

    if synthetic:
        ss = _synthetic_smoke()
        fit_epoch, stimuli, targets = ss.make_synthetic_cell()
        fidelity, efficiency = ss.run_model(model, fit_epoch, stimuli, targets)
        verification = {"status": "self-reported", "data_present": False, "synthetic": True,
                        "note": "synthetic wiring smoke; Gamma is NOT a biological score"}
        data_present = False
    else:
        cells = available_primary_cells(ev) if ev.data_available() else []
        data_present = bool(cells)
        if not data_present:
            fidelity = {"mean_delta_vs_template": None,
                        "note": "DATA ABSENT -> clean skip (Allen raw / allensdk not present). "
                                "Re-run with the pinned venv + fetched data, or use --synthetic "
                                "to smoke-test the interface wiring offline."}
            efficiency = {"param_count": model.n_params(),
                          "note": "not measured (data absent)"}
            verification = {"status": "self-reported", "data_present": False, "synthetic": False,
                            "note": "data-absent clean skip"}
        else:
            if max_cells:
                cells = cells[:max_cells]
            t_fit = time.perf_counter()
            res = ev.score_submission(as_submission(model), cells=cells)
            agg = res["aggregate"]
            fidelity = {
                "mean_delta_vs_template": agg.get("mean_delta_vs_template"),
                "delta_ci95": agg.get("delta_ci95"),
                "ci_separated_from_zero": agg.get("ci_separated_from_zero"),
                "mean_gamma": round(float(sum(c["gamma_submission"] for c in res["per_cell"]
                                              if c.get("gamma_submission") is not None)
                                          / max(1, sum(1 for c in res["per_cell"]
                                                       if c.get("gamma_submission") is not None))), 4)
                             if res["per_cell"] else None,
                "n_cells": agg.get("n_cells"),
                "note": res.get("metric"),
            }
            efficiency = {"param_count": model.n_params(),
                          "fit_wall_s": round(time.perf_counter() - t_fit, 2),
                          "note": "fidelity scored by the frozen bench-001 scorer"}
            verification = {"status": "self-reported", "data_present": True, "synthetic": False,
                            "scored_cells": cells, "note": res.get("verified")}
    runtime_s = round(time.perf_counter() - t0, 3)
    return {
        "entry": entry, "fidelity": fidelity, "efficiency": efficiency,
        "verification": verification, "runtime_s": runtime_s, "seeds": seeds,
        "model": {"name": model_name, "architecture": arch,
                  "training_method": train, "version": "reference-1.0.0"},
        "data_present": data_present, "synthetic": synthetic,
    }


def _build_record(ctx) -> dict:
    entry = ctx["entry"]
    import numpy as _np
    try:
        import scipy as _sp
        scipy_v = _sp.__version__
    except Exception:
        scipy_v = "absent"
    return rr.build_record(
        benchmark={"id": entry["id"], "version": entry.get("status", "build-ready"),
                   "metric": entry.get("metric", "held-out Gamma vs within-type template")},
        dataset=_dataset_meta(entry),
        model=ctx["model"],
        fidelity=ctx["fidelity"],
        efficiency=ctx["efficiency"],
        runtime_s=ctx["runtime_s"],
        seeds=ctx["seeds"],
        verification=ctx["verification"],
        key_deps={"numpy": _np.__version__, "scipy": scipy_v},
    )


def cmd_evaluate(args) -> int:
    ctx = _run_eval(args.id, args.model, args.synthetic, getattr(args, "max_cells", None))
    print(f"benchmark : {ctx['entry']['id']}  ({'SYNTHETIC smoke' if ctx['synthetic'] else 'real-data path'})")
    print(f"model     : {ctx['model']['name']}  [architecture class: {ctx['model']['architecture']}]")
    print(f"training  : {ctx['model']['training_method']}")
    print("FIDELITY  :", json.dumps(ctx["fidelity"]))
    print("EFFICIENCY:", json.dumps(ctx["efficiency"]), "   (kept separate from fidelity)")
    print("verify    :", json.dumps(ctx["verification"]))
    if not ctx["data_present"] and not ctx["synthetic"]:
        print("\nNOTE: Allen raw data absent -> clean skip (no fabricated biological score). "
              "Use `--synthetic` to prove the interface wiring offline.")
    return 0


def cmd_report(args) -> int:
    ctx = _run_eval(args.id, args.model, args.synthetic, getattr(args, "max_cells", None))
    record = _build_record(ctx)
    ok, detail = rr.validate(record)
    text = rr.emit(record, args.out)
    print(text)
    print(f"\n# schema validation: {'OK' if ok else 'FAIL'} ({detail})", file=sys.stderr)
    if args.out:
        print(f"# written to {args.out}", file=sys.stderr)
    return 0 if ok else 1


def cmd_selftest(_args) -> int:
    """Offline end-to-end: list, inspect, both baselines through the SAME interface + scorer,
    result record build+validate, save/load round-trip. No raw data required."""
    rc = 0
    print("== list ==")
    cmd_list(None)
    print("\n== inspect OBRI-BENCH-001 ==")
    cmd_inspect(argparse.Namespace(id="OBRI-BENCH-001"))
    for name in REFERENCE_BASELINES:
        print(f"\n== evaluate --synthetic --model {name} (SAME NeuralModel interface + frozen scorer) ==")
        ctx = _run_eval("OBRI-BENCH-001", name, synthetic=True)
        print("  architecture class:", ctx["model"]["architecture"])
        print("  FIDELITY  :", json.dumps(ctx["fidelity"]))
        print("  EFFICIENCY:", json.dumps(ctx["efficiency"]))
        record = _build_record(ctx)
        ok, detail = rr.validate(record)
        print(f"  result record: schema {'OK' if ok else 'FAIL'} ({detail})")
        if not ok:
            rc = 1
        # save/load round-trip
        ss = _synthetic_smoke()
        model = resolve_model(name)
        fit_epoch, stimuli, targets = ss.make_synthetic_cell()
        model.fit(fit_epoch)
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            tmp = fh.name
        model.save(tmp)
        restored = type(model).load(tmp)
        p1 = model.predict(stimuli[0]["i_pA"], ss.normalize_metadata(stimuli[0]))
        p2 = restored.predict(stimuli[0]["i_pA"], ss.normalize_metadata(stimuli[0]))
        same = json.dumps(p1, default=list) == json.dumps(p2, default=list)
        print(f"  save/load round-trip identical prediction: {same}")
        os.remove(tmp)
        if not same:
            rc = 1
    print("\n== real-data path (no --synthetic): run if data present, else clean skip ==")
    ctx = _run_eval("OBRI-BENCH-001", "glm", synthetic=False, max_cells=1)
    if ctx["data_present"]:
        print("  real Allen data present -> scored 1 cell through the FROZEN scorer (GLM):")
        print("  FIDELITY  :", json.dumps(ctx["fidelity"]))
        print("  verify    :", json.dumps({k: ctx["verification"][k] for k in
                                           ("status", "data_present", "synthetic", "scored_cells")}))
    else:
        skip_ok = ctx["fidelity"].get("mean_delta_vs_template") is None
        print(f"  data absent -> clean skip, no fabricated score: {skip_ok}")
        if not skip_ok:
            rc = 1
    print("\nSELFTEST:", "PASS" if rc == 0 else "FAIL")
    return rc


# --------------------------------------------------------------------------- argparse
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="voyager-bench",
                                description="Architecture-neutral Voyager Bench evaluator.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="show benchmarks from the registry").set_defaults(fn=cmd_list)
    pi = sub.add_parser("inspect", help="show a benchmark's spec/inputs/target/baselines")
    pi.add_argument("id")
    pi.set_defaults(fn=cmd_inspect)
    for name, fn in (("evaluate", cmd_evaluate), ("report", cmd_report)):
        sp = sub.add_parser(name, help=f"{name} a NeuralModel against a benchmark")
        sp.add_argument("id")
        sp.add_argument("--model", required=True,
                        help="adex | glm | path/to/model.py[:Class]")
        sp.add_argument("--synthetic", action="store_true",
                        help="offline interface-wiring smoke on synthetic data (NOT a biological score)")
        sp.add_argument("--max-cells", type=int, default=None, dest="max_cells",
                        help="real-data path: score at most N available cells (quick real-data check)")
        if name == "report":
            sp.add_argument("--out", default=None, help="write the result record JSON here")
        sp.set_defaults(fn=fn)
    sub.add_parser("selftest", help="offline end-to-end self-test").set_defaults(fn=cmd_selftest)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
