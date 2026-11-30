#!/usr/bin/env python3
"""EXP-INDIV-CIRCUIT-CAUSAL — individual-vs-generic held-out reconstruction of
causal ICMS recruitment maps (DANDI:001868 sub-ICMS43).

Frozen prereg: PREREG_INDIV_CIRCUIT.md (git a82e894). No leakage; predict held-out
condition only; identity/CellReg used as LABEL (LOSO matching) not feature.
CPU-light, pure numpy (no sklearn/NEURON/GPU).
"""
import os, sys, json, glob, hashlib
import numpy as np
# h5py is a research extra, imported lazily inside load_session() so this module (and --self-test,
# which prints the committed reference table) imports on a core install without it.

np.random.seed(20261128)
# External users: point OBRI_DATA_DIR at the dir that holds the sub-ICMS43 folder (default = the
# repo-relative data/raw/dandi/001868). No internal absolute path is baked into this vendored public copy.
_REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
DATA = os.path.join(os.environ.get("OBRI_DATA_DIR", os.path.join(_REPO, "data", "raw", "dandi", "001868")), "sub-ICMS43")
SEG = "processing/ophys/ImageSegmentation_ControlSurvey/PlaneSegmentation_ControlSurvey/"
SC = "processing/ophys/stimulus_conditions/"

# ---------------------------------------------------------------- loaders
def load_session(fn):
    import h5py  # lazy: only needed to actually read NWB/HDF5 data (research extra)
    f = h5py.File(fn, "r")
    if SEG + "activation" not in f:
        f.close(); return None
    act = f[SEG + "activation"][:].astype(np.int8)       # N x C
    rid = f[SEG + "roi_id_source"][:]
    vm = f[SEG + "voxel_mask"][:]
    nv = f[SEG + "n_voxels"][:]
    idx = np.concatenate([[0], np.cumsum(nv)])
    cents = np.zeros((len(nv), 3))
    for i in range(len(nv)):
        sl = vm[idx[i]:idx[i + 1]]
        w = sl["weight"].astype(float)
        cents[i] = [np.average(sl["x"], weights=w),
                    np.average(sl["y"], weights=w),
                    np.average(sl["z"], weights=w)]
    cur = f[SC + "current_uA"][:].astype(float)
    ch = np.array([c.decode() if isinstance(c, bytes) else str(c)
                   for c in f[SC + "stim_channel"][:]])
    # electrode positions (contact = channel-1)
    ep = "processing/ophys/stim_electrode_positions/"
    ex, ey = f[ep + "x"][:], f[ep + "y"][:]
    epos = {c: (ex[int(c) - 1], ey[int(c) - 1]) for c in set(ch)}
    f.close()
    return dict(act=act, rid=rid, cents=cents, cur=cur, ch=ch, epos=epos,
                name=os.path.basename(fn))

# ---------------------------------------------------------------- metrics
def auc(scores, labels):
    """Mann-Whitney ROC-AUC. Returns np.nan if one class absent."""
    labels = np.asarray(labels); scores = np.asarray(scores, float)
    pos = labels == 1; neg = labels == 0
    npos, nneg = pos.sum(), neg.sum()
    if npos == 0 or nneg == 0:
        return np.nan
    order = np.argsort(scores, kind="mergesort")
    ranks = np.empty(len(scores)); ranks[order] = np.arange(1, len(scores) + 1)
    # average ties
    s_sorted = scores[order]
    i = 0
    while i < len(s_sorted):
        j = i
        while j + 1 < len(s_sorted) and s_sorted[j + 1] == s_sorted[i]:
            j += 1
        if j > i:
            avg = (ranks[order[i]] + ranks[order[j]]) / 2.0
            ranks[order[i:j + 1]] = avg
        i = j + 1
    return (ranks[pos].sum() - npos * (npos + 1) / 2.0) / (npos * nneg)

# ---------------------------------------------------------------- ridge logistic (numpy)
def fit_logistic(X, y, l2=1.0, iters=300, lr=0.5):
    Xs = X.copy()
    mu = Xs.mean(0); sd = Xs.std(0); sd[sd == 0] = 1
    Xs = (Xs - mu) / sd
    Xs = np.hstack([np.ones((len(Xs), 1)), Xs])
    w = np.zeros(Xs.shape[1])
    n = len(y)
    for _ in range(iters):
        p = 1 / (1 + np.exp(-Xs @ w))
        g = Xs.T @ (p - y) / n + l2 * np.r_[0, w[1:]] / n
        w -= lr * g
    return dict(w=w, mu=mu, sd=sd)

def predict_logistic(model, X):
    Xs = (X - model["mu"]) / model["sd"]
    Xs = np.hstack([np.ones((len(Xs), 1)), Xs])
    return 1 / (1 + np.exp(-Xs @ model["w"]))

def spatial_features(cents, current):
    x, y, z = cents[:, 0], cents[:, 1], cents[:, 2]
    cur = np.full(len(cents), current)
    return np.column_stack([x, y, z, x * x, y * y, z * z, x * y, cur])

