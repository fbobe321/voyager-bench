"""
OBRI Bench 001 -- EXAMPLE submission (trivial-null reference baseline).

This is the simplest possible valid submission: it demonstrates the fit()/simulate() contract
end-to-end and reproduces the committed `trivial-null` baseline (replay the cell's own Noise-1
spike train as the Noise-2 prediction). It does NOT model the input->output transform, so it
scores at the trivial floor -- that is the point: a real submission must beat the within-type
template, which this does not.

Replace fit() and simulate() with your own model to attack the real headroom.

Contract:
    fit(fit_epoch)            -> model
    simulate(model, stimulus) -> prediction   # here: {"spike_times_ms": [...]}
"""
import numpy as np


def fit(fit_epoch):
    """'Model' = the recorded spike train of the FIRST Noise-1 fit sweep (in ms).
    This is exactly OBRI's trivial-null baseline: a fit-epoch spike train replayed as the
    held-out prediction. No parameters are learned; nothing in Noise-2 is touched."""
    sweeps = fit_epoch["noise1_sweeps"]
    first = sweeps[0]
    return {"replay_spike_times_ms": np.asarray(first["spk_t_ms"], dtype=float),
            "cell_id": fit_epoch["cell_id"]}


def simulate(model, stimulus):
    """Ignore the held-out stimulus; emit the stored Noise-1 spike train. The scorer compares
    these against the (never-exposed) Noise-2 targets with the Gamma metric."""
    return {"spike_times_ms": model["replay_spike_times_ms"]}
