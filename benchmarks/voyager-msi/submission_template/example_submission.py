#!/usr/bin/env python3
"""Example VOYAGER-MSI submission -- the reviewed empirical-Bayes reference, as an MSIModel.

A submission is a Python module exposing `build() -> MSIModel`. evaluate.py calls:
    fit(train)                 # train = enriched connection dicts (allowed covariates +
                               #         measurement-half repeats + frozen leave-exp-out EB
                               #         components mu_type/tau2/sw2/subclass_resid_var).
                               #         NO truth-half target is ever present.
    predict_efficacy(conn, k)  # Track A/B/D: yhat from conn's own first-k measurement trials
    select_order(conns)        # Track C: truth-free per-connection score (higher=measure earlier)

This example defers to EBReferenceModel (the reviewed EB shrinkage baseline). Replace it with
your own MSIModel to attack the open headroom:
  * Track A k>=2 efficiency (beat A1_matched's ~+0.02-0.03 heteroscedastic gain), or
  * Track C: a feasible, truth-free selector that CI-separably beats the subclass proxy toward
    the oracle (feasible selectors to date ~= the proxy; the oracle f80=0.3 is UNREACHED).

LEAKAGE: never read a truth-half target; never use a forbidden covariate
(psp_amplitude / psc_amplitude / psp_rise_time / psp_decay_tau / dynamics).
"""
import os
import sys

# import the MSIModel interface from the bench dir (one level up)
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from msi_model import EBReferenceModel  # noqa: E402


def build():
    """Return an MSIModel instance. Required entry point."""
    return EBReferenceModel()


if __name__ == "__main__":
    m = build()
    print(f"built {type(m).__name__}: architecture={m.architecture!r}")
    print("predict_efficacy / select_order ready; score via "
          "benchmarks/voyager-msi/evaluate.py --submission <this file> <track> [k]")
