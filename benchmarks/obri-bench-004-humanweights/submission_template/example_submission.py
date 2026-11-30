"""
OBRI Bench 004 -- example submission (the leak-free global-mean floor).

A submission exposes two functions:

    fit(train_rows) -> model
        train_rows: list of dicts, one per training edge, each with keys
            row_index, cellid_pre, cellid_post, patientid, clusterid, sliceid,
            distance, amp_mV   (amp_mV is the measured EPSP amplitude target)

    predict(model, heldout_rows) -> list/array of float amplitudes (mV)
        heldout_rows: same dicts but WITHOUT amp_mV (held-out targets are never
        shown to the submission). Return one predicted amplitude per held-out row,
        in the SAME order as heldout_rows.

This example predicts the training-set mean amplitude for every held-out edge.
Under the grouped-BY-PATIENT split the held-out patients are unseen, so this is
exactly the leak-free global-mean floor a real method must beat. It demonstrates
the pipeline end-to-end and makes the honest point: with whole patients held out,
there is no within-patient/within-session offset to exploit.
"""
import numpy as np


def fit(train_rows):
    amps = [r["amp_mV"] for r in train_rows]
    return {"mean_amp_mV": float(np.mean(amps))}


def predict(model, heldout_rows):
    return np.full(len(heldout_rows), model["mean_amp_mV"], dtype=float)
