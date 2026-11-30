#!/usr/bin/env python3
"""OBRI Bench 003 -- FROZEN leave-one-CONDITION-out protocol generator (pre-registration).

Produces `split.json`. Challenge 3 is a held-out-INTERVENTION prediction task; the
"split" is the frozen HELD-OUT PROTOCOL + the scored sessions + the per-file SHA-256,
stored as SMALL METADATA only -- NEVER raw data, NEVER activation matrices. The
protocol is byte-identical to the committed experiment freeze a82e894
(experiments/EXP-INDIV-CIRCUIT-CAUSAL/PREREG_INDIV_CIRCUIT.md + MANIFEST.md).

The per-session SHA-256 (from the experiment MANIFEST.md) lets the split<->data
correspondence be verified without committing data. A content hash over the frozen
protocol parameters is also stored.

Run (regenerates split.json identically):
    .venv/bin/python benchmarks/obri-bench-003-circuit/make_split.py
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "split.json")

# per-session SHA-256 from experiments/EXP-INDIV-CIRCUIT-CAUSAL/MANIFEST.md (committed; metadata only)
SESSION_SHA256 = {
    "sub-ICMS43_ses-2022-01-11_ophys.nwb": "cf2d21bd290bb8cffe79d48f9dafaf1c25174b41cf4186bb28aabb9d96fb60cc",
    "sub-ICMS43_ses-2022-01-21_ophys.nwb": "c94b3a0d385e195cfc24dbe5c5758341629c50b86ca3932696831a1b7821fad3",
    "sub-ICMS43_ses-2022-01-27_ophys.nwb": "4c29a4fa1ab2833dc8c95867b1fe3e30e343083a3db8b4e5a8b198a3c5989539",
    "sub-ICMS43_ses-2022-02-05_ophys.nwb": "421dc29ec5a8584863dfb58ce5f07b2d2264143f16e9a00ed3d83ce22f5b52f2",
}


def build():
    protocol = {
        "benchmark_id": "OBRI-BENCH-003",
        "task": "predict a withheld ICMS (channel, current) condition's per-cell binary activation from the other conditions",
        "dataset": "DANDI:001868",
        "subject": "sub-ICMS43",
        "readout": "per-ROI binary activation (uint8 {0,1}) to each ICMS stimulus condition",
        "held_out_direction": "leave-one-CONDITION-out (one (channel,current) column held out; its column is never in any model's training)",
        "full_design_grid": "28 conditions = stim_channel {8,12,14,17,23,25,32} x current_uA {2,5,7,10}",
        "scored_sessions_full_design": [
            "sub-ICMS43_ses-2022-01-11_ophys.nwb",
            "sub-ICMS43_ses-2022-01-21_ophys.nwb",
            "sub-ICMS43_ses-2022-01-27_ophys.nwb",
            "sub-ICMS43_ses-2022-02-05_ophys.nwb",
        ],
        "primary_session": "sub-ICMS43_ses-2022-01-11_ophys.nwb",
        "base_rate_approx": 0.064,
        "identity_use": "roi_id_source / CellReg used as a LOSO matching LABEL only, never a feature; NO leakage",
        "metric": "Mann-Whitney ROC-AUC per held-out condition (analyze.auc), averaged over scored conditions (analyze.mean_auc)",
        "mandatory_baselines": {
            "M_generic": "current-spread field: logistic fit on cell (x,y,z) spatial features for electrode k at the other currents",
            "M_rate": "population-excitability: each cell's marginal activation rate over all training conditions",
            "rate_matched_shuffle_null": "cell-identity shuffle within marginal-rate quintile strata (MANDATORY confound control)",
        },
        "positive_rule": "own-animal model beats M_generic (paired-bootstrap 95% CI > 0) AND beats M_rate (CI > 0) AND beats the rate-matched shuffle null (p < 0.05)",
        "bootstrap": "paired bootstrap over cells, 2000 reps (analyze.paired_bootstrap); shuffle null nperm=1000 (analyze.shuffle_null)",
        "scorer": "experiments/EXP-INDIV-CIRCUIT-CAUSAL/analyze.py :: auc/mean_auc/paired_bootstrap/shuffle_null (reused verbatim; not re-derived)",
        "prereg_freeze": "a82e894",
        "bounded_scope_negatives": {
            "novel_electrode": "leave-one-whole-CHANNEL-out is ~chance for every model (no individual advantage) -- NOT in scope",
            "cross_session": "leave-one-later-session-out AUC ~0.49-0.52 ~ rate ~ chance -- NOT in scope",
        },
    }
    protocol["session_sha256"] = SESSION_SHA256
    blob = json.dumps(protocol, sort_keys=True, separators=(",", ":"))
    content_sha = hashlib.sha256(blob.encode()).hexdigest()
    return {
        "benchmark_id": "OBRI-BENCH-003",
        "kind": "frozen-protocol (held-out-intervention; metadata only, NO raw data, NO activation matrices)",
        "protocol": protocol,
        "content_sha256": content_sha,
        "content_sha256_desc": "sha256 over the sorted JSON of the frozen protocol (incl. per-session SHA-256); "
                               "freezes the held-out protocol + target sessions so the pre-registration is "
                               "verifiable without committing data",
    }


def main():
    out = build()
    with open(OUT, "w") as f:
        json.dump(out, f, indent=2)
    print(f"wrote {OUT}")
    print(f"content_sha256={out['content_sha256']}")


if __name__ == "__main__":
    main()