# ---------------------------------------------------------------- LOCO core
def loco_scores(sess):
    """For each held-out condition return per-cell scores for each model + labels."""
    act, cents, cur, ch, epos = (sess["act"], sess["cents"], sess["cur"],
                                 sess["ch"], sess["epos"])
    N, C = act.shape
    out = []
    for c in range(C):
        k, I = ch[c], cur[c]
        y = act[:, c].astype(float)
        if y.sum() == 0 or y.sum() == N:
            continue  # undefined AUC
        same_ch = np.where((ch == k) & (np.arange(C) != c))[0]       # other currents, same channel
        train_cols = np.where(np.arange(C) != c)[0]                   # all other 27
        # M_individual: cell's own mean response to electrode k at other currents
        s_ind = act[:, same_ch].mean(1)
        # M_rate: marginal rate over all training conditions
        s_rate = act[:, train_cols].mean(1)
        # M_generic spatial field fit on channel k other currents
        Xtr = np.vstack([spatial_features(cents, cur[cc]) for cc in same_ch])
        ytr = np.concatenate([act[:, cc].astype(float) for cc in same_ch])
        gm = fit_logistic(Xtr, ytr, l2=1.0)
        s_gen = predict_logistic(gm, spatial_features(cents, I))
        # M_generic_dist (registration-approximate, secondary)
        ex, ey = epos[k]
        s_dist = -np.sqrt((cents[:, 0] - ex) ** 2 + (cents[:, 1] - ey) ** 2)
        out.append(dict(cond=f"{k}@{I:g}", y=y, ind=s_ind, gen=s_gen,
                        rate=s_rate, dist=s_dist))
    return out

def mean_auc(conds, key, cell_idx=None):
    vals = []
    for d in conds:
        y, s = d["y"], d[key]
        if cell_idx is not None:
            y, s = y[cell_idx], s[cell_idx]
        a = auc(s, y)
        if not np.isnan(a):
            vals.append(a)
    return np.mean(vals) if vals else np.nan

# ---------------------------------------------------------------- bootstrap & nulls
def paired_bootstrap(conds, keyA, keyB, N, reps=2000):
    diffs = []; aA = []; aB = []
    for _ in range(reps):
        idx = np.random.randint(0, N, N)
        mA = mean_auc(conds, keyA, idx); mB = mean_auc(conds, keyB, idx)
        if not (np.isnan(mA) or np.isnan(mB)):
            diffs.append(mA - mB); aA.append(mA); aB.append(mB)
    diffs = np.array(diffs)
    return dict(delta=float(np.mean(diffs)),
                ci=[float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))],
                ciA=[float(np.percentile(aA, 2.5)), float(np.percentile(aA, 97.5))],
                ciB=[float(np.percentile(aB, 2.5)), float(np.percentile(aB, 97.5))])

def shuffle_null(conds, rate_matched=False, nperm=1000):
    """Null distribution of mean-AUC of M_individual under cell-identity shuffle.
    rate_matched: permute only within marginal-rate quintile strata."""
    obs = mean_auc(conds, "ind")
    null = np.zeros(nperm)
    # precompute strata per condition
    strata = []
    for d in conds:
        if rate_matched:
            r = d["rate"]
            q = np.quantile(r, [.2, .4, .6, .8])
            lab = np.digitize(r, q)
        else:
            lab = np.zeros(len(d["y"]), int)
        strata.append(lab)
    for p in range(nperm):
        vals = []
        for d, lab in zip(conds, strata):
            s = d["ind"].copy()
            for g in np.unique(lab):
                m = np.where(lab == g)[0]
                s[m] = s[np.random.permutation(m)]
            a = auc(s, d["y"])
            if not np.isnan(a):
                vals.append(a)
        null[p] = np.mean(vals)
    p_val = (np.sum(null >= obs) + 1) / (nperm + 1)
    return dict(obs=float(obs), null_mean=float(null.mean()),
                null_p975=float(np.percentile(null, 97.5)),
                p_value=float(p_val), nperm=nperm)

# ---------------------------------------------------------------- mismatched session null
def mismatch_session(target, donor):
    """Use donor session's per-cell channel-k sensitivities, aligned to target cells by
    nearest (x,y) centroid, as the individual score. Only channels shared by both."""
    tc, dc = target["cents"], donor["cents"]
    # nearest donor cell for each target cell (x,y)
    nn = np.array([np.argmin((dc[:, 0] - x) ** 2 + (dc[:, 1] - y) ** 2)
                   for x, y in tc[:, :2]])
    shared = set(target["ch"]) & set(donor["ch"])
    act, cur, ch = target["act"], target["cur"], target["ch"]
    N, C = act.shape
    vals = []
    for c in range(C):
        k, I = ch[c], cur[c]
        if k not in shared:
            continue
        y = act[:, c].astype(float)
        if y.sum() == 0 or y.sum() == N:
            continue
        dcols = np.where((donor["ch"] == k) & (donor["cur"] != I))[0]
        if len(dcols) == 0:
            continue
        donor_sens = donor["act"][:, dcols].mean(1)
        s = donor_sens[nn]
        a = auc(s, y)
        if not np.isnan(a):
            vals.append(a)
    return float(np.mean(vals)) if vals else np.nan

