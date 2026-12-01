#!/usr/bin/env python3
"""VOYAGER-MSI — vendored, self-contained reference scorer (CPU, LLM-free, pure-numpy).

This is a VERBATIM copy of the reviewed `experiments/EXP-MSI-SYNPHYS/msi.py` algorithm
(the frozen MSI protocol: disjoint measurement/truth trial halves, leave-experiment-out
EB priors, experiment-cluster bootstrap, subset-selection f-to-gap). The scoring math,
every frozen constant (SEED, NMIN, K_GRID, KFOLD, NBOOT, LAM) and every function body are
reproduced UNCHANGED so the benchmark metric cannot be reimplemented or drifted.

The ONLY differences from the source experiment file (public-CI safety, per the WP-RC /
vendoring pattern used by benchmarks/obri-bench-003-circuit/scorer/analyze.py):
  * data access is LAZY and OBRI_DATA_DIR-only (no /data3 path, no SYNPHYS_DIR sys.exit at
    import). The module imports cleanly with no data present; `load()` raises a clear
    DataNotAvailable pointing at baselines.json instead of crashing.
  * NO raw data is ever written or committed; the (uncommitted) repeat cache is read-only.

Reconstruction target y_i = mean of a held-out TRUTH half of connection i's recovered
first-pulse log|amp| repeats. Approaches (predict y_i, leave-experiment-out for priors):
null, structural(distance), type(cre+class), measured(k), combined(k)=EB(type,measured).
"""
import pickle, os, json, sys
import numpy as np
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
# External users: point OBRI_DATA_DIR (or the legacy SYNPHYS_DIR) at the local Allen SynPhys
# release dir that holds cache_circuit_recon/msi_extract_v1.pkl (built by the experiment's
# extract.py). No internal absolute path is baked into this vendored public copy.
DATA_DIR = os.environ.get("OBRI_DATA_DIR") or os.environ.get("SYNPHYS_DIR")
SEED = 20261130
NMIN = 20          # min recovered first-pulse repeats
K_GRID = [1, 2, 3, 4, 5, 8, 12]
KFOLD = 5
NBOOT = 2000
LAM = 10.0         # ridge
NOISE_ALPHAS = [0.0, 0.5, 1.0, 2.0]
MISSING_RHO = [0.0, 0.25, 0.5, 0.75]
SUBSET_F = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]


class DataNotAvailable(RuntimeError):
    """Raised when scoring needs the (uncommitted) SynPhys repeat cache but it is absent."""


def cache_path():
    if not DATA_DIR:
        return None
    return os.path.join(DATA_DIR, "cache_circuit_recon", "msi_extract_v1.pkl")


def data_available():
    p = cache_path()
    return bool(p) and os.path.exists(p)


# ---------- data ----------
def load():
    p = cache_path()
    if not p or not os.path.exists(p):
        raise DataNotAvailable(
            "Allen SynPhys repeat cache not present -- cannot live-score. Set OBRI_DATA_DIR to the "
            "local Allen SynPhys release dir and run experiments/EXP-MSI-SYNPHYS/extract.py first. "
            "Committed reference numbers are in benchmarks/voyager-msi/baselines.json.")
    conns = pickle.load(open(p, "rb"))
    out = []
    for sid, d in conns.items():
        r = np.asarray(d["repeats"], float)
        if len(r) < NMIN or d.get("distance") is None:
            continue
        # deterministic per-connection split seed (independent of PYTHONHASHSEED):
        # built-in hash() is salted per process, so the old hash(("split", sid)) made the
        # meas/truth split -- and every reported number -- irreproducible run-to-run.
        rng = np.random.default_rng((SEED * 2654435761 ^ (int(sid) * 40503)) % (2**32))
        perm = rng.permutation(len(r))
        r = r[perm]
        half = len(r) // 2
        meas = r[:len(r) - half]   # ceil(n/2)
        truth = r[len(r) - half:]  # floor(n/2)
        out.append(dict(sid=int(sid), stype=d["synapse_type"], exp=d["experiment_id"],
                        dist=float(d["distance"]), pre_cre=d["pre_cre"] or "unknown",
                        post_cre=d["post_cre"] or "unknown", pre_cls=d["pre_cls"] or "na",
                        post_cls=d["post_cls"] or "na", meas=meas, truth=truth,
                        y=float(truth.mean()), n_truth=len(truth), n_meas=len(meas)))
    return out


