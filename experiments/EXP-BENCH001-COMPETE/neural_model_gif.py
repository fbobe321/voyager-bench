"""
GIF / SRM model exposed through the toolkit's architecture-neutral NeuralModel interface
(benchmarks/toolkit/neural_model.py), so the EXP-BENCH001-COMPETE GIF submission can be
scored / packaged through the identical frozen-scorer path as the toolkit baselines.

Wraps experiments/EXP-BENCH001-COMPETE/gifmodel.py + submission_gif.py (no new scoring logic).
"""
from __future__ import annotations
import os, sys
from typing import Any, Mapping, Sequence
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

# the toolkit package import (relative) or a direct path import both work:
try:
    from benchmarks.toolkit.neural_model import NeuralModel  # type: ignore
except Exception:
    _TK = os.path.abspath(os.path.join(_HERE, "..", "..", "benchmarks", "toolkit"))
    if _TK not in sys.path:
        sys.path.insert(0, _TK)
    from neural_model import NeuralModel  # type: ignore

import gifmodel as G
import submission_gif as S


class GIFModel(NeuralModel):
    name = "GIF/SRM (regression-fit subthreshold + gamma-tuned adaptive threshold)"
    architecture = "reduced-gif"
    training_method = ("ridge regression of recorded Noise-1 Vm -> (C,gL,EL)+spike-triggered "
                       "current eta; adaptive-threshold spike mechanism fit by max fit-split Gamma")

    def __init__(self, de_popsize=10, de_maxiter=15, thr_fit_sweeps=1):
        self._kw = dict(de_popsize=de_popsize, de_maxiter=de_maxiter, thr_fit_sweeps=thr_fit_sweeps)
        self._model = None

    def fit(self, training_data: Mapping[str, Any]) -> "GIFModel":
        self._model = S.fit(training_data, **self._kw)
        return self

    def predict(self, inputs: Sequence[float], metadata: Mapping[str, Any]):
        I = np.asarray(inputs, float)
        dt_ms = float(metadata.get("dt_ms", metadata["dt_s"] * 1e3))
        spk = G.simulate_spikes(self._model, I, dt_ms)
        return {"spike_times_ms": spk}

    def n_params(self) -> int:
        # subthreshold: C,gL,EL + 3 eta amps (6) ; spike mech: theta_inf,2 thr amps,Vreset,t_ref (5)
        return 11

    def save(self, path: str) -> None:
        import json
        json.dump(self._model, open(path, "w"), default=float)

    @classmethod
    def load(cls, path: str) -> "GIFModel":
        import json
        obj = cls()
        obj._model = json.load(open(path))
        return obj


def build_model():
    return GIFModel()


def build():
    """Toolkit CLI entry point (`--model neural_model_gif.py`)."""
    return GIFModel()
