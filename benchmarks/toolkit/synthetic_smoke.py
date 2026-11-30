"""
Synthetic interface-wiring smoke for the Voyager Bench toolkit.

PURPOSE: prove that a NeuralModel -> adapter -> FROZEN scoring path is wired correctly,
WITHOUT the Allen raw data (which is link-not-mirror and absent in most containers). It
fabricates a tiny current-clamp recording from a known AdEx, then runs each baseline through
the exact NeuralModel contract and scores it with the FROZEN metric (`_adex().gamma_factor`) and
the FROZEN prediction normalizer (`evaluate._prediction_to_spike_times_ms`).

THE GAMMA NUMBERS HERE ARE ON SYNTHETIC DATA. They are a wiring/sanity check ONLY and are
NEVER a biological score. Every emitted record is flagged verification.synthetic = true.
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_EXP = os.path.abspath(os.path.join(HERE, "..", "..", "experiments", "EXP-NEURON-RECON"))

from .neural_model import NeuralModel, normalize_metadata  # noqa: E402
from .scorer_adapter import load_frozen_evaluator  # noqa: E402


def _adex():
    """Lazy import of the frozen metric/integrator (pulls in scipy)."""
    if _EXP not in sys.path:
        sys.path.insert(0, _EXP)
    import adex
    return adex

GT_PARAMS = (120.0, 6.0, -70.0, -50.0, 2.0, 2.0, 80.0, 120.0, -55.0)
DELTA_MS = 3.0


def _ou_current(n, dt_ms, rng, tau_ms=5.0, mu=180.0, sigma=160.0):
    """Ornstein-Uhlenbeck injected-current waveform (pA)."""
    i = np.empty(n)
    i[0] = mu
    a = dt_ms / tau_ms
    s = sigma * np.sqrt(2 * a)
    noise = rng.standard_normal(n)
    for k in range(1, n):
        i[k] = i[k - 1] + a * (mu - i[k - 1]) + s * noise[k]
    return i


def _make_sweep(sweep, dur_s, dt_ms, rng, seed_offset):
    n = int(dur_s / (dt_ms / 1e3))
    i_pA = _ou_current(n, dt_ms, np.random.default_rng(1000 + seed_offset))
    spk_ms, vm = _adex().integrate_adex(i_pA, dt_ms, GT_PARAMS, return_vm=True)
    t_s = np.arange(n) * (dt_ms / 1e3)
    return {
        "sweep": sweep, "dt_s": dt_ms / 1e3, "dt_ms": dt_ms,
        "i_pA": i_pA, "v_mV": vm, "t_s": t_s,
        "spk_t_s": spk_ms / 1e3, "spk_t_ms": spk_ms,
        "t_total_s": dur_s,
    }


def make_synthetic_cell(dur_s=2.0, dt_ms=0.1, n_fit=2, n_heldout=2, rng=None):
    """A synthetic cell in the exact bench-001 fit_epoch / held-out-stimulus shape."""
    rng = rng or np.random.default_rng(0)
    fit_sweeps = [_make_sweep(i, dur_s, dt_ms, rng, i) for i in range(n_fit)]
    held = [_make_sweep(100 + j, dur_s, dt_ms, rng, 500 + j) for j in range(n_heldout)]
    fit_epoch = {"cell_id": "SYNTH-0001", "cre": "synthetic", "layer": "n/a",
                 "epoch_s": [0.0, dur_s], "noise1_sweeps": fit_sweeps}
    stimuli = [{"sweep": s["sweep"], "dt_s": s["dt_s"], "dt_ms": s["dt_ms"],
                "i_pA": s["i_pA"], "t_s": s["t_s"], "t_total_s": s["t_total_s"]} for s in held]
    targets = {s["sweep"]: {"spk_t_ms": s["spk_t_ms"], "t_total_s": s["t_total_s"]} for s in held}
    return fit_epoch, stimuli, targets


def run_model(model: NeuralModel, fit_epoch, stimuli, targets):
    """Fit + predict + score through the FROZEN normalizer and FROZEN gamma metric.
    Returns (fidelity_dict, efficiency_dict)."""
    ev = load_frozen_evaluator()  # frozen bench-001 evaluate.py (for the normalizer)
    t0 = time.perf_counter()
    model.fit(fit_epoch)
    fit_wall_s = time.perf_counter() - t0

    gammas, lat = [], []
    for stim in stimuli:
        tp = time.perf_counter()
        pred = model.predict(stim["i_pA"], normalize_metadata(stim))
        lat.append((time.perf_counter() - tp) * 1e3)
        model_ms = ev._prediction_to_spike_times_ms(pred, stim)  # FROZEN normalizer
        tgt = targets[stim["sweep"]]
        g = _adex().gamma_factor(tgt["spk_t_ms"], model_ms, tgt["t_total_s"], DELTA_MS)
        if not np.isnan(g):
            gammas.append(float(g))

    try:
        import resource
        peak_rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    except Exception:
        peak_rss_mb = None

    fidelity = {
        "mean_gamma": round(float(np.mean(gammas)), 4) if gammas else None,
        "n_cells": 1,
        "note": "SYNTHETIC wiring smoke -- NOT a biological score",
    }
    efficiency = {
        "param_count": model.n_params(),
        "predict_latency_ms_per_sweep": round(float(np.mean(lat)), 3) if lat else None,
        "fit_wall_s": round(fit_wall_s, 3),
        "peak_rss_mb": round(peak_rss_mb, 1) if peak_rss_mb else None,
    }
    return fidelity, efficiency
