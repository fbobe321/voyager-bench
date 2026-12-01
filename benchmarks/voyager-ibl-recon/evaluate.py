#!/usr/bin/env python3
"""
VOYAGER-IBL-RECON -- reference scorer / submission orchestrator (population / single-trial
neural reconstruction; co-smoothing bits/spike on the IBL Brain-Wide Map, DANDI:000409).

Task: predict a set of HELD-OUT neurons' binned spike counts, on HELD-OUT trials, from the
SIMULTANEOUSLY-RECORDED HELD-IN population of the same session, scored in co-smoothing bits/spike.

HONEST FRAMING (binding): this is POPULATION / SINGLE-TRIAL reconstruction -- NOT individual-
specific reconstruction and NOT an individual fingerprint. The individual-specificity claim was
DOWNGRADED by adversarial review (the 'individual advantage' is the standard single-trial-vs-PSTH
co-smoothing gap, definitionally own-animal; condition tuning is generic across mice). The scoped
measurement-requirement finding (own simultaneous recording required; no other-animal/pooled prior
substitutes) is carried as a SECONDARY diagnostic in baselines.json. See BENCHMARK.md.

This WRAPS the reviewed EXP-IBL-RECON co-smoothing core. It does NOT re-derive the metric: the
reduced-rank Poisson latent, the condition-PSTH null, the within-condition shuffle null, the
per-neuron blow-up drop and the pooled bits/spike reduction are computed by a self-contained
VENDORED copy (verbatim algorithm, IBL_RECON_DATA_DIR-only paths) shipped inside this bench dir:
    benchmarks/voyager-ibl-recon/scorer/cosmooth.py :: cosmooth_core / poisson_ridge / pois_ll /
        smooth / condition_id / make_splits / _pooled / boot_ci / score_model_session (reused
        VERBATIM, never re-implemented)
evaluate.py only orchestrates the submission / leak-gate / data-presence plumbing and swaps a
submission's held-out-neuron rate predictions into the frozen scorer, keeping the reviewed
baselines unchanged.

Honesty / safety:
  - Leak gate: refuses to score unless split.json (the frozen protocol) is committed to git and
    an ancestor of HEAD (frozen BEFORE scoring). See split_committed().
  - Content-hash: the loaded protocol's sha256 must match the frozen split.
  - Data-absent path: with no local IBL cache the scorer still imports and its API is callable;
    data-touching calls raise a clear DataNotAvailable pointing at baselines.json, never fabricating.
  - Open-data-reproducibility label: DANDI:000409 is public CC-BY, so a live score is a
    reproducible reference number (NOT blind competitive validation).

CPU-only, pure numpy/scipy. No network, no raw data written.
Run:  python3 benchmarks/voyager-ibl-recon/evaluate.py --self-test
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SCORER = os.path.join(HERE, "scorer")
SPLIT = os.path.join(HERE, "split.json")
BASELINES = os.path.join(HERE, "baselines.json")

if SCORER not in sys.path:
    sys.path.insert(0, SCORER)
import cosmooth  # noqa: E402  (frozen scorer, reused verbatim -- NOT rewritten here)

DataNotAvailable = cosmooth.DataNotAvailable


class LeakGateError(RuntimeError):
    """Raised when the frozen protocol is not provably frozen-before-scoring."""


# --------------------------------------------------------------------------- loaders
def load_split():
    with open(SPLIT) as f:
        return json.load(f)


def load_baselines():
    with open(BASELINES) as f:
        return json.load(f)


# --------------------------------------------------------------------------- leak gate
def split_committed(strict=True):
    """Provenance / leak check: split.json (frozen protocol) must be committed to git history
    and an ancestor of HEAD (committed before this scoring runs). Returns (ok, detail).
    NOTE: this proves the protocol is committed, not that it pre-dates any specific submission;
    for a live competition a submission's commit must post-date the split commit."""
    detail = {"split": SPLIT}
    try:
        tracked = subprocess.run(["git", "-C", REPO, "ls-files", "--error-unmatch", SPLIT],
                                 capture_output=True, text=True)
        detail["tracked"] = (tracked.returncode == 0)
        if tracked.returncode != 0:
            detail["reason"] = "split.json is not tracked by git (cannot prove it was frozen before scoring)"
            if strict:
                raise LeakGateError(detail["reason"])
            return False, detail
        commit = subprocess.run(["git", "-C", REPO, "log", "-1", "--format=%H", "--", SPLIT],
                                capture_output=True, text=True)
        detail["split_commit"] = commit.stdout.strip()
        anc = subprocess.run(
            ["git", "-C", REPO, "merge-base", "--is-ancestor", detail["split_commit"], "HEAD"],
            capture_output=True, text=True)
        detail["ancestor_of_head"] = (anc.returncode == 0)
        if anc.returncode != 0:
            detail["reason"] = "split.json commit is not an ancestor of HEAD"
            if strict:
                raise LeakGateError(detail["reason"])
            return False, detail
        detail["ok"] = True
        return True, detail
    except FileNotFoundError:
        detail["git"] = "unavailable"
        exists = os.path.exists(SPLIT)
        detail["split_exists"] = exists
        detail["reason"] = "git unavailable; relied on split file presence only (weaker guarantee)"
        if not exists and strict:
            raise LeakGateError("split.json missing and git unavailable")
        return exists, detail


