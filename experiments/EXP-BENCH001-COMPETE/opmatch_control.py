"""
Operating-point-matched control for the GIF/SRM submission (independent review, Q2).

The benchmark's PRIMARY metric is Delta vs the RAW within-type template. Per the B1c
lesson (EXP-NEURON-RECON/CONTROL_RESULT.md), part of ANY model's advantage over the raw
template is EXCITABILITY / operating-point, not individual spike-TIMING: the Allen
frozen-noise stimulus is rheobase-scaled, so a within-type donor fired at its OWN operating
point mis-counts spikes on the recipient's stimulus, and Gamma conflates rate/count with
timing.

This control asks: does the GIF still beat the within-type template AFTER the template is
placed at the recipient's operating point (gain-rescaled to fire the recipient's spike
COUNT on the recipient's held-out stimulus)?

We REUSE the already-computed operating-point-matched template Gamma from B1c
(experiments/EXP-NEURON-RECON/control_results.json, field gamma_template_matched_mean),
which was scored on the IDENTICAL frozen held-out Noise-2 sweeps with the IDENTICAL
adex.gamma_factor metric and loader (the RAW within-type template values are byte-identical
between baselines.json, control_results.json, and the GIF scorer output, confirming the
pipelines are consistent). We compare the GIF's held-out Gamma (results.json) against that
matched template, with the SAME cell-bootstrap 95% CI the Authority scorer uses (seed 20261127).

CAVEAT recorded in RESULT.md: the matched template is built from AdEx DONOR models, whereas
the GIF is a richer model class, so a surviving GIF>matched residual conflates individual-
timing capture with GIF-vs-AdEx model-class improvement. This is a DIAGNOSTIC control, not a
new leaderboard metric. No scorer / frozen artifact is modified.

CPU only. Run:
  experiments/EXP-MAMM-NEURON01/external/venv/bin/python opmatch_control.py
"""
import os, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SEED = 20261127  # same seed as benchmarks/obri-bench-001/evaluate.py

GIF = json.load(open(os.path.join(HERE, "results.json")))
CTRL = json.load(open(os.path.join(REPO, "experiments", "EXP-NEURON-RECON", "control_results.json")))


def boot_ci(deltas, seed=SEED, n=10000):
    deltas = np.asarray(deltas, float)
    rng = np.random.default_rng(seed)
    b = [rng.choice(deltas, len(deltas), replace=True).mean() for _ in range(n)]
    lo, hi = np.percentile(b, [2.5, 97.5])
    return (round(float(deltas.mean()), 4), [round(float(lo), 4), round(float(hi), 4)],
            bool(lo > 0 or hi < 0), int((deltas > 0).sum()), len(deltas))


def main():
    rows = []
    for c in GIF["per_cell"]:
        cid = c["cell_id"]
        gifg = c["gamma_submission"]
        raw = c["gamma_within_type_template"]
        matched = CTRL["cells"][cid]["gamma_template_matched_mean"]
        # consistency guard: RAW template must match between the two pipelines
        assert abs(raw - CTRL["cells"][cid]["template_RAW_mean"]) < 1e-3, cid
        nd = np.mean([s["n_data_spk"] for s in c["per_sweep"]])
        nm = np.mean([s["n_model_spk"] for s in c["per_sweep"]])
        rows.append({"cid": cid, "cre": c["cre"], "gif": gifg, "raw": raw, "matched": matched,
                     "d_raw": round(gifg - raw, 4), "d_matched": round(gifg - matched, 4),
                     "frac_ceiling": c["frac_of_ceiling"], "rate_ratio": round(nm / nd, 2)})

    out = {"meta": {"seed": SEED, "metric": "GIF held-out Gamma minus within-type template "
                    "(RAW and operating-point-matched); cell-bootstrap 95% CI",
                    "matched_template_source": "experiments/EXP-NEURON-RECON/control_results.json "
                    "(B1c, gamma_template_matched_mean, identical held-out sweeps + metric)"},
           "per_cell": rows, "aggregate": {}}

    subsets = [("all9", ()), ("drop_1.39cell_314642645", ("314642645",)),
               ("drop_top_pvalb_396608557", ("396608557",)),
               ("drop_both", ("314642645", "396608557"))]
    for metric_key, dkey in [("delta_vs_RAW_template", "d_raw"),
                             ("delta_vs_MATCHED_template", "d_matched")]:
        out["aggregate"][metric_key] = {}
        for label, excl in subsets:
            rs = [r for r in rows if r["cid"] not in excl]
            m, ci, sep, npos, n = boot_ci([r[dkey] for r in rs])
            out["aggregate"][metric_key][label] = {
                "n": n, "mean_delta": m, "ci95": ci, "ci_separated_from_zero": sep,
                "n_positive": f"{npos}/{n}"}

    print(json.dumps(out["aggregate"], indent=2))
    json.dump(out, open(os.path.join(HERE, "opmatch_result.json"), "w"), indent=2)
    print("wrote opmatch_result.json")


if __name__ == "__main__":
    main()