# ---------------------------------------------------------------- main
def main():
    full = {}
    for fn in sorted(glob.glob(DATA + "/*.nwb")):
        s = load_session(fn)
        if s is None:
            continue
        if s["act"].shape[1] == 28 and set(s["ch"]) == {"8","12","14","17","23","25","32"}:
            full[s["name"]] = s
    print("Full 28-cond sessions:", list(full.keys()))

    results = {"prereg_commit": "a82e894", "sessions": {}}
    PRIMARY = [n for n in full if "2022-01-11" in n][0]

    for name, sess in full.items():
        N = sess["act"].shape[0]
        conds = loco_scores(sess)
        n_scored = len(conds)
        base = {k: mean_auc(conds, k) for k in ["ind", "gen", "rate", "dist"]}
        dG = paired_bootstrap(conds, "ind", "gen", N)
        dR = paired_bootstrap(conds, "ind", "rate", N)
        dD = paired_bootstrap(conds, "ind", "dist", N)
        sh = shuffle_null(conds, rate_matched=False, nperm=1000)
        rsh = shuffle_null(conds, rate_matched=True, nperm=1000)
        results["sessions"][name] = dict(
            n_cells=int(N), n_conditions_scored=int(n_scored),
            base_rate=float(sess["act"].mean()),
            auc=base,
            delta_individual_vs_generic=dG,
            delta_individual_vs_rate=dR,
            delta_individual_vs_dist=dD,
            shuffle_null=sh, rate_matched_shuffle_null=rsh,
        )
        print(f"\n=== {name}  (N={N}, conds={n_scored}) ===")
        print(f"  AUC individual={base['ind']:.4f} generic={base['gen']:.4f} "
              f"rate={base['rate']:.4f} dist={base['dist']:.4f}")
        print(f"  dG(ind-gen)={dG['delta']:+.4f} CI{dG['ci']}")
        print(f"  dR(ind-rate)={dR['delta']:+.4f} CI{dR['ci']}")
        print(f"  rate-matched shuffle: obs={rsh['obs']:.4f} null_mean={rsh['null_mean']:.4f} "
              f"p={rsh['p_value']:.4f}")

    # mismatched-session null on primary (donor = another full session)
    donor_name = [n for n in full if n != PRIMARY][0]
    mm = mismatch_session(full[PRIMARY], full[donor_name])
    results["mismatch_session_primary"] = dict(
        target=PRIMARY, donor=donor_name, auc_mismatch=float(mm),
        auc_individual_own=float(results["sessions"][PRIMARY]["auc"]["ind"]))
    print(f"\nMismatch-session (donor {donor_name[:24]}): AUC={mm:.4f} vs "
          f"own={results['sessions'][PRIMARY]['auc']['ind']:.4f}")

    # ---- LOSO secondary: predict later session from earlier via roi_id_source match
    loso = loso_secondary(full)
    results["loso_secondary"] = loso

    # ---- verdict evaluation (primary session)
    results["primary_session"] = PRIMARY
    ps = results["sessions"][PRIMARY]
    pos = (ps["delta_individual_vs_generic"]["ci"][0] > 0 and
           ps["rate_matched_shuffle_null"]["p_value"] < 0.05 and
           ps["delta_individual_vs_rate"]["ci"][0] > 0)
    results["verdict_primary_POSITIVE"] = bool(pos)

    with open(os.path.join(os.path.dirname(__file__), "results.json"), "w") as f:
        json.dump(results, f, indent=2)
    print("\nPRIMARY verdict POSITIVE:", pos)
    print("wrote results.json")

def loso_secondary(full):
    """Leave-one-later-session-out: train individual channel-sensitivity on an EARLIER
    session, predict a LATER session's held-out conditions for cells matched by roi_id_source."""
    names = sorted(full.keys())
    out = []
    for a in range(len(names)):
        for b in range(a + 1, len(names)):
            early, late = full[names[a]], full[names[b]]
            common, ie, il = np.intersect1d(early["rid"], late["rid"],
                                            return_indices=True)
            if len(common) < 30:
                continue
            # predict each condition of LATE using EARLY same-cell channel sensitivity
            vals_ind = []; vals_rate = []
            for c in range(late["act"].shape[1]):
                k, I = late["ch"][c], late["cur"][c]
                y = late["act"][il, c].astype(float)
                if y.sum() == 0 or y.sum() == len(y):
                    continue
                ecols = np.where(early["ch"] == k)[0]
                if len(ecols) == 0:
                    continue
                s_ind = early["act"][np.ix_(ie, ecols)].mean(1)
                s_rate = early["act"][ie, :].mean(1)
                aI, aR = auc(s_ind, y), auc(s_rate, y)
                if not np.isnan(aI):
                    vals_ind.append(aI); vals_rate.append(aR)
            if vals_ind:
                out.append(dict(early=names[a][:24], late=names[b][:24],
                                n_common=int(len(common)),
                                auc_ind=float(np.mean(vals_ind)),
                                auc_rate=float(np.mean(vals_rate))))
    return out

if __name__ == "__main__":
    main()