def verify_split_content(split):
    """Confirm split.json's content hash matches the frozen protocol it stores (tamper gate)."""
    blob = json.dumps(split["protocol"], sort_keys=True, separators=(",", ":"))
    sha = hashlib.sha256(blob.encode()).hexdigest()
    if sha != split["content_sha256"]:
        return False, "content_sha256 mismatch (protocol differs from the frozen split)"
    return True, "ok"


# --------------------------------------------------------------------------- data presence
def data_available():
    return cosmooth.data_available()


def _require_data():
    if not data_available():
        raise DataNotAvailable(
            "IBL BWM per-session cache not present -- cannot live-score. Set IBL_RECON_DATA_DIR to a "
            "local dir holding hsess_*.npz / sess_*.npz built by "
            "experiments/EXP-IBL-RECON/hardening.py --extract (streams DANDI:000409 over byte-range; "
            "nothing committed). Committed reference numbers: benchmarks/voyager-ibl-recon/baselines.json.")


# --------------------------------------------------------------------------- reference reproduction
def reference_table():
    """Reproduce the reviewed co-smoothing reference numbers by reusing the frozen scorer verbatim
    on the (uncommitted) IBL cache. Per-mouse co-bps + bootstrap CI over mice."""
    _require_data()
    rng = np.random.default_rng(cosmooth.SEED)
    per_mouse = {}
    cos, psth, delta, shuf = [], [], [], []
    for sub, npz in cosmooth.load_sessions():
        counts, cond = cosmooth.load_counts(npz)
        T, U, B = counts.shape
        if U < 18 or T < 80:
            per_mouse[sub] = {"skip": "too few units/trials", "U": int(U), "T": int(T)}
            continue
        held_in, held_out, folds = cosmooth.make_splits(U, T, rng)
        r = cosmooth.cosmooth_core(counts, cond, held_in, held_out, folds, rng,
                                   do_shuffle=True, do_ceiling=True)
        per_mouse[sub] = {k: (float(v) if isinstance(v, float) else v) for k, v in r.items()}
        cos.append(r["cosmooth_vs_mean"]); psth.append(r["psth_vs_mean"])
        delta.append(r["delta"]); shuf.append(r["shuffle_vs_mean"])
    return {
        "benchmark_id": "VOYAGER-IBL-RECON-001",
        "metric": "co-smoothing bits/spike (pooled, Poisson); bootstrap CI over mice",
        "eval_label": "open-data-reproducibility",
        "honest_framing": "population / single-trial reconstruction; NOT individual-specific",
        "n_mice": len(cos),
        "cosmooth_vs_mean": cosmooth.boot_ci(cos),
        "psth_vs_mean": cosmooth.boot_ci(psth),
        "delta_individual_minus_population": cosmooth.boot_ci(delta),
        "within_condition_shuffle_vs_mean": cosmooth.boot_ci(shuf),
        "per_mouse": per_mouse,
    }


