#!/usr/bin/env python3
"""OBRI Bench 002 -- FROZEN identity-matching protocol generator (pre-registration).

Produces `split.json`. Because Challenge 2 is an IDENTITY-MATCHING task (not a
train/fit regression), the "split" is the frozen HELD-OUT PROTOCOL + target set,
stored as SMALL METADATA only -- NEVER raw data, NEVER measurements. The protocol
parameters are byte-identical to the committed experiment freezes:
    confirm_676.py        freeze a071dc1  (shape-only CONFIRM variant)
    confirm_676_broaden.py freeze ccd1950 (richer-fingerprint PASS variant)
both in experiments/EXP-LONGITUDINAL-INDIV/.

A content hash over the frozen protocol parameters is stored so the committed
protocol is verifiable without committing data.

Run (regenerates split.json identically):
    .venv/bin/python benchmarks/obri-bench-002-sameneuron/make_split.py
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "split.json")


def build():
    protocol = {
        "benchmark_id": "OBRI-BENCH-002",
        "task": "re-identify individual neurons across sessions by PD-removed HD tuning SHAPE",
        "dataset": "DANDI:001676",
        "held_out_direction": "predict-later-session-from-earlier (all ordered session pairs per cohort)",
        "identity_label": "CellReg scratch/'Cell registration' global-ROI x session table (LABEL only, never a feature); cross-session reliability excluded as leakage",
        "reliability_gate": "per-session tuning MVL >= 0.2 (label-free)",
        "fingerprint": "per-cell HD tuning = dF/F binned by continuous head-direction (120 bins, circular smoothing sigma=1.5), PD-removed by circular-mean (von Mises mu) alignment, z-scored SHAPE",
        "matched_distractor_band_deg": 45,
        "matched_distractor_rule": "candidate set = cells with |PD_query - PD_ref| <= 45 deg; true match always a candidate (hard distractor; PD held ~constant so only residual SHAPE can discriminate)",
        "null": "within-band shuffled-identity permutation null (nperm)",
        "artifact_control": "HD-shuffle: fingerprint recomputed from dF/F binned by circularly time-shifted head-direction (breaks dF/F<->HD binding); identity must collapse toward chance",
        "gate_A": "obs top-1 > null_mean + 5 * null_SD",
        "gate_B": "bootstrap-95%-CI lower bound >= 1.5 * within-band chance",
        "min_sessions_per_cohort": 8,
        "metric_source": "experiments/EXP-LONGITUDINAL-INDIV/confirm_676.py :: score() (reused verbatim; not re-derived)",
        "freeze_confirm": "a071dc1",
        "freeze_broaden": "ccd1950",
    }
    target_set = {
        "confirm_variant_subjects": ["sub-A0642", "sub-A0670"],
        "broaden_variant_subjects": ["sub-A0668", "sub-A0662"],
        "structurally_unscoreable_7session_subjects": ["sub-A0683", "sub-A0682", "sub-A0678"],
        "scoreable_rule": "cohort admitted only if CellReg shape[1] (#sessions) >= 8; disclosed dataset ceiling, not a signal failure",
    }
    blob = json.dumps({"protocol": protocol, "target_set": target_set},
                      sort_keys=True, separators=(",", ":"))
    content_sha = hashlib.sha256(blob.encode()).hexdigest()
    return {
        "benchmark_id": "OBRI-BENCH-002",
        "kind": "frozen-protocol (identity-matching; metadata only, NO raw data, NO measurements)",
        "protocol": protocol,
        "target_set": target_set,
        "content_sha256": content_sha,
        "content_sha256_desc": "sha256 over the sorted JSON of {protocol, target_set}; freezes the held-out "
                               "protocol + target set so the pre-registration is verifiable without committing data",
    }


def main():
    out = build()
    with open(OUT, "w") as f:
        json.dump(out, f, indent=2)
    print(f"wrote {OUT}")
    print(f"content_sha256={out['content_sha256']}")


if __name__ == "__main__":
    main()
