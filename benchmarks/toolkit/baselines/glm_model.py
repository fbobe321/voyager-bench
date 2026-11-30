"""
Reference baseline (b) -- LINEAR-NONLINEAR / GLM model, architecture class "statistical-glm".

A deliberately DIFFERENT architecture class from the AdEx biophysical model (PRD VB-04 /
architecture-neutrality): no ODE, no biophysical state, pure NumPy. It is a linear-nonlinear
(LN) spiking predictor:

    1. Design: at each time bin, a short causal window of the injected current (plus its
       running mean) is the feature vector -> a linear filter (ridge regression) predicts a
       spike drive.
    2. Nonlinearity: a deterministic threshold on the linear drive (calibrated on the fit
       epoch so the predicted spike fraction matches the observed one) with an absolute
       refractory period emits spike times.

This model receives EXACTLY the same input information as the AdEx baseline (PRD 6.4):
the noise fit epoch (current + recorded spikes) and, at prediction, the held-out current
ONLY. Both are scored through the identical frozen interface. No heavy deps (numpy only).
"""
from __future__ import annotations

import json
from typing import Any, Mapping, Sequence

import numpy as np

from ..neural_model import NeuralModel


def _design(i_pA, dt_ms, n_lags, lag_stride):
    """Causal current-history design matrix. Row t = [i(t), i(t-s), i(t-2s), ..., mean_i]."""
    i = np.asarray(i_pA, float)
    n = i.size
    cols = []
    for L in range(n_lags):
        shift = L * lag_stride
        c = np.empty(n)
        if shift == 0:
            c[:] = i
        else:
            c[:shift] = i[0]
            c[shift:] = i[:n - shift]
        cols.append(c)
    # slow running mean (captures adaptation/DC level) over ~50 ms
    win = max(1, int(round(50.0 / dt_ms)))
    kern = np.ones(win) / win
    run = np.convolve(i, kern, mode="same")
    cols.append(run)
    cols.append(np.ones(n))  # bias
    return np.column_stack(cols)


class GLMModel(NeuralModel):
    """Linear-nonlinear spiking model (statistical architecture class)."""

    architecture = "statistical-glm"
    training_method = "ridge-regression linear filter + rate-calibrated threshold (LN)"

    def __init__(self, n_lags: int = 8, lag_ms: float = 2.0, ridge: float = 10.0,
                 refractory_ms: float = 3.0):
        self.n_lags = n_lags
        self.lag_ms = lag_ms
        self.ridge = ridge
        self.refractory_ms = refractory_ms
        self.weights = None
        self.threshold = None
        self._dt_ms_fit = None

    # ------------------------------------------------------------------ NeuralModel API
    def fit(self, training_data: Mapping[str, Any]) -> "GLMModel":
        sweeps = training_data["noise1_sweeps"]
        X_all, y_all = [], []
        spike_fracs = []
        for s in sweeps:
            dt_ms = float(s.get("dt_ms", s["dt_s"] * 1e3))
            self._dt_ms_fit = dt_ms
            lag_stride = max(1, int(round(self.lag_ms / dt_ms)))
            X = _design(s["i_pA"], dt_ms, self.n_lags, lag_stride)
            n = X.shape[0]
            y = np.zeros(n)
            spk_s = np.asarray(s["spk_t_s"], float)
            idx = np.clip((spk_s * 1e3 / dt_ms).astype(int), 0, n - 1)
            y[idx] = 1.0
            X_all.append(X); y_all.append(y)
            spike_fracs.append(y.mean())
        X = np.vstack(X_all); y = np.concatenate(y_all)
        # ridge regression: (X'X + lambda I) w = X'y   (bias column unpenalized)
        p = X.shape[1]
        reg = self.ridge * np.eye(p)
        reg[-1, -1] = 0.0
        w = np.linalg.solve(X.T @ X + reg, X.T @ y)
        self.weights = w
        drive = X @ w
        target_frac = float(np.mean(spike_fracs))
        # threshold at the (1 - target_frac) quantile so predicted spike fraction ~ observed
        q = np.clip(1.0 - target_frac, 0.0, 1.0)
        self.threshold = float(np.quantile(drive, q)) if drive.size else 0.0
        return self

    def predict(self, inputs: Sequence[float], metadata: Mapping[str, Any]):
        if self.weights is None:
            raise RuntimeError("GLMModel.predict called before fit()")
        dt_ms = float(metadata["dt_ms"])
        lag_stride = max(1, int(round(self.lag_ms / dt_ms)))
        X = _design(inputs, dt_ms, self.n_lags, lag_stride)
        drive = X @ self.weights
        above = drive >= self.threshold
        refr = int(round(self.refractory_ms / dt_ms))
        spikes_ms = []
        last = -(10 ** 9)
        # local-maxima crossings above threshold, with refractory
        for k in range(1, len(drive) - 1):
            if above[k] and drive[k] >= drive[k - 1] and drive[k] > drive[k + 1]:
                if k - last >= refr:
                    spikes_ms.append(k * dt_ms)
                    last = k
        return {"spike_times_ms": spikes_ms}

    def n_params(self) -> int:
        return 0 if self.weights is None else int(self.weights.size)

    # ------------------------------------------------------------------ persistence
    def save(self, path: str) -> None:
        with open(path, "w") as f:
            json.dump({"architecture": self.architecture,
                       "weights": None if self.weights is None else self.weights.tolist(),
                       "threshold": self.threshold, "n_lags": self.n_lags,
                       "lag_ms": self.lag_ms, "ridge": self.ridge,
                       "refractory_ms": self.refractory_ms}, f)

    @classmethod
    def load(cls, path: str) -> "GLMModel":
        with open(path) as f:
            d = json.load(f)
        m = cls(n_lags=d["n_lags"], lag_ms=d["lag_ms"], ridge=d["ridge"],
                refractory_ms=d["refractory_ms"])
        m.weights = None if d["weights"] is None else np.asarray(d["weights"], float)
        m.threshold = d["threshold"]
        return m


def build() -> GLMModel:
    """Factory used by the CLI (`--model glm`)."""
    return GLMModel()