# --------------------------------------------------------------------------- submission scoring
def score_submission(build_fn=None, enforce_leak_gate=True, fold_runner=None):
    """Score a ReconModel across the cached mice: per-mouse co-bps (submission vs mean-rate null)
    and the paired Delta over the k=8 reduced-rank Poisson baseline, with a bootstrap CI over mice.
    Reuses the frozen scorer's per-fold held-in representation + pooled co-bps VERBATIM; the
    submission only supplies predict_rates for the held-out neurons (leakage-clean: held-out
    excluded from the latent, readouts train-trials only, test counts never handed to the model).

    TRUSTED path: pass build_fn (reference / local model, in-process, fast, byte-identical).
    UNTRUSTED path: pass fold_runner (benchmarks.harness.IsolatedIBLFoldRunner) -- each fold's
    fit/predict runs in a fresh hardened subprocess. See isolated_fold_runner()."""
    ok, gate = (split_committed(strict=True) if enforce_leak_gate else split_committed(strict=False))
    vok, vmsg = verify_split_content(load_split())
    if not vok:
        raise LeakGateError(vmsg)
    _require_data()
    rng = np.random.default_rng(cosmooth.SEED)
    sub_v, base_v, delta_v = [], [], []
    per_mouse = {}
    for sub, npz in cosmooth.load_sessions():
        counts, cond = cosmooth.load_counts(npz)
        T, U, B = counts.shape
        if U < 18 or T < 80:
            per_mouse[sub] = {"skip": "too few units/trials", "U": int(U), "T": int(T)}
            continue
        held_in, held_out, folds = cosmooth.make_splits(U, T, rng)
        r = cosmooth.score_model_session(counts, cond, held_in, held_out, folds,
                                         build_fn=build_fn, fold_runner=fold_runner)
        per_mouse[sub] = {k: (float(v) if isinstance(v, float) else v) for k, v in r.items()}
        if np.isfinite(r["submission_vs_mean"]):
            sub_v.append(r["submission_vs_mean"])
        if np.isfinite(r["baseline_vs_mean"]):
            base_v.append(r["baseline_vs_mean"])
        if np.isfinite(r["delta_sub_minus_baseline"]):
            delta_v.append(r["delta_sub_minus_baseline"])
    dci = cosmooth.boot_ci(delta_v)
    return {
        "benchmark_id": "VOYAGER-IBL-RECON-001",
        "eval_protocol": "per-session held-out-neuron co-smoothing (neuron ~75/25 split, 4-fold trial "
                         "CV, seed 7); frozen window/bins/k=8; paired Delta vs the k=8 reduced-rank "
                         "Poisson baseline, bootstrap over mice",
        "leak_gate": gate, "split_content_verified": vmsg,
        "metric": "held-out-neuron co-smoothing bits/spike vs per-neuron mean-rate null; paired Delta "
                  "vs the frozen reduced-rank Poisson baseline on the SAME held-in representation",
        "eval_label": "open-data-reproducibility",
        "verified": "self-reported (re-run by Voyager evaluate.py; not a public-verified number)",
        "honest_framing": "POPULATION / SINGLE-TRIAL reconstruction -- NOT individual-specific, NOT an "
                          "individual fingerprint (the individual-specificity claim was DOWNGRADED by review).",
        "n_mice": len(sub_v),
        "submission_co_bps": cosmooth.boot_ci(sub_v),
        "baseline_co_bps_k8": cosmooth.boot_ci(base_v),
        "delta_submission_vs_baseline": {"mean": dci.get("mean"), "ci95": [dci.get("lo"), dci.get("hi")],
                                         "frac_pos": dci.get("frac_pos"), "n": dci.get("n"),
                                         "ci_lower_gt_0": bool(dci.get("lo") is not None and dci["lo"] > 0)},
        "beats_baseline_ci_sep": bool(dci.get("lo") is not None and dci["lo"] > 0),
        "honest_note": ("The reconstruction bar is the k=8 reduced-rank Poisson baseline (~0.256 co-bps, "
                        "N=26) toward the full-rank linear ceiling (~0.292). The rung-3 GPU pilot found NO "
                        "nonlinear headroom above the LINEAR ceiling on this 50 ms-binned stimulus-locked "
                        "metric (a documented negative). A CI-separated paired Delta over the baseline "
                        "across mice is the bar. Open-data reproducibility, NOT blind validation."),
        "per_mouse": per_mouse,
    }