def onehot(vals, cats):
    idx = {c: i for i, c in enumerate(cats)}
    M = np.zeros((len(vals), len(cats)))
    for r, v in enumerate(vals):
        if v in idx:
            M[r, idx[v]] = 1.0
    return M


def type_features(rows, keep_cre):
    pre_cre = [r["pre_cre"] if r["pre_cre"] in keep_cre else "other" for r in rows]
    post_cre = [r["post_cre"] if r["post_cre"] in keep_cre else "other" for r in rows]
    crecats = sorted(set(pre_cre) | set(post_cre) | {"other"})
    pre_cls = [r["pre_cls"] for r in rows]; post_cls = [r["post_cls"] for r in rows]
    clscats = sorted(set(pre_cls) | set(post_cls))
    return np.column_stack([onehot(pre_cre, crecats), onehot(post_cre, crecats),
                            onehot(pre_cls, clscats), onehot(post_cls, clscats)])


def struct_features(rows):
    d = np.array([r["dist"] for r in rows], float)
    return np.column_stack([d, np.log(d + 1e-9)])


def ridge(Xtr, ytr, Xte, lam=LAM):
    mu = ytr.mean()
    # standardize columns on train
    sd = Xtr.std(0); sd[sd < 1e-9] = 1.0
    m = Xtr.mean(0)
    Xtr2 = (Xtr - m) / sd; Xte2 = (Xte - m) / sd
    beta = np.linalg.solve(Xtr2.T @ Xtr2 + lam * np.eye(Xtr2.shape[1]), Xtr2.T @ (ytr - mu))
    return Xte2 @ beta + mu


def r2(pred, true):
    pred = np.asarray(pred); true = np.asarray(true)
    ss_res = np.sum((true - pred) ** 2); ss_tot = np.sum((true - true.mean()) ** 2)
    return 1 - ss_res / ss_tot if ss_tot > 0 else np.nan


