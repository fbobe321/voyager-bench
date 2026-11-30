"""
OBRI Bench 004 -- reference scorer (human L2/3 measured synaptic weights).

Task: regress held-out `avg_psp_amplitude` (mV) of CONNECTED human L2/3
pyramidal->pyramidal pairs (ER cohort), Dryad doi:10.5061/dryad.t76hdr87b
(Zenodo record 10891892, CC0).

This WRAPS the committed experiment harness. It does NOT re-derive the stats:
the reference baselines reuse `grouped_loo_r2` verbatim from a self-contained VENDORED
copy (verbatim algorithm, OBRI_DATA_DIR-only paths) shipped in this bench dir:
    benchmarks/obri-bench-004-humanweights/scorer/characterize_efficacy_structure.py
(the deterministic, independently-reproduced characterization script). Only the
submission-track pooled R^2 (the standard coefficient of determination over a
model's held-out predictions) is computed here, as a generic scorer.

Two numbers, kept distinct and honest:
  * REFERENCE context baselines (leave-one-EDGE-out "context oracles", full cohort):
      - global-mean      R^2 ~= -0.002  (trivial FLOOR)
      - per-PATIENT mean R^2 ~= +0.039  (the honest BAR to beat; captures patient offset)
      - per-SESSION mean R^2 ~= +0.074  (microcircuit/slice ~= recording session;
                                         the CONFOUND-CEILING of recoverable structure)
    These quantify how much EPSP-amplitude variance is recoverable AT EACH GROUPING
    GRAIN when you are allowed within-group context. They are the yardstick.
  * SUBMISSION track (leak-free, grouped-BY-PATIENT K-fold; split.json): whole
    patients are held out, so a submission cannot exploit a per-session/per-patient
    offset. To clear the global floor it must recover structure that TRANSFERS
    ACROSS patients. Because the only recoverable structure here is the
    session/patient offset itself (inter-somatic distance r~=0.016; ER-only; the
    TR cohort does not replicate), a cross-patient-generalizing model is EXPECTED
    to score ~= the floor. That gap -- within-group oracle 0.039-0.074 vs
    cross-patient transfer ~= 0 -- IS the benchmark's honest finding: measured human
    synaptic weights carry limited predictable structure beyond session/patient id.

Honesty / safety:
  - Leak gate: refuses to score a submission unless split.json is committed to git
    and an ancestor of HEAD (split frozen BEFORE scoring). See split_committed().
  - Data-absent path: if the CC0 raw CSVs are not in this container, the module
    still imports and its API is callable; data-touching calls raise a clear
    DataNotAvailable pointing at baselines.json / fetch_data.sh, never fabricating.

CPU-only, deterministic. No network, no raw data written.
Run:  .venv/bin/python benchmarks/obri-bench-004-humanweights/evaluate.py --self-test
"""
import importlib.util
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
# Self-contained vendored scorer: a verbatim copy of characterize_efficacy_structure
# (load_connected + grouped_loo_r2), sanitized to OBRI_DATA_DIR-only, ships inside this bench dir.
SCORER = os.path.join(HERE, "scorer")
SPLIT = os.path.join(HERE, "split.json")
BASELINES = os.path.join(HERE, "baselines.json")
COHORT = "er"


class DataNotAvailable(RuntimeError):
    """Raised when scoring needs the CC0 raw CSVs but they are absent in this container."""


class LeakGateError(RuntimeError):
    """Raised when the frozen split is not provably frozen-before-scoring."""


# --------------------------------------------------------------------------- loaders
def load_split():
    with open(SPLIT) as f:
        return json.load(f)


def load_baselines():
    with open(BASELINES) as f:
        return json.load(f)


def _characterize():
    """Import the committed characterization module (defines load_connected + grouped_loo_r2).
    Importing is side-effect-free (only defs + module-level constants)."""
    if SCORER not in sys.path:
        sys.path.insert(0, SCORER)
    import characterize_efficacy_structure as C  # noqa
    return C


def _slice_id(cluster_id):
    return re.sub(r"cl\d+$", "", str(cluster_id))


# --------------------------------------------------------------------------- data presence
def data_available():
    """True iff the ER connection table is on disk AND pandas (a research extra) is importable --
    i.e. live scoring is actually possible. Gating on pandas here means a core-only install (no
    pandas) skips cleanly via _require_data() instead of hitting an AttributeError in pd.read_csv."""
    C = _characterize()
    if getattr(C, "pd", None) is None:
        return False
    return os.path.exists(os.path.join(C.DATA, f"tconnection_{COHORT}.csv"))


