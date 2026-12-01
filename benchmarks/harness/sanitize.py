#!/usr/bin/env python3
"""Invalid-prediction handling for UNTRUSTED Voyager-Bench submissions (shared, TRUSTED parent-side).

THREAT: a submission can try to improve its score by SELECTIVE OMISSION -- return NaN / inf /
missing / wrong-shape predictions for the cases it would score POORLY on, so a downstream
bootstrap that masks non-finite values silently drops them and computes the metric on the easy
subset only. (IBL: a NaN neuron poisons a whole mouse -> the mouse is dropped from the bootstrap.
MSI: `cluster_boot_r2` does `ok = isfinite(pred) & isfinite(true)` -> non-finite predictions are
dropped.) Either way the attacker is REWARDED for omitting hard cases.

RULE (owner directive S3.3): invalid predictions must be PENALIZED, never dropped-to-help. An
invalid prediction is replaced by the NULL/FLOOR prediction for that case (the mean-rate null for
IBL co-bps -> co-bps 0; the type-prior mu_type for MSI R^2 -> the baseline floor). The case still
counts, so the aggregate is pulled toward the floor rather than computed on a favourable subset.

These are pure, deterministic, numpy-only helpers. They run in the TRUSTED parent (they never
execute submission code); the submission's raw output is the only tainted input and it is coerced
to a finite array of the exact expected shape before it can touch the scorer.
"""
from __future__ import annotations

import numpy as np


def coerce_matrix(raw, expected_shape, *, strict=False):
    """Coerce a submission's rate matrix to a finite-marked array of `expected_shape`.

    Returns (arr, any_invalid) where `arr` is float64 of shape `expected_shape`:
      * wrong shape / None / non-array  -> all-NaN array (whole output invalid), any_invalid=True
        (unless `strict`, in which case a wrong shape RAISES -- used ONLY on the trusted reference
        path, whose model is guaranteed to return the right shape; this preserves the historical
        hard error for an internal bug while never silently mis-scoring).
      * correct shape                   -> values passed through UNCHANGED (so a fully-finite,
        correctly-shaped reference output is byte-identical; the scorer applies its own per-column
        finiteness check and floor substitution).

    The per-column floor substitution is done by the scorer (it owns the per-case null), not here;
    this function only guarantees shape and surfaces whether anything is non-finite.
    """
    try:
        arr = np.asarray(raw, dtype=float)
    except Exception:
        arr = None
    if arr is None or arr.shape != tuple(expected_shape):
        if strict:
            raise ValueError(
                f"prediction shape {None if arr is None else arr.shape} != expected {tuple(expected_shape)}")
        return np.full(tuple(expected_shape), np.nan, dtype=float), True
    return arr, bool(not np.all(np.isfinite(arr)))


def floor_scalar_vector(yhat, floor, scorable_mask):
    """MSI Track A/B/D: replace invalid submission scalars with the per-connection FLOOR.

    `yhat`, `floor`, `scorable_mask` are 1-D arrays of equal length. For every connection that is
    SCORABLE (the reference baseline has a value there) but whose submission prediction is
    non-finite, substitute `floor` (the type prior). Connections that are not scorable (the
    baseline is NaN there too -> symmetric exclusion) are left as-is. Returns (yhat2, n_floored).

    This removes the selective-omission channel: a scorable connection can no longer be dropped by
    returning NaN; it is forced to the baseline floor and stays in the paired comparison.
    """
    yhat = np.asarray(yhat, float).copy()
    floor = np.asarray(floor, float)
    scorable_mask = np.asarray(scorable_mask, bool)
    bad = scorable_mask & ~np.isfinite(yhat)
    yhat[bad] = floor[bad]
    return yhat, int(bad.sum())


def floor_order_vector(order, scorable_mask):
    """MSI Track C: an invalid selection score must not drop a connection; rank it LAST (worst).
    Non-finite order among scorable connections -> (min finite order - 1), i.e. measured last.
    Returns (order2, n_floored)."""
    order = np.asarray(order, float).copy()
    scorable_mask = np.asarray(scorable_mask, bool)
    finite = order[np.isfinite(order)]
    worst = (float(np.min(finite)) - 1.0) if finite.size else 0.0
    bad = scorable_mask & ~np.isfinite(order)
    order[bad] = worst
    return order, int(bad.sum())
