#!/usr/bin/env python3
"""Generate VOYAGER-IBL-RECON split.json -- the FROZEN protocol (metadata only, NO raw data).

Mirrors benchmarks/voyager-msi/make_split.py: emits the pre-registered protocol (substrate,
cohort / QC filter, window/bins/latent, trial+neuron split seed, leakage controls, scorer ref)
and a content_sha256 over the `protocol` block so evaluate.py can refuse a tampered split. NO
spike times, NO counts, NO DANDI rows are stored -- only the deterministic recipe by which the
frozen scorer re-derives the co-smoothing split from the (uncommitted) streamed IBL cache.
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

PROTOCOL = {
    "benchmark_id": "VOYAGER-IBL-RECON-001",
    "task": "co-smoothing: predict a set of HELD-OUT neurons' binned spike counts, on HELD-OUT "
            "trials, from the SIMULTANEOUSLY-RECORDED HELD-IN population of the same session. "
            "Scored in co-smoothing bits/spike (NLB co-bps) vs a per-neuron mean-rate null (and "
            "reported vs a condition-PSTH null). POPULATION / SINGLE-TRIAL reconstruction -- NOT "
            "individual-specific reconstruction, NOT an individual fingerprint.",
    "substrate": "IBL Brain-Wide Map, DANDI:000409 (CC-BY-4.0; 139 mice, 459 sessions, one shared "
                 "visual-decision task). Per-session *_desc-processed_behavior+ecephys.nwb "
                 "(~200-400 MB: processed spike_times + trials table). Streamed via remfile HTTP "
                 "byte-range; NEVER committed / NEVER re-hosted (submitters fetch from DANDI).",
    "target": "held-out neurons' binned spike counts on held-out trials, peri-stimulus window "
              "[-0.5, +1.0] s around gabor_stimulus_onset_time, 50 ms bins (30 bins)",
    "cohort": {
        "qc": "per session: ibl_quality_score-ranked units, firing_rate >= 1 Hz, cap 90 units/session",
        "max_units": 90, "min_fr_hz": 1.0,
        "n_mice_substrate": 139, "n_sessions_substrate": 459,
        "note": "a session enters scoring iff U >= 18 units and T >= 80 valid trials after QC "
                "(cosmooth_core / run_mouse gates); scores are a LOWER BOUND conditioned on QC-pass "
                "units (no per-submission cohort redefinition)."
    },
    "split": {
        "neuron_split": "per session, neurons split held-in / held-out ~75/25 (held_out = max(3, U//4)); "
                        "the held-out neurons are EXCLUDED from the held-in latent (no target in X)",
        "trial_split": "disjoint 4-fold trial CV; readouts fit on TRAIN trials only, scored on the "
                       "held-out fold; eval neurons AND eval trials are both held out",
        "seed": 7,
        "determinism_note": "numpy default_rng(SEED); neuron/trial permutations seeded deterministically; "
                            "window/bins/k frozen.",
        "mouse_disjoint": "for cross-individual (multi-mouse) framing a mouse's sessions never mix across "
                          "split roles; the shipped per-session metric is within-session co-smoothing.",
        "n_splits": 4
    },
    "metric": {
        "co_bps": "pooled (LL_model - LL_null) / (Sum spikes * ln2), Poisson, over held-out neurons x bins",
        "nulls": "(a) per-neuron mean rate (standard NLB co-bps); (b) condition-PSTH (single-trial-beyond-stimulus)",
        "latent": "reduced-rank Poisson, k=8 (baseline linear-saturation point); full-rank linear = ceiling",
        "sanity": "per-neuron |co-bps| > 6.0 (CBPS_SANITY) = sparse-GLM blow-up -> that neuron dropped from "
                  "all keys; eval neurons require >= 8 spikes in both train and test halves",
        "uncertainty": "nonparametric bootstrap over mice (B=5000); CI-separation = paired Delta CI-lower > 0"
    },
    "controls": [
        "within-condition trial-shuffle null (must collapse the signal -- destroys single-trial alignment, keeps stimulus)",
        "condition-PSTH null (the population/stimulus-only baseline)",
        "area-matched (held-in+out restricted to one brain area/mouse)",
        "yield parity (fixed held-in/held-out unit counts across mice)",
        "linear full-rank ceiling + split-half Delta reliability"
    ],
    "win_rule": "a submission beats the reference iff its co-bps paired Delta over the k=8 reduced-rank "
                "Poisson baseline is CI-separated above 0 (bootstrap over mice), on the same frozen "
                "window/bins/split, WITHOUT reading any held-out neuron's test counts.",
    "eval_label": "open-data-reproducibility (DEFAULT; DANDI:000409 is public CC-BY, so all targets are "
                  "re-derivable -- scores are reproducible reference scores, NOT blind competitive "
                  "validation).",
    "honest_framing": "POPULATION / SINGLE-TRIAL neural reconstruction. NOT individual-specific. The "
                      "individual-specificity claim was DOWNGRADED by adversarial review: the 'individual "
                      "advantage' IS the standard single-trial-vs-PSTH co-smoothing gap (definitionally "
                      "own-animal); condition/stimulus tuning is GENERIC across mice. A scoped "
                      "measurement-requirement finding (own simultaneous recording required; no "
                      "other-animal/pooled prior substitutes) is carried as a SECONDARY diagnostic.",
    "scorer": "benchmarks/voyager-ibl-recon/scorer/cosmooth.py (vendored VERBATIM from "
              "experiments/EXP-IBL-RECON/hardening.py + baseline.py): cosmooth_core / poisson_ridge / "
              "pois_ll / smooth / condition_id / make_splits / _pooled / boot_ci reused, never re-implemented",
    "source_experiments": [
        "experiments/EXP-IBL-RECON (DESIGN + FEASIBILITY + HARDENING: N=26 confound-robust co-bps)",
        "experiments/EXP-IBL-RECON/gpu (rung-3 LFADS-lite: nonlinear does NOT beat the linear ceiling -- a NEGATIVE)",
        "experiments/EXP-IBL-RECON/CROSSMOUSE + CROSSMOUSE_REVIEW (measurement-requirement diagnostic; DOWNGRADED)"
    ],
    "scope": "population / single-trial neural reconstruction on IBL BWM, 50 ms-binned stimulus-locked "
             "windows, reduced-rank linear latent regime, no connectome/weights (functional-without-weights); "
             "open-data reproducibility, NOT blind validation, NOT individual-specific, NOT a persistent "
             "individual fingerprint."
}


def main():
    blob = json.dumps(PROTOCOL, sort_keys=True, separators=(",", ":"))
    content_sha256 = hashlib.sha256(blob.encode()).hexdigest()
    split = {
        "benchmark_id": "VOYAGER-IBL-RECON-001",
        "kind": "frozen-protocol (population/single-trial co-smoothing; metadata only, NO raw data, NO "
                "spike times, NO counts, NO DANDI rows -- only the deterministic recipe by which the "
                "frozen scorer re-derives the split from the uncommitted streamed IBL cache)",
        "protocol": PROTOCOL,
        "content_sha256": content_sha256,
        "content_sha256_desc": "sha256 of json.dumps(protocol, sort_keys=True, separators=(',',':'))",
    }
    out = os.path.join(HERE, "split.json")
    with open(out, "w") as f:
        json.dump(split, f, indent=2)
    print(f"wrote {out}\ncontent_sha256={content_sha256}")


if __name__ == "__main__":
    main()
