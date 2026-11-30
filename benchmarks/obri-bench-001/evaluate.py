"""
OBRI Bench 001 -- reference scorer.

This WRAPS the validated EXP-NEURON-RECON harness. It does NOT rewrite the metric,
the loader, or the AdEx integrator -- it imports a self-contained VENDORED copy
(verbatim algorithm, OBRI_DATA_DIR-only paths) that ships inside this bench dir:

    benchmarks/obri-bench-001/scorer/adex.py    (gamma_factor, integrate_adex, ...)
    benchmarks/obri-bench-001/scorer/loader.py  (Cell -- Allen NWB loader; needs allensdk + raw data)

Submission contract (see submission_template/README.md):
    A submission is a Python object/module exposing
        fit(fit_epoch)            -> model        # fit_epoch = the cell's Noise-1 recording (fit split)
        simulate(model, stimulus) -> prediction   # stimulus = held-out Noise-2 stimulus ONLY (no targets)
    The submitter NEVER sees the Noise-2 spike targets. This scorer loads them separately,
    runs the submission on the held-out stimulus, scores with the existing Gamma metric,
    applies the reliability-ceiling / MDE gate, and reports Delta vs the frozen within-type
    template with a cell-bootstrap 95% CI.

Honesty / safety:
    - Leak gate: refuses to score unless the frozen split manifest is committed to git and is
      an ancestor of HEAD (split frozen BEFORE scoring). See frozen_split_committed().
    - Data-absent path: if the Allen raw data or the allensdk venv is not present in this
      container, the module still imports and its API is callable; live scoring raises a clear
      DataNotAvailable pointing at baselines.json rather than crashing or fabricating numbers.

CPU-only. Run live scoring with the pinned venv:
    experiments/EXP-MAMM-NEURON01/external/venv/bin/python benchmarks/obri-bench-001/evaluate.py --self-test
"""
import os
import sys
import json
import subprocess
import importlib.util

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
# Self-contained vendored scorer: a verbatim copy of the EXP-NEURON-RECON harness (adex + loader),
# sanitized to OBRI_DATA_DIR-only, lives beside this scorer so the bench dir is self-contained.
SCORER = os.path.join(HERE, "scorer")
FROZEN_MANIFEST = os.path.join(HERE, "frozen_manifest_full.json")
BASELINES = os.path.join(HERE, "baselines.json")

# adex only needs numpy+scipy, so it is safe to import anywhere; loader needs allensdk
# and the raw NWB data, so it is imported lazily inside the data-touching functions.
if SCORER not in sys.path:
    sys.path.insert(0, SCORER)
import adex  # noqa: E402  (metric + integrator, reused verbatim -- NOT rewritten here)

DELTA_MS = 3.0
SEED = 20261127


class DataNotAvailable(RuntimeError):
    """Raised when live scoring is requested but the Allen raw data / allensdk is absent."""


class LeakGateError(RuntimeError):
    """Raised when the frozen split is not provably frozen-before-scoring."""


# --------------------------------------------------------------------------- loaders
def load_manifest():
    with open(FROZEN_MANIFEST) as f:
        return json.load(f)


def load_baselines():
    with open(BASELINES) as f:
        return json.load(f)


def frozen_constants():
    return load_manifest()["frozen_constants"]


# --------------------------------------------------------------------------- leak gate
def frozen_split_committed(strict=True):
    """Provenance / leak check: the frozen split manifest must be committed to git and be an
    ancestor of HEAD, i.e. the held-out split was frozen BEFORE this scoring runs.

    Returns (ok: bool, detail: dict). With strict=True, raises LeakGateError when not ok."""
    detail = {"manifest": FROZEN_MANIFEST}
    try:
        tracked = subprocess.run(
            ["git", "-C", REPO, "ls-files", "--error-unmatch", FROZEN_MANIFEST],
            capture_output=True, text=True)
        detail["tracked"] = (tracked.returncode == 0)
        if tracked.returncode != 0:
            detail["reason"] = "frozen manifest is not tracked by git (cannot prove it was frozen before scoring)"
            if strict:
                raise LeakGateError(detail["reason"])
            return False, detail
        commit = subprocess.run(
            ["git", "-C", REPO, "log", "-1", "--format=%H", "--", FROZEN_MANIFEST],
            capture_output=True, text=True)
        manifest_commit = commit.stdout.strip()
        detail["manifest_commit"] = manifest_commit
        anc = subprocess.run(
            ["git", "-C", REPO, "merge-base", "--is-ancestor", manifest_commit, "HEAD"],
            capture_output=True, text=True)
        detail["ancestor_of_head"] = (anc.returncode == 0)
        if anc.returncode != 0:
            detail["reason"] = "frozen manifest commit is not an ancestor of HEAD"
            if strict:
                raise LeakGateError(detail["reason"])
            return False, detail
        detail["ok"] = True
        return True, detail
    except FileNotFoundError:
        # git not available: fall back to asserting the frozen manifest file exists on disk.
        detail["git"] = "unavailable"
        exists = os.path.exists(FROZEN_MANIFEST)
        detail["manifest_exists"] = exists
        detail["reason"] = ("git unavailable; relied on manifest file presence only "
                            "(weaker guarantee)")
        if not exists and strict:
            raise LeakGateError("frozen manifest file missing and git unavailable")
        return exists, detail


