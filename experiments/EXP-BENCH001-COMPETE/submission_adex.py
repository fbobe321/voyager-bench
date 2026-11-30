"""
OBRI-BENCH-001 submission: improved AdEx (M2, safety / comparison).

Same AdEx model class as the reference baseline, but:
  - passive (C,gL,EL) estimated from the Noise-1 subthreshold trace (regression),
    since the submission does not receive long-square hyperpolarizing sweeps;
  - a much stronger optimizer budget than the reference (popsize=6,maxiter=8).
Reuses the Authority scorer's adex.integrate_adex / fit_spiking / gamma_factor verbatim.
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
_SCORER = os.path.abspath(os.path.join(HERE, "..", "..", "benchmarks", "obri-bench-001", "scorer"))
if _SCORER not in sys.path:
    sys.path.insert(0, _SCORER)
import adex  # noqa
import gifmodel as G


def fit(fit_epoch, seed=0, popsize=15, maxiter=40):
    sweeps = fit_epoch["noise1_sweeps"]
    sub = G.fit_subthreshold(sweeps)
    passive = (sub["C"], sub["gL"], sub["EL"])
    # adex.fit_spiking expects sweeps with i_pA, dt_s, spk_t_s, t_total_s
    fs = []
    for s in sweeps:
        fs.append({"i_pA": np.asarray(s["i_pA"], float),
                   "dt_s": s["dt_ms"] / 1e3,
                   "spk_t_s": np.asarray(s["spk_t_ms"], float) / 1e3,
                   "t_total_s": s["t_total_s"]})
    p, info = adex.fit_spiking(fs, passive, delta_ms=3.0, seed=seed,
                               popsize=popsize, maxiter=maxiter)
    return {"p": list(p), "fit_info": info, "passive": passive}


def simulate(model, stimulus):
    I = np.asarray(stimulus["i_pA"], float)
    dt_ms = stimulus["dt_ms"]
    mt, _ = adex.integrate_adex(I, dt_ms, tuple(model["p"]))
    return {"spike_times_ms": mt}
