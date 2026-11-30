#!/usr/bin/env python3
"""
EXP-HUMANWEIGHTS-t76hdr87b
Characterization of measured synaptic efficacy structure in human L2/3 cortex
(Dryad doi:10.5061/dryad.t76hdr87b, Zenodo 10891892, CC0).

PRE-REGISTERED QUESTION (frozen in DESIGN.md):
  How much of the variance in measured EPSP amplitude (avg_psp_amplitude, mV) of
  CONNECTED pyramidal->pyramidal pairs is explained by the available identity /
  grouping factor (microcircuit = `clusterid`; and, secondarily, `patientid`)
  versus irreducible per-edge variability?

NOTE ON SCOPE (disciplined-stop on the LITERAL cell-type-pair question):
  The originally-targeted factor -- cell-type-PAIR identity -- is DEGENERATE in
  this dataset: every recorded cell is pyramidal (type==1) and every edge is the
  single synapse class `s11` (celltype_pre==celltype_post==1 for all rows). There
  is therefore NO cell-type-pair variance to explain. We do not force that
  analysis. We instead pre-register the analogous measured-efficacy-structure
  characterization using the identity factor that IS present: the recorded
  microcircuit (`clusterid`), with `patientid` as a secondary (coarser) factor.

METRICS
  - eta^2  = SS_between(group) / SS_total  (fraction of amplitude variance that is
             between-group).  Observed vs:
  - Label-shuffle NULL: permute amplitudes across edges, destroying group
             structure; recompute eta^2.  N_SHUFFLE draws -> null mean/95%/p.
  - Bootstrap CI: resample whole CLUSTERS with replacement (hierarchical) ->
             95% CI on observed eta^2.
  - Held-out predictive validation (benchmark-substrate framing): grouped
             leave-one-out. For each connected edge whose cluster has >=2 connected
             edges, predict its amplitude from the MEAN of the OTHER edges in its
             cluster; baseline = leave-one-out global mean. Report held-out R^2 of
             the cluster-context predictor vs baseline, plus a shuffle null.

CPU-only, deterministic (seed=20261128). No GPU, no network, no raw data written.
"""
import json, os, sys
import numpy as np
try:
    import pandas as pd
except ModuleNotFoundError:
    pd = None

SEED = 20261128
N_SHUFFLE = 2000
N_BOOT = 2000
rng = np.random.default_rng(SEED)

# Portable data location: override with OBRI_DATA_DIR (holds the per-dataset subdirs); defaults to the
# repo-relative data/raw. No internal absolute path is baked into this vendored public copy.
_REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
DATA = os.path.join(os.environ.get("OBRI_DATA_DIR", os.path.join(_REPO, "data", "raw")), "dryad_t76hdr87b", "data")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")


def load_connected(cohort):
    tc = pd.read_csv(os.path.join(DATA, f"tconnection_{cohort}.csv"))
    tc = tc[tc["connected"] == 1].copy()
    tc["amp"] = pd.to_numeric(tc["avg_psp_amplitude"], errors="coerce")
    tc = tc[np.isfinite(tc["amp"])].reset_index(drop=True)
    return tc


def eta2(values, groups):
    """Fraction of variance between groups (one-way, unbalanced)."""
    values = np.asarray(values, float)
    grand = values.mean()
    ss_total = np.sum((values - grand) ** 2)
    if ss_total == 0:
        return 0.0
    ss_between = 0.0
    for g in np.unique(groups):
        v = values[groups == g]
        ss_between += len(v) * (v.mean() - grand) ** 2
    return ss_between / ss_total


def shuffle_null(values, groups, n):
    vals = np.asarray(values, float)
    out = np.empty(n)
    for i in range(n):
        out[i] = eta2(rng.permutation(vals), groups)
    return out


def cluster_bootstrap_ci(values, groups, n):
    """Resample whole clusters with replacement; recompute eta^2 each draw."""
    vals = np.asarray(values, float)
    groups = np.asarray(groups)
    uniq = np.unique(groups)
    idx_by_g = {g: np.where(groups == g)[0] for g in uniq}
    out = []
    for _ in range(n):
        picked = rng.choice(uniq, size=len(uniq), replace=True)
        vv, gg = [], []
        for j, g in enumerate(picked):
            ii = idx_by_g[g]
            vv.append(vals[ii])
            gg.append(np.full(len(ii), j))  # relabel so repeats are distinct groups
        vv = np.concatenate(vv)
        gg = np.concatenate(gg)
        out.append(eta2(vv, gg))
    lo, hi = np.percentile(out, [2.5, 97.5])
    return float(lo), float(hi)


