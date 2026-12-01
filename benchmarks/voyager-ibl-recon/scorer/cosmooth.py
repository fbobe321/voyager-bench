#!/usr/bin/env python3
"""VOYAGER-IBL-RECON -- vendored, self-contained co-smoothing scorer (CPU, LLM-free, pure-numpy/scipy).

This is a VERBATIM copy of the reviewed co-smoothing core from
`experiments/EXP-IBL-RECON/hardening.py` (+ the `baseline.py` primitives it imports). The
scoring math -- the reduced-rank Poisson latent, the condition-PSTH null, the within-condition
shuffle null, the per-neuron CBPS_SANITY blow-up drop, the pooled bits/spike reduction, every
frozen constant (SEED, K_LAT, N_SPLITS, WIN_PRE/WIN_POST/BIN, CBPS_SANITY) and every function
body -- is reproduced UNCHANGED so the benchmark metric cannot be reimplemented or drifted.

The ONLY differences from the source experiment files (public-CI safety, per the vendoring
pattern used by benchmarks/obri-bench-003-circuit/scorer and benchmarks/voyager-msi/scorer/msi.py):
  * NO network / streaming / extraction code is vendored (the DANDI byte-range streamer lives in
    the experiment's baseline.py/hardening.py `--extract`). This module only SCORES already-cached
    per-session derived arrays.
  * data access is LAZY and IBL_RECON_DATA_DIR-only (no /data3 path, no import-time crash). The
    module imports cleanly with no data present; `load_sessions()` raises a clear DataNotAvailable
    pointing at baselines.json / the experiment extractor instead of fabricating a number.
  * NO raw data is ever written or committed; the (uncommitted, gitignored) per-session cache is
    read-only.

Co-smoothing metric: co-bps = pooled (LL_model - LL_null) / (Sum spikes * ln2), Poisson, over
held-out neurons x time bins, held-out-neuron / held-out-time. Two nulls: (a) per-neuron mean
rate (standard NLB), (b) condition-PSTH (isolates single-trial structure beyond the stimulus).
Peri-stimulus window [-0.5, +1.0] s around gabor_stimulus_onset_time, 50 ms bins (30 bins),
k=8 reduced-rank latent (the baseline linear-saturation point).
"""
import os
import glob
import json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

# ----- frozen constants (verbatim from experiments/EXP-IBL-RECON/baseline.py + hardening.py) -----
WIN_PRE, WIN_POST, BIN = -0.5, 1.0, 0.05  # seconds
N_BINS = int(round((WIN_POST - WIN_PRE) / BIN))
MAX_UNITS = 90       # cap per session (CPU budget)
MIN_FR = 1.0         # Hz, drop near-silent units
K_LAT = 8            # frozen saturation point from baseline capacity sweep
N_SPLITS = 4
NFIX_IN = 30         # yield-matched fixed held-in count
NFIX_OUT = 12        # yield-matched fixed held-out count
SEED = 7
CBPS_SANITY = 6.0    # per-neuron |co-bps| above this = numerical blowup -> drop that neuron

# External users: point IBL_RECON_DATA_DIR at the local dir holding the (uncommitted) per-session
# derived .npz cache built by experiments/EXP-IBL-RECON/{baseline,hardening}.py --extract. No
# internal absolute path is baked into this vendored public copy.
DATA_DIR = os.environ.get("IBL_RECON_DATA_DIR") or os.environ.get("OBRI_DATA_DIR")


class DataNotAvailable(RuntimeError):
    """Raised when scoring needs the (uncommitted) IBL per-session cache but it is absent."""


# ----------------------------- modeling primitives (VERBATIM from baseline.py) -----------------------------
def poisson_ridge(X, y, lam=1.0, iters=25):
    """IRLS Poisson GLM with ridge (X already has intercept col). Returns beta."""
    n, p = X.shape
    beta = np.zeros(p)
    beta[0] = np.log(max(y.mean(), 1e-3))
    R = lam * np.eye(p); R[0, 0] = 0.0
    for _ in range(iters):
        eta = np.clip(X @ beta, -12, 12)
        mu = np.exp(eta)
        W = mu
        z = eta + (y - mu) / np.maximum(mu, 1e-6)
        XtW = X.T * W
        A = XtW @ X + R
        b = XtW @ z
        try:
            nb = np.linalg.solve(A, b)
        except np.linalg.LinAlgError:
            nb = np.linalg.lstsq(A, b, rcond=None)[0]
        if np.max(np.abs(nb - beta)) < 1e-6:
            beta = nb; break
        beta = nb
    return beta


