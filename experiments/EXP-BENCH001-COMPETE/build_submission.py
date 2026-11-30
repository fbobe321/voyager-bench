"""
Assemble a reproducible OBRI-BENCH-001 submission manifest from the VERIFIED 9-cell held-out
result (results.json, produced by the frozen Authority scorer benchmarks/obri-bench-001/evaluate.py).
Conforms to benchmarks/toolkit/{submission_manifest,result_record}.schema.json. Validate with
benchmarks/toolkit/validate_submission.py. No held-out targets are embedded; numbers only.
"""
import os, sys, json, subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
res = json.load(open(os.path.join(HERE, "results.json")))
per = res["per_cell"]
agg = res["aggregate"]
gammas = [c["gamma_submission"] for c in per if c["gamma_submission"] is not None]
fracs = [c["frac_of_ceiling"] for c in per if c.get("frac_of_ceiling") is not None]
n_above_mde = sum(1 for c in per if c.get("below_detection") is False)

sha = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
dirty = bool(subprocess.run(["git", "-C", REPO, "status", "--porcelain"], capture_output=True, text=True).stdout.strip())

record = {
    "record_version": "1.0.0",
    "benchmark": {"id": "OBRI-BENCH-001", "version": "build-ready",
                  "metric": ("held-out Noise-2 gamma coincidence (Jolivet-Kistler, delta=3 ms), reported as "
                             "Delta = Gamma_model - Gamma_within-type-template with cell-bootstrap 95% CI")},
    "dataset": {"provider": "ALLEN", "dataset": "Allen Cell Types all-active (30-cell corpus)",
                "version": "Split-C (frozen epoch [10,21]s; fit dt ~0.2 ms, score dt ~0.1 ms; seed 20261127)",
                "redistribution": "reference-only (Allen ToU)"},
    "model": {"name": "GIF/SRM (regression-fit subthreshold + gamma-tuned adaptive threshold)",
              "architecture": "reduced-gif",
              "training_method": ("ridge regression of recorded Noise-1 Vm -> (C,gL,EL)+3-timescale spike-"
                                  "triggered current eta; adaptive-threshold spike mechanism fit by maximizing "
                                  "fit-split Gamma; deterministic; physical units"),
              "version": "exp-bench001-compete-1"},
    "metrics": {
        "fidelity": {
            "mean_gamma": round(float(np.mean(gammas)), 4),
            "mean_delta_vs_template": agg["mean_delta_vs_template"],
            "delta_ci95": agg.get("delta_ci95"),
            "ci_separated_from_zero": agg.get("ci_separated_from_zero"),
            "frac_of_ceiling": round(float(np.mean(fracs)), 3) if fracs else None,
            "n_cells": agg["n_cells"],
            "n_above_mde": n_above_mde,
            "note": ("Full 9-cell primary-eligible corpus, scored through the frozen Authority scorer "
                     "benchmarks/obri-bench-001/evaluate.py (leak gate ON). Beats the own-AdEx reference "
                     "(mean_gamma 0.1832, delta +0.0656) on mean held-out gamma (0.2703) and delta-vs-template "
                     "(+0.1529, CI [0.0628,0.2616], CI-separated). CAVEAT: the operating-point-matched control "
                     "(B1c) that collapsed the reference's template advantage has NOT yet been run on this model; "
                     "no individual-timing-reconstruction claim is made (leading submitted score on the primary "
                     "metric only). Self-reported re-run; not a public-verified leaderboard number.")},
        "efficiency": {"param_count": 11, "predict_latency_ms_per_sweep": None,
                       "fit_wall_s": None, "peak_rss_mb": None,
                       "note": "~27 s/cell fit (CPU, differential-evolution threshold search); ~14 ms/sweep simulate."}},
    "environment": {"hardware": "CPU-only; x86_64", "python": "3.12.3",
                    "key_deps": {"numpy": "2.5.5", "scipy": "1.18.1", "allensdk": "2.16.2"},
                    "runtime_s": res.get("wall_s"), "seeds": [20261127, 0]},
    "provenance": {"git_sha": sha, "git_dirty": dirty,
                   "toolkit": "benchmarks/toolkit (OBRI Bench)",
                   "scorer": "benchmarks/obri-bench-001/evaluate.py (frozen; adex.gamma_factor Delta=3 ms)"},
    "verification": {"status": "self-reported", "data_present": True, "synthetic": False,
                     "note": "Scored by the frozen evaluate.py on the full 9-cell corpus in the pinned venv."},
}

manifest = {
    "manifest_version": "1.0.0",
    "submission_id": "SUB-gif-srm-exp-bench001-compete",
    "benchmark_id": "OBRI-BENCH-001",
    "model": {"name": record["model"]["name"], "architecture": record["model"]["architecture"],
              "training_method": record["model"]["training_method"],
              "entry_point": "experiments/EXP-BENCH001-COMPETE/neural_model_gif.py:GIFModel",
              "deps": {"numpy": "2.5.5", "scipy": "1.18.1", "allensdk": "2.16.2"}},
    "result_record": record,
    "scope_statement": ("Held-out Noise-2 spike-timing agreement (Jolivet-Kistler Gamma, delta=3 ms) over the "
                        "9 primary-eligible Allen somatic recordings, scored through the frozen scorer. Measures "
                        "input->output timing agreement only; it is NOT neural reconstruction, emulation, identity, "
                        "or consciousness, and fidelity does not imply mechanism. The operating-point-matched "
                        "control is not yet run, so no individual-timing-reconstruction claim is made."),
    "leakage_declaration": {"held_out_targets_read": False,
                            "note": ("The model receives only the held-out Noise-2 injected-current STIMULUS at "
                                     "predict time; the held-out spike/voltage response is never read (equal-"
                                     "information, PRD 6.4). Selection/tuning used a Noise-1-only temporal dev split.")},
    "verification": {"status": "self-reported", "synthetic": False, "data_present": True},
}

out = os.path.join(REPO, "benchmarks", "submissions", "SUB-gif-srm-exp-bench001-compete.json")
json.dump(manifest, open(out, "w"), indent=2)
print("wrote", out)
print(json.dumps({"mean_gamma": record["metrics"]["fidelity"]["mean_gamma"],
                  "delta": record["metrics"]["fidelity"]["mean_delta_vs_template"],
                  "ci": record["metrics"]["fidelity"]["delta_ci95"],
                  "n_above_mde": n_above_mde, "git_sha": sha[:10], "dirty": dirty}, indent=2))