def grouped_loo_r2(df, group):
    """Leave-one-edge-out held-out R^2: predict amp from mean of OTHER edges in
    the same group (only edges whose group has >=2 connected edges). Baseline =
    leave-one-out global mean. Returns (r2_group, r2_baseline, n_eval)."""
    vals = df["amp"].to_numpy(float)
    grp = df[group].to_numpy()
    n = len(vals)
    gsum, gcount = {}, {}
    for g in np.unique(grp):
        m = grp == g
        gsum[g] = vals[m].sum()
        gcount[g] = int(m.sum())
    total_sum = vals.sum()
    preds_g, preds_b, targets = [], [], []
    for i in range(n):
        g = grp[i]
        if gcount[g] < 2:
            continue
        pg = (gsum[g] - vals[i]) / (gcount[g] - 1)        # cluster-context predictor
        pb = (total_sum - vals[i]) / (n - 1)               # global-mean baseline
        preds_g.append(pg); preds_b.append(pb); targets.append(vals[i])
    t = np.asarray(targets); pg = np.asarray(preds_g); pb = np.asarray(preds_b)
    ss_tot = np.sum((t - t.mean()) ** 2)
    r2g = 1 - np.sum((t - pg) ** 2) / ss_tot
    r2b = 1 - np.sum((t - pb) ** 2) / ss_tot
    return float(r2g), float(r2b), len(t)


def grouped_loo_shuffle_null(df, group, n):
    """Shuffle amplitudes across edges, recompute grouped-LOO R^2 of the
    cluster-context predictor -> null distribution."""
    base = df.copy()
    out = np.empty(n)
    vals = base["amp"].to_numpy(float)
    for i in range(n):
        d = base.copy()
        d["amp"] = rng.permutation(vals)
        r2g, _, _ = grouped_loo_r2(d, group)
        out[i] = r2g
    return out


def analyze(cohort, primary=False):
    df = load_connected(cohort)
    res = {
        "cohort": cohort,
        "n_connected_edges_with_amp": int(len(df)),
        "n_patients": int(df["patientid"].nunique()),
        "n_clusters": int(df["clusterid"].nunique()),
        "amp_mV": {
            "min": float(df["amp"].min()), "median": float(df["amp"].median()),
            "max": float(df["amp"].max()), "mean": float(df["amp"].mean()),
            "std": float(df["amp"].std()), "n_negative": int((df["amp"] < 0).sum()),
        },
    }
    for factor in ["clusterid", "patientid"]:
        obs = eta2(df["amp"].to_numpy(), df[factor].to_numpy())
        null = shuffle_null(df["amp"].to_numpy(), df[factor].to_numpy(), N_SHUFFLE)
        lo, hi = cluster_bootstrap_ci(df["amp"].to_numpy(), df[factor].to_numpy(), N_BOOT)
        p = (np.sum(null >= obs) + 1) / (len(null) + 1)
        res[f"eta2_{factor}"] = {
            "observed": float(obs),
            "boot95_ci": [lo, hi],
            "null_mean": float(null.mean()),
            "null_95pct": float(np.percentile(null, 95)),
            "p_one_sided": float(p),
            "z_over_null": float((obs - null.mean()) / (null.std() + 1e-12)),
        }
    # Held-out predictive (benchmark-substrate) on the microcircuit factor
    r2g, r2b, nev = grouped_loo_r2(df, "clusterid")
    null_r2 = grouped_loo_shuffle_null(df, "clusterid", min(N_SHUFFLE, 1000))
    res["heldout_clustercontext"] = {
        "r2_cluster_context": r2g,
        "r2_global_baseline": r2b,
        "n_eval_edges": nev,
        "null_r2_mean": float(null_r2.mean()),
        "null_r2_95pct": float(np.percentile(null_r2, 95)),
        "p_one_sided": float((np.sum(null_r2 >= r2g) + 1) / (len(null_r2) + 1)),
        "interpretation": "held-out target = EPSP amplitude of a left-out connected "
                          "edge; structured predictor = mean of other edges in same "
                          "recorded microcircuit (cluster); baseline = global mean.",
    }
    res["primary"] = primary
    return res


def main():
    out = {
        "experiment": "EXP-HUMANWEIGHTS-t76hdr87b",
        "dataset_doi": "10.5061/dryad.t76hdr87b",
        "zenodo_record": "10891892",
        "license": "CC0",
        "seed": SEED, "n_shuffle": N_SHUFFLE, "n_boot": N_BOOT,
        "literal_celltype_pair_question": "DISCIPLINED-STOP: degenerate -- all cells "
            "pyramidal (type==1), all edges synapse class s11, celltype_pre==celltype_post==1 "
            "for every row; no cell-type-pair variance exists.",
        "preregistered_factor": "clusterid (recorded microcircuit); patientid secondary",
        "cohorts": {},
    }
    out["cohorts"]["er"] = analyze("er", primary=True)   # epilepsy resection, larger
    out["cohorts"]["tr"] = analyze("tr", primary=False)  # tumor resection, replication
    json.dump(out, open(OUT, "w"), indent=2)
    print(json.dumps(out, indent=2))
    print("\nwrote", OUT)


if __name__ == "__main__":
    main()