# ---------- core leave-exp-out scoring ----------
def score_sign(rows):
    """Return per-connection held-out predictions for every approach/k (+ truth, exp, meta)."""
    n = len(rows)
    # frozen cre keep-set (>=5 experiments), computed on full cohort (category identity, no leakage)
    exps_of = defaultdict(set)
    for r in rows:
        exps_of[r["pre_cre"]].add(r["exp"]); exps_of[r["post_cre"]].add(r["exp"])
    keep_cre = {k for k, v in exps_of.items() if len(v) >= 5}
    Xtype = type_features(rows, keep_cre); Xstruct = struct_features(rows)
    y = np.array([r["y"] for r in rows])
    exps = np.array([r["exp"] for r in rows])
    # fold assignment by experiment
    uniq = np.array(sorted(set(exps))); rng = np.random.default_rng(SEED); rng.shuffle(uniq)
    fold_of = {e: i % KFOLD for i, e in enumerate(uniq)}
    fold = np.array([fold_of[e] for e in exps])

    pred = {a: np.full(n, np.nan) for a in ("null", "struct", "type")}
    mu_type_all = np.full(n, np.nan)          # held-out type prediction (prior mean)
    sw2 = np.full(n, np.nan); tau2 = np.full(n, np.nan)  # EB variance comps (from train fold)
    subclass_resid_var = np.full(n, np.nan)   # feasible-proxy selection signal
    for k in range(KFOLD):
        te = fold == k; tr = ~te
        if te.sum() == 0 or tr.sum() < 20:
            continue
        pred["null"][te] = y[tr].mean()
        pred["struct"][te] = ridge(Xstruct[tr], y[tr], Xstruct[te])
        mt_tr = ridge(Xtype[tr], y[tr], Xtype[tr])
        mt_te = ridge(Xtype[tr], y[tr], Xtype[te])
        pred["type"][te] = mt_te; mu_type_all[te] = mt_te
        # within-connection trial variance (pooled over train connections)
        wv = []
        for i in np.where(tr)[0]:
            m = rows[i]["meas"]
            if len(m) >= 2:
                wv.append(np.var(m, ddof=1))
        sw2_tr = float(np.mean(wv)) if wv else 1.0
        # residual between-connection variance unexplained by type (deconfound truth sampling noise)
        resid_full = np.full(n, np.nan); resid_full[tr] = y[tr] - mt_tr
        resid_tr = resid_full[tr]
        ntr_bar = np.mean([rows[i]["n_truth"] for i in np.where(tr)[0]])
        tau2_tr = max(float(np.var(resid_tr)) - sw2_tr / max(ntr_bar, 1.0), 1e-6)
        sw2[te] = sw2_tr; tau2[te] = tau2_tr
        # feasible proxy: residual variance per pre->post subclass, from train
        sub_tr = defaultdict(list)
        for i in np.where(tr)[0]:
            sub_tr[(rows[i]["pre_cls"], rows[i]["post_cls"])].append(resid_full[i])
        glob = float(np.var(resid_tr))
        sub_var = {s: float(np.var(v)) if len(v) >= 3 else glob for s, v in sub_tr.items()}
        for i in np.where(te)[0]:
            subclass_resid_var[i] = sub_var.get((rows[i]["pre_cls"], rows[i]["post_cls"]), glob)

    # measured(k) and combined(k): within-connection, held-out truth
    meas_k = {k: np.full(n, np.nan) for k in K_GRID}
    comb_k = {k: np.full(n, np.nan) for k in K_GRID}
    ceil_pred = np.full(n, np.nan)
    for i, r in enumerate(rows):
        m = r["meas"]; ceil_pred[i] = m.mean()
        for k in K_GRID:
            if len(m) >= k and np.isfinite(mu_type_all[i]):
                xk = m[:k].mean()
                meas_k[k][i] = xk
                w = tau2[i] / (tau2[i] + sw2[i] / k)
                comb_k[k][i] = mu_type_all[i] + w * (xk - mu_type_all[i])
    return dict(rows=rows, y=y, exps=exps, pred=pred, mu_type=mu_type_all, ceil=ceil_pred,
                meas_k=meas_k, comb_k=comb_k, sw2=sw2, tau2=tau2,
                subclass_resid_var=subclass_resid_var, keep_cre=keep_cre)


# ---------- bootstrap ----------
def cluster_boot_r2(pred, true, exps, nboot=NBOOT, seed=SEED):
    ok = np.isfinite(pred) & np.isfinite(true)
    pred, true, exps = pred[ok], true[ok], exps[ok]
    by = defaultdict(list)
    for j, e in enumerate(exps):
        by[e].append(j)
    uniq = list(by.keys()); rng = np.random.default_rng(seed)
    base = r2(pred, true); out = []
    for _ in range(nboot):
        idx = np.concatenate([by[e] for e in rng.choice(uniq, len(uniq), replace=True)])
        out.append(r2(pred[idx], true[idx]))
    out = np.array(out)
    return dict(r2=float(base), lo=float(np.nanpercentile(out, 2.5)),
                hi=float(np.nanpercentile(out, 97.5)), n=int(ok.sum()))


def cluster_boot_delta_r2(pa, pb, true, exps, nboot=NBOOT, seed=SEED):
    """paired bootstrap of R2(a)-R2(b) on shared finite support, same exp resample."""
    ok = np.isfinite(pa) & np.isfinite(pb) & np.isfinite(true)
    pa, pb, true, exps = pa[ok], pb[ok], true[ok], exps[ok]
    by = defaultdict(list)
    for j, e in enumerate(exps):
        by[e].append(j)
    uniq = list(by.keys()); rng = np.random.default_rng(seed)
    base = r2(pa, true) - r2(pb, true); out = []
    for _ in range(nboot):
        idx = np.concatenate([by[e] for e in rng.choice(uniq, len(uniq), replace=True)])
        out.append(r2(pa[idx], true[idx]) - r2(pb[idx], true[idx]))
    out = np.array(out)
    return dict(delta=float(base), lo=float(np.nanpercentile(out, 2.5)),
                hi=float(np.nanpercentile(out, 97.5)), frac_pos=float(np.mean(out > 0)))


