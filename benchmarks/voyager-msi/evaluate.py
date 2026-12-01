#!/usr/bin/env python3
"""
VOYAGER-MSI -- reference scorer / submission orchestrator (Minimum Sufficient Information;
measured Allen SynPhys synaptic efficacy).

Task: reconstruct per-connection scalar synaptic efficacy under FIXED measurement budgets
(Tracks A/B), on held-out independent experiments (Track D), per unit compute (Track E), and
CHOOSE which connections to measure under an acquisition budget (Track C).

This WRAPS the reviewed EXP-MSI-SYNPHYS harness. It does NOT re-derive the metric: the split,
leave-experiment-out EB priors, experiment-cluster bootstrap and f80 selection readout are
computed by a self-contained VENDORED copy (verbatim algorithm, OBRI_DATA_DIR-only paths)
shipped inside this bench dir:
    benchmarks/voyager-msi/scorer/msi.py :: load/score_sign/approach_table/msi_crossover/
        subset_selection/cluster_boot_r2/cluster_boot_delta_r2   (reused VERBATIM, never re-implemented)
evaluate.py only orchestrates the submission / leak-gate / data-presence plumbing and swaps a
submission's per-connection predictions (Track A) or truth-free selection order (Track C) into
the frozen scorer, keeping the reviewed baselines unchanged.

Honesty / safety:
  - Leak gate: refuses to score unless split.json (the frozen protocol) is committed to git and
    an ancestor of HEAD (frozen BEFORE scoring). See split_committed().
  - Content-hash: the loaded protocol's sha256 must match the frozen split.
  - Data-absent path: with no local Allen SynPhys cache the module still imports and its API is
    callable; data-touching calls raise a clear DataNotAvailable pointing at baselines.json /
    the experiment's extract.py, never fabricating.
  - Open-data-reproducibility label: the SynPhys DB is public, so a live score is a reproducible
    reference number (NOT blind competitive validation).

CPU-only, pure numpy. No network, no raw data written.
Run:  python3 benchmarks/voyager-msi/evaluate.py --self-test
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
import msi  # noqa: E402  (frozen scorer, reused verbatim -- NOT rewritten here)

# re-export for callers / clarity
DataNotAvailable = msi.DataNotAvailable


class LeakGateError(RuntimeError):
    """Raised when the frozen protocol is not provably frozen-before-scoring."""


# --------------------------------------------------------------------------- harness bridge
# External/untrusted execution is DISABLED unless explicitly opted in AND independently
# security-reviewed (owner directive S3; see benchmarks/harness/SECURITY.md). Nothing auto-runs it.
_UNTRUSTED_ENV = "VOYAGER_ALLOW_UNTRUSTED_EXEC"


def _untrusted_gate_ok():
    return os.environ.get(_UNTRUSTED_ENV) == "1"


def _harness():
    if REPO not in sys.path:
        sys.path.insert(0, REPO)
    import benchmarks.harness as h  # optional dependency; only needed for untrusted/invalid handling
    return h


def _floor_scalar_vector(yhat, floor, scorable):
    return _harness().floor_scalar_vector(yhat, floor, scorable)


def _floor_order_vector(order, scorable):
    return _harness().floor_order_vector(order, scorable)


def _isolated_msi_predict(path, dev_conns, eval_conns, k):
    return _harness().isolated_msi_predict(path, dev_conns, eval_conns, k, syspath=(HERE, SCORER))


def _isolated_msi_select(path, dev_conns, eval_conns):
    return _harness().isolated_msi_select(path, dev_conns, eval_conns, syspath=(HERE, SCORER))


# --------------------------------------------------------------------------- loaders
def load_split():
    with open(SPLIT) as f:
        return json.load(f)


def load_baselines():
    with open(BASELINES) as f:
        return json.load(f)


# --------------------------------------------------------------------------- leak gate
def dev_eval_masks(rows):
    """Deterministic 60/40 DEV/EVAL partition BY EXPERIMENT (seed 90210; G6). Returns
    (dev_exps, eval_exps) sets. Matches the frozen protocol in split.json: method selection /
    submission fit() happens on DEV; a submission is scored ONCE on held-out EVAL experiments.
    This closes in-sample optimism (the exact failure that falsified COMPETE B1's DEV AUC)."""
    exps = sorted(set(r["exp"] for r in rows))
    rng = np.random.default_rng(90210)
    perm = rng.permutation(len(exps))
    exps = [exps[i] for i in perm]
    n_dev = int(round(0.6 * len(exps)))
    return set(exps[:n_dev]), set(exps[n_dev:])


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
    """Confirm split.json's content hash matches the frozen protocol it stores (G2 tamper gate)."""
    blob = json.dumps(split["protocol"], sort_keys=True, separators=(",", ":"))
    sha = hashlib.sha256(blob.encode()).hexdigest()
    if sha != split["content_sha256"]:
        return False, "content_sha256 mismatch (protocol differs from the frozen split)"
    return True, "ok"


# --------------------------------------------------------------------------- data presence
def data_available():
    return msi.data_available()


def _require_data():
    if not data_available():
        raise DataNotAvailable(
            "Allen SynPhys repeat cache not present -- cannot live-score. Set OBRI_DATA_DIR to the "
            "local Allen SynPhys release dir and run experiments/EXP-MSI-SYNPHYS/extract.py. "
            "Committed reference numbers: benchmarks/voyager-msi/baselines.json.")


# --------------------------------------------------------------------------- reference reproduction
def reference_table(group="pooled"):
    """Reproduce the reviewed EB baseline table by reusing the frozen scorer verbatim on the
    (uncommitted) Allen SynPhys cohort. group in {excitatory, inhibitory, pooled}."""
    _require_data()
    rows = msi.load()
    if group == "excitatory":
        rows = [r for r in rows if r["stype"] == "ex"]
    elif group == "inhibitory":
        rows = [r for r in rows if r["stype"] == "in"]
    res, _S = msi.run_group(rows)
    return res


# --------------------------------------------------------------------------- submission scoring
def _enrich(rows, S):
    """Attach the frozen scorer's leave-exp-out EB components to each connection dict so an
    MSIModel.predict_efficacy / select_order sees the SAME train-fold scalars the EB baseline
    uses (no metric drift). The TRUTH-half target y is NOT attached (leakage guard)."""
    out = []
    for i, r in enumerate(rows):
        out.append({
            "sid": r["sid"], "stype": r["stype"], "exp": r["exp"], "dist": r["dist"],
            "pre_cre": r["pre_cre"], "post_cre": r["post_cre"],
            "pre_cls": r["pre_cls"], "post_cls": r["post_cls"],
            "meas": r["meas"],  # measurement-half trials ONLY (never truth)
            "n_meas": r["n_meas"],
            "mu_type": float(S["mu_type"][i]), "tau2": float(S["tau2"][i]), "sw2": float(S["sw2"][i]),
            "subclass_resid_var": float(S["subclass_resid_var"][i]),
        })
    return out


def score_submission_track_A(submission=None, k=5, group="pooled", enforce_leak_gate=True,
                             untrusted_path=None):
    """Track A: score an MSIModel's predict_efficacy at a FIXED budget k against the frozen
    held-out truth, paired vs EB combined(k) at the SAME k (exp-cluster bootstrap).

    TRUSTED path: pass a live `submission` (reference / reviewed model, in-process).
    UNTRUSTED path: pass `untrusted_path` (a submission file) -> fit()+predict_efficacy() run in a
    fresh hardened subprocess (benchmarks.harness); the submission never sees the truth half or EVAL
    labels. INVALID predictions (NaN/inf/raise) on a scorable EVAL connection are floored to the
    type prior mu_type (the baseline floor), never dropped -- so selective omission cannot help."""
    ok, gate = (split_committed(strict=True) if enforce_leak_gate else split_committed(strict=False))
    vok, vmsg = verify_split_content(load_split())
    if not vok:
        raise LeakGateError(vmsg)
    _require_data()
    rows = msi.load()
    if group == "excitatory":
        rows = [r for r in rows if r["stype"] == "ex"]
    elif group == "inhibitory":
        rows = [r for r in rows if r["stype"] == "in"]
    S = msi.score_sign(rows)
    conns = _enrich(rows, S)
    n = len(rows)
    # G6: fit on DEV experiments only; score once on held-out EVAL experiments.
    dev_exps, eval_exps = dev_eval_masks(rows)
    dev_conns = [c for c in conns if c["exp"] in dev_exps]
    eval_mask = np.array([rows[i]["exp"] in eval_exps for i in range(n)])
    # a connection is SCORABLE iff the EB baseline has a value there (eval, >=k trials, finite prior)
    scorable = np.array([bool(eval_mask[i] and len(conns[i]["meas"]) >= k and np.isfinite(conns[i]["mu_type"]))
                         for i in range(n)])
    # ENFORCE the budget: hand predict_efficacy a connection whose measurement half is PHYSICALLY
    # truncated to k (a model cannot read trials it was not budgeted).
    scor_idx = [i for i in range(n) if scorable[i]]
    eval_conns = []
    for i in scor_idx:
        c_k = dict(conns[i]); c_k["meas"] = np.asarray(conns[i]["meas"], float)[:k]
        eval_conns.append(c_k)
    yhat = np.full(n, np.nan)
    if untrusted_path is None:
        submission.fit(dev_conns)  # contract: no truth; trains on DEV connections only
        for pos, i in enumerate(scor_idx):
            try:
                yhat[i] = float(submission.predict_efficacy(eval_conns[pos], k))
            except Exception:
                yhat[i] = np.nan  # a per-connection failure -> invalid -> floored below
    else:
        yh, reason = _isolated_msi_predict(untrusted_path, dev_conns, eval_conns, k)
        if yh is not None and len(yh) == len(scor_idx):
            for pos, i in enumerate(scor_idx):
                yhat[i] = yh[pos]
        # a None / short return leaves scorable connections NaN -> floored to mu_type below
    # INVALID-PREDICTION HANDLING: floor invalid scorable predictions to the type prior (no omission)
    yhat, _n_floored = _floor_scalar_vector(yhat, S["mu_type"], scorable)
    # like-for-like paired comparison, EVAL connections only
    eb = np.where(eval_mask, S["comb_k"][k], np.nan)
    y_eval = np.where(eval_mask, S["y"], np.nan)
    sub_r2 = msi.cluster_boot_r2(yhat, y_eval, S["exps"])
    eb_r2 = msi.cluster_boot_r2(eb, y_eval, S["exps"])
    dvs = msi.cluster_boot_delta_r2(yhat, eb, y_eval, S["exps"])
    regime = ("k=1 fidelity (headline; EB unbeaten + near-definitional)" if k == 1
              else f"k>={k} EFFICIENCY-ONLY regime (a matched-budget noise model ties EB at k=1 -- the "
                   "A1 attempt was DOWNGRADED on exactly this; a k>=2 beat is efficiency, not a fidelity win)")
    return {
        "benchmark_id": "VOYAGER-MSI-001", "track": "A", "budget_k": k, "group": group,
        "eval_protocol": "fit on DEV experiments (60%, seed 90210); scored once on held-out EVAL (40%); budget k enforced",
        "n_eval_connections": int(np.isfinite(yhat).sum()),
        "leak_gate": gate, "split_content_verified": vmsg,
        "metric": "held-out EVAL reconstruction R^2 (exp-cluster bootstrap); paired Delta vs EB combined(k) at SAME k",
        "eval_label": "open-data-reproducibility",
        "verified": "self-reported (re-run by Voyager evaluate.py; not a public-verified number)",
        "submission_r2": sub_r2, "EB_r2": eb_r2,
        "delta_submission_vs_EB": {"delta": dvs["delta"], "ci95": [dvs["lo"], dvs["hi"]],
                                   "frac_pos": dvs["frac_pos"], "ci_lower_gt_0": bool(dvs["lo"] > 0)},
        "beats_EB_at_this_k_ci_sep": bool(dvs["lo"] > 0),
        "regime": regime,
        "honest_note": ("k=1 is published near-saturated/unbeaten (combined_k1 ~0.40 near-definitional); "
                        "the only genuine contest headroom is k>=2 EFFICIENCY (A1 already takes ~+0.02-0.03, "
                        "DOWNGRADED to efficiency-only) or richer-than-scalar targets. A k>=2 CI-sep beat is "
                        "NOT a fidelity win. Scalar first-pulse efficacy, mammalian cortex, detectable-only "
                        "lower bound, estimation-theoretic."),
    }


def score_submission_track_C(submission=None, group="pooled", enforce_leak_gate=True,
                             select_trial_budget=0, untrusted_path=None):
    """Track C: score an MSIModel's truth-free select_order against the frozen f80 readout vs
    random / the FEASIBLE subclass proxy / the oracle upper bound. The win rule is f80 < feasible
    proxy f80 AND the curve CI-above the feasible proxy -- beating random alone is NOT a win.

    G6 enforced: the selector is FIT on DEV experiments and SCORED on held-out EVAL only (an
    in-sample selector can spuriously approach the oracle -- SELECT-RESOLVE showed in-sample
    Track-C AUC +0.118 vs held-out +0.024). Trial access is CAPPED at `select_trial_budget`
    (default 0 = covariate-only; set 1 for the declared spend-1-trial variant) so a selector
    cannot build a near-oracle surrogate |mean(full meas) - mu_type| by spending the whole budget."""
    ok, gate = (split_committed(strict=True) if enforce_leak_gate else split_committed(strict=False))
    vok, vmsg = verify_split_content(load_split())
    if not vok:
        raise LeakGateError(vmsg)
    _require_data()
    rows = msi.load()
    if group == "excitatory":
        rows = [r for r in rows if r["stype"] == "ex"]
    elif group == "inhibitory":
        rows = [r for r in rows if r["stype"] == "in"]
    S = msi.score_sign(rows)
    conns = _enrich(rows, S)
    n = len(rows)
    dev_exps, eval_exps = dev_eval_masks(rows)
    dev_conns = [c for c in conns if c["exp"] in dev_exps]
    eval_mask = np.array([rows[i]["exp"] in eval_exps for i in range(n)])
    # cap trial access for the selector (truth-free; default 0 trials)
    eval_conns = []
    eval_idx = []
    for i, c in enumerate(conns):
        if eval_mask[i]:
            cc = dict(c); cc["meas"] = np.asarray(c["meas"], float)[:select_trial_budget]
            eval_conns.append(cc); eval_idx.append(i)
    if untrusted_path is None:
        submission.fit(dev_conns)  # fit on DEV only
        try:
            order_eval = np.asarray(submission.select_order(eval_conns), float)  # higher = earlier
        except Exception:
            order_eval = np.full(len(eval_conns), np.nan)
        if order_eval.shape != (len(eval_conns),):
            order_eval = np.full(len(eval_conns), np.nan)
    else:
        oe, reason = _isolated_msi_select(untrusted_path, dev_conns, eval_conns)
        order_eval = oe if (oe is not None and len(oe) == len(eval_conns)) \
            else np.full(len(eval_conns), np.nan)
    sub_full = np.full(n, np.nan)
    for pos, i in enumerate(eval_idx):
        sub_full[i] = order_eval[pos]
    # INVALID-SELECTION HANDLING: an invalid order among EVAL connections ranks LAST (worst),
    # never dropped -- a selector cannot omit the edges it would rank badly.
    sub_full, _nf = _floor_order_vector(sub_full, eval_mask)
    # restrict the frozen subset-selection readout to EVAL connections (nan elsewhere -> excluded)
    S_eval = dict(S)
    for key in ("y", "mu_type", "ceil", "subclass_resid_var"):
        a = np.array(S[key], float); a[~eval_mask] = np.nan; S_eval[key] = a
    ss = msi.subset_selection(S_eval, extra_order={"submission": sub_full})
    ft = ss["f_targets"]
    f80_sub = ft["submission"]["f80"]; f80_feas = ft["feasible"]["f80"]
    f80_rand = ft["random"]["f80"]; f80_oracle = ft["oracle"]["f80"]
    beats_feasible = (f80_sub is not None and f80_feas is not None and f80_sub < f80_feas)
    return {
        "benchmark_id": "VOYAGER-MSI-001", "track": "C", "group": group,
        "eval_protocol": f"fit on DEV experiments (60%, seed 90210); scored on held-out EVAL (40%); "
                         f"selector trial access capped at {select_trial_budget} trial(s)/edge",
        "leak_gate": gate, "split_content_verified": vmsg,
        "metric": "held-out EVAL whole-map f80 (fraction of budget to reach 80% of the type->ceiling gap); "
                  "vs random / FEASIBLE subclass proxy (the bar) / oracle upper bound",
        "eval_label": "open-data-reproducibility",
        "verified": "self-reported (re-run by Voyager evaluate.py; not a public-verified number)",
        "f80": {"submission": f80_sub, "feasible_proxy_THE_BAR": f80_feas, "random": f80_rand, "oracle_upper_bound": f80_oracle},
        "curves": {k: ss["curves"][k] for k in ("submission", "feasible", "random", "oracle")},
        "beats_feasible_proxy_on_f80": bool(beats_feasible),
        "win_note": ("Frozen win rule: f80 < feasible-proxy f80 AND the R^2-vs-f curve CI-above the feasible "
                     "proxy over a non-trivial f-range. Beating random-but-not-the-feasible-proxy is NOT a win "
                     "(that was the FALSIFIED B1 claim). Reviewed status: feasible selectors to date ~= the "
                     "subclass proxy; the oracle (f80 0.3) is UNREACHED -- an OPEN challenge."),
    }


# --------------------------------------------------------------------------- submission loading
def load_submission_module(path):
    spec = importlib.util.spec_from_file_location("voyager_msi_submission", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "build"):
        raise AttributeError(f"submission {path} must expose build() -> MSIModel")
    return mod


# --------------------------------------------------------------------------- CLI
def _self_test():
    ok, gate = split_committed(strict=False)
    print(f"leak gate: ok={ok} detail={gate.get('reason', 'split.json committed and ancestor of HEAD')}")
    split = load_split()
    vok, vmsg = verify_split_content(split)
    print(f"split content hash: {vmsg}  ({split['content_sha256'][:16]}...)")
    reused = all(hasattr(msi, f) for f in
                 ["load", "score_sign", "approach_table", "msi_crossover", "subset_selection",
                  "cluster_boot_r2", "cluster_boot_delta_r2"])
    print(f"scorer reused verbatim (scorer/msi.py): {reused}")
    bl = load_baselines()
    fb = bl["fidelity_baselines_pooled_deterministic"]
    print("\n-- reviewed reference baselines (pooled, deterministic) --")
    print(f"  type prior      R2={fb['type_informed_prior_cre_class']['r2']:+.3f}  (bar to beat)")
    print(f"  EB combined_k1  R2={fb['EB_combined_k1']['r2']:+.3f}  (k=1 UNBEATEN, near-definitional)")
    print(f"  EB combined_k5  R2={fb['EB_combined_k5']['r2']:+.3f}")
    print(f"  reliability ceil R2={fb['reliability_ceiling_full_meas_half']['r2']:+.3f}  (finite-n cap, unbeaten)")
    sel = bl["selection_baselines_track_C"]
    print("  Track C f80: random={} feasible_proxy(EVAL)={} oracle={} (DOWNGRADED/FALSIFIED competitors preserved)"
          .format(sel["random"]["f80"], sel["feasible_subclass_residual_variance_proxy"]["f80_eval"],
                  sel["oracle_true_abs_y_minus_mu_type"]["f80"]))
    est = bl["estimator_competitive_baseline_track_A_B_kge2"]
    print(f"  Track A k>=2 reference (A1, {est['review_verdict'][:34]}...): k5 Delta +0.024 [+0.017,+0.032]")
    tc = bl["track_C_resolution_EXP_MSI_SELECT_RESOLVE"]
    print(f"  Track C resolution: {tc['verdict'][:70]}...")
    if not data_available():
        print("\nDATA NOT PRESENT -> cannot live-score. See baselines.json. (API still importable.)")
        print("Track-C framing: NEGATIVE BASELINE = OPEN CHALLENGE (beat the feasible proxy toward the oracle).")
        return 0
    print("\nDATA PRESENT -> live reproduction of the pooled EB reference table (reuses scorer/msi.py verbatim):")
    rt = reference_table("pooled")
    ac = rt["approach_comparison"]
    for a in ("type", "combined_k1", "combined_k5", "ceiling"):
        t = ac[a]
        print(f"  {a:14s} R2={t['r2']:+.3f} CI[{t['lo']:+.3f},{t['hi']:+.3f}] n={t['n']}")
    print(f"  subset f80: random={rt['subset_selection']['f_targets']['random']['f80']} "
          f"feasible={rt['subset_selection']['f_targets']['feasible']['f80']} "
          f"oracle={rt['subset_selection']['f_targets']['oracle']['f80']}")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--self-test" in args or not args:
        sys.exit(_self_test())
    if args and args[0] == "--reference":
        grp = args[1] if len(args) > 1 else "pooled"
        print(json.dumps(reference_table(grp), indent=2, default=float))
        sys.exit(0)
    if args and args[0] == "--submission":
        # TRUSTED in-process path: reference / already-reviewed models ONLY (executes code locally).
        mod = load_submission_module(args[1])
        track = args[2] if len(args) > 2 else "A"
        sub = mod.build()
        if track == "C":
            print(json.dumps(score_submission_track_C(submission=sub), indent=2, default=float))
        else:
            k = int(args[3]) if len(args) > 3 else 5
            print(json.dumps(score_submission_track_A(submission=sub, k=k), indent=2, default=float))
        sys.exit(0)
    if args and args[0] == "--submission-untrusted":
        # UNTRUSTED isolated path: GATED. fit/predict run in a fresh hardened subprocess.
        if not _untrusted_gate_ok():
            print(f"REFUSED: executing an external/untrusted submission is DISABLED pending "
                  f"independent SECURITY REVIEW (owner directive S3; benchmarks/harness/SECURITY.md).\n"
                  f"The isolation harness is IMPLEMENTED but auto-execution stays off. "
                  f"To run a reviewed submission in isolation, set {_UNTRUSTED_ENV}=1 explicitly.")
            sys.exit(3)
        path = args[1]
        track = args[2] if len(args) > 2 else "A"
        if track == "C":
            print(json.dumps(score_submission_track_C(untrusted_path=path), indent=2, default=float))
        else:
            k = int(args[3]) if len(args) > 3 else 5
            print(json.dumps(score_submission_track_A(untrusted_path=path, k=k), indent=2, default=float))
        sys.exit(0)
    print(__doc__)
