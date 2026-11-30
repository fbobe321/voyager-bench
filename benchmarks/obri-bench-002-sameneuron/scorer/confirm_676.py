#!/usr/bin/env python
"""R2 CONFIRMATION (frozen prereg a071dc1). Runs the de-novo-floor PD-matched-distractor
shape-beyond-PD identification + HD-shuffle artifact control, per cohort / per subject.

Primary statistic: PD-matched-distractor (+/-45 deg) tie-fair top-1 identification on
circular-mean(=vonMises-mu)-aligned SHAPE fingerprints, predict-later-from-earlier,
vs within-band shuffled-identity null; de-novo floor requires BOTH
  (A) obs > null_mean + 5*null_SD   AND   (B) bootstrap CI-lower >= 1.5 * within-band chance.
HD-shuffle control: same, but tuning computed from dFF binned by circularly time-shifted HD.

Light CPU / numpy. NO NEURON. CellReg = scoring label only. Raw data gitignored.
"""
import numpy as np, glob, os, json, sys, datetime as dt
try:
    import h5py
except ModuleNotFoundError:
    h5py = None

# Portable data location: override with OBRI_DATA_DIR (holds the per-dataset subdirs); defaults to the
# repo-relative data/raw. No internal absolute path is baked into this vendored public copy.
_REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
DATA = os.path.join(os.environ.get("OBRI_DATA_DIR", os.path.join(_REPO, "data", "raw")), "dandi", "001676")
OUT = os.path.join(os.path.dirname(__file__), "artifacts676")
NB = 120
SMOOTH_SIGMA = 1.5
BAND = np.deg2rad(45)
ang = np.linspace(0, 2 * np.pi, NB, endpoint=False)
rng = np.random.default_rng(42)


