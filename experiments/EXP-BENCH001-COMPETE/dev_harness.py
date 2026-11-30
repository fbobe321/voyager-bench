"""
Leak-free DEV harness for OBRI-BENCH-001 competition.

Dev protocol (frozen in DESIGN.md): temporal holdout carved from Noise-1 ONLY.
  - fit the submission on the first DEV_FIT_FRAC of the 11 s Noise-1 window (both repeats);
  - simulate on the full Noise-1 stimulus (so model history warms up), then score Gamma
    ONLY in the last (1-DEV_FIT_FRAC) window against the Noise-1 data spikes in that window.
  - dev-Gamma = mean over the 2 repeats, then reported per cell and as the 9-cell mean.
The held-out Noise-2 targets are NEVER touched here. This is the ONLY selection signal.
"""
import os, sys, json, time, argparse, importlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "benchmarks", "obri-bench-001"))
sys.path.insert(0, os.path.join(REPO, "benchmarks", "obri-bench-001", "scorer"))
sys.path.insert(0, HERE)
import evaluate as E
import adex

DEV_FIT_FRAC = 0.70


def _truncate_epoch(fit_epoch, frac):
    """Return a copy of fit_epoch whose Noise-1 sweeps are clipped to the first `frac`
    of samples (stimulus, Vm, and spikes), for fit-only use."""
    out = {k: v for k, v in fit_epoch.items() if k != "noise1_sweeps"}
    sw = []
    for s in fit_epoch["noise1_sweeps"]:
        n = len(s["i_pA"]); kcut = int(n * frac)
        tcut = kcut * s["dt_ms"] / 1e3
        spk = np.asarray(s["spk_t_ms"], float)
        sw.append({**s,
                   "i_pA": np.asarray(s["i_pA"], float)[:kcut],
                   "v_mV": np.asarray(s["v_mV"], float)[:kcut],
                   "t_s": np.asarray(s["t_s"], float)[:kcut],
                   "spk_t_ms": spk[spk < tcut * 1e3],
                   "spk_t_s": spk[spk < tcut * 1e3] / 1e3,
                   "t_total_s": tcut})
    out["noise1_sweeps"] = sw
    return out


def dev_score(sub, fit_kwargs=None, cells=None, frac=DEV_FIT_FRAC, verbose=True):
    fit_kwargs = fit_kwargs or {}
    man = E.load_manifest()
    cells = cells or man["primary_eligible_cells"]
    per = {}
    for cid in cells:
        fe = E.build_fit_epoch(cid)
        trunc = _truncate_epoch(fe, frac)
        t0 = time.time()
        model = sub.fit(trunc, **fit_kwargs)
        gs = []
        for s in fe["noise1_sweeps"]:
            I = np.asarray(s["i_pA"], float); dt_ms = s["dt_ms"]
            n = len(I); kcut = int(n * frac); tcut_ms = kcut * dt_ms
            pred = sub.simulate(model, {"i_pA": I, "dt_ms": dt_ms, "t_total_s": s["t_total_s"]})
            mt = np.asarray(pred["spike_times_ms"], float)
            mt_w = mt[mt >= tcut_ms] - tcut_ms
            dspk = np.asarray(s["spk_t_ms"], float)
            d_w = dspk[dspk >= tcut_ms] - tcut_ms
            T_w = s["t_total_s"] - tcut_ms / 1e3
            g = adex.gamma_factor(d_w, mt_w, T_w, 3.0)
            if not np.isnan(g):
                gs.append(g)
        dev = float(np.mean(gs)) if gs else None
        per[cid] = {"dev_gamma": None if dev is None else round(dev, 4),
                    "cre": fe["cre"], "fit_s": round(time.time() - t0, 1)}
        if verbose:
            print(f"  {cid} {fe['cre']:<16} dev_gamma={per[cid]['dev_gamma']} ({per[cid]['fit_s']}s)", flush=True)
    vals = [v["dev_gamma"] for v in per.values() if v["dev_gamma"] is not None]
    mean = round(float(np.mean(vals)), 4) if vals else None
    return {"frac": frac, "mean_dev_gamma": mean, "n": len(vals), "per_cell": per}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", required=True, help="submission module name, e.g. submission_gif")
    ap.add_argument("--kwargs", default="{}", help="JSON fit kwargs")
    ap.add_argument("--cells", default="", help="comma list, default all 9")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    sub = importlib.import_module(args.method)
    fk = json.loads(args.kwargs)
    cells = args.cells.split(",") if args.cells else None
    print(f"DEV {args.method} kwargs={fk}", flush=True)
    res = dev_score(sub, fit_kwargs=fk, cells=cells)
    res["method"] = args.method; res["fit_kwargs"] = fk
    print("MEAN_DEV_GAMMA", res["mean_dev_gamma"], "n", res["n"], flush=True)
    if args.out:
        json.dump(res, open(args.out, "w"), indent=2)
        print("wrote", args.out)
