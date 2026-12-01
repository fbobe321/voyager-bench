#!/usr/bin/env python3
"""MSIModel -- the thin submission interface for VOYAGER-MSI (DESIGN.md §6.2).

A sibling of the toolkit's single-neuron `NeuralModel`. `NeuralModel` is a
current->spike-timing interface and does NOT fit the per-edge efficacy-map task, so MSI
defines its own small interface. A submission ships a module exposing `build() -> MSIModel`
(or an MSIModel subclass with a no-arg constructor).

LEAKAGE CONTRACT (enforced by evaluate.py + declared in the submission manifest):
  * `fit(train)` sees ONLY, for TRAIN experiments: each connection's ALLOWED covariates
    (pre/post cre_type + cell_class, geometry, pre/post intrinsic ephys from separate steps)
    and its MEASUREMENT-half repeats. NEVER the TRUTH-half target, NEVER EVAL experiments.
  * `predict_efficacy(conn, k)` (Tracks A/B/D) sees ONLY connection `conn`'s own
    measurement-half trials (first k) + its allowed covariates; returns a scalar yhat.
  * `select_order(conns)` (Track C) returns a TRUTH-FREE ranking signal over connections
    (higher = measure earlier); it may use allowed covariates and, for a declared
    "spend-1-trial" variant, one measurement trial/edge. NEVER truth, NEVER eval info.

FORBIDDEN covariates (leakage G3 -- anything derived from the pulse response itself):
  psp_amplitude, psc_amplitude, psp_rise_time, psp_decay_tau, dynamics.

This module has NO data dependency and imports anywhere (CPU, pure-python).
"""
from __future__ import annotations
import abc
from typing import Any, Mapping, Sequence

# the forbidden-covariate list is frozen here so a submission (and the validator) can import it
FORBIDDEN_COVARIATES = (
    "psp_amplitude", "psc_amplitude", "psp_rise_time", "psp_decay_tau", "dynamics",
)


class MSIModel(abc.ABC):
    """Architecture-neutral interface for a Minimum-Sufficient-Information submission."""

    architecture: str = "unspecified"      # "empirical-bayes" / "hierarchical" / "gbrt" / ...
    training_method: str = "unspecified"

    @abc.abstractmethod
    def fit(self, train: Sequence[Mapping[str, Any]]) -> "MSIModel":
        """Fit on TRAIN-experiment connections (allowed covariates + measurement-half repeats).
        Must NOT read any truth-half target and must NOT see EVAL experiments. Returns self."""
        raise NotImplementedError

    @abc.abstractmethod
    def predict_efficacy(self, conn: Mapping[str, Any], k: int) -> float:
        """Tracks A/B/D. Predict connection `conn`'s held-out TRUTH-half mean efficacy using
        ONLY the first `k` of its own measurement-half trials + its allowed covariates."""
        raise NotImplementedError

    def select_order(self, conns: Sequence[Mapping[str, Any]]):
        """Track C (optional). Return a truth-free score per connection (higher = measure
        earlier). Default: not implemented (a fidelity-only submission may omit this)."""
        raise NotImplementedError("this submission does not implement Track C select_order")

    # round-trip, like NeuralModel (optional; default no-op persistence)
    def save(self, path: str) -> None:  # pragma: no cover - optional
        import pickle, io
        with open(path, "wb") as fh:
            pickle.dump(self, fh)

    @classmethod
    def load(cls, path: str) -> "MSIModel":  # pragma: no cover - optional
        import pickle
        with open(path, "rb") as fh:
            return pickle.load(fh)


class EBReferenceModel(MSIModel):
    """The reviewed empirical-Bayes shrinkage baseline, exposed as an MSIModel so a submitter
    can see a concrete, passing reference. It reproduces the frozen scorer's combined(k):
    yhat = mu_type + w*(xk - mu_type), w = tau2/(tau2 + sw2/k). mu_type / tau2 / sw2 are fit
    leave-experiment-out by the FROZEN scorer (scorer/msi.py), so this model is a thin wrapper
    that defers to those train-fold scalars rather than re-deriving them (no metric drift).

    NOTE: because the EB prior + variance components are produced by the frozen leave-exp-out
    scorer, the official EB baseline numbers come from scorer/msi.py directly (see
    evaluate.py::reference_table). This class exists as the canonical *example* of the
    MSIModel contract, not as a second implementation of the metric."""

    architecture = "empirical-bayes"
    training_method = "leave-experiment-out shrinkage (type prior + within-connection trial variance)"

    def __init__(self):
        self._mu_type = None
        self._tau2 = None
        self._sw2 = None

    def fit(self, train):  # the frozen scorer fits the EB components; this is a declared no-op
        return self

    def predict_efficacy(self, conn, k):
        import numpy as np
        m = np.asarray(conn["meas"], float)
        kk = min(k, len(m))
        if kk < 1:
            return float(conn.get("mu_type", np.nan))
        xk = float(m[:kk].mean())
        mu = float(conn["mu_type"]); tau2 = float(conn["tau2"]); sw2 = float(conn["sw2"])
        w = tau2 / (tau2 + sw2 / kk)
        return mu + w * (xk - mu)

    def select_order(self, conns):
        # the reviewed FEASIBLE proxy: subclass residual-variance (higher = measure earlier)
        return [float(c.get("subclass_resid_var", 0.0)) for c in conns]
