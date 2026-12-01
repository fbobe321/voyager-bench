#!/usr/bin/env python3
"""ReconModel -- the thin submission interface for VOYAGER-IBL-RECON.

A sibling of the toolkit's single-neuron `NeuralModel`. `NeuralModel` is a
current->spike-timing interface and does NOT fit the population co-smoothing task, so
IBL-RECON defines its own small interface. A submission ships a module exposing
`build() -> ReconModel` (or a ReconModel subclass with a no-arg constructor).

THE TASK (honest, binding): co-smoothing. Predict a set of HELD-OUT neurons' binned spike
counts, on HELD-OUT trials, from the SIMULTANEOUSLY-RECORDED HELD-IN population of the same
session. Scored in co-smoothing bits/spike vs a per-neuron mean-rate null (and reported vs a
condition-PSTH null). This is POPULATION / SINGLE-TRIAL neural reconstruction -- it is NOT
"individual-specific" reconstruction and NOT an individual fingerprint (see BENCHMARK.md: the
cross-mouse individual-specificity claim was DOWNGRADED by adversarial review).

LEAKAGE CONTRACT (enforced by evaluate.py's scorer + declared in the submission manifest):
  * `fit(pop_train, y_train)` sees ONLY the held-in population representation and the held-out
    neurons' counts on TRAIN trials. The held-out neurons are EXCLUDED from `pop_*` (they are
    never part of the latent input); readouts are fit on TRAIN trials only.
  * `predict_rates(pop_test)` sees ONLY the held-in population representation on the held-out
    (test) trials. It NEVER sees the held-out neurons' test counts (the target) and NEVER sees
    other trials/sessions.
  * The scorer hands the SAME z-scored, gaussian-smoothed held-in representation the frozen
    linear baseline / ceiling use, so any gain is attributable to the model, not a richer input.

`pop_*` shape: (n_trials * N_BINS, n_held_in). `y_train` / returned rates: (n_rows, n_held_out),
rows in the same (trial x bin) order. Returned values are non-negative Poisson RATES (lambda).

This module has NO data dependency and imports anywhere (CPU, pure-python + numpy).
"""
from __future__ import annotations
import abc
import os
import sys
from typing import Any

import numpy as np

# the frozen window/bins so a submission can reshape (trial x bin) rows if it wants temporal context
WIN_PRE, WIN_POST, BIN = -0.5, 1.0, 0.05
N_BINS = int(round((WIN_POST - WIN_PRE) / BIN))


class ReconModel(abc.ABC):
    """Architecture-neutral interface for a co-smoothing (population reconstruction) submission."""

    architecture: str = "unspecified"      # "reduced-rank-poisson" / "lfads" / "transformer" / ...
    training_method: str = "unspecified"
    n_bins: int = N_BINS                    # rows are blocked as n_trials x n_bins

    @abc.abstractmethod
    def fit(self, pop_train: np.ndarray, y_train: np.ndarray) -> "ReconModel":
        """Fit on one session's TRAIN fold. pop_train: (ntr*N_BINS, n_held_in) z-scored smoothed
        held-in population; y_train: (ntr*N_BINS, n_held_out) held-out-neuron spike counts. Must
        NOT read held-out test trials. Returns self. (Re-fit per fold by the scorer.)"""
        raise NotImplementedError

    @abc.abstractmethod
    def predict_rates(self, pop_test: np.ndarray) -> np.ndarray:
        """Predict held-out-neuron Poisson RATES (lambda, >=0) on the test fold from
        pop_test: (nte*N_BINS, n_held_in). Return (nte*N_BINS, n_held_out)."""
        raise NotImplementedError

    # round-trip, like NeuralModel (optional; default pickle persistence)
    def save(self, path: str) -> None:  # pragma: no cover - optional
        import pickle
        with open(path, "wb") as fh:
            pickle.dump(self, fh)

    @classmethod
    def load(cls, path: str) -> "ReconModel":  # pragma: no cover - optional
        import pickle
        with open(path, "rb") as fh:
            return pickle.load(fh)


class ReducedRankPoissonModel(ReconModel):
    """The reviewed k=8 reduced-rank Poisson reference, exposed as a ReconModel so a submitter sees
    a concrete, passing example. It reproduces the frozen scorer's own-population linear model:
    SVD the z-scored held-in population to k=8 latents, then fit a per-held-out-neuron ridge Poisson
    GLM (IRLS) latent->rate. It defers to the vendored scorer's poisson_ridge so there is no metric
    drift; this class is the canonical EXAMPLE of the contract, not a second metric implementation.

    NOTE: the official baseline co-bps numbers come from scorer/cosmooth.py::cosmooth_core directly
    (see evaluate.py::reference_table). A ReconModel scored through evaluate.py's submission path
    reproduces that number to numerical noise because it reuses the identical latent + readout."""

    architecture = "reduced-rank-poisson"
    training_method = "SVD k=8 latent + per-neuron ridge Poisson IRLS readout (train-trials only)"

    def __init__(self, k: int = 8, lam: float = 2.0):
        self.k = k
        self.lam = lam
        self._W = None
        self._betas = None

    def fit(self, pop_train, y_train):
        # vendored verbatim poisson_ridge (no metric drift); scorer dir is importable alongside us
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "scorer"))
        from cosmooth import poisson_ridge  # noqa: E402
        Zc = np.asarray(pop_train, float)
        Uu, Ss, Vt = np.linalg.svd(Zc, full_matrices=False)
        kk = min(self.k, Vt.shape[0])
        self._W = Vt[:kk].T
        Xlat = np.column_stack([np.ones(Zc.shape[0]), Zc @ self._W])
        Y = np.asarray(y_train, float)
        self._betas = [poisson_ridge(Xlat, Y[:, j], lam=self.lam) for j in range(Y.shape[1])]
        return self

    def predict_rates(self, pop_test):
        Zc = np.asarray(pop_test, float)
        Xlat = np.column_stack([np.ones(Zc.shape[0]), Zc @ self._W])
        lam = np.column_stack([np.exp(np.clip(Xlat @ b, -12, 12)) for b in self._betas])
        return lam
