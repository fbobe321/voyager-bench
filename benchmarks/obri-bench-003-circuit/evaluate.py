"""
OBRI Bench 003 -- reference scorer (Predict a Neural Circuit; DANDI:001868 sub-ICMS43).

Task: predict a WITHHELD ICMS (channel, current) condition's per-cell binary activation
from an animal's OWN measured causal recruitment map, beating three mandatory baselines.

This WRAPS the committed experiment harness. It does NOT re-derive the metric: ROC-AUC,
paired-bootstrap deltas and the (rate-matched) shuffle null are computed by a self-contained
VENDORED copy (verbatim algorithm, OBRI_DATA_DIR-only paths) shipped in this bench dir:
    benchmarks/obri-bench-003-circuit/scorer/analyze.py :: auc/mean_auc/paired_bootstrap/shuffle_null
reused VERBATIM (imported, never re-implemented). evaluate.py only orchestrates the
submission/leak-gate/data-presence plumbing and swaps a submission's per-cell scores into
the "individual" slot while keeping the reference baselines from analyze.py.

Honesty / safety:
  - Leak gate: refuses to score unless split.json (the frozen protocol) is committed to
    git and an ancestor of HEAD (frozen BEFORE scoring). See split_committed().
  - Per-file SHA-256 check: the loaded NWB's hash must match the frozen split.
  - Data-absent path: if the raw NWBs are absent the module still imports and its API is
    callable; data-touching calls raise a clear DataNotAvailable pointing at baselines.json
    / fetch_data.sh, never fabricating.

CPU-only, pure numpy (no sklearn/NEURON/GPU), no network, no raw data written.
Run:  .venv/bin/python benchmarks/obri-bench-003-circuit/evaluate.py --self-test
"""
import glob
import hashlib
import importlib.util
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
# Self-contained vendored scorer: a verbatim copy of analyze.py (ROC-AUC / paired-bootstrap /
# shuffle-null), sanitized to OBRI_DATA_DIR-only, ships inside this bench dir.
SCORER = os.path.join(HERE, "scorer")
SPLIT = os.path.join(HERE, "split.json")
BASELINES = os.path.join(HERE, "baselines.json")
# External users: set OBRI_DATA_DIR to the dir holding the sub-ICMS43 folder (default = container store).
DATA_DIR = os.path.join(os.environ.get("OBRI_DATA_DIR", os.path.join(REPO, "data", "raw", "dandi", "001868")), "sub-ICMS43")
FULL_CHANNELS = {"8", "12", "14", "17", "23", "25", "32"}


class DataNotAvailable(RuntimeError):
    """Raised when scoring needs the raw NWBs but they are absent in this container."""


class LeakGateError(RuntimeError):
    """Raised when the frozen protocol is not provably frozen-before-scoring."""


# --------------------------------------------------------------------------- loaders
def load_split():
    with open(SPLIT) as f:
        return json.load(f)


def load_baselines():
    with open(BASELINES) as f:
        return json.load(f)


def _scorer():
    """Import the committed scorer module (defines load_session/auc/mean_auc/loco_scores/
    paired_bootstrap/shuffle_null/spatial_features/fit_logistic). Importing is
    side-effect-free (defs + np.random.seed + module constants)."""
    if SCORER not in sys.path:
        sys.path.insert(0, SCORER)
    import analyze as A  # noqa
    return A


# --------------------------------------------------------------------------- data presence
def data_available():
    """True iff the DANDI:001868 sub-ICMS43 NWBs are on disk (live scoring possible)."""
    return os.path.isdir(DATA_DIR) and len(glob.glob(os.path.join(DATA_DIR, "*.nwb"))) > 0


def _require_data():
    if not data_available():
        raise DataNotAvailable(
            "Raw DANDI:001868 sub-ICMS43 NWBs (%s) not present -- cannot live-score. "
            "Fetch via benchmarks/obri-bench-003-circuit/fetch_data.sh (DANDI 001868, CC-BY); "
            "committed reference numbers are in benchmarks/obri-bench-003-circuit/baselines.json."
            % DATA_DIR)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_session_sha256(name, split=None):
    """Verify a session file's SHA-256 matches the frozen split (split<->data correspondence)."""
    _require_data()
    split = split or load_split()
    want = split["protocol"]["session_sha256"].get(name)
    if want is None:
        return False, f"{name} not in frozen split session_sha256"
    got = _sha256(os.path.join(DATA_DIR, name))
    return (got == want), ("ok" if got == want else f"sha256 mismatch for {name}")