def pois_ll(y, lam):
    lam = np.maximum(lam, 1e-9)
    from scipy.special import gammaln
    return np.sum(y * np.log(lam) - lam - gammaln(y + 1))


def co_bps(y, lam_model, lam_null):
    """Pooled co-smoothing bits/spike of model over a null, both (T,) count/rate arrays."""
    ll_m = pois_ll(y, lam_model)
    ll_0 = pois_ll(y, lam_null)
    ns = y.sum()
    if ns <= 0:
        return np.nan
    return (ll_m - ll_0) / (ns * np.log(2))


def smooth(x, sigma=1.5):
    from scipy.ndimage import gaussian_filter1d
    return gaussian_filter1d(x, sigma, axis=-1, mode="nearest")


def condition_id(sc, ch):
    # bucket signed contrast into 7 levels x choice sign
    levels = np.array([-1, -0.25, -0.0625, 0, 0.0625, 0.25, 1.0])
    b = np.argmin(np.abs(sc[:, None] - levels[None, :]), axis=1)
    cs = (ch > 0).astype(int)
    return b * 2 + cs


# ----------------------------- co-smoothing core (VERBATIM from hardening.py) ------------------------------
def _pooled(num, den):
    return (num / (den * np.log(2))) if den > 0 else np.nan


def cosmooth_core(counts, cond, held_in, held_out, folds, rng,
                  k=K_LAT, do_shuffle=True, do_ceiling=False):
    """Pooled co-bps for own-population latent model, PSTH null, shuffle null,
    and (optional) full-rank linear ceiling. Returns dict of co-bps numbers.
    counts: (T,U,B). held_in/held_out: unit index arrays. folds: list of trial idx.
    Per-neuron contributions with |co-bps| > CBPS_SANITY are dropped from ALL keys
    (sparse-neuron GLM extrapolation blowups; <1% of neurons)."""
    B = counts.shape[2]
    keys = ["cosmooth_vs_mean", "psth_vs_mean", "shuffle_vs_mean"]
    if do_ceiling:
        keys.append("ceiling_vs_mean")
    acc = {kk: [0.0, 0.0] for kk in keys}
    n_eval_neurons = 0
    n_dropped = 0

    for f in range(len(folds)):
        te = folds[f]
        trn = np.concatenate([folds[j] for j in range(len(folds)) if j != f])
        if len(te) < 5 or len(trn) < 15:
            continue
        ntr, nte = len(trn), len(te)
        Hin_tr = smooth(counts[np.ix_(trn, held_in)].astype(float))
        Hin_te = smooth(counts[np.ix_(te, held_in)].astype(float))
        Xin_tr = Hin_tr.transpose(0, 2, 1).reshape(ntr * B, len(held_in))
        Xin_te = Hin_te.transpose(0, 2, 1).reshape(nte * B, len(held_in))
        mu = Xin_tr.mean(0); sd = Xin_tr.std(0) + 1e-6
        Zc_tr = (Xin_tr - mu) / sd
        Zc_te = (Xin_te - mu) / sd
        Uu, Ss, Vt = np.linalg.svd(Zc_tr, full_matrices=False)
        kk = min(k, Vt.shape[0])
        W = Vt[:kk].T
        Xlat_tr = np.column_stack([np.ones(ntr * B), Zc_tr @ W])
        Xlat_te = np.column_stack([np.ones(nte * B), Zc_te @ W])
        # full-rank linear ceiling design (all held-in dims)
        if do_ceiling:
            Xfr_tr = np.column_stack([np.ones(ntr * B), Zc_tr])
            Xfr_te = np.column_stack([np.ones(nte * B), Zc_te])

        # within-condition shuffle of held-in trajectories (eval trials)
        if do_shuffle:
            cond_te = cond[te]
            shuf = np.arange(nte)
            for c in np.unique(cond_te):
                ii = np.where(cond_te == c)[0]
                if len(ii) > 1:
                    shuf[ii] = rng.permutation(ii)
            Zc_te_sh = Zc_te.reshape(nte, B, len(held_in))[shuf].reshape(nte * B, len(held_in))
            Xlat_te_sh = np.column_stack([np.ones(nte * B), Zc_te_sh @ W])

        for no in held_out:
            y_tr = counts[np.ix_(trn, [no])].reshape(ntr * B)
            y_te = counts[np.ix_(te, [no])].reshape(nte * B)
            if y_te.sum() < 8 or y_tr.sum() < 8:
                continue
            ns = y_te.sum()
            mean_rate = max(y_tr.mean(), 1e-3)
            null_mean = np.full_like(y_te, mean_rate, dtype=float)
            # condition-PSTH null
            psth = np.full((int(cond.max()) + 1, B), mean_rate)
            yt3 = counts[np.ix_(trn, [no])].reshape(ntr, B)
            for c in np.unique(cond[trn]):
                mi = cond[trn] == c
                if mi.sum() >= 2:
                    psth[c] = yt3[mi].mean(0) + 1e-3
            lam_psth = psth[cond[te]].reshape(-1)

            beta = poisson_ridge(Xlat_tr, y_tr, lam=2.0)
            lam_cs = np.exp(np.clip(Xlat_te @ beta, -12, 12))
            b0 = pois_ll(y_te, null_mean)
            contrib = {}  # key -> (lldiff, spikes)
            contrib["cosmooth_vs_mean"] = (pois_ll(y_te, lam_cs) - b0, ns)
            contrib["psth_vs_mean"] = (pois_ll(y_te, lam_psth) - b0, ns)
            if do_shuffle:
                lam_sh = np.exp(np.clip(Xlat_te_sh @ beta, -12, 12))
                contrib["shuffle_vs_mean"] = (pois_ll(y_te, lam_sh) - b0, ns)
            if do_ceiling:
                beta_fr = poisson_ridge(Xfr_tr, y_tr, lam=5.0)
                lam_fr = np.exp(np.clip(Xfr_te @ beta_fr, -12, 12))
                contrib["ceiling_vs_mean"] = (pois_ll(y_te, lam_fr) - b0, ns)
            # per-neuron sanity: drop the whole neuron from all keys if ANY key blows up
            bad = any(abs(ld / (sp * np.log(2))) > CBPS_SANITY
                      for ld, sp in contrib.values() if sp > 0)
            if bad:
                n_dropped += 1
                continue
            n_eval_neurons += 1
            for kk, (ld, sp) in contrib.items():
                acc[kk][0] += ld
                acc[kk][1] += sp

    out = {kk: _pooled(*acc[kk]) for kk in keys}
    out["delta"] = out["cosmooth_vs_mean"] - out["psth_vs_mean"]
    out["n_eval_neurons"] = n_eval_neurons
    out["n_dropped"] = n_dropped
    return out


