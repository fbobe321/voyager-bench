"""
OBRI Bench 002 -- reference scorer (Identify the Same Neuron; DANDI:001676).

Task: re-identify individual neurons across sessions by their PD-removed HD tuning
SHAPE, under a PD-matched distractor band + HD-shuffle artifact control.

This WRAPS the committed experiment harness. It does NOT re-derive the metric: the
identity statistic + gates A/B + the within-band null are computed by a self-contained
VENDORED copy (verbatim algorithm, OBRI_DATA_DIR-only paths) shipped in this bench dir:
    benchmarks/obri-bench-002-sameneuron/scorer/confirm_676.py :: score()
reused VERBATIM (imported, never re-implemented). evaluate.py only orchestrates the
submission/leak-gate/data-presence plumbing.

Two numbers, kept distinct and honest (see baselines.json):
  * REFERENCE baselines: the committed per-cohort gate table from the frozen
    experiment runs (broaden freeze ccd1950 = richer-fingerprint PASS; confirm freeze
    a071dc1 = shape-only sub-threshold). These are the committed yardstick.
  * SUBMISSION track: a submission supplies per-(cell,session) fingerprints; evaluate
    feeds them to confirm_676.score (the frozen metric) and reports gates A+B + the
    HD-shuffle collapse. Live scoring needs the raw NWBs (gitignored) and is CPU-only
    but heavy (loads many NWB files).

Honesty / safety:
  - Leak gate: refuses to score unless split.json (the frozen protocol) is committed to
    git and an ancestor of HEAD (frozen BEFORE scoring). See split_committed().
  - Data-absent path: if the raw NWBs are not in this container, the module still imports
    and its API is callable; data-touching calls raise a clear DataNotAvailable pointing
    at baselines.json / fetch_data.sh, never fabricating.

CPU-only, no network, no raw data written.
Run:  .venv/bin/python benchmarks/obri-bench-002-sameneuron/evaluate.py --self-test
"""
import glob
import importlib.util
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
# Self-contained vendored scorer: a verbatim copy of confirm_676 (the frozen identity metric),
# sanitized to OBRI_DATA_DIR-only, ships inside this bench dir.
SCORER = os.path.join(HERE, "scorer")
SPLIT = os.path.join(HERE, "split.json")
BASELINES = os.path.join(HERE, "baselines.json")
DATA_DIR = os.path.join(os.environ.get("OBRI_DATA_DIR", os.path.join(REPO, "data", "raw")), "dandi", "001676")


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
    """Import the committed scorer module (defines score/extract_cohort/session_tuning/
    run_subject_cohort). Importing is side-effect-free (defs + module constants only)."""
    if SCORER not in sys.path:
        sys.path.insert(0, SCORER)
    import confirm_676 as C  # noqa
    return C


# --------------------------------------------------------------------------- data presence
def data_available():
    """True iff the DANDI:001676 NWBs are on disk (live scoring possible)."""
    return os.path.isdir(DATA_DIR) and len(glob.glob(os.path.join(DATA_DIR, "*.nwb"))) > 0


def _require_data():
    if not data_available():
        raise DataNotAvailable(
            "Raw DANDI:001676 NWBs (%s) not present -- cannot live-score. "
            "Fetch via benchmarks/obri-bench-002-sameneuron/fetch_data.sh (DANDI 001676, CC-BY); "
            "committed reference gate numbers are in benchmarks/obri-bench-002-sameneuron/baselines.json."
            % DATA_DIR)


# --------------------------------------------------------------------------- leak gate
def split_committed(strict=True):
    """Provenance / leak check: split.json (the frozen protocol) must be committed to git
    and an ancestor of HEAD (frozen BEFORE scoring). Returns (ok, detail)."""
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
    """Confirm split.json's content hash matches the frozen protocol parameters it stores."""
    import hashlib
    blob = json.dumps({"protocol": split["protocol"], "target_set": split["target_set"]},
                      sort_keys=True, separators=(",", ":"))
    sha = hashlib.sha256(blob.encode()).hexdigest()
    if sha != split["content_sha256"]:
        return False, "content_sha256 mismatch (protocol differs from the frozen split)"
    return True, "ok"