# --------------------------------------------------------------------------- data presence
def data_available():
    """True iff the allensdk loader imports AND at least one primary-eligible cell's raw NWB
    is on disk -- i.e. live scoring is possible in this container."""
    try:
        importlib.import_module("allensdk.core.nwb_data_set")
    except Exception:
        return False
    try:
        man = load_manifest()
    except Exception:
        return False
    from loader import DATA_DIR  # noqa
    for cid in man["primary_eligible_cells"]:
        if os.path.exists(os.path.join(DATA_DIR, f"{cid}_ephys.nwb")):
            return True
    return False


def _require_data():
    if not data_available():
        raise DataNotAvailable(
            "Allen raw data / allensdk not present in this container -- cannot live-score. "
            "See benchmarks/obri-bench-001/baselines.json for the OBRI-re-run baseline numbers.")


def _load_cell(cid):
    _require_data()
    from loader import Cell
    return Cell(cid)


def _decimation(cell, sw, target_dt_ms):
    swd = cell.nwb.get_sweep(int(sw))
    hz = float(swd["sampling_rate"])
    return max(1, int(round(target_dt_ms / (1e3 / hz))))


def _load_noise_epoch(cell, sw, epoch, target_dt_ms):
    """Reuse the same windowing the harness uses (loader.Cell.load_sweep + epoch clip)."""
    dec = _decimation(cell, sw, target_dt_ms)
    s = cell.load_sweep(sw, decimate=dec)
    a0, b0 = epoch
    dt = s["dt_s"]
    k0, k1 = int(a0 / dt), int(b0 / dt)
    return {
        "sweep": int(sw), "dt_s": dt,
        "i_pA": s["i_pA"][k0:k1], "v_mV": s["v_mV"][k0:k1],
        "t_s": s["t_s"][k0:k1] - a0,
        "spk_t_s": s["spk_t_s"][(s["spk_t_s"] >= a0) & (s["spk_t_s"] < b0)] - a0,
        "t_total_s": b0 - a0,
    }


# --------------------------------------------------------------------------- submission IO
def build_fit_epoch(cid):
    """The FIT split handed to a submission: the cell's Noise-1 recording (stimulus + recorded
    Vm + detected spikes). This is allowed -- it is the fit epoch, not the held-out target."""
    man = load_manifest()
    cell = _load_cell(cid)
    fc = man["frozen_constants"]
    epoch = tuple(fc["noise_epoch_s"])
    fit_sw = man["cells"][cid]["splitC"]["fit_Noise1"]
    sweeps = []
    for sw in fit_sw:
        d = _load_noise_epoch(cell, sw, epoch, fc["fit_target_dt_ms"])
        sweeps.append({
            "sweep": d["sweep"], "dt_s": d["dt_s"], "dt_ms": d["dt_s"] * 1e3,
            "i_pA": d["i_pA"], "t_s": d["t_s"], "v_mV": d["v_mV"],
            "spk_t_s": d["spk_t_s"], "spk_t_ms": d["spk_t_s"] * 1e3,
            "t_total_s": d["t_total_s"],
        })
    return {"cell_id": cid, "epoch_s": list(epoch),
            "cre": man["cells"][cid]["cre"], "layer": man["cells"][cid]["layer"],
            "noise1_sweeps": sweeps}


