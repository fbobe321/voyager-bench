# Voyager IBL-RECON — IBL Brain-Wide Map Population / Single-Trial Neural Reconstruction

**Benchmark id:** `VOYAGER-IBL-RECON-001` · **Family:** scientific · **Status:** build-ready (internal) ·
**Compute:** CPU-only, pure-numpy/scipy · **Promotion to frozen / public: OWNER-GATED**

> ## HONEST FRAMING (binding — read first)
> This is an **open-data POPULATION / SINGLE-TRIAL neural-reconstruction benchmark** (co-smoothing
> bits/spike) on the IBL Brain-Wide Map. **It is NOT "individual-specific reconstruction" and it carries
> NO individual-fingerprint claim.** The individual-specificity claim was **DOWNGRADED by adversarial
> review** (`CLM-IBL-CROSSMOUSE-OWNPOP-REQUIRED-SINGLETRIAL-SURVIVES-DOWNGRADED`): the "individual
> advantage" IS the standard **single-trial-vs-condition-PSTH co-smoothing gap**, which is definitionally
> own-animal; **condition/stimulus tuning is GENERIC across mice** (a pooled, strongly-aligned donor
> model meets-or-beats a target's own condition means). Its genuine value is twofold: **(1)** the IBL BWM
> has **no existing co-smoothing / reconstruction leaderboard** — Voyager sets the bar on a 139-mouse open
> substrate; **(2)** it ships the scoped **measurement-requirement** finding (own simultaneous recording
> required for single-trial reconstruction; no other-animal/pooled prior substitutes — condition structure
> is all that transfers) as a documented **secondary diagnostic**.
>
> **Honest eval label: OPEN-DATA REPRODUCIBILITY — NOT blind competitive validation.** DANDI:000409 is
> public CC-BY, so every target is re-derivable from public data. Scores here are *reproducible reference
> scores worth challenging*, not blind-validated results.

## The task

> *Given one session's simultaneously-recorded population, reconstruct a set of **held-out neurons'**
> single-trial binned spike activity on **held-out trials** from the **held-in** population — and beat the
> reviewed reduced-rank Poisson baseline toward the linear ceiling.*

No connectome or synaptic weights are used → every result is **functional-without-weights (FwoW)** by
construction. This benchmark **wraps already-reviewed results** (`EXP-IBL-RECON`) into a standing,
falsifiable, reproducible reference. It makes **no new scientific claim**, and it **preserves the
individual-specificity downgrade and the rung-3 nonlinear negative faithfully** — honesty is the point.

## Data (substrate)

- **Source:** IBL Brain-Wide Map, **DANDI:000409** (CC-BY-4.0, open; 139 mice · 459 sessions · one shared
  visual-decision task). Per-session **`*_desc-processed_behavior+ecephys.nwb`** (~200–400 MB: processed
  `spike_times` + an 18-column trials table). Raw `_ecephys.nwb` (18–40 GB) and the mp4 video (49.7 TB
  corpus) are **never touched**.
- **Access:** **streamed per-session over HTTP byte-range (`remfile` + `h5py`)** — the whole processed file
  is ~200 MB read in a handful of Range requests. **Held locally, never committed / never re-hosted**;
  submitters fetch from DANDI themselves (link-not-mirror).

## Metric

**Co-smoothing bits/spike (NLB co-bps)**, Poisson, pooled over held-out neurons × bins:
`co-bps = (LL_model − LL_null) / (Σ spikes · ln2)`.
Two nulls: **(a) per-neuron mean rate** (the standard NLB co-bps, the scored metric) and **(b) the
condition-PSTH** (reported; isolates single-trial structure beyond the stimulus).
Peri-stimulus window **[−0.5, +1.0] s** around `gabor_stimulus_onset_time`, **50 ms** bins (30 bins),
**k=8** reduced-rank Poisson latent (the baseline linear-saturation point).

## Protocol (frozen — `split.json`, content-hashed, metadata only, NO raw data)

| Element | Frozen definition |
|---|---|
| Neuron split | per session, held-in / held-out ~**75/25** (`held_out = max(3, U//4)`); **held-out neurons excluded from the latent** |
| Trial split | disjoint **4-fold** trial CV; readouts **train-trials only**, scored on the held-out fold (eval neurons AND eval trials both held out) |
| QC (frozen) | `ibl_quality_score`-ranked units, `firing_rate ≥ 1 Hz`, cap **90** units/session; a session scores iff `U ≥ 18` and `T ≥ 80` |
| Latent | reduced-rank Poisson, **k=8**; full-rank linear = the ceiling |
| Window/bins | **[−0.5, +1.0] s**, **50 ms** (30 bins); seed **7** |
| Sanity | per-neuron `|co-bps| > 6.0` (sparse-GLM blow-up) → that neuron dropped from all keys; eval neurons require ≥ 8 spikes each half |
| Uncertainty | **bootstrap over mice (B=5000)**; CI-separation = paired Δ CI-lower > 0 |
| Scorer | `scorer/cosmooth.py` — **vendored VERBATIM** from `experiments/EXP-IBL-RECON/hardening.py` (+ `baseline.py` primitives); the metric cannot be reimplemented/drifted |

## Baselines (reviewed; full numbers in `baselines.json`)

Reviewed reconstruction bars (N=26 confound-hardening run, `HARDENING.md`; bootstrap 95% CI over mice):

| Model | co-bps | 95% CI | role |
|---|---|---|---|
| per-neuron mean-rate null | 0.000 | — | floor |
| condition-PSTH (population / stimulus-only) | **+0.067** | [0.048, 0.087] | the stimulus-only baseline |
| **co-smoothing own-population (k=8)** | **+0.256** | [0.211, 0.304] | **THE RECONSTRUCTION BAR** (26/26 mice > 0) |
| full-rank linear **ceiling** | +0.292 | [0.241, 0.345] | finite-n linear cap (k=8 reaches **88%** of it) |
| within-condition **shuffle null** | −0.146 | [−0.208, −0.093] | collapses+reverses → sanity passed |
| **LFADS-lite GRU − linear ceiling** (rung-3 GPU) | **−0.026** | [−0.056, −0.0005] | **NONLINEAR does NOT beat the linear ceiling — a documented NEGATIVE** |

**Headroom (honest).** Beat the k=8 reduced-rank Poisson baseline (0.256) toward the linear ceiling
(0.292). Published IBL/Maze co-bps (~0.3–0.4) exceed linear baselines via nonlinear sequence dynamics —
but the rung-3 GPU pilot found **no nonlinear headroom above the linear ceiling** on this 50 ms-binned
stimulus-locked metric. A different temporal prior / raw unsmoothed spikes is an **untested axis**, not a
promised win. Reliability: per-mouse Δ reproduces across disjoint trial halves (r = 0.92); the IBL task has
**no identical-stimulus repeats**, so a formal single-trial noise ceiling is not defined — the
linear-capacity ceiling + split-half Δ stability are the honest reliability proxies (MDE wall).

## Secondary diagnostic — measurement-requirement (NOT a leaderboard metric, NOT a fingerprint)

Carried from `CROSSMOUSE.md` + `CROSSMOUSE_REVIEW.md` (N=26; **independently reviewed → DOWNGRADED**).
It documents a scoped, mission-relevant result — **not** an individuality claim:

| predictor | co-bps | role |
|---|---|---|
| own single-trial population | 0.265 | own simultaneous held-in population → held-out neurons |
| own condition-average (oracle condition ceiling) | 0.059 | any condition-level predictor is bounded near this |
| mismatched-individual, aligned (25 donors avg) | 0.061 | a strongly-aligned donor's condition structure |
| **pooled aligned donor (reviewer's fairer OTHER)** | **0.072** | pooled/denoised donor — its best realistic shot |
| **own_cond − other_pooled** | **−0.012** | a pooled donor **BEATS** the target's own condition means → **condition tuning is GENERIC across mice** |

**Scoped finding (honest).** To reconstruct a target's **single-trial** held-out activity you must observe
the target's **own simultaneously-recorded** population; no other individual's population — even a
strongly-aligned, pooled, denoised donor that meets-or-beats the target's own condition means —
substitutes. The mechanism is within-session single-trial population co-activity (the standard
single-trial-vs-PSTH co-smoothing gap), which is **definitionally own-animal**. It is **NOT** a persistent
individual fingerprint and **NOT** individual stimulus-tuning specificity. What the cross-mouse control
genuinely *adds* over the within-mouse shuffle is the **negative**: condition/stimulus-contrast tuning is
generic across mice.

## Submit

A submission is a module exposing `build() -> ReconModel` (see `submission_template/` and
`ibl_recon_model.py`). `evaluate.py` re-fits it per session/fold (no test-target access), runs
`predict_rates` on the held-out neurons through the **frozen** scorer, and reports the paired Δ vs the
k=8 reduced-rank Poisson baseline with a bootstrap CI over mice. The automated gate
(`../toolkit/validate_submission.py`, reused verbatim) grants at most **`format-validated`** (schema +
provenance + leakage); a real score is a **maintainer re-run**; public publication is **owner-gated**.

## Gaming vectors mitigated

| # | Vector | Mitigation |
|---|---|---|
| G1 | Re-derive targets from the public DANDI set | default = **open-data-reproducibility** label (not blind validation) |
| G2 | Held-out-neuron leakage into the latent | held-out neurons **structurally excluded** from `pop_*`; declared `held_out_neurons_in_latent == false` |
| G3 | Reading the held-out TEST counts (the target) | scorer never hands test counts to `predict_rates`; hard leakage gate `held_out_targets_read == false` |
| G4 | In-sample optimism | readouts fit on **train trials only**; scored on the disjoint fold; re-fit per fold |
| G5 | Metric gaming / reimplementation | metric computed by the **vendored verbatim** `cosmooth.py` (same pooling, same CBPS_SANITY drop, same spike floor); content-hashed `split.json` |
| G6 | Mislabelling single-trial gap as "individual" | **binding honest framing**: nothing is labeled individual-specific; the downgrade + its decomposition are carried in `baselines.json` and here |
| G7 | Cohort cherry-picking | QC frozen (`ibl_quality_score`, ≥1 Hz, cap 90; U≥18, T≥80); scores are a lower bound conditioned on it |

## Scope + honesty (binding)

Population / single-trial neural reconstruction (co-smoothing), IBL BWM, 50 ms-binned stimulus-locked
windows, reduced-rank linear latent regime, **no connectome/weights** (FwoW). **Open-data reproducibility,
NOT blind validation. NOT individual-specific reconstruction. NOT a persistent individual fingerprint. NOT
new biology / identity / consciousness.** Nonlinear modeling shows no headroom above the linear ceiling on
this metric (a documented negative). Promotion to frozen / any public leaderboard is **OWNER-GATED**.
