#!/usr/bin/env python3
"""Submission DRIVERS executed INSIDE the isolated child subprocess.

This module is TRUSTED harness code, but it runs in the SAME (already-hardened, network-blocked,
resource-limited, fresh-per-unit) interpreter as the untrusted submission. Its only job is to
drive the submission's declared interface (build -> fit -> predict) over the allowed inputs and
hand back ONLY the numeric predictions. It must NEVER be given -- and therefore can never leak --
the held-out TEST targets: the parent (which holds the eval labels) passes exactly the allowed
inputs through `arrays` / `meta` and scores the returned predictions itself.

A driver takes (build, arrays, meta) and returns a dict[str, np.ndarray] (the response, written
back as an allow_pickle=False .npz). `build` is the submission's `build()` factory.
"""
from __future__ import annotations

import numpy as np


def ibl_fold(build, arrays, meta):
    """VOYAGER-IBL-RECON, ONE CV fold. A FRESH submission model is built here, in a FRESH
    interpreter, for this fold only: nothing (module state, in-process cache, /dev/shm handle it
    opened, a child it forked into this process group) can survive to the next fold.

    Inputs (allowed only):
      Zc_tr : (ntr*B, n_held_in)  z-scored, gaussian-smoothed held-in population, TRAIN trials
      Y_tr  : (ntr*B, n_held_out) held-out-neuron spike counts, TRAIN trials (legitimate fit target)
      Zc_te : (nte*B, n_held_in)  held-in population, TEST trials
    Returns {"lam": (nte*B, n_held_out)} predicted Poisson rates. The TEST targets Y_te are never
    passed in; the parent scores `lam` against them.
    """
    model = build()
    model.fit(arrays["Zc_tr"], arrays["Y_tr"])
    lam = np.asarray(model.predict_rates(arrays["Zc_te"]), dtype=float)
    return {"lam": lam}


def msi_predict(build, arrays, meta):
    """VOYAGER-MSI Track A/B/D. fit() on DEV connections, then predict_efficacy() per EVAL
    connection at the enforced budget k. conns carry ONLY allowed covariates + the (already
    budget-truncated) measurement half -- never the truth half. Returns {"yhat": (n_eval,)}."""
    k = int(meta["k"])
    model = build()
    model.fit(list(meta["dev_conns"]))
    eval_conns = list(meta["eval_conns"])
    out = np.full(len(eval_conns), np.nan, dtype=float)
    for i, c in enumerate(eval_conns):
        try:
            out[i] = float(model.predict_efficacy(c, k))
        except Exception:
            out[i] = np.nan  # a per-connection failure is an invalid prediction -> floored upstream
    return {"yhat": out}


def msi_select(build, arrays, meta):
    """VOYAGER-MSI Track C. fit() on DEV, then a TRUTH-FREE select_order() over EVAL connections
    (trial access already capped upstream). Returns {"order": (n_eval,)} (higher = measure earlier)."""
    model = build()
    model.fit(list(meta["dev_conns"]))
    eval_conns = list(meta["eval_conns"])
    try:
        order = np.asarray(model.select_order(eval_conns), dtype=float)
    except Exception:
        order = np.full(len(eval_conns), np.nan, dtype=float)
    if order.shape != (len(eval_conns),):
        order = np.full(len(eval_conns), np.nan, dtype=float)
    return {"order": order}
