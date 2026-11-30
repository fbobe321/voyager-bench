"""
OBRI Bench 003 -- example submission (the reference own-animal causal map, M_individual).

A submission exposes one function:

    predict_condition(session, held_col_idx) -> per-cell scores
        session:      the loaded session dict (analyze.load_session output) with keys
                      act (N x C binary activation), cents (N x 3 ROI centroids),
                      cur (C currents), ch (C channel labels), epos (electrode positions),
                      rid (N roi_id_source).  The held-out condition's OWN column
                      act[:, held_col_idx] must NOT be used (no leakage).
        held_col_idx: the column index of the withheld (channel, current) condition.
        returns:      length-N float scores (higher = more likely to be activated in the
                      held-out condition), scored by ROC-AUC against the true labels.

This example reproduces the committed M_individual: each cell's mean measured response to
the SAME electrode at the OTHER currents (current-interpolation within a probed electrode)
-> it reproduces the committed per-session AUCs (primary 0.868). A real submission replaces
this with its own model of the animal's causal recruitment map.
"""
import numpy as np


def predict_condition(session, held_col_idx):
    act, ch, cur = session["act"], session["ch"], session["cur"]
    k, I = ch[held_col_idx], cur[held_col_idx]
    C = act.shape[1]
    # same electrode, OTHER currents (never the held-out column itself -> no leakage)
    same_ch = np.where((ch == k) & (np.arange(C) != held_col_idx))[0]
    return act[:, same_ch].mean(1).astype(float)