# --------------------------------------------------------------------------- leak gate
def split_committed(strict=True):
    """Provenance / leak check: split.json (frozen protocol) must be committed to git and
    an ancestor of HEAD (frozen BEFORE scoring). Returns (ok, detail)."""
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
    """Confirm split.json's content hash matches the frozen protocol it stores."""
    blob = json.dumps(split["protocol"], sort_keys=True, separators=(",", ":"))
    sha = hashlib.sha256(blob.encode()).hexdigest()
    if sha != split["content_sha256"]:
        return False, "content_sha256 mismatch (protocol differs from the frozen split)"
    return True, "ok"


# --------------------------------------------------------------------------- reference baselines
def reference_baselines():
    """Return the committed reference numbers (the benchmark's committed yardstick), read
    from baselines.json (extracted verbatim from the committed experiment result JSONs)."""
    return load_baselines()


def load_full_session(name):
    """Load a full-design session via the committed loader (data-gated), verifying the
    file SHA-256 against the frozen split and that it is a 28-condition full-design grid."""
    _require_data()
    A = _scorer()
    ok, msg = verify_session_sha256(name)
    if not ok:
        raise DataNotAvailable(f"split/data correspondence failed: {msg}")
    sess = A.load_session(os.path.join(DATA_DIR, name))
    if sess is None:
        raise DataNotAvailable(f"{name} has no activation table")
    if sess["act"].shape[1] != 28 or set(sess["ch"]) != FULL_CHANNELS:
        raise DataNotAvailable(f"{name} is not a full 28-condition design session")
    return sess


# --------------------------------------------------------------------------- submission track
def _conds_with_submission(A, sess, submission):
    """Build the per-held-out-condition score dicts (same structure as analyze.loco_scores),
    but with the 'ind' slot filled by the SUBMISSION's per-cell scores. The reference
    baselines (gen/rate/dist) are computed by analyze.py exactly as in the committed harness."""
    base = A.loco_scores(sess)  # reference gen/rate/dist/ind + labels for each held-out condition
    act, ch, cur = sess["act"], sess["ch"], sess["cur"]
    N, C = act.shape
    # map each held-out condition back to its column index so the submission predicts the same one
    col_of = {}
    for c in range(C):
        col_of.setdefault(f"{ch[c]}@{cur[c]:g}", c)
    out = []
    for d in base:
        c = col_of[d["cond"]]
        s = np.asarray(submission.predict_condition(sess, c), float)
        if s.shape[0] != N:
            raise ValueError(f"submission returned {s.shape[0]} scores for {N} cells (cond {d['cond']})")
        out.append(dict(cond=d["cond"], y=d["y"], ind=s, gen=d["gen"], rate=d["rate"], dist=d["dist"]))
    return out


def score_submission(submission, session="sub-ICMS43_ses-2022-01-11_ophys.nwb",
                     enforce_leak_gate=True, reps=2000, nperm=1000):
    """Evaluate a submission on one full-design session under the frozen leave-one-condition-out
    protocol. Submission contract (see submission_template/README.md):
        predict_condition(session, held_col_idx) -> per-cell scores (higher = more likely active)
    Reference baselines (generic current-spread, population-excitability) + the rate-matched
    shuffle null are computed by analyze.py (reused verbatim)."""
    ok, gate = (split_committed(strict=True) if enforce_leak_gate
                else split_committed(strict=False))
    split = load_split()
    vok, vmsg = verify_split_content(split)
    if not vok:
        raise LeakGateError(vmsg)
    A = _scorer()
    sess = load_full_session(session)
    N = sess["act"].shape[0]
    conds = _conds_with_submission(A, sess, submission)
    auc = {k: float(A.mean_auc(conds, k)) for k in ["ind", "gen", "rate", "dist"]}
    dG = A.paired_bootstrap(conds, "ind", "gen", N, reps=reps)
    dR = A.paired_bootstrap(conds, "ind", "rate", N, reps=reps)
    rsh = A.shuffle_null(conds, rate_matched=True, nperm=nperm)
    positive = (dG["ci"][0] > 0 and dR["ci"][0] > 0 and rsh["p_value"] < 0.05)
    return {
        "benchmark_id": "OBRI-BENCH-003", "session": session,
        "leak_gate": gate, "split_content_verified": vmsg,
        "metric": "leave-one-condition-out mean ROC-AUC; own-map vs current-spread + population-excitability + "
                  "rate-matched shuffle (analyze.py reused verbatim)",
        "verified": "self-reported (re-run by OBRI evaluate.py; not a public-verified number)",
        "n_cells": int(N), "n_conditions_scored": len(conds),
        "auc": auc,
        "delta_individual_vs_generic": {"delta": dG["delta"], "ci95": dG["ci"], "ci_separated_from_0": bool(dG["ci"][0] > 0)},
        "delta_individual_vs_rate": {"delta": dR["delta"], "ci95": dR["ci"], "ci_separated_from_0": bool(dR["ci"][0] > 0)},
        "rate_matched_shuffle_null": {"obs": rsh["obs"], "null_mean": rsh["null_mean"], "p_value": rsh["p_value"]},
        "positive_by_frozen_rule": bool(positive),
        "honest_note": (
            "BOUNDED: within-session, probed-electrode current-interpolation only. Does NOT extend to a novel "
            "electrode (leave-whole-channel-out ~chance) or across sessions (~chance). Held-out FUNCTIONAL "
            "PREDICTION, NOT reconstruction/identity/consciousness."),
    }