# --------------------------------------------------------------------------- submission loading
def load_submission_module(path):
    """TRUSTED loader: import a submission module IN-PROCESS. Use ONLY for the local reference /
    a submission that has already passed independent security review. For PUBLIC / untrusted
    submissions use isolated_fold_runner() (subprocess isolation) instead -- never import untrusted
    code in-process."""
    spec = importlib.util.spec_from_file_location("voyager_ibl_recon_submission", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "build"):
        raise AttributeError(f"submission {path} must expose build() -> ReconModel")
    return mod


def isolated_fold_runner(submission_path, limits=None):
    """Build an UNTRUSTED fold runner that executes the submission's per-fold fit/predict in a
    fresh hardened subprocess (benchmarks.harness). The bench dir + scorer dir are on the child's
    syspath so the submission's own imports (e.g. ibl_recon_model) resolve."""
    sys.path.insert(0, os.path.join(REPO))
    from benchmarks.harness import IsolatedIBLFoldRunner  # local import: harness is optional
    return IsolatedIBLFoldRunner(submission_path, limits=limits, syspath=(HERE, SCORER))


# External/untrusted execution is DISABLED unless explicitly opted in AND independently
# security-reviewed (owner directive S3; see benchmarks/harness/SECURITY.md). This is the
# single gate; nothing auto-executes external submissions.
_UNTRUSTED_ENV = "VOYAGER_ALLOW_UNTRUSTED_EXEC"


def _untrusted_gate_ok():
    return os.environ.get(_UNTRUSTED_ENV) == "1"


