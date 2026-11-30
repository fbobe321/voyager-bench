"""
Bridge a `NeuralModel` to the FROZEN bench-001 scorer without touching the scoring rule.

`benchmarks/obri-bench-001/evaluate.py` scores a "submission" object that exposes
`fit(fit_epoch) -> model` and `simulate(model, stimulus) -> prediction`. This module wraps
a NeuralModel instance in exactly that shape, so `evaluate.score_submission(...)` runs it
verbatim (frozen metric, frozen split, frozen leak gate, frozen reliability gating).

The adapter is the ONLY translation layer. It does not score, split, or load data.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from typing import Any, Mapping

from .neural_model import NeuralModel, normalize_metadata

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH001 = os.path.abspath(os.path.join(HERE, "..", "obri-bench-001"))


def load_frozen_evaluator():
    """Import the frozen bench-001 evaluate.py module (the scoring rule), unchanged."""
    if BENCH001 not in sys.path:
        sys.path.insert(0, BENCH001)
    spec = importlib.util.spec_from_file_location(
        "obri_bench001_evaluate", os.path.join(BENCH001, "evaluate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _SubmissionShim:
    """Presents a NeuralModel to the frozen scorer in its expected fit()/simulate() shape."""

    def __init__(self, model: NeuralModel):
        self._model = model

    def fit(self, fit_epoch: Mapping[str, Any]) -> NeuralModel:
        self._model.fit(fit_epoch)
        return self._model  # handed straight back to simulate() by the frozen scorer

    def simulate(self, model: NeuralModel, stimulus: Mapping[str, Any]):
        inputs = stimulus["i_pA"]  # injected current, pA
        return model.predict(inputs, normalize_metadata(stimulus))


def as_submission(model: NeuralModel) -> _SubmissionShim:
    """Wrap a NeuralModel so it can be passed to evaluate.score_submission / score_cell."""
    return _SubmissionShim(model)