def make_splits(U, T, rng, n_out=None):
    perm = rng.permutation(U)
    no = n_out if n_out is not None else max(3, U // 4)
    no = min(no, U - 6)
    held_out = perm[:no]; held_in = perm[no:]
    tr_perm = rng.permutation(T)
    folds = np.array_split(tr_perm, N_SPLITS)
    return held_in, held_out, folds


def balanced_condition_subsample(cond, rng, per_cond=None):
    """Return trial indices with a balanced count per condition (behavior matching)."""
    uniq, counts = np.unique(cond, return_counts=True)
    # keep conditions with at least a few trials
    good = uniq[counts >= 4]
    if len(good) < 2:
        return np.arange(len(cond))
    k = per_cond if per_cond else int(np.median(counts[counts >= 4]))
    k = max(4, min(k, int(counts[counts >= 4].min())))
    sel = []
    for c in good:
        ii = np.where(cond == c)[0]
        sel.extend(rng.choice(ii, size=k, replace=False).tolist())
    return np.array(sorted(sel))


def boot_ci(vals, nboot=5000, seed=11):
    vals = np.array([v for v in vals if v is not None and np.isfinite(v)], float)
    if len(vals) < 2:
        return dict(mean=None, lo=None, hi=None, n=len(vals))
    rng = np.random.default_rng(seed)
    bs = np.array([rng.choice(vals, len(vals), replace=True).mean() for _ in range(nboot)])
    return dict(mean=float(vals.mean()), sd=float(vals.std()),
                lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)),
                n=int(len(vals)),
                frac_pos=float(np.mean(vals > 0)))


# ----------------------------- lazy data layer (public-CI safe; NOT in the source file) ---------------------
def data_dir():
    return DATA_DIR


def data_available():
    d = DATA_DIR
    if not d or not os.path.isdir(d):
        return False
    return bool(_session_npzs())


def _session_npzs():
    """Cached per-session derived arrays (hsess_*.npz preferred -- carry per-unit area; else sess_*.npz)."""
    if not DATA_DIR:
        return []
    hs = sorted(glob.glob(os.path.join(DATA_DIR, "hsess_*.npz")))
    if hs:
        return hs
    return sorted(glob.glob(os.path.join(DATA_DIR, "sess_*.npz")))