def build_heldout_stimulus(cid):
    """The held-out Noise-2 STIMULUS ONLY (no voltage, no spike targets). This is what a
    submission's simulate() sees. Targets are loaded separately by the scorer."""
    man = load_manifest()
    cell = _load_cell(cid)
    fc = man["frozen_constants"]
    epoch = tuple(fc["noise_epoch_s"])
    out = []
    for sw in man["cells"][cid]["splitC"]["predict_Noise2"]:
        d = _load_noise_epoch(cell, sw, epoch, fc["score_target_dt_ms"])
        out.append({"sweep": d["sweep"], "dt_s": d["dt_s"], "dt_ms": d["dt_s"] * 1e3,
                    "i_pA": d["i_pA"], "t_s": d["t_s"], "t_total_s": d["t_total_s"]})
    return out


def _load_heldout_targets(cid):
    """INTERNAL: the Noise-2 spike targets. Never returned to a submission."""
    man = load_manifest()
    cell = _load_cell(cid)
    fc = man["frozen_constants"]
    epoch = tuple(fc["noise_epoch_s"])
    tgt = {}
    for sw in man["cells"][cid]["splitC"]["predict_Noise2"]:
        d = _load_noise_epoch(cell, sw, epoch, fc["score_target_dt_ms"])
        tgt[sw] = {"spk_t_ms": d["spk_t_s"] * 1e3, "n_data_spk": int(len(d["spk_t_s"])),
                   "t_total_s": d["t_total_s"]}
    return tgt


def _prediction_to_spike_times_ms(pred, stimulus):
    """Normalize a submission's simulate() output to spike times in ms.
    Accepts: 1D array (ms), dict {spike_times_ms|spike_times_s}, or
    dict {voltage_mV, dt_ms} -> detect spikes at the frozen threshold."""
    thr = frozen_constants()["spike_detection_threshold_mV"]
    refr_ms = frozen_constants()["spike_refractory_ms"]
    if isinstance(pred, dict):
        if "spike_times_ms" in pred:
            return np.asarray(pred["spike_times_ms"], dtype=float)
        if "spike_times_s" in pred:
            return np.asarray(pred["spike_times_s"], dtype=float) * 1e3
        if "voltage_mV" in pred:
            v = np.asarray(pred["voltage_mV"], dtype=float)
            dt_ms = float(pred.get("dt_ms", stimulus["dt_ms"]))
            above = v >= thr
            cross = np.where((~above[:-1]) & (above[1:]))[0] + 1
            if cross.size == 0:
                return np.array([], dtype=float)
            out = [cross[0] * dt_ms]
            for idx in cross[1:]:
                if idx * dt_ms - out[-1] >= refr_ms:
                    out.append(idx * dt_ms)
            return np.asarray(out, dtype=float)
        raise ValueError("simulate() dict must contain spike_times_ms, spike_times_s, or voltage_mV")
    return np.asarray(pred, dtype=float)  # assume ms


# --------------------------------------------------------------------------- scoring
def score_cell(submission, cid):
    """Fit the submission on the cell's Noise-1, score on held-out Noise-2 with the existing
    Gamma metric, gate against the per-cell reliability ceiling / MDE, and report Delta vs the
    frozen within-type template (committed in baselines.json)."""
    bl = load_baselines()
    per_cell_bl = bl["baselines"]["within_type_template"]["per_cell_gamma_template_mean"]
    own_bl = bl["baselines"]["own_adex_fit"]["per_cell"].get(cid, {})

    fit_epoch = build_fit_epoch(cid)
    model = submission.fit(fit_epoch)

    stimuli = build_heldout_stimulus(cid)
    targets = _load_heldout_targets(cid)

    per_sweep = []
    gammas = []
    for stim in stimuli:
        pred = submission.simulate(model, stim)
        model_ms = _prediction_to_spike_times_ms(pred, stim)
        tgt = targets[stim["sweep"]]
        g = adex.gamma_factor(tgt["spk_t_ms"], model_ms, tgt["t_total_s"], DELTA_MS)
        g = None if np.isnan(g) else float(g)
        if g is not None:
            gammas.append(g)
        per_sweep.append({"sweep": stim["sweep"], "n_data_spk": tgt["n_data_spk"],
                          "n_model_spk": int(len(model_ms)),
                          "gamma_submission": None if g is None else round(g, 4)})

    gamma_sub = float(np.mean(gammas)) if gammas else None
    gamma_template = per_cell_bl.get(cid)
    delta = (round(gamma_sub - gamma_template, 4)
             if (gamma_sub is not None and gamma_template is not None) else None)
    mde = own_bl.get("mde")
    ceiling = own_bl.get("ceiling")
    return {
        "cell_id": cid, "cre": fit_epoch["cre"], "layer": fit_epoch["layer"],
        "gamma_submission": None if gamma_sub is None else round(gamma_sub, 4),
        "gamma_within_type_template": gamma_template,
        "delta_vs_template": delta,
        "per_cell_mde": mde, "reliability_ceiling": ceiling,
        "frac_of_ceiling": (round(gamma_sub / ceiling, 3)
                            if (gamma_sub is not None and ceiling) else None),
        "below_detection": (None if (delta is None or mde is None)
                            else bool(abs(delta) < mde)),
        "reference_own_adex_delta": own_bl.get("delta"),
        "per_sweep": per_sweep,
    }