def approach_table(S):
    y, exps = S["y"], S["exps"]
    T = {}
    for a in ("null", "struct", "type"):
        T[a] = cluster_boot_r2(S["pred"][a], y, exps)
    T["ceiling"] = cluster_boot_r2(S["ceil"], y, exps)
    for k in K_GRID:
        T[f"measured_k{k}"] = cluster_boot_r2(S["meas_k"][k], y, exps)
        T[f"combined_k{k}"] = cluster_boot_r2(S["comb_k"][k], y, exps)
    return T


def msi_crossover(S):
    """k* = min k with combined(k) R2 CI-lower > type R2 CI-upper (CI-separated)."""
    y, exps = S["y"], S["exps"]
    typ = cluster_boot_r2(S["pred"]["type"], y, exps)
    rows = []; kstar = None
    for k in K_GRID:
        cb = cluster_boot_r2(S["comb_k"][k], y, exps)
        dvt = cluster_boot_delta_r2(S["comb_k"][k], S["pred"]["type"], y, exps)
        mvt = cluster_boot_delta_r2(S["meas_k"][k], S["pred"]["type"], y, exps)
        sep = cb["lo"] > typ["hi"]
        rows.append(dict(k=k, combined_r2=cb, delta_combined_vs_type=dvt,
                         delta_measured_vs_type=mvt, ci_separated=sep))
        if sep and kstar is None:
            kstar = k
    return dict(type_r2=typ, k_sweep=rows, k_star=kstar)


def subset_selection(S, extra_order=None):
    """whole-map reconstruction: fraction f fully-measured (ceil pred), rest = type prior.
    orders: random / oracle(|y-mu_type|) / feasible(subclass resid var). A submission's
    truth-free selection order can be injected via extra_order={name: score_vector}
    (higher score = measure earlier); it is scored on the identical frozen curve/f80 readout."""
    y = S["y"]; n = len(y); mu = S["mu_type"]; full = S["ceil"]
    ok = np.isfinite(mu) & np.isfinite(full) & np.isfinite(y)
    yk, muk, fullk = y[ok], mu[ok], full[ok]
    m = len(yk)
    oracle_score = np.abs(yk - muk)
    feasible_score = S["subclass_resid_var"][ok]
    rng = np.random.default_rng(SEED + 33)
    orders = {"random": rng.permutation(m),
              "oracle": np.argsort(-oracle_score),
              "feasible": np.argsort(-feasible_score)}
    if extra_order:
        for name, score in extra_order.items():
            sc = np.asarray(score, float)[ok]
            orders[name] = np.argsort(-sc)
    ceil_r2 = r2(fullk, yk); type_r2 = r2(muk, yk)
    curves = {}
    for name, order in orders.items():
        pts = []
        for f in SUBSET_F:
            nm = int(round(f * m))
            measured = np.zeros(m, bool); measured[order[:nm]] = True
            pred = np.where(measured, fullk, muk)
            pts.append(dict(f=f, map_r2=float(r2(pred, yk))))
        curves[name] = pts
    # f to reach 80% of ceiling-gap above type, per order
    def f_to_frac(curve, frac):
        target = type_r2 + frac * (ceil_r2 - type_r2)
        for p in curve:
            if p["map_r2"] >= target:
                return p["f"]
        return None
    frac_targets = {name: {"f50": f_to_frac(c, 0.5), "f80": f_to_frac(c, 0.8)} for name, c in curves.items()}
    return dict(type_map_r2=float(type_r2), ceiling_map_r2=float(ceil_r2),
                curves=curves, f_targets=frac_targets)


def run_group(rows):
    S = score_sign(rows)
    return dict(
        n=len(rows), n_experiments=len(set(r["exp"] for r in rows)),
        approach_comparison=approach_table(S),
        msi=msi_crossover(S),
        subset_selection=subset_selection(S),
    ), S
