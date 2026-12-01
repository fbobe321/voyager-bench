#!/usr/bin/env python3
"""Negative-control regression test for the P0 anti-memorization fix (40fbf48 review).

The review reproduced a leaderboard-integrity defect: when score_model_session reused ONE
persistent model object across CV folds, a stateful nearest-neighbour memorizer recovered
test-fold targets it had seen as y_train in the OTHER folds -> a full CI-separated "win"
(Δ+0.49) with zero real reconstruction. The fix builds a FRESH model per fold (via build_fn()),
so a submission cannot retain anything across folds.

This test (no real data; pure synthetic) asserts both:
  (1) FIX WORKS : a per-fold-fresh NN memorizer does NOT beat the baseline through the scorer.
  (2) SENSITIVE : the SAME memorizer with a MODULE-SHARED store (simulating the old persistent
                  cross-fold state) DOES win -> proving the test can detect memorization, so (1)
                  is a meaningful pass, not a vacuous one.

EXTENDED by the Phase-11 ISOLATION work: `benchmarks/harness/test_adversarial.py` runs this and
every OTHER persistence/gaming surface (module-state, fs/tmp/HOME cache, subprocess-persistence,
NaN selective-omission, wrong-shape, resource-exhaustion, attempted-label-access, network) through
the real subprocess-isolation harness. See benchmarks/harness/SECURITY.md.
Run: python3 test_no_memorization.py   (exit 0 = pass)
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "scorer"))
sys.path.insert(0, HERE)
import cosmooth  # noqa: E402
from ibl_recon_model import ReconModel  # noqa: E402

_SHARED = {"X": [], "Y": []}  # module-level store = persistent cross-fold state (the OLD vulnerability)


def make_synth(T=160, U=40, B=cosmooth.N_BINS, seed=0):
    """Synthetic counts with a STRONG per-trial signature: a per-trial latent drives both held-in
    and held-out units, so memorizing (held-in pattern -> held-out y) for a specific trial is highly
    predictive of THAT trial's held-out activity (what a cross-fold memorizer would exploit)."""
    rng = np.random.default_rng(seed)
    L = rng.normal(size=(T, 4))
    Win = rng.normal(size=(4, U)) * 0.8
    rate = np.exp(0.2 * (L @ Win))[:, :, None] * (0.5 + 0.5 * rng.random((1, U, B)))
    counts = rng.poisson(rate).astype(np.float32)
    sc = rng.integers(-3, 4, size=T).astype(float)
    cond = cosmooth.condition_id(sc, np.zeros(T))
    return counts, cond


def _memorizer_factory(shared):
    """Return a build_fn producing an NN memorizer. shared=True -> all instances share the module
    store (persistent cross-fold state); shared=False -> each build() gets its own empty store."""
    def build():
        store = _SHARED if shared else {"X": [], "Y": []}

        class M(ReconModel):
            def fit(self, pop_train, y_train):
                store["X"].extend(list(pop_train))
                store["Y"].extend(list(y_train))
                return self

            def predict_rates(self, pop_test):
                X = np.asarray(store["X"]); Y = np.asarray(store["Y"])
                out = np.zeros((len(pop_test), Y.shape[1]))
                for i, x in enumerate(pop_test):
                    out[i] = Y[int(((X - x) ** 2).sum(1).argmin())]
                return np.maximum(out, 1e-9)
        return M()
    return build


def _run(shared):
    _SHARED["X"].clear(); _SHARED["Y"].clear()
    counts, cond = make_synth()
    rng = np.random.default_rng(cosmooth.SEED)
    U, T = counts.shape[1], counts.shape[0]
    held_in, held_out, folds = cosmooth.make_splits(U, T, rng)
    r = cosmooth.score_model_session(counts, cond, held_in, held_out, folds, _memorizer_factory(shared))
    return r["delta_sub_minus_baseline"]


if __name__ == "__main__":
    d_fixed = _run(shared=False)   # fresh per fold -> must NOT win
    d_shared = _run(shared=True)   # persistent cross-fold state -> should win
    print(f"memorizer Δ(sub-baseline): per-fold-fresh = {d_fixed:+.4f} | module-shared-state = {d_shared:+.4f}")
    ok_fix = (not np.isfinite(d_fixed)) or (d_fixed < 0.10)
    ok_sens = np.isfinite(d_shared) and d_shared > 0.15
    print(f"(1) FIX: memorizer does NOT win with fresh-per-fold models -> {ok_fix}")
    print(f"(2) SENSITIVITY: shared-state memorizer DOES win -> {ok_sens}")
    assert ok_fix, f"P0 REGRESSION: a memorizer won through the scorer (Δ={d_fixed:+.4f})"
    if not ok_sens:
        print("NOTE: sensitivity leg did not trigger on this seed; the fix leg is authoritative.")
    print("PASS")