def score_submission(submission, cells=None, enforce_leak_gate=True):
    """Full evaluation across the primary-eligible cells, with a cell-bootstrap 95% CI on
    Delta-vs-template. Refuses to run unless the frozen split is provably frozen-before-scoring."""
    if enforce_leak_gate:
        ok, detail = frozen_split_committed(strict=True)
    else:
        ok, detail = frozen_split_committed(strict=False)
    _require_data()
    man = load_manifest()
    if cells is None:
        cells = man["primary_eligible_cells"]
        # data_available() is True if ANY one cell's NWB is on disk; the official full-corpus score
        # needs ALL primary cells. Guard a partial corpus with a clear message instead of a raw
        # FileNotFoundError from _load_cell (preserves full-corpus scoring: when all present this is a no-op).
        from loader import DATA_DIR  # noqa
        missing = [c for c in cells
                   if not os.path.exists(os.path.join(DATA_DIR, f"{c}_ephys.nwb"))]
        if missing:
            raise DataNotAvailable(
                f"Partial corpus: {len(missing)} of {len(cells)} primary-eligible cells' raw NWBs are "
                f"missing ({missing}). The official Voyager Bench 001 score requires the full corpus -- "
                f"fetch it via benchmarks/obri-bench-001/fetch_data.sh. For a quick partial check, call "
                f"score_submission(..., cells=[<present cids>]).")
    per = [score_cell(submission, cid) for cid in cells]
    deltas = np.array([c["delta_vs_template"] for c in per
                       if c["delta_vs_template"] is not None], dtype=float)
    agg = {"n_cells": len(per),
           "mean_delta_vs_template": round(float(deltas.mean()), 4) if len(deltas) else None,
           "n_submission_gt_template": int((deltas > 0).sum()) if len(deltas) else 0}
    if len(deltas) >= 2:
        rng = np.random.default_rng(SEED)
        boot = [rng.choice(deltas, len(deltas), replace=True).mean() for _ in range(10000)]
        lo, hi = np.percentile(boot, [2.5, 97.5])
        agg["delta_ci95"] = [round(float(lo), 4), round(float(hi), 4)]
        agg["ci_separated_from_zero"] = bool(lo > 0 or hi < 0)
    return {"leak_gate": detail, "metric": "held-out Noise-2 gamma (Delta=3 ms); "
            "Delta vs frozen within-type template; cell-bootstrap 95% CI",
            "verified": "self-reported (re-run by OBRI evaluate.py; not a public-verified number)",
            "per_cell": per, "aggregate": agg}


# --------------------------------------------------------------------------- submission loading
def load_submission_module(path):
    spec = importlib.util.spec_from_file_location("obri_submission", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not (hasattr(mod, "fit") and hasattr(mod, "simulate")):
        raise AttributeError(f"submission {path} must expose fit() and simulate()")
    return mod


# --------------------------------------------------------------------------- CLI
def _self_test():
    """Score the bundled example submission on a single cell, end-to-end."""
    ok, detail = frozen_split_committed(strict=False)
    print(f"leak gate: ok={ok} detail={detail.get('reason', 'frozen manifest is committed and ancestor of HEAD')}")
    if not data_available():
        print("DATA NOT PRESENT -> cannot live-score. See baselines.json. (API still importable.)")
        return 0
    sub = load_submission_module(os.path.join(HERE, "submission_template", "example_submission.py"))
    man = load_manifest()
    cid = "396608557"  # representative Pvalb cell (clearest signal)
    if cid not in man["primary_eligible_cells"]:
        cid = man["primary_eligible_cells"][0]
    res = score_cell(sub, cid)
    print(json.dumps(res, indent=2, default=float))
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--self-test" in args or not args:
        sys.exit(_self_test())
    if args[0] == "--submission":
        sub = load_submission_module(args[1])
        print(json.dumps(score_submission(sub), indent=2, default=float))
        sys.exit(0)
    print(__doc__)
