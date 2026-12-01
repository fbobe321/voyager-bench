#!/usr/bin/env python3
"""Generate VOYAGER-MSI split.json -- the FROZEN protocol (metadata only, NO raw data).

Mirrors benchmarks/obri-bench-003-circuit/make_split.py: emits the pre-registered protocol
(cohort filter, trial-split seed, dev/eval partition seed, leakage controls, scorer ref) and
a content_sha256 over the `protocol` block so evaluate.py can refuse a tampered split. NO
connection traces, NO targets, NO DB rows are stored -- only the deterministic recipe by
which the frozen scorer re-derives the split from the (uncommitted) Allen SynPhys DB.
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

PROTOCOL = {
    "benchmark_id": "VOYAGER-MSI-001",
    "task": "reconstruct per-connection scalar synaptic efficacy (held-out TRUTH-half mean of "
            "log|first-pulse amp|) from measured measurement-half trials + allowed covariates; "
            "and (Track C) choose which connections to measure under a fixed acquisition budget",
    "substrate": "Allen SynPhys medium DB (synphys_r2.0_medium.sqlite); public-fetchable, never committed",
    "target": "y_i = held-out TRUTH-half mean of log|first-pulse amp| (pulse_number==0, "
              "previous_pulse_dt>0.5 s, clamp_mode='ic', QC pass)",
    "cohort": {
        "filter": "detectable connections with >= NMIN recovered first-pulse ic repeats (both halves >=10)",
        "nmin_repeats": 20,
        "n_connections_approx": 1852,
        "n_excitatory_approx": 863,
        "n_inhibitory_approx": 989,
        "n_experiments_approx": 862,
        "note": "cohort is a LOWER BOUND: all scores are conditioned on detectable-only connections "
                "(gaming vector G7: no per-submission cohort redefinition)"
    },
    "split": {
        "trial_half": "per-connection DISJOINT measurement/truth halves; meas=r[:ceil(n/2)], "
                      "truth=r[floor(n/2):] on a permutation seeded by (SEED, sid)",
        "seed_trial_split": 20261130,
        "determinism_note": "seeded by explicit (SEED, sid) -- NOT built-in hash() (G2: the original "
                            "run used salted hash() and was non-reproducible; fixed).",
        "priors": "leave-experiment-out, K=5 folds (experiment = independent biological unit)",
        "kfold": 5,
        "dev_eval": {
            "partition": "experiments split once 60/40 into DEV (all method selection) and EVAL (scored once)",
            "seed_dev_eval": 90210,
            "dev_connections_approx": 1113, "dev_experiments_approx": 517,
            "eval_connections_approx": 739, "eval_experiments_approx": 345,
            "mandatory": "closes in-sample optimism (G6): selectors/priors trained on DEV, scored once on EVAL"
        }
    },
    "uncertainty": "experiment-cluster bootstrap, B=2000 (msi.cluster_boot_r2 / cluster_boot_delta_r2); "
                   "CI-separation = paired Delta CI-lower > 0",
    "metric_family": {
        "fidelity": "reconstruction R^2 of held-out y_i (Tracks A/B/D)",
        "selection": "whole-map R^2-vs-f curve; f80 = fraction of budget to reach 80% of the "
                     "type->ceiling gap (Track C; lower = better)",
        "efficiency": "R^2-per-compute reporting axis (Track E); NO composite with fidelity"
    },
    "tracks": {
        "A": "Max-Fidelity @ fixed measurement budget k in {1,2,5} (reference track; honest small headroom)",
        "B": "Min-Measurement @ target fidelity R^2>=0.70 (reference track; dual of A)",
        "C": "Active-Selection @ fixed acquisition budget -- beat the FEASIBLE subclass proxy toward the "
             "oracle (retained reference challenge; feasible selectors to date ~= proxy, oracle unreached)",
        "D": "Generalization on held-out independent experiments (4a within-substrate READY; 4b cross-cohort "
             "CANDIDATE; 4c cross-substrate NEEDS-DATA)",
        "E": "Efficiency (fidelity-per-compute reporting axis)"
    },
    "forbidden_covariates": [
        "psp_amplitude", "psc_amplitude", "psp_rise_time", "psp_decay_tau", "dynamics"
    ],
    "allowed_covariates": "pre/post cre_type + cell_class, geometry (distance/depth/layer), pre/post "
                          "intrinsic ephys (from separate current steps, NOT from the pulse response)",
    "win_rules": {
        "A": "paired Delta(sub-EB) R^2 CI-lower > 0 on EVAL AT the declared budget k (no cross-budget "
             "substitution). k=1 is published near-saturated/unbeaten (combined_k1 ~0.40 near-definitional).",
        "B": "submission budget-at-target CI-upper < baseline budget-at-target on EVAL",
        "C": "feasible truth-free selector beats iff f80 < feasible-proxy f80 AND its R^2-vs-f curve is "
             "CI-above the feasible proxy (NOT merely above random) over a non-trivial f-range, on EVAL. "
             "Beating random-but-not-the-feasible-proxy is explicitly NOT a win.",
        "D": "paired Delta vs EB on held-out experiments, CI-lower > 0"
    },
    "eval_label": "open-data-reproducibility (DEFAULT; the full SynPhys DB is public, so all targets are "
                  "re-derivable -- scores are reproducible reference scores, NOT blind competitive "
                  "validation). A weakly-blind secret-split track is possible but DEFEATABLE by "
                  "re-derivation from the public Allen DB and is a caveated secondary validation only.",
    "scorer": "benchmarks/voyager-msi/scorer/msi.py (vendored VERBATIM from "
              "experiments/EXP-MSI-SYNPHYS/msi.py): load/score_sign/approach_table/msi_crossover/"
              "subset_selection/cluster_boot_r2/cluster_boot_delta_r2 reused, never re-implemented",
    "source_experiments": [
        "experiments/EXP-MSI-SYNPHYS (frozen protocol + EB baselines; SURVIVES-DOWNGRADED)",
        "experiments/EXP-MSI-SYNPHYS-COMPETE (two competitive attempts DOWNGRADED/FALSIFIED by review)",
        "experiments/EXP-MSI-SELECT-RESOLVE (Track-C resolution: effectively closed; proxy ~ oracle-unreached)"
    ],
    "scope": "scalar first-pulse efficacy, mammalian cortex, detectable connections only (lower bound), "
             "estimation-theoretic -- a quantification of the measurement-necessity result, NOT new "
             "biology, NOT reconstruction/identity/consciousness; does NOT transfer to C. elegans."
}


def main():
    blob = json.dumps(PROTOCOL, sort_keys=True, separators=(",", ":"))
    content_sha256 = hashlib.sha256(blob.encode()).hexdigest()
    split = {
        "benchmark_id": "VOYAGER-MSI-001",
        "kind": "frozen-protocol (minimum-sufficient-information; metadata only, NO raw data, NO targets, "
                "NO DB rows -- only the deterministic recipe by which the frozen scorer re-derives the split)",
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