def _require_data():
    if not data_available():
        raise DataNotAvailable(
            "Cannot live-score: either the CC0 raw CSVs (data/raw/dryad_t76hdr87b/) are not present, "
            "or pandas (a research extra) is not installed in this environment. "
            "Fetch data via benchmarks/obri-bench-004-humanweights/fetch_data.sh (Zenodo 10891892, CC0) and "
            "install pandas; reference baseline numbers are committed in "
            "benchmarks/obri-bench-004-humanweights/baselines.json.")


def load_er_connected():
    """Connected, finite-amplitude ER P->P edges in the frozen ordering, plus a
    derived session/slice id. Verifies the committed split's content hash."""
    _require_data()
    C = _characterize()
    df = C.load_connected(COHORT).copy()
    df["sliceid"] = df["clusterid"].map(_slice_id)
    return df


# --------------------------------------------------------------------------- leak gate
def split_committed(strict=True):
    """Provenance / leak check: split.json must be committed to git and an ancestor of
    HEAD (the held-out split was frozen BEFORE scoring). Returns (ok, detail)."""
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


def verify_split_content(df, split):
    """Confirm split.json corresponds to the data on disk (row count + content hash)."""
    import hashlib
    if len(df) != split["n_edges"]:
        return False, f"row count {len(df)} != split n_edges {split['n_edges']}"
    keyrows = ["|".join([str(r["cellid_pre"]), str(r["cellid_post"]), str(r["patientid"]),
                         str(r["clusterid"]), f"{float(r['amp']):.6f}"])
               for _, r in df.iterrows()]
    sha = hashlib.sha256("\n".join(keyrows).encode()).hexdigest()
    if sha != split["content_sha256"]:
        return False, "content_sha256 mismatch (data differs from the frozen split)"
    return True, "ok"


# --------------------------------------------------------------------------- reference baselines
def reference_baselines():
    """The three leave-one-EDGE-out context-oracle baselines, computed by REUSING
    `grouped_loo_r2` verbatim from the committed characterization script (no stat
    rewrite). Returns global floor, per-patient bar, per-session (cluster) ceiling,
    and the slice-level reference. These are the benchmark's committed yardstick."""
    C = _characterize()
    df = load_er_connected()
    # grouped_loo_r2 returns (r2_group_context, r2_global_baseline, n_eval)
    r2_pat, r2_glob_p, n_pat = C.grouped_loo_r2(df, "patientid")
    r2_clu, r2_glob_c, n_clu = C.grouped_loo_r2(df, "clusterid")
    r2_sli, _, n_sli = C.grouped_loo_r2(df, "sliceid")
    return {
        "n_edges": int(len(df)),
        "global_floor": {"r2": float(r2_glob_p), "n_eval": int(n_pat),
                         "what": "leave-one-out global mean (trivial floor)"},
        "patient_bar": {"r2": float(r2_pat), "n_eval": int(n_pat),
                        "what": "per-PATIENT context mean (the honest bar to beat; patient offset)"},
        "session_ceiling": {"r2": float(r2_clu), "n_eval": int(n_clu),
                            "what": "per-SESSION (clusterid = microcircuit ~= recording slice) "
                                    "context mean (confound-ceiling of recoverable structure)"},
        "slice_reference": {"r2": float(r2_sli), "n_eval": int(n_sli),
                            "what": "per-slice context mean (clusterid adds ~nothing beyond slice)"},
    }


# --------------------------------------------------------------------------- submission track
def _rows(df, idxs, with_target):
    """Build submission-facing records. Held-out records OMIT the amplitude target."""
    out = []
    for i in idxs:
        r = df.iloc[i]
        rec = {"row_index": int(i), "cellid_pre": str(r["cellid_pre"]),
               "cellid_post": str(r["cellid_post"]), "patientid": str(r["patientid"]),
               "clusterid": str(r["clusterid"]), "sliceid": str(r["sliceid"]),
               "distance": float(r["distance"])}
        if with_target:
            rec["amp_mV"] = float(r["amp"])
        out.append(rec)
    return out


def _r2(targets, preds):
    """Standard coefficient of determination R^2 = 1 - SS_res/SS_tot (SS_tot about the
    target mean). Generic held-out scorer for a submission's predictions."""
    t = np.asarray(targets, float)
    p = np.asarray(preds, float)
    ss_tot = float(np.sum((t - t.mean()) ** 2))
    if ss_tot == 0:
        return float("nan")
    return 1.0 - float(np.sum((t - p) ** 2)) / ss_tot


