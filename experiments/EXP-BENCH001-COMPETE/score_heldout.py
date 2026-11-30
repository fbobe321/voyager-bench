"""
Final held-out scoring via the Authority scorer (benchmarks/obri-bench-001/evaluate.py).
This touches the frozen Noise-2 targets ONLY here, for the single final score of the
selected method. Run exactly as an external submitter would.

    OBRI_DATA_DIR=.../data/raw venv/bin/python score_heldout.py --method submission_gif \
        --kwargs '{"de_popsize":10,"de_maxiter":15,"thr_fit_sweeps":1}' --out results.json
"""
import os, sys, json, time, argparse, importlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "benchmarks", "obri-bench-001"))
sys.path.insert(0, HERE)
import evaluate as E


class _Bound:
    """Bind fit kwargs into the fit()/simulate() contract the scorer calls."""
    def __init__(self, mod, fit_kwargs):
        self.mod = mod; self.fit_kwargs = fit_kwargs or {}
    def fit(self, fit_epoch):
        return self.mod.fit(fit_epoch, **self.fit_kwargs)
    def simulate(self, model, stimulus):
        return self.mod.simulate(model, stimulus)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", required=True)
    ap.add_argument("--kwargs", default="{}")
    ap.add_argument("--out", default="results.json")
    args = ap.parse_args()
    mod = importlib.import_module(args.method)
    sub = _Bound(mod, json.loads(args.kwargs))
    t0 = time.time()
    res = E.score_submission(sub, enforce_leak_gate=True)
    res["method"] = args.method
    res["fit_kwargs"] = json.loads(args.kwargs)
    res["wall_s"] = round(time.time() - t0, 1)
    agg = res["aggregate"]
    # the headline comparison vs the 0.1832 reference: mean held-out gamma
    gammas = [c["gamma_submission"] for c in res["per_cell"] if c["gamma_submission"] is not None]
    res["mean_heldout_gamma"] = round(float(np.mean(gammas)), 4) if gammas else None
    res["reference_own_adex_gamma"] = 0.1832
    print(json.dumps({"mean_heldout_gamma": res["mean_heldout_gamma"],
                      "reference": 0.1832,
                      "mean_delta_vs_template": agg.get("mean_delta_vs_template"),
                      "delta_ci95": agg.get("delta_ci95"),
                      "ci_separated_from_zero": agg.get("ci_separated_from_zero"),
                      "n_submission_gt_template": agg.get("n_submission_gt_template"),
                      "leak_gate_ok": res["leak_gate"].get("ok")}, indent=2))
    json.dump(res, open(os.path.join(HERE, args.out), "w"), indent=2, default=float)
    print("wrote", args.out)