# --------------------------------------------------------------------------- reference baselines
def reference_baselines():
    """Return the committed per-cohort gate table (the benchmark's committed yardstick),
    read from baselines.json (extracted verbatim from the committed experiment result
    JSONs). Not re-run here -- the live re-run is run_reference_live()."""
    bl = load_baselines()
    return {
        "within_dataset_001676_PASS": bl["within_dataset_001676"]["richer_fingerprint_PASS"]["cohorts"],
        "within_dataset_001676_shape_only_subthreshold":
            bl["within_dataset_001676"]["shape_only_CONFIRM_variant_subthreshold"]["cohorts"],
        "cross_dataset_001431_PARTIAL": bl["cross_dataset_001431_PARTIAL_LIMIT"],
    }


# --------------------------------------------------------------------------- submission track
def score_fingerprints(Zs, PD, REL, **kw):
    """Score per-(cell,session) fingerprints with the FROZEN metric, reused VERBATIM.
    Zs: (n_global_cells, n_sessions, NB) PD-removed z-scored SHAPE tensor (NaN = absent)
    PD: (n_global_cells, n_sessions) preferred direction (rad)
    REL:(n_global_cells, n_sessions) reliability (tuning MVL)
    Returns confirm_676.score(...) -> dict incl. obs_top1, gates A/B, null, boot CI."""
    C = _scorer()
    return C.score(Zs, PD, REL, **kw)


def _load_cohort(subject):
    """Load a subject's largest admissible CellReg cohort files + table (reuses the
    committed loaders). Data-gated."""
    _require_data()
    C = _scorer()
    import h5py
    by_sub = C.get_cohorts()  # groups the DATA_DIR nwbs by subject prefix
    if subject not in by_sub:
        raise DataNotAvailable(f"subject {subject} not present under {DATA_DIR}")
    files = by_sub[subject]
    from collections import defaultdict
    groups = defaultdict(list)
    for fp in files:
        f = h5py.File(fp, "r"); s = tuple(f["scratch"]["Cell registration"].shape); f.close()
        groups[s].append(fp)
    # largest admissible cohort (>=8 sessions), most sessions first
    for shape, gfiles in sorted(groups.items(), key=lambda x: -x[0][1]):
        if shape[1] < 8:
            continue
        gfiles = sorted(gfiles)
        f = h5py.File(gfiles[0], "r"); creg = f["scratch"]["Cell registration"][:]; f.close()
        if creg.shape != shape:
            creg = creg[:, :shape[1]]
        return gfiles, creg, shape
    raise DataNotAvailable(f"subject {subject} has no >=8-session cohort (structurally unscoreable)")


def score_submission(submission, subject="sub-A0668", enforce_leak_gate=True):
    """Evaluate a submission under the frozen protocol on one subject's largest cohort.

    Submission contract (see submission_template/README.md):
        build_fingerprints(session_files, cellreg) -> (Zs, PD, REL)
            session_files: sorted list of this cohort's NWB paths (earlier -> later)
            cellreg:       global-ROI x session identity LABEL table (-1 = absent)
            returns the fingerprint tensors the frozen scorer consumes.
    evaluate feeds (Zs, PD, REL) to confirm_676.score (the frozen metric) and also runs
    the HD-shuffle artifact control, then reports gates A+B + the collapse."""
    ok, gate = (split_committed(strict=True) if enforce_leak_gate
                else split_committed(strict=False))
    split = load_split()
    vok, vmsg = verify_split_content(split)
    if not vok:
        raise LeakGateError(vmsg)
    gfiles, creg, shape = _load_cohort(subject)
    C = _scorer()
    Zs, PD, REL = submission.build_fingerprints(gfiles, creg)
    normal = C.score(Zs, PD, REL)
    # HD-shuffle artifact control: rebuild fingerprints with HD time-shift, same cells
    Zsh, PDh, RELh = C.extract_cohort(gfiles, creg, hd_shift=True)
    base0 = C.score(Zs, PD, REL, rel_floor=0.0, nperm=500)
    shuf0 = C.score(Zsh, PDh, RELh, rel_floor=0.0, nperm=500)
    return {
        "benchmark_id": "OBRI-BENCH-002",
        "subject": subject, "cohort": f"creg{shape[0]}x{shape[1]}", "n_sessions": int(shape[1]),
        "leak_gate": gate, "split_content_verified": vmsg,
        "metric": "PD-matched-distractor tie-fair top-1 on PD-removed SHAPE; gate A (obs>null_mean+5SD) + "
                  "gate B (boot-CI-lower >= 1.5x within-band chance); confirm_676.score reused verbatim",
        "verified": "self-reported (re-run by OBRI evaluate.py; not a public-verified number)",
        "normal": normal,
        "hd_shuffle_control": {
            "normal_relfloor0_fold": base0["fold_vs_chance"] if base0 else None,
            "hd_shuffle_relfloor0_fold": shuf0["fold_vs_chance"] if shuf0 else None,
            "collapses": (bool(shuf0["fold_vs_chance"] < 1.5) if shuf0 else None),
        },
        "honest_note": (
            "Passing gates A+B under the PD-matched distractor AND collapsing under HD-shuffle demonstrates "
            "residual-SHAPE individual identity (a necessary condition for reconstruction), NOT reconstruction, "
            "NOT identity/consciousness. Within-dataset only; cross-dataset (001431) is PARTIAL/rate-carried."),
    }