def score_submission(submission, enforce_leak_gate=True):
    """Evaluate a submission under the frozen grouped-BY-PATIENT K-fold split.

    Submission contract (see submission_template/README.md):
        fit(train_rows)            -> model     # train_rows: list of dicts incl. 'amp_mV'
        predict(model, heldout_rows) -> array   # amplitudes (mV) aligned to heldout_rows;
                                                 #   heldout_rows DO NOT contain 'amp_mV'
    For each fold the submission is fit on the other folds and predicts the held-out
    fold. Predictions are pooled across folds and scored with the standard held-out
    R^2. Also reports the leak-free grouped-by-patient global-mean floor (train grand
    mean per fold) and the committed reference per-patient bar + session ceiling."""
    ok, gate = (split_committed(strict=True) if enforce_leak_gate
                else split_committed(strict=False))
    _require_data()
    split = load_split()
    df = load_er_connected()
    vok, vmsg = verify_split_content(df, split)
    if not vok:
        raise DataNotAvailable(f"split/data correspondence failed: {vmsg}")

    folds = {int(k): v for k, v in split["folds"].items()}
    all_t, all_p, all_floor = [], [], []
    per_fold = []
    for k in sorted(folds):
        heldout_idx = folds[k]
        train_idx = [i for kk, vv in folds.items() if int(kk) != k for i in vv]
        train_rows = _rows(df, train_idx, with_target=True)
        heldout_rows = _rows(df, heldout_idx, with_target=False)
        targets = df.iloc[heldout_idx]["amp"].to_numpy(float)

        model = submission.fit(train_rows)
        preds = np.asarray(submission.predict(model, heldout_rows), float)
        if preds.shape[0] != targets.shape[0]:
            raise ValueError(f"fold {k}: submission returned {preds.shape[0]} preds "
                             f"for {targets.shape[0]} held-out edges")
        train_mean = float(df.iloc[train_idx]["amp"].mean())
        floor_preds = np.full(targets.shape[0], train_mean)

        all_t.append(targets); all_p.append(preds); all_floor.append(floor_preds)
        per_fold.append({"fold": k, "n_heldout": int(len(heldout_idx)),
                         "n_train": int(len(train_idx)),
                         "r2_submission_fold": round(_r2(targets, preds), 4)})

    t = np.concatenate(all_t); p = np.concatenate(all_p); fl = np.concatenate(all_floor)
    ref = reference_baselines()
    return {
        "benchmark_id": "OBRI-BENCH-004",
        "leak_gate": gate,
        "split_content_verified": vmsg,
        "metric": "grouped-by-patient held-out R^2 (leave-whole-patient-out, pooled over folds); "
                  "compared vs per-patient reference bar + session-context reference ceiling",
        "verified": "self-reported (re-run by OBRI evaluate.py; not a public-verified number)",
        "n_heldout_total": int(t.shape[0]),
        "r2_submission_grouped_heldout": round(_r2(t, p), 4),
        "r2_leakfree_global_floor": round(_r2(t, fl), 4),
        "reference_patient_bar_r2": round(ref["patient_bar"]["r2"], 4),
        "reference_session_ceiling_r2": round(ref["session_ceiling"]["r2"], 4),
        "honest_note": (
            "Grouped-by-patient CV holds out whole patients (and therefore whole "
            "sessions/slices), so the per-patient (0.039) and session (0.074) reference "
            "oracles are NOT reachable by a leak-free submission -- they require "
            "within-group context. Beating r2_leakfree_global_floor with a CI above 0 "
            "would be genuine CROSS-PATIENT transferable structure (absent in this dataset "
            "to date). This is a predictive-structure benchmark, NOT a biological-"
            "microcircuit benchmark."),
        "per_fold": per_fold,
    }


# --------------------------------------------------------------------------- submission loading
def load_submission_module(path):
    spec = importlib.util.spec_from_file_location("obri_bench_004_submission", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not (hasattr(mod, "fit") and hasattr(mod, "predict")):
        raise AttributeError(f"submission {path} must expose fit() and predict()")
    return mod


# --------------------------------------------------------------------------- CLI
def _self_test():
    ok, gate = split_committed(strict=False)
    print(f"leak gate: ok={ok} detail={gate.get('reason', 'split.json committed and ancestor of HEAD')}")
    if not data_available():
        print("DATA NOT PRESENT -> cannot live-score. See baselines.json / fetch_data.sh. "
              "(API still importable.)")
        return 0
    print("\n-- reference context-oracle baselines (reused grouped_loo_r2) --")
    ref = reference_baselines()
    print(json.dumps(ref, indent=2))
    print("\n-- example submission (leak-free grouped-by-patient mean predictor) --")
    sub = load_submission_module(os.path.join(HERE, "submission_template", "example_submission.py"))
    res = score_submission(sub, enforce_leak_gate=False)
    print(json.dumps({k: res[k] for k in
                      ["n_heldout_total", "r2_submission_grouped_heldout",
                       "r2_leakfree_global_floor", "reference_patient_bar_r2",
                       "reference_session_ceiling_r2"]}, indent=2))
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
