# OBRI Bench 004 — Predict Held-out Human Synaptic Weights

**Family:** scientific · **Status:** build-ready · **Compute:** CPU-only · **Workstream C (real measured data)**

OBRI Bench's first benchmark wrapping a **real, CC0, measured human synaptic-weight** dataset. The science
is **confirmatory** (already characterized + independently reviewed in `experiments/EXP-HUMANWEIGHTS-t76hdr87b`);
this packages it as a frozen, reproducible, honest benchmark task.

## The task
Given measured human layer 2/3 multipatch paired recordings, **predict the EPSP amplitude (mV) of connected
pyramidal→pyramidal pairs that were held out from fitting.** You fit on a set of patients; you are scored on
**whole patients you never saw during fitting** (grouped-by-patient held-out prediction).

This is a **predictive-structure** benchmark — *not* a biological-microcircuit or circuit-reconstruction
benchmark. The honest finding it packages is that measured human synaptic weights carry **limited predictable
structure beyond session/patient identity**, and that the little that is recoverable is a per-recording-session
amplitude offset confounded with acquisition batch.

## Data
- **Source:** Dryad `doi:10.5061/dryad.t76hdr87b` (Zenodo mirror record `10891892`), "Directed and acyclic
  synaptic connectivity in the human layer 2–3 cortical microcircuit" (Planert et al., bioRxiv 2023,
  doi:10.1101/2021.11.08.467668). **License: CC0-1.0** (public-domain dedication → redistribution-permitted;
  OBRI still fetches-not-rehosts). See `manifest.json` (WS03-validated).
- **Fetch:** `fetch_data.sh` (Zenodo API record 10891892). **Data is NEVER committed** (gitignored).
- **Cohort (primary):** `er` (epilepsy resection) — **1046** connected finite-amplitude P→P edges, **23**
  patients, **149** clusters, **138** slices. `tr` (tumor resection) is a **negative replication** (below).
- **Target:** `avg_psp_amplitude` (mV) of connected (`connected==1`) pairs.

## Frozen, pre-registered split (`split.json`)
**Grouped-by-PATIENT K=5 folds**, leave-whole-patient-out. Deterministic rule (no RNG): `fold = lexicographic
rank of patientid % 5`. Stored as **row indices** into the deterministic `load_connected("er")` ordering plus
the `patient→fold` map, with a `content_sha256` over the ordered edge keys so the split's correspondence to the
raw data is verifiable **without committing data**.

**Why grouped by patient (leakage condition, independent review e85373a):** a recording session/slice is nested
inside a patient (`clusterid = P_<patient>_s<slice>cl<n>`; **92.8%** of slices carry exactly one cluster).
Holding out **whole patients** therefore holds out **whole sessions/slices**, so a submission cannot exploit a
per-session or per-patient amplitude offset learned from a same-session training edge. A plain random edge split
would leak that offset and inflate the score.

## Metric
- **Primary:** grouped-by-patient **held-out R²** of predicted vs measured EPSP amplitude (leave-whole-patient-out,
  pooled over the 5 folds).
- **Compared against two committed reference baselines** (the honest bar + the confound-ceiling):

| Reference baseline (leave-one-edge-out context oracle) | held-out R² | role |
|---|---|---|
| global mean | **−0.0019** | trivial FLOOR |
| **per-patient mean** | **+0.0393** | **the honest BAR** (captures the per-patient offset) |
| **per-session mean** (clusterid ≈ slice ≈ session) | **+0.0736** | **CONFOUND-CEILING** of recoverable structure |
| per-slice mean | +0.0835 | reference (clusterid adds ≈nothing beyond slice) |

The per-patient and per-session numbers are **oracles** — they use within-group context (other edges of the
same patient/session) and are computed by reusing `grouped_loo_r2` **verbatim** from the characterization script
(no stat rewrite). They state how much amplitude variance is recoverable *at each grouping grain*.

**The honest bar is per-patient (0.039), NOT global-mean.** Global-mean (R²≈0) is too weak: it lets a model
claim credit for merely learning session/patient offsets (independent review, condition 1).

- **Leak-free floor (what a leave-whole-patient-out submission actually faces):** the example mean-predictor
  scores **R² = −0.0207** under the frozen grouped-by-patient split. Because whole patients are held out, the
  0.039/0.074 oracles are **unreachable** — there is no within-patient context to exploit.
- **Uncertainty:** the reference oracles carry the shuffle-null p-values in `results.json` (cluster z=8.9,
  p=5e-4; within-patient permutation p=0.001). A submission's headline delta is bootstrapped by the scorer.

## What a result means (honesty)
- Beating the **leak-free grouped-by-patient floor** (CI above 0) would demonstrate **cross-patient
  transferable** structure in measured human synaptic weights — an **open, currently-negative** problem
  (inter-somatic distance r≈0.016; TR non-replication). That is the real headroom.
- Approaching the **0.039–0.074 oracles** *with* within-group context demonstrates recovery of
  **session/patient offset** structure — **not** synaptic biology.

## Baselines (reproduced; numbers in `baselines.json`)
All numbers are OBRI-re-run from the committed experiment via `grouped_loo_r2`; none is invented. Reproduce:
```
.venv/bin/python benchmarks/obri-bench-004-humanweights/evaluate.py --self-test   # CPU-only, ~seconds
```

## Submit
Provide a module exposing `fit(train_rows) -> model` and `predict(model, heldout_rows) -> amplitudes(mV)`
(see `submission_template/`). `heldout_rows` **never** contain the amplitude target. `evaluate.py` runs your
model under the frozen grouped-by-patient split, scores held-out R², and reports it against the per-patient bar
and session ceiling, with a git-ancestry leak gate (split frozen before scoring) and a `content_sha256` check.
OBRI-re-run results are `verified`; self-reported numbers are never shown as verified.

## Scope + honesty (limits stated up front)
- **Single cell type:** all cells pyramidal (`celltype==1`), single synapse class `s11`,
  `celltype_pre==celltype_post==1` for every row → **no cell-type-pair effect is testable** (disciplined-stop on
  the literal cell-type-pair question).
- **ER-only:** the TR (tumor-resection) cohort does **not** replicate (held-out cluster-context R² = −0.47;
  a genuine cohort difference, not merely power — independent review check 5).
- **Session-offset confound:** the recoverable signal is a per-slice/session mean offset inseparable here from
  acquisition batch; it adds ≈nothing beyond slice identity and halves under a per-patient baseline
  (0.074 → +0.032 beyond patient). This is the DOWNGRADE recorded in `RESULT.md` / `INDEP_REVIEW.md` (e85373a).
- **Not** reconstruction, **not** mechanism, **not** cell subtypes, **not** predicting unseen circuits. The
  honest smallness + session-confound of the signal **is** the benchmark.

## Provenance
`experiments/EXP-HUMANWEIGHTS-t76hdr87b/{DESIGN.md, RESULT.md, results.json, INDEP_REVIEW.md,
characterize_efficacy_structure.py}`. Public-table / leaderboard launch is **owner-gated**.