def run_reference_live(subject="sub-A0668"):
    """Reproduce the committed reference numbers by reusing confirm_676.run_subject_cohort
    VERBATIM on the raw data. Heavy (loads many NWBs); data-gated; CPU-only."""
    _require_data()
    C = _scorer()
    by_sub = C.get_cohorts()
    if subject not in by_sub:
        raise DataNotAvailable(f"subject {subject} not present under {DATA_DIR}")
    return C.run_subject_cohort(subject, by_sub[subject])


# --------------------------------------------------------------------------- submission loading
def load_submission_module(path):
    spec = importlib.util.spec_from_file_location("obri_bench_002_submission", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "build_fingerprints"):
        raise AttributeError(f"submission {path} must expose build_fingerprints()")
    return mod


# --------------------------------------------------------------------------- CLI
def _self_test():
    ok, gate = split_committed(strict=False)
    print(f"leak gate: ok={ok} detail={gate.get('reason', 'split.json committed and ancestor of HEAD')}")
    split = load_split()
    vok, vmsg = verify_split_content(split)
    print(f"split content hash: {vmsg}")
    print(f"scorer reused verbatim: confirm_676.score -> {bool(hasattr(_scorer(), 'score'))}")
    print("\n-- committed reference gate table (within-dataset 001676) --")
    ref = reference_baselines()
    print("richer-fingerprint PASS cohorts (gate A & B):")
    for c in ref["within_dataset_001676_PASS"]:
        print(f"  {c['subject']} {c['cohort']}: obs={c['obs_top1']} fold={c['fold']}x "
              f"A={c['gate_A']} B={c['gate_B']} HD-shuffle={c['hd_shuffle_fold']}x")
    print("shape-only CONFIRM variant (gate A passes, gate B sub-threshold):")
    for c in ref["within_dataset_001676_shape_only_subthreshold"]:
        print(f"  {c['subject']} {c['cohort']}: obs={c['obs_top1']} fold={c['fold']}x "
              f"A={c['gate_A']} B={c['gate_B']}")
    print("cross-dataset 001431:", ref["cross_dataset_001431_PARTIAL"]["verdict"])
    if not data_available():
        print(f"\nDATA NOT PRESENT ({DATA_DIR}) -> cannot live-score. See baselines.json / fetch_data.sh. "
              "(API still importable.)")
        return 0
    print("\nDATA PRESENT -> live re-run available via run_reference_live(subject) "
          "(reuses confirm_676.run_subject_cohort verbatim; heavy, CPU-only).")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--self-test" in args or not args:
        sys.exit(_self_test())
    if args[0] == "--submission":
        sub = load_submission_module(args[1])
        subj = args[2] if len(args) > 2 else "sub-A0668"
        print(json.dumps(score_submission(sub, subject=subj), indent=2, default=float))
        sys.exit(0)
    if args[0] == "--reference-live":
        subj = args[1] if len(args) > 1 else "sub-A0668"
        print(json.dumps(run_reference_live(subj), indent=2, default=float))
        sys.exit(0)
    print(__doc__)
