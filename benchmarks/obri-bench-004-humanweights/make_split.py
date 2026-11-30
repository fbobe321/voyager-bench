#!/usr/bin/env python3
"""OBRI Bench 004 -- FROZEN grouped-by-patient split generator (pre-registration).

Produces `split.json`: a deterministic, leak-free, grouped-BY-PATIENT K-fold
assignment over the ER-cohort connected, finite-amplitude P->P edges. It stores
only SMALL METADATA (integer row indices into the deterministic
`load_connected("er")` ordering + the patient->fold map), NEVER raw data.

Leak-freeness: whole patients are assigned to a single fold. Because a recording
session / slice is nested inside a patient (clusterid = `P_<patient>_s<slice>cl<n>`),
holding out whole patients also holds out whole sessions/slices -- so a submission
scored on a held-out fold cannot exploit a per-session or per-patient amplitude
offset learned from a same-session/same-patient training edge. This is the
"prevent session/slice leakage" condition mandated by the independent review
(e85373a).

Deterministic rule (no RNG): sort the unique patient ids lexicographically, then
assign fold = rank % K. K=5. Fully reproducible from the committed data.

A content hash of the ordered edge keys (cellid_pre, cellid_post, patientid,
clusterid, rounded amplitude) is stored so the split's correspondence to the raw
data is verifiable WITHOUT committing the data.

Run (regenerates split.json identically):
    .venv/bin/python benchmarks/obri-bench-004-humanweights/make_split.py
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
EXP = os.path.join(REPO, "experiments", "EXP-HUMANWEIGHTS-t76hdr87b")
OUT = os.path.join(HERE, "split.json")

K_FOLDS = 5
COHORT = "er"
SEED_TAG = 20261128  # provenance tag only; the rule is deterministic (no RNG draw)


def _slice_id(cluster_id):
    """Session/slice id = clusterid with the trailing 'cl<n>' stripped
    (clusterid = 'P_<patient>_s<slice>cl<n>')."""
    import re
    return re.sub(r"cl\d+$", "", str(cluster_id))


def build():
    if EXP not in sys.path:
        sys.path.insert(0, EXP)
    import characterize_efficacy_structure as C  # reuse the committed loader

    df = C.load_connected(COHORT)  # connected==1, finite avg_psp_amplitude, reset_index
    n = len(df)

    patients = sorted(df["patientid"].astype(str).unique().tolist())
    patient_to_fold = {p: (i % K_FOLDS) for i, p in enumerate(patients)}

    folds = {k: [] for k in range(K_FOLDS)}
    for row_idx, pid in enumerate(df["patientid"].astype(str).tolist()):
        folds[patient_to_fold[pid]].append(row_idx)

    # content hash over the ordered edge keys -> verify split<->data correspondence
    # without committing data.
    keyrows = []
    for _, r in df.iterrows():
        keyrows.append("|".join([
            str(r["cellid_pre"]), str(r["cellid_post"]),
            str(r["patientid"]), str(r["clusterid"]),
            f"{float(r['amp']):.6f}",
        ]))
    content_sha = hashlib.sha256("\n".join(keyrows).encode()).hexdigest()

    slices_per_patient = (
        df.assign(sliceid=df["clusterid"].map(_slice_id))
          .groupby("patientid")["sliceid"].nunique().to_dict()
    )

    out = {
        "benchmark_id": "OBRI-BENCH-004",
        "cohort": COHORT,
        "task": "regress held-out avg_psp_amplitude (mV) of connected human L2/3 P->P pairs",
        "grouping": "patient (leave-whole-patient-out; sessions/slices nested in patient -> no session/slice leakage)",
        "k_folds": K_FOLDS,
        "assignment_rule": "fold = (lexicographic rank of patientid) %% K; deterministic, no RNG",
        "seed_tag": SEED_TAG,
        "n_edges": n,
        "n_patients": len(patients),
        "ordering": "row index into experiments/EXP-HUMANWEIGHTS-t76hdr87b "
                    "characterize_efficacy_structure.load_connected('er') "
                    "(connected==1, finite avg_psp_amplitude, reset_index(drop=True))",
        "content_sha256": content_sha,
        "content_sha256_desc": "sha256 of newline-joined 'pre|post|patient|cluster|amp(.6f)' over the "
                               "ordered edges; verifies split<->data correspondence without committing data",
        "patient_to_fold": patient_to_fold,
        "slices_per_patient": {str(k): int(v) for k, v in slices_per_patient.items()},
        "folds": {str(k): v for k, v in folds.items()},
    }
    return out


def main():
    out = build()
    with open(OUT, "w") as f:
        json.dump(out, f, indent=2)
    sizes = {k: len(v) for k, v in out["folds"].items()}
    print(f"wrote {OUT}")
    print(f"n_edges={out['n_edges']} n_patients={out['n_patients']} K={out['k_folds']}")
    print(f"fold sizes (edges): {sizes}")
    print(f"content_sha256={out['content_sha256']}")


if __name__ == "__main__":
    main()