# --------------------------------------------------------------------------- CLI
def _self_test():
    ok, gate = split_committed(strict=False)
    print(f"leak gate: ok={ok} detail={gate.get('reason', 'split.json committed and ancestor of HEAD')}")
    split = load_split()
    vok, vmsg = verify_split_content(split)
    print(f"split content hash: {vmsg}  ({split['content_sha256'][:16]}...)")
    reused = all(hasattr(cosmooth, f) for f in
                 ["cosmooth_core", "poisson_ridge", "pois_ll", "smooth", "condition_id",
                  "make_splits", "_pooled", "boot_ci", "score_model_session"])
    print(f"scorer reused verbatim (scorer/cosmooth.py): {reused}")
    bl = load_baselines()
    print("\n-- honest framing --")
    print("  POPULATION / SINGLE-TRIAL reconstruction (co-smoothing bits/spike). NOT individual-specific.")
    print("  Individual-specificity claim DOWNGRADED by review; condition tuning is GENERIC across mice.")
    fb = bl["fidelity_baselines_reviewed"]
    print("\n-- reviewed reference baselines (N=26, bootstrap CI over mice) --")
    print(f"  mean-rate null                co-bps = {fb['population_mean_null']['co_bps']:+.3f}  (floor)")
    print(f"  condition-PSTH (population)    co-bps = {fb['condition_psth_population']['co_bps']:+.3f}  "
          f"CI{fb['condition_psth_population']['ci95']}  (stimulus-only baseline)")
    print(f"  co-smoothing (own population)  co-bps = {fb['cosmooth_individual_own_population']['co_bps']:+.3f}  "
          f"CI{fb['cosmooth_individual_own_population']['ci95']}  (THE RECONSTRUCTION BAR, k=8)")
    print(f"  linear full-rank ceiling       co-bps = {fb['linear_full_rank_ceiling']['co_bps']:+.3f}  "
          f"CI{fb['linear_full_rank_ceiling']['ci95']}  (k=8 reaches 88% of it)")
    print(f"  within-condition shuffle null  co-bps = {fb['within_condition_shuffle_null']['co_bps']:+.3f}  "
          f"(collapses+reverses -> sanity)")
    g = bl["rung3_gpu_pilot_nonlinear"]
    print(f"  LFADS-lite GRU - linear ceiling co-bps = {g['gru_minus_linear_ceiling']['co_bps']:+.4f}  "
          f"CI{g['gru_minus_linear_ceiling']['ci95']}  -> {g['gru_minus_linear_ceiling']['verdict'][:38]}...")
    md = bl["measurement_requirement_diagnostic_SECONDARY"]
    print("\n-- SECONDARY diagnostic (measurement-requirement; NOT a leaderboard metric, NOT a fingerprint) --")
    print(f"  own single-trial     co-bps = {md['own_single_trial_co_bps']['co_bps']:+.3f}")
    print(f"  pooled-aligned-other co-bps = {md['other_mouse_pooled_aligned_co_bps']['co_bps']:+.3f}  "
          f"(own_cond - other_pooled = {md['own_cond_minus_other_pooled']['co_bps']:+.3f} -> condition tuning GENERIC)")
    print(f"  finding: {md['scoped_finding'][:96]}...")
    if not data_available():
        print("\nDATA NOT PRESENT -> cannot live-score. See baselines.json. (Scorer API still importable.)")
        print("Framing: open-data reproducibility, population/single-trial reconstruction, NOT individual-specific.")
        return 0
    print("\nDATA PRESENT -> live reproduction of the co-bps reference table (reuses scorer/cosmooth.py verbatim):")
    rt = reference_table()
    for k in ("cosmooth_vs_mean", "psth_vs_mean", "delta_individual_minus_population",
              "within_condition_shuffle_vs_mean"):
        c = rt[k]
        if c.get("mean") is not None:
            print(f"  {k:36s} co-bps={c['mean']:+.3f} CI[{c['lo']:+.3f},{c['hi']:+.3f}] n={c['n']} fracpos={c.get('frac_pos')}")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--self-test" in args or not args:
        sys.exit(_self_test())
    if args and args[0] == "--reference":
        print(json.dumps(reference_table(), indent=2, default=float))
        sys.exit(0)
    if args and args[0] == "--submission":
        # TRUSTED in-process path: reference / already-reviewed models ONLY (executes code locally).
        mod = load_submission_module(args[1])
        # pass the FACTORY, not a live instance -> score_submission rebuilds a fresh model per fold
        print(json.dumps(score_submission(build_fn=mod.build), indent=2, default=float))
        sys.exit(0)
    if args and args[0] == "--submission-untrusted":
        # UNTRUSTED isolated path: GATED. Each fold runs in a fresh hardened subprocess.
        if not _untrusted_gate_ok():
            print(f"REFUSED: executing an external/untrusted submission is DISABLED pending "
                  f"independent SECURITY REVIEW (owner directive S3; benchmarks/harness/SECURITY.md).\n"
                  f"The isolation harness (subprocess + rlimit + network-block + wiped temp-fs + "
                  f"killpg, optional bwrap namespaces) is IMPLEMENTED but auto-execution stays off.\n"
                  f"To run a reviewed submission in isolation, set {_UNTRUSTED_ENV}=1 explicitly.")
            sys.exit(3)
        runner = isolated_fold_runner(args[1])
        print(json.dumps(score_submission(fold_runner=runner), indent=2, default=float))
        sys.exit(0)
    print(__doc__)
