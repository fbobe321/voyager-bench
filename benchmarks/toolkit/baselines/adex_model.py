"""
Reference baseline (a) -- AdEx BIOPHYSICAL model, architecture class "biophysical-ode".

This WRAPS the frozen EXP-NEURON-RECON `adex` module (integrate_adex / fit_spiking /
gamma_factor). It does NOT reimplement the integrator or the fitter. It exposes that
biophysical model through the architecture-neutral `NeuralModel` interface so it is scored
through the identical path as the statistical baseline.

Passive note (equal-information, PRD 6.4): the frozen OBRI own-AdEx reference fits passive
constants (C,gL,EL) from the cell's hyperpolarizing long-square steps. Those steps are NOT
part of the Voyager Bench fit epoch handed to a submission (which is the noise-current
recording only). To receive the SAME input information as the statistical baseline, this
adapter estimates passive constants by least-squares on the SUBTHRESHOLD samples of the
noise fit epoch (C*dV/dt = -gL*(V-EL) + I, away from spikes). The spiking parameters are
then fit with the frozen `adex.fit_spiking`. So both baselines see only the noise epoch.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Mapping, Sequence

import numpy as np

from ..neural_model import NeuralModel

# Path to the frozen integrator/fitter. `adex` is imported LAZILY (it pulls in scipy via
# differential_evolution); importing this module / the toolkit must not require scipy, so the
# GLM baseline and the CLI `list`/`inspect` work in a bare env.
_EXP = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..",
                                    "experiments", "EXP-NEURON-RECON"))


def _adex():
    if _EXP not in sys.path:
        sys.path.insert(0, _EXP)
    import adex  # frozen; integrate_adex / fit_spiking reused verbatim
    return adex


DELTA_MS = 3.0
SEED = 20261127
SPIKE_THRESH_MV = -20.0  # frozen bench spike-detection threshold (for masking only)


def _estimate_passive_from_noise(sweeps):
    """Least-squares (C, gL, EL) from subthreshold noise samples.
       C dV/dt = -gL (V - EL) + I   ->   dV/dt = A*V + B*I + D
       with A=-gL/C, B=1/C, D=gL*EL/C. Solve for C=1/B, gL=-A/B, EL=D/(-A)."""
    Vs, Is, dVdt = [], [], []
    for s in sweeps:
        v = np.asarray(s["v_mV"], float)
        i = np.asarray(s["i_pA"], float)
        dt_ms = float(s.get("dt_ms", s["dt_s"] * 1e3))
        if v.size < 4:
            continue
        dv = np.gradient(v, dt_ms)  # mV/ms
        # subthreshold mask: below threshold and not adjacent to a steep spike upstroke
        mask = (v < (SPIKE_THRESH_MV - 5.0)) & (np.abs(dv) < 5.0)
        if mask.sum() < 10:
            continue
        Vs.append(v[mask]); Is.append(i[mask]); dVdt.append(dv[mask])
    if not Vs:
        return None
    V = np.concatenate(Vs); I = np.concatenate(Is); Y = np.concatenate(dVdt)
    X = np.column_stack([V, I, np.ones_like(V)])
    try:
        coef, *_ = np.linalg.lstsq(X, Y, rcond=None)
    except np.linalg.LinAlgError:
        return None
    A, B, D = coef
    if B <= 1e-9 or A >= -1e-9:
        return None
    C = 1.0 / B                 # pF  (dt in ms, I in pA, V in mV -> C in pF)
    gL = -A / B                 # nS
    EL = D / (-A)               # mV
    if not (1.0 < C < 2000.0 and 0.1 < gL < 200.0 and -95.0 < EL < -40.0):
        return None
    return float(C), float(gL), float(EL)


class AdExModel(NeuralModel):
    architecture = "biophysical-ode"
    training_method = ("passive: subthreshold least-squares on the noise epoch; "
                       "spiking: differential-evolution Gamma fit (frozen adex.fit_spiking)")

    def __init__(self, seed: int = SEED, popsize: int = 6, maxiter: int = 8):
        self.seed = seed
        self.popsize = popsize
        self.maxiter = maxiter
        self.params = None          # the 9-tuple AdEx parameter vector
        self.fit_info = None

    # ------------------------------------------------------------------ NeuralModel API
    def fit(self, training_data: Mapping[str, Any]) -> "AdExModel":
        sweeps = training_data["noise1_sweeps"]
        passive = _estimate_passive_from_noise(sweeps)
        if passive is None:
            # weakly-informed fallback so the interface still produces a prediction
            v0 = np.mean([np.median(np.asarray(s["v_mV"], float)) for s in sweeps])
            passive = (100.0, 5.0, float(v0))
        # frozen adex.fit_spiking expects dicts with i_pA, dt_s, spk_t_s(s), t_total_s
        fit_sweeps = [{
            "i_pA": np.asarray(s["i_pA"], float),
            "dt_s": float(s["dt_s"]),
            "spk_t_s": np.asarray(s["spk_t_s"], float),
            "t_total_s": float(s["t_total_s"]),
        } for s in sweeps]
        params, info = _adex().fit_spiking(fit_sweeps, passive, DELTA_MS,
                                           seed=self.seed, popsize=self.popsize,
                                           maxiter=self.maxiter)
        self.params = [float(x) for x in params]
        self.fit_info = {k: info[k] for k in info}
        return self

    def predict(self, inputs: Sequence[float], metadata: Mapping[str, Any]):
        if self.params is None:
            raise RuntimeError("AdExModel.predict called before fit()")
        i_pA = np.asarray(inputs, float)
        dt_ms = float(metadata["dt_ms"])
        spk_ms, _ = _adex().integrate_adex(i_pA, dt_ms, tuple(self.params))
        # return spike times in seconds (preferred channel); scorer also accepts ms
        return {"spike_times_s": (np.asarray(spk_ms, float) / 1e3).tolist()}

    def n_params(self) -> int:
        return 0 if self.params is None else len(self.params)

    # ------------------------------------------------------------------ persistence
    def save(self, path: str) -> None:
        with open(path, "w") as f:
            json.dump({"architecture": self.architecture, "params": self.params,
                       "fit_info": self.fit_info, "seed": self.seed}, f, default=float)

    @classmethod
    def load(cls, path: str) -> "AdExModel":
        with open(path) as f:
            d = json.load(f)
        m = cls(seed=d.get("seed", SEED))
        m.params = d["params"]
        m.fit_info = d.get("fit_info")
        return m


def build() -> AdExModel:
    """Factory used by the CLI (`--model adex`)."""
    return AdExModel()