def load_sessions():
    """Yield (sub, npz_path). Raises DataNotAvailable with a clear pointer if the cache is absent.
    The cache is built (streamed byte-range from DANDI:000409, nothing committed) by
    experiments/EXP-IBL-RECON/hardening.py --extract 26  (or baseline.py --extract N)."""
    npzs = _session_npzs()
    if not npzs:
        raise DataNotAvailable(
            "IBL BWM per-session cache not present -- cannot live-score. Set IBL_RECON_DATA_DIR to a "
            "local dir holding hsess_*.npz / sess_*.npz built by "
            "experiments/EXP-IBL-RECON/hardening.py --extract (streams DANDI:000409 over byte-range; "
            "nothing is committed). Committed reference numbers: benchmarks/voyager-ibl-recon/baselines.json.")
    for p in npzs:
        base = os.path.basename(p)
        sub = base.split("_", 1)[1][:-4] if "_" in base else base[:-4]
        yield sub, p


def load_counts(npz_path):
    """Load one session's (counts, cond) from a cached npz (the same arrays the experiment scores)."""
    d = np.load(npz_path, allow_pickle=True)
    counts = d["counts"]            # (trials, units, bins) float32
    sc, ch = d["signed_contrast"], d["choice"]
    cond = condition_id(sc, ch)
    return counts, cond


