#!/usr/bin/env python3
"""Example VOYAGER-IBL-RECON submission -- the reviewed reduced-rank Poisson reference, as a ReconModel.

A submission is a Python module exposing `build() -> ReconModel`. evaluate.py calls, per session
and per trial-CV fold:
    fit(pop_train, y_train)    # pop_train: (ntr*N_BINS, n_held_in) z-scored smoothed held-in
                               #            population; y_train: (ntr*N_BINS, n_held_out) held-out
                               #            neurons' spike counts on TRAIN trials. The held-out
                               #            neurons are NOT in pop_train (never part of the latent).
    predict_rates(pop_test)    # pop_test: (nte*N_BINS, n_held_in); return (nte*N_BINS, n_held_out)
                               #           non-negative Poisson RATES for the held-out neurons.

This example defers to ReducedRankPoissonModel (the reviewed k=8 reduced-rank Poisson baseline).
Replace it with your own ReconModel to attack the open headroom:
  * beat the k=8 reduced-rank Poisson baseline (~0.256 co-bps, N=26) toward the full-rank linear
    ceiling (~0.292) -- and note the rung-3 GPU pilot found NO nonlinear headroom above the LINEAR
    ceiling on this 50 ms-binned stimulus-locked metric (a documented negative; a different
    temporal prior / raw unsmoothed spikes is an untested axis, not a promised win).

HONEST FRAMING: this is POPULATION / SINGLE-TRIAL reconstruction (co-smoothing). It is NOT
individual-specific reconstruction and NOT an individual fingerprint (that claim was DOWNGRADED by
adversarial review). See ../BENCHMARK.md.

LEAKAGE: never read a held-out neuron's TEST counts (the target); the scorer never hands them to
you. Fit readouts on TRAIN trials only; the held-out neurons are excluded from pop_*.
"""
import os
import sys

# import the ReconModel interface from the bench dir (one level up)
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from ibl_recon_model import ReducedRankPoissonModel  # noqa: E402


def build():
    """Return a ReconModel instance. Required entry point."""
    return ReducedRankPoissonModel(k=8, lam=2.0)


if __name__ == "__main__":
    m = build()
    print(f"built {type(m).__name__}: architecture={m.architecture!r}")
    print("fit / predict_rates ready; score via "
          "benchmarks/voyager-ibl-recon/evaluate.py --submission <this file>")