def circ_smooth(tc):
    x = np.arange(NB)
    k = np.exp(-0.5 * (np.minimum(np.abs(x - NB // 2), NB - np.abs(x - NB // 2)) / SMOOTH_SIGMA) ** 2)
    k /= k.sum()
    return np.real(np.fft.ifft(np.fft.fft(tc) * np.fft.fft(np.roll(k, -NB // 2))))


def session_tuning(fp, hd_shift=False):
    f = h5py.File(fp, "r")
    dff = f["processing"]["ophys"]["DfOverF"]["ROI_dFF"]
    D = dff["data"][:]; Dt = dff["timestamps"][:]; roi_ids = dff["rois"][:]
    pseg_id = f["processing"]["ophys"]["ImageSegmentation"]["PlaneSegmentation"]["id"][:]
    hd = f["acquisition"]["head-direction"]; H = hd["data"][:]; Ht = hd["timestamps"][:]
    f.close()
    idx = np.clip(np.searchsorted(Ht, Dt), 0, len(Ht) - 1)
    hd_at = H[idx]
    if hd_shift:  # break dFF<->HD binding, preserve each signal's own temporal structure
        s = rng.integers(len(hd_at) // 4, 3 * len(hd_at) // 4)
        hd_at = np.roll(hd_at, s)
    good = ~np.isnan(hd_at)
    bins = np.clip(np.floor(hd_at / (2 * np.pi) * NB).astype(int), 0, NB - 1)
    ncell = D.shape[1]
    TC = np.zeros((ncell, NB))
    for b in range(NB):
        m = good & (bins == b)
        if m.sum() > 0:
            TC[:, b] = D[m].mean(0)
    TC = np.array([circ_smooth(TC[i]) for i in range(ncell)])
    local_id = pseg_id[roi_ids]
    return TC, local_id


def vonmises_mu(tc):
    w = tc - tc.min()
    if w.sum() <= 0:
        return 0.0
    return np.arctan2((w * np.sin(ang)).sum(), (w * np.cos(ang)).sum())


def mvl(tc):
    w = tc - tc.min()
    if w.sum() <= 0:
        return 0.0
    w = w / w.sum()
    return np.hypot((w * np.cos(ang)).sum(), (w * np.sin(ang)).sum())


def extract_cohort(files, creg, hd_shift=False):
    NGc, NSc = creg.shape
    Zs = np.full((NGc, NSc, NB), np.nan)   # circular-mean-aligned, z-scored SHAPE
    PD = np.full((NGc, NSc), np.nan)
    REL = np.full((NGc, NSc), np.nan)
    for j, fp in enumerate(files):
        TC, local_id = session_tuning(fp, hd_shift=hd_shift)
        lid2row = {int(l): i for i, l in enumerate(local_id)}
        for g in range(NGc):
            L = creg[g, j]
            if L < 0 or int(L) not in lid2row:
                continue
            tc = TC[lid2row[int(L)]]
            mu = vonmises_mu(tc)
            PD[g, j] = mu % (2 * np.pi)
            REL[g, j] = mvl(tc)
            shift = -int(round(mu / (2 * np.pi) * NB))
            a = np.roll(tc, shift)
            s = a.std()
            Zs[g, j] = (a - a.mean()) / (s if s > 0 else 1)
    return Zs, PD, REL


def circdist(a, b):
    d = np.abs(a - b)
    return np.minimum(d, 2 * np.pi - d)


def score(Zs, PD, REL, Kmin=5, rel_floor=0.2, nperm=1000):
    NGc, NSc, _ = Zs.shape
    present = ~np.isnan(Zs[:, :, 0])
    reliable = present & (REL >= rel_floor)
    cells = np.where(present.sum(1) >= Kmin)[0]
    pairs = [(e, l) for e in range(NSc) for l in range(NSc) if l > e]
    # collect per-pair structures
    P = []
    for e, l in pairs:
        qc = np.array([g for g in cells if reliable[g, e] and reliable[g, l]])
        if len(qc) < 10:
            continue
        S = (Zs[qc, l] @ Zs[qc, e].T) / NB          # query=later rows, ref=earlier cols
        pql = PD[qc, l]; pre = PD[qc, e]
        Bmask = circdist(pql[:, None], pre[None, :]) <= BAND   # band on query PD vs ref PD
        np.fill_diagonal(Bmask, True)                # true match always a candidate
        P.append((S, Bmask, qc))
    if not P:
        return None

    def tiefair_top1(S, Bmask, t):
        nq, nr = S.shape; eps = 1e-9
        tot = 0.0
        for i in range(nq):
            cand = Bmask[i].copy(); cand[t[i]] = True
            sims = np.where(cand, S[i], -np.inf)
            true = S[i, t[i]]; mx = sims.max()
            if true >= mx - eps:
                tot += 1.0 / int((sims >= mx - eps).sum())
        return tot / nq

    # observed
    obs = np.mean([tiefair_top1(S, B, np.arange(S.shape[0])) for S, B, _q in P])
    # within-band analytic chance (mean 1/candidate-count)
    chances = []
    for S, B, _q in P:
        cc = B.sum(1).astype(float)  # diagonal already True
        chances.append(np.mean(1.0 / cc))
    chance = float(np.mean(chances))
    # null: shuffled identity per pair
    null = np.empty(nperm)
    for p in range(nperm):
        null[p] = np.mean([tiefair_top1(S, B, rng.permutation(S.shape[0])) for S, B, _q in P])
    # bootstrap over cells (per-cell mean top1 across pairs)
    cellcredit = {}
    for (S, B, qc) in P:
        nq = S.shape[0]
        for i in range(nq):
            cand = B[i]; sims = np.where(cand, S[i], -np.inf)
            true = S[i, i]; mx = sims.max(); eps = 1e-9
            cr = (1.0 / int((sims >= mx - eps).sum())) if true >= mx - eps else 0.0
            cellcredit.setdefault(int(qc[i]), []).append(cr)   # bootstrap unit = global cell id
    cm = np.array([np.mean(v) for v in cellcredit.values()])
    boot = np.array([cm[rng.integers(0, len(cm), len(cm))].mean() for _ in range(2000)])
    ci = [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]
    nmean, nsd = float(null.mean()), float(null.std())
    gateA = obs > nmean + 5 * nsd
    gateB = ci[0] >= 1.5 * chance
    return {"n_pairs": len(P), "mean_cand_per_query": round(float(np.mean([B.sum(1).mean() for _, B, _q in P])), 1),
            "obs_top1": round(float(obs), 4), "within_band_chance": round(chance, 4),
            "fold_vs_chance": round(float(obs / chance), 2),
            "null_mean": round(nmean, 4), "null_sd": round(nsd, 4),
            "z_vs_null": round(float((obs - nmean) / nsd), 2) if nsd > 0 else None,
            "boot_ci95": [round(ci[0], 4), round(ci[1], 4)],
            "floorA_z5": bool(gateA), "floorB_15x_chance": bool(gateB),
            "floor_1.5x_chance_value": round(1.5 * chance, 4), "passes_floor": bool(gateA and gateB)}


def get_cohorts():
    files = sorted(glob.glob(os.path.join(DATA, "*.nwb")))
    from collections import defaultdict
    by_sub = defaultdict(list)
    for fp in files:
        sub = os.path.basename(fp).split("_")[0]
        by_sub[sub].append(fp)
    return by_sub


def run_subject_cohort(label, files):
    # group this subject's files by CellReg shape; pick target cohort(s)
    from collections import defaultdict
    groups = defaultdict(list)
    for fp in files:
        f = h5py.File(fp, "r"); s = tuple(f["scratch"]["Cell registration"].shape); f.close()
        groups[s].append(fp)
    results = {}
    for shape, gfiles in sorted(groups.items(), key=lambda x: -x[0][1]):
        if shape[1] < 8:   # need enough sessions
            continue
        gfiles = sorted(gfiles)
        f = h5py.File(gfiles[0], "r"); creg = f["scratch"]["Cell registration"][:]; f.close()
        if creg.shape != shape:
            creg = creg[:, :shape[1]]
        tag = f"{label}_creg{shape[0]}x{shape[1]}"
        Zs, PD, REL = extract_cohort(gfiles, creg, hd_shift=False)
        norm = score(Zs, PD, REL)                      # primary: rel_floor 0.2
        Zsh, PDh, RELh = extract_cohort(gfiles, creg, hd_shift=True)
        shuf = score(Zsh, PDh, RELh)                   # shuffle at rel_floor 0.2 (usually None: reliability collapses)
        # clean artifact control at rel_floor=0 (same cells both ways) so collapse is demonstrated, not an exclusion artifact
        base0 = score(Zs, PD, REL, rel_floor=0.0, nperm=500)
        shuf0 = score(Zsh, PDh, RELh, rel_floor=0.0, nperm=500)
        n_rel_norm = int(((REL >= 0.2) & ~np.isnan(REL)).sum())
        n_rel_shuf = int(((RELh >= 0.2) & ~np.isnan(RELh)).sum())
        artifact = {"n_reliable_cellsessions_normal": n_rel_norm, "n_reliable_cellsessions_hdshuffle": n_rel_shuf,
                    "relfloor0_normal_top1": base0["obs_top1"] if base0 else None,
                    "relfloor0_normal_chance": base0["within_band_chance"] if base0 else None,
                    "relfloor0_hdshuffle_top1": shuf0["obs_top1"] if shuf0 else None,
                    "relfloor0_hdshuffle_chance": shuf0["within_band_chance"] if shuf0 else None,
                    "relfloor0_hdshuffle_fold": shuf0["fold_vs_chance"] if shuf0 else None}
        results[tag] = {"n_sessions": shape[1], "n_global": shape[0], "normal": norm,
                        "hd_shuffle_relfloor02": shuf, "artifact_control": artifact}
        print(tag, "normal top1:", norm["obs_top1"] if norm else None, "passes:", norm["passes_floor"] if norm else None,
              "| artifact: reliable norm/shuf=%s/%s, relfloor0 normal=%s shuffle=%s(fold %s)" % (
                  n_rel_norm, n_rel_shuf, artifact["relfloor0_normal_top1"],
                  artifact["relfloor0_hdshuffle_top1"], artifact["relfloor0_hdshuffle_fold"]), flush=True)
    return results


if __name__ == "__main__":
    targets = sys.argv[1:] if len(sys.argv) > 1 else ["sub-A0642"]
    by_sub = get_cohorts()
    allres = {"freeze": "a071dc1", "band_deg": 45, "align": "circular-mean (vonMises mu)", "subjects": {}}
    for sub in targets:
        if sub not in by_sub:
            print("MISSING", sub, flush=True); continue
        allres["subjects"][sub] = run_subject_cohort(sub, by_sub[sub])
        json.dump(allres, open(os.path.join(OUT, "r2_confirm_result.json"), "w"), indent=2)
    print("WROTE r2_confirm_result.json", flush=True)
