# OBRI Bench 003 — Predict a Neural Circuit

**Family:** scientific · **Status:** build-ready · **Compute:** CPU-only · **Challenge 3**

Given an animal's **own measured causal recruitment map**, predict how a circuit responds to a **withheld
intervention** — a held-out intracortical-microstimulation (ICMS) current condition — better than a generic
current-spread field, a population-excitability model, and a rate-matched shuffle. This benchmark wraps the
committed experiment `experiments/EXP-INDIV-CIRCUIT-CAUSAL` (DANDI:001868 `sub-ICMS43`). `evaluate.py` imports
the committed scorer `analyze.py` and reuses its ROC-AUC / paired-bootstrap / shuffle-null functions
**verbatim** (no metric rewrite).

## The task
Within one session, a NET probe delivers ICMS at a grid of (electrode channel × current) conditions and a
2-photon field reports per-cell binary **activation**. Hold out **one (channel, current) condition**; from the
other conditions predict each cell's activation in the held-out condition. The held-out condition's own column
is never in any model's training (no leakage). Identity/CellReg is a **label** (LOSO matching), never a feature.

## Data
- **Source:** DANDI **001868** — "Chronic electrophysiology + two-photon calcium imaging of mouse S1 during
  ICMS learning" (longitudinal same-animal). **License: CC-BY-4.0** (attribution; OBRI fetches-not-rehosts).
  See `manifest.json` (WS03-validated). **Readout:** `sub-ICMS43` only (binary `activation` table present);
  `sub-ICMS100` excluded (volumetric ΔF/F, no per-condition binary activation table).
- **Location:** place the raw NWBs under `$OBRI_DATA_DIR` (default `data/raw/dandi/001868`), in the `sub-ICMS43`
  subfolder (~134 MB subset; raw NWB **never** committed; per-file SHA-256 in `split.json`, from the experiment
  `MANIFEST.md`).
- **Full-design sessions scored:** 2022-01-11 (627 ROIs), 01-21 (403), 01-27 (448), 02-05 (416); 28-condition
  grid = channels {8,12,14,17,23,25,32} × currents {2,5,7,10} µA; base rate ≈ 6.4%.

## Frozen, pre-registered protocol (`split.json`)
Metadata only — **no raw data, no activation matrices committed.** The split records the frozen
**leave-one-CONDITION-out** protocol, the 4 full-design sessions, the (channel × current) grid, the three
mandatory baselines, the null definitions, and the per-session file **SHA-256** (so the split↔data
correspondence is verifiable without committing data). Prereg freeze: `a82e894` (committed before scoring).

## Metric (reused verbatim from `analyze.py`)
Per held-out condition: Mann-Whitney **ROC-AUC** of per-cell scores vs the binary activation labels
(`analyze.auc`), averaged over scored conditions (`analyze.mean_auc`). The own-animal model must beat **all
three mandatory baselines** with a paired-bootstrap 95% CI separated from 0 (`analyze.paired_bootstrap`), and
beat a cell-identity shuffle null (`analyze.shuffle_null`):

| Baseline | what |
|---|---|
| **M_generic** (current-spread field) | logistic fit on cell (x,y,z) spatial features for electrode k at the other currents |
| **M_rate** (population-excitability) | each cell's marginal activation rate over all training conditions |
| **rate-matched shuffle null** (MANDATORY confound) | cell-identity shuffle *within marginal-rate quintile strata* |

## Baselines (reproduced; numbers in `baselines.json`; cite committed experiment files)
From `experiments/EXP-INDIV-CIRCUIT-CAUSAL/results.json` (prereg `a82e894`). Primary session 2022-01-11:

| Model | mean AUC | Δ vs individual (paired-bootstrap 95% CI) |
|---|---|---|
| **M_individual (own causal map)** | **0.868** | — |
| M_generic (current-spread) | 0.658 | ΔG = **+0.201** [+0.152, +0.246] ✓ CI-separated |
| M_rate (population-excitability) | 0.564 | ΔR = **+0.308** [+0.268, +0.344] ✓ survives rate-match |

- **Rate-matched cell-shuffle null (mandatory):** obs 0.868 vs null mean **0.537** (97.5th pct 0.572),
  **p = 0.001** → the win is **not** carried by activation rate.
- **Replicates in all 4 full-design sessions:** AUC_ind 0.79–0.92; ΔG CI-separated > 0 and rate-matched
  shuffle p = 0.001 in every session (see `baselines.json`).
- **Mismatched-session null** (donor session's map, cells aligned by position): AUC **0.545** vs own 0.868 →
  the map is session-specific, not a transferable field.

## Honest scope + limits (BOUNDED — do not oversell)
The positive is **tightly bounded**; two post-freeze stricter checks define the edges, carried here as explicit
NEGATIVES so the benchmark cannot be oversold:
- **Does NOT extend to a NOVEL electrode.** Leave-one-whole-CHANNEL-out (predict an *unprobed* electrode's
  recruitment from the others) is ≈ chance for every model (generic 0.47–0.59, individual-cross-electrode
  0.43–0.52, rate 0.22–0.49) — the own map has **no** advantage. The positive is **current-interpolation within
  already-probed electrodes**, not prediction of where an unseen electrode recruits.
- **Does NOT persist across sessions.** Leave-one-later-session-out AUC ≈ 0.49–0.52 ≈ rate ≈ chance — the
  recruitment map is **session-specific**, not a durable individual fingerprint (contrast with OBRI Bench 002's
  cross-week tuning persistence).
- **Single animal, binary readout** (base rate ~6%, so AUC carries label noise); cross-animal mismatch is
  unavailable (ICMS100 incompatible) — the decisive confound control is the within-animal rate-matched shuffle
  (met), with mismatched-session as the cross-specimen substitute (met).
- **Scope of the positive:** within-session, probed-electrode, current-interpolation held-out FUNCTIONAL
  PREDICTION — a necessary step toward reconstruction, **NOT** reconstruction/identity/consciousness.
  Cross-animal / cross-session extension is **owner-gated acquisition**.

## Submit
Provide a module exposing `predict_condition(session, held_idx) -> per-cell scores` for the held-out condition
(see `submission_template/`). `evaluate.py` scores your per-cell predictions with `analyze.auc`/`mean_auc`
against the three mandatory baselines (reused verbatim), with the rate-matched shuffle null, a git-ancestry leak
gate (protocol frozen before scoring), and a per-file SHA-256 check. OBRI-re-run results are `verified`;
self-reported numbers never are. CPU-only.

## Provenance
`experiments/EXP-INDIV-CIRCUIT-CAUSAL/{analyze.py (metric, reused verbatim), PREREG_INDIV_CIRCUIT.md,
RESULT.md, MANIFEST.md (SHA-256), results.json (primary + nulls + LOSO), robustness.json (novel-electrode),
adv_baselines.json (population + kNN baselines)}`. Public challenge / leaderboard launch is **owner-gated**;
cross-animal/cross-session causal data is **owner-gated acquisition**.