def run_reference_live(session="sub-ICMS43_ses-2022-01-11_ophys.nwb", base_only=True,
                       reps=2000, nperm=1000):
    """Reproduce the committed reference numbers by reusing analyze.py verbatim on the raw
    data (data-gated, CPU-only). base_only=True returns just the fast mean AUCs (no bootstrap)."""
    A = _scorer()
    sess = load_full_session(session)
    conds = A.loco_scores(sess)
    auc = {k: float(A.mean_auc(conds, k)) for k in ["ind", "gen", "rate", "dist"]}
    out = {"session": session, "n_cells": int(sess["act"].shape[0]),
           "n_conditions_scored": len(conds), "auc": auc}
    if not base_only:
        N = sess["act"].shape[0]
        out["delta_individual_vs_generic"] = A.paired_bootstrap(conds, "ind", "gen", N, reps=reps)
        out["delta_individual_vs_rate"] = A.paired_bootstrap(conds, "ind", "rate", N, reps=reps)
        out["rate_matched_shuffle_null"] = A.shuffle_null(conds, rate_matched=True, nperm=nperm)
    return out


# --------------------------------------------------------------------------- submission loading
def load_submission_module(path):
    spec = importlib.util.spec_from_file_location("obri_bench_003_submission", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "predict_condition"):
        raise AttributeError(f"submission {path} must expose predict_condition()")
    return mod


# --------------------------------------------------------------------------- CLI
def _self_test():
    ok, gate = split_committed(strict=False)
    print(f"leak gate: ok={ok} detail={gate.get('reason', 'split.json committed and ancestor of HEAD')}")
    split = load_split()
    vok, vmsg = verify_split_content(split)
    print(f"split content hash: {vmsg}")
    print(f"scorer reused verbatim: analyze.auc/mean_auc/paired_bootstrap/shuffle_null -> "
          f"{all(hasattr(_scorer(), f) for f in ['auc','mean_auc','paired_bootstrap','shuffle_null'])}")
    bl = load_baselines()
    ps = bl["primary_session_2022_01_11"]
    print("\n-- committed reference (primary session 2022-01-11) --")
    print(f"  AUC individual={ps['auc']['individual']} generic={ps['auc']['generic_current_spread']} "
          f"rate={ps['auc']['rate_population_excitability']}")
    print(f"  dG(ind-gen)={ps['delta_individual_vs_generic']['delta']} CI{ps['delta_individual_vs_generic']['ci95']}")
    print(f"  rate-matched shuffle null_mean={ps['rate_matched_shuffle_null_MANDATORY']['null_mean']} "
          f"p={ps['rate_matched_shuffle_null_MANDATORY']['p_value']}")
    neg = bl["bounded_scope_NEGATIVES"]
    print("  NEGATIVE (novel electrode):", neg["novel_electrode_leave_whole_channel_out_NEGATIVE"]["verdict"][:90], "...")
    print("  NEGATIVE (cross-session):", neg["cross_session_leave_one_later_session_out_NEGATIVE"]["verdict"][:90], "...")
    if not data_available():
        print(f"\nDATA NOT PRESENT ({DATA_DIR}) -> cannot live-score. See baselines.json / fetch_data.sh. "
              "(API still importable.)")
        return 0
    print("\nDATA PRESENT -> live base-AUC reproduction of the primary session (reuses analyze.py verbatim):")
    live = run_reference_live(base_only=True)
    print(f"  live AUC individual={live['auc']['ind']:.4f} generic={live['auc']['gen']:.4f} "
          f"rate={live['auc']['rate']:.4f}  (committed: 0.8679 / 0.6585 / 0.5643)")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--self-test" in args or not args:
        sys.exit(_self_test())
    if args[0] == "--submission":
        sub = load_submission_module(args[1])
        sess = args[2] if len(args) > 2 else "sub-ICMS43_ses-2022-01-11_ophys.nwb"
        print(json.dumps(score_submission(sub, session=sess), indent=2, default=float))
        sys.exit(0)
    if args[0] == "--reference-live":
        print(json.dumps(run_reference_live(base_only=False), indent=2, default=float))
        sys.exit(0)
    print(__doc__)