# ----------------------------- submission scoring (orchestration; reuses VERBATIM helpers) ------------------
def score_model_session(counts, cond, held_in, held_out, folds, build_fn=None, fold_runner=None):
    """Score a submission ReconModel on ONE session, co-bps vs the per-neuron mean-rate null,

    build_fn: a zero-arg factory returning a FRESH ReconModel. A fresh instance is built PER FOLD
    (P0 anti-memorization review fix, 40fbf48 review): reusing one persistent model across folds let
    a stateful submission carry test-fold targets it had seen as y_train in the OTHER folds' fit()
    calls, so a trivial nearest-neighbour memorizer won the leaderboard (Δ+0.49, CI-separated) with
    zero real reconstruction. A fresh per-fold model cannot retain anything across folds, so held-out
    test trials (excluded from THIS fold's train) are unreachable. The stateless reference model is
    unaffected (its result is byte-identical).

    fold_runner: OPTIONAL callable(Zc_tr, Y_tr, Zc_te) -> predicted rate matrix | None, used for
    UNTRUSTED submissions. It runs the submission's fit()+predict_rates() in a FRESH, hardened
    SUBPROCESS per fold (benchmarks.harness) so NOT EVEN module-level state / a tmp cache / shared
    memory / a spawned child can survive across folds -- the residual channels a fresh in-process
    object (build_fn alone) does not close. When fold_runner is None the TRUSTED in-process path is
    used (build_fn built fresh per fold); that path is byte-identical to before. A None return (the
    isolated child crashed / timed out / was rlimit-killed) is treated as an all-invalid fold ->
    every held-out neuron floored to the mean-rate null (co-bps 0), never dropped-to-help.

    INVALID-PREDICTION HANDLING (adversarial): a per-neuron prediction column that is non-finite
    (NaN/inf) or a wrong-shaped output is replaced by the per-neuron mean-rate NULL (co-bps 0 floor)
    for that neuron -- the neuron STILL counts, so a submission cannot omit the cases it would score
    poorly on to lift its aggregate. The reference model returns finite, correctly-shaped, positive
    rates, so this is a no-op for it (byte-identical).

    pooled over held-out neurons x bins. This MIRRORS cosmooth_core's own-population path exactly
    -- same z-scored, gaussian-smoothed held-in representation, same per-neuron mean-rate null,
    same >=8-spike floor, same CBPS_SANITY per-neuron blow-up drop, same pooled (LL/spikes/ln2)
    reduction (all reused VERBATIM) -- but swaps the frozen k=8 reduced-rank Poisson readout for the
    submission's model.predict_rates. Leakage-clean: held-out neurons are EXCLUDED from the held-in
    representation handed to the model; the model is fit on TRAIN trials only and never sees the
    held-out test counts.

    Returns {"submission_vs_mean", "baseline_vs_mean", "delta_sub_minus_baseline",
             "n_eval_neurons", "n_dropped", "n_invalid"} in co-bps.
    """
    if build_fn is None and fold_runner is None:
        raise ValueError("score_model_session needs build_fn (trusted) or fold_runner (untrusted)")
    B = counts.shape[2]
    acc_sub = [0.0, 0.0]   # [sum_lldiff, sum_spikes]
    acc_base = [0.0, 0.0]
    n_eval = 0
    n_dropped = 0
    n_invalid = 0          # held-out-neuron columns floored to the null (invalid submission output)
    for f in range(len(folds)):
        te = folds[f]
        trn = np.concatenate([folds[j] for j in range(len(folds)) if j != f])
        if len(te) < 5 or len(trn) < 15:
            continue
        ntr, nte = len(trn), len(te)
        Hin_tr = smooth(counts[np.ix_(trn, held_in)].astype(float))
        Hin_te = smooth(counts[np.ix_(te, held_in)].astype(float))
        Xin_tr = Hin_tr.transpose(0, 2, 1).reshape(ntr * B, len(held_in))
        Xin_te = Hin_te.transpose(0, 2, 1).reshape(nte * B, len(held_in))
        mu = Xin_tr.mean(0); sd = Xin_tr.std(0) + 1e-6
        Zc_tr = (Xin_tr - mu) / sd
        Zc_te = (Xin_te - mu) / sd

        # held-out-neuron TRAIN/TEST count matrices (rows = trial x bin, same order as Zc)
        Y_tr = counts[np.ix_(trn, held_out)].transpose(0, 2, 1).reshape(ntr * B, len(held_out))
        Y_te = counts[np.ix_(te, held_out)].transpose(0, 2, 1).reshape(nte * B, len(held_out))

        if fold_runner is None:
            # TRUSTED path: FRESH model per fold (anti-memorization), in-process. A stateful
            # submission cannot carry test-fold targets seen as y_train in OTHER folds across fit()
            # calls. Shape is asserted (the reference model is guaranteed correct; a mismatch here
            # is an internal bug, not an adversarial submission).
            model = build_fn()
            model.fit(Zc_tr, Y_tr)
            lam_sub = np.asarray(model.predict_rates(Zc_te), float)
            if lam_sub.shape != Y_te.shape:
                raise ValueError(f"predict_rates returned {lam_sub.shape}, expected {Y_te.shape}")
        else:
            # UNTRUSTED path: fit()+predict_rates() run in a fresh hardened subprocess for THIS fold
            # only; a wrong shape / None (crash/timeout/kill) becomes an all-NaN fold -> every
            # held-out neuron floored to the null below (penalized, never dropped-to-help).
            lam_raw = fold_runner(Zc_tr, Y_tr, Zc_te)
            try:
                lam_sub = np.asarray(lam_raw, float)
            except Exception:
                lam_sub = None
            if lam_sub is None or lam_sub.shape != Y_te.shape:
                lam_sub = np.full(Y_te.shape, np.nan, dtype=float)

        # frozen reference readout (k=8 reduced-rank Poisson) on the SAME representation (for paired Delta)
        Uu, Ss, Vt = np.linalg.svd(Zc_tr, full_matrices=False)
        kk = min(K_LAT, Vt.shape[0])
        W = Vt[:kk].T
        Xlat_tr = np.column_stack([np.ones(ntr * B), Zc_tr @ W])
        Xlat_te = np.column_stack([np.ones(nte * B), Zc_te @ W])

        for j in range(len(held_out)):
            y_tr = Y_tr[:, j]
            y_te = Y_te[:, j]
            if y_te.sum() < 8 or y_tr.sum() < 8:
                continue
            ns = y_te.sum()
            mean_rate = max(y_tr.mean(), 1e-3)
            null_mean = np.full_like(y_te, mean_rate, dtype=float)
            b0 = pois_ll(y_te, null_mean)
            col = lam_sub[:, j]
            if not np.all(np.isfinite(col)):
                # INVALID prediction (NaN/inf/missing) -> score this neuron at the mean-rate NULL
                # (co-bps 0 floor). The neuron still counts; selective omission cannot help.
                lam_s = null_mean
                n_invalid += 1
            else:
                lam_s = np.maximum(col, 1e-9)
            beta = poisson_ridge(Xlat_tr, y_tr, lam=2.0)
            lam_b = np.exp(np.clip(Xlat_te @ beta, -12, 12))
            contrib = {"sub": (pois_ll(y_te, lam_s) - b0, ns),
                       "base": (pois_ll(y_te, lam_b) - b0, ns)}
            bad = any(abs(ld / (sp * np.log(2))) > CBPS_SANITY
                      for ld, sp in contrib.values() if sp > 0)
            if bad:
                n_dropped += 1
                continue
            n_eval += 1
            acc_sub[0] += contrib["sub"][0]; acc_sub[1] += contrib["sub"][1]
            acc_base[0] += contrib["base"][0]; acc_base[1] += contrib["base"][1]

    sub = _pooled(*acc_sub)
    base = _pooled(*acc_base)
    return {"submission_vs_mean": sub, "baseline_vs_mean": base,
            "delta_sub_minus_baseline": (sub - base) if (np.isfinite(sub) and np.isfinite(base)) else np.nan,
            "n_eval_neurons": n_eval, "n_dropped": n_dropped, "n_invalid": n_invalid}
