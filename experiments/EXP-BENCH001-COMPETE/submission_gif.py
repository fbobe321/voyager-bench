"""
OBRI-BENCH-001 submission: GIF / SRM (M1).

Exposes the scorer contract:
    fit(fit_epoch)            -> model
    simulate(model, stimulus) -> {"spike_times_ms": [...]}

Subthreshold membrane + spike-triggered current are fit by linear regression to the
recorded Noise-1 Vm (gifmodel.fit_subthreshold). The spike mechanism (adaptive
threshold + reset) is fit by maximizing fit-split gamma. Deterministic simulate.
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
# use the Authority scorer's gamma_factor so the fit objective matches scoring exactly
_SCORER = os.path.abspath(os.path.join(HERE, "..", "..", "benchmarks", "obri-bench-001", "scorer"))
if _SCORER not in sys.path:
    sys.path.insert(0, _SCORER)
import adex  # noqa  (gamma_factor)
import gifmodel as G

from scipy.optimize import differential_evolution

THR_TAUS = G.THR_TAUS


def _sweeps_from_epoch(fit_epoch):
    return fit_epoch["noise1_sweeps"]


def fit(fit_epoch, seed=0, de_popsize=10, de_maxiter=18, thr_fit_sweeps=1):
    sweeps = _sweeps_from_epoch(fit_epoch)
    sub = G.fit_subthreshold(sweeps)
    dt_ms = sweeps[0]["dt_ms"]

    # spike-mechanism fit: maximize mean gamma over (a subset of) fit sweeps
    fit_set = sweeps[:thr_fit_sweeps] if thr_fit_sweeps else sweeps
    prep = []
    for s in fit_set:
        prep.append((np.asarray(s["i_pA"], float), dt_ms,
                     np.asarray(s["spk_t_ms"], float), s["t_total_s"]))
    EL = sub["EL"]

    def make_params(x):
        theta_inf, ja, jb, Vreset, t_ref = x
        return {**sub, "thr_taus": THR_TAUS.tolist(), "thr_amp": [ja, jb],
                "theta_inf": theta_inf, "Vreset": Vreset, "t_ref_ms": t_ref}

    def obj(x):
        p = make_params(x)
        gs = []
        for I, dtm, dspk, T in prep:
            mt = G.simulate_spikes(p, I, dtm)
            g = adex.gamma_factor(dspk, mt, T, 3.0)
            if not np.isnan(g):
                gs.append(g)
        return -(np.mean(gs) if gs else -1.0)

    bounds = [(EL + 8.0, -30.0),     # theta_inf (mV)
              (0.0, 25.0),           # threshold jump fast (mV)
              (0.0, 15.0),           # threshold jump slow (mV)
              (EL - 5.0, -40.0),     # Vreset (mV)
              (1.0, 6.0)]            # t_ref (ms)
    res = differential_evolution(obj, bounds, seed=seed, popsize=de_popsize,
                                 maxiter=de_maxiter, tol=0.01, polish=True,
                                 mutation=(0.5, 1.0), recombination=0.7, init="sobol")
    model = make_params(res.x)
    model["fit_gamma"] = float(-res.fun)
    model["subthreshold"] = {k: sub[k] for k in ("C", "gL", "EL", "r_in_Mohm", "eta_amp")}
    return model


def simulate(model, stimulus):
    I = np.asarray(stimulus["i_pA"], float)
    dt_ms = stimulus["dt_ms"]
    spk = G.simulate_spikes(model, I, dt_ms)
    return {"spike_times_ms": spk}
