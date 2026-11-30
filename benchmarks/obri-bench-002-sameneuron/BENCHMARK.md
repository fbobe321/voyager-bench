# OBRI Bench 002 — Identify the Same Neuron

**Family:** scientific · **Status:** build-ready · **Compute:** CPU-only · **Challenge 2**

Can you recognize an **individual neuron across sessions** by a stable functional property — its graded
tuning fingerprint — *under matched nuisance-variable controls*? This benchmark wraps the committed
experiment `experiments/EXP-LONGITUDINAL-INDIV` (the R2 tuning-fingerprint identity result) as a frozen,
reproducible, honest task. It does **not** re-derive the metric: `evaluate.py` imports the committed scorer
`confirm_676.score` **verbatim** (gates A+B, PD-matched distractor, HD-shuffle control).

## The task
Given per-cell head-direction (HD) tuning fingerprints computed on an **earlier** session, re-identify the
same cells on a **later** session (predict-later-from-earlier), choosing among **nuisance-matched
distractors**. The whole point is the matched control: the candidate set for each query cell is restricted to
cells whose preferred direction (PD) is within **±45°** of the query's PD (a "PD-matched distractor" band), and
the fingerprint is **PD-removed** (circular-mean / von Mises-µ aligned, z-scored SHAPE). So a correct match
must come from residual tuning *shape beyond the shared PD label*, not from the PD label itself.

## Data
- **Primary (CONFIRMED-within-dataset):** DANDI **001676** — "Months-long stability of the head-direction
  system" (Peyrache Lab; chronic 1-photon miniscope calcium, freely-moving mouse, anterodorsal thalamus HD
  cells, ~20 sessions/subject over ~4 weeks). **License: CC-BY-4.0** (attribution; OBRI fetches-not-rehosts).
  See `manifest.json` (WS03-validated). CellReg cross-session table = ground-truth identity LABEL only (never a
  feature). Place the raw NWBs under `$OBRI_DATA_DIR` (default `data/raw/dandi/001676`); raw NWB is **never** committed.
- **Secondary (PARTIAL / rate-carried — a LIMIT, not a win):** DANDI **001431** — chronic ephys, mouse V1,
  drifting-grating orientation tuning, 15 days. Carried only to state the honest cross-dataset boundary.
- **Fetch:** `fetch_data.sh` (DANDI API; CC-BY). Data is **NEVER** committed (gitignored).

## Frozen, pre-registered protocol (`split.json`)
This is an **identity-matching** task, not a train/fit regression, so the "split" is the frozen *held-out
protocol* + target set (metadata only, **no raw data, no measurements**):
- **Held-out direction:** predict-later-session-from-earlier, all ordered session pairs per registration cohort.
- **Identity label:** CellReg global-ROI table (scoring label only; cross-session reliability excluded as
  leakage). **Reliability gate:** per-session tuning MVL ≥ 0.2 (label-free).
- **Matched distractor:** candidate set = cells with |PD_query − PD_ref| ≤ 45° (the true match is always a
  candidate). **Alignment:** circular-mean (von Mises µ); fingerprint = z-scored PD-removed SHAPE.
- **Frozen target set:** the subjects/cohorts scored under freeze `a071dc1` (confirm) and `ccd1950` (broaden,
  richer fingerprint); 7-session subjects are structurally unscoreable (cohort needs ≥8 sessions) — a disclosed
  dataset ceiling, not a signal failure.
- The split records a `content_sha256` over the frozen protocol parameters so the committed protocol is
  verifiable without committing data.

## Metric (gates A + B — reused verbatim from `confirm_676.score`)
Primary statistic = PD-matched-distractor **tie-fair top-1** identification on PD-removed SHAPE fingerprints,
vs a **within-band shuffled-identity null** (nperm). A cohort is CONFIRMED-positive only if **BOTH**:
- **Gate A (null separation):** observed top-1 > `null_mean + 5·null_SD`.
- **Gate B (effect-size floor):** bootstrap-95%-CI **lower bound** ≥ **1.5 × within-band chance**.

**Mandatory artifact control (HD-shuffle):** recompute the fingerprint from ΔF/F binned by a *circularly
time-shifted* head-direction (breaks ΔF/F↔HD binding, preserves each signal's own temporal structure). The
signal is valid only if identification **collapses toward chance** under HD-shuffle.

## Baselines (reproduced; numbers in `baselines.json`; cite committed experiment files)
All numbers are extracted from the committed experiment result JSONs (tracked in git); none is invented.

**Within-dataset 001676 — richer-fingerprint PASS (freeze `ccd1950`, `confirm_676_broaden.py`,
`artifacts676/r2_broaden_result.json`):** 2 fresh subjects, **6/6 admitted cohorts pass gates A+B**, HD-shuffle
collapses on all 6.

| subject · cohort (largest) | obs top-1 | within-band chance | fold | z vs null | boot CI95 | 1.5×chance | A | B | HD-shuffle fold |
|---|---|---|---|---|---|---|---|---|---|
| A0668 · creg448×40 | 0.1717 | 0.0669 | 2.57× | 105.8 | [0.1487, 0.1826] | 0.1004 | ✓ | ✓ | 1.35× (collapses) |
| A0662 · creg233×37 | 0.4396 | 0.1373 | 3.20× | 122.7 | [0.3963, 0.4807] | 0.2059 | ✓ | ✓ | 1.15× (collapses) |

**Within-dataset 001676 — shape-only CONFIRM variant (freeze `a071dc1`, `confirm_676.py`,
`artifacts676/r2_confirm_result.json`):** gate A passes everywhere (z = 16–80, existence replicated across 2
subjects / 6 cohorts) but gate B is **sub-threshold** (point fold 1.39–2.07×, CI-lower below 1.5×chance). A
real-but-modest, honestly sub-threshold effect under the shape-only fingerprint.

> **Reproduction-path note (read before reproducing).** The shipped `run_reference_live()` / `--reference-live`
> command live-recomputes the **shape-only** reference (metric `confirm_676.score`, freeze `a071dc1`) — so a live
> run reproduces the *shape-only CONFIRM variant* numbers (gate A pass, gate B sub-threshold), NOT the headline
> **richer-fingerprint PASS** table. That richer table was produced by a *different fingerprint construction*
> (`confirm_676_broaden.py`, freeze `ccd1950`, `artifacts676/r2_broaden_result.json`) and is echoed from its
> committed JSON; to live-reproduce it, run that script directly. Both are real (gates + HD-shuffle collapse hold
> in each); the submission scorer a contestant is measured against is `confirm_676.score` (shape-only). This is a
> traceability note, not an integrity issue (per the external-readiness audit, 2026-11-29).

**Cross-dataset 001431 — PARTIAL / rate-carried (the honest LIMIT):** under **rate-matched** within-animal
distractors, rate-normalized tuning-SHAPE identity **FAILS gate B** at every band (fold ~1.58–2.03, CI-lower
below floor); unmatched 4.16× conflated mean rate with shape. Cross-dataset generality is **NOT confirmed**.

## Honest scope + limits (stated up front — do not oversell)
- This measures a **necessary condition** for individual reconstruction (identity persistence of a tuning
  fingerprint) — **NOT** reconstruction, **NOT** identity/consciousness, **NOT** recovery of a neuron's
  computation.
- **The matched-distractor control is the entire point.** Unmatched distractors inflate the score (they let the
  shared PD label or stable mean rate do the work); the benchmark only credits shape-beyond-nuisance.
- **Within-dataset status:** the richer-fingerprint signal passes gates A+B on multiple subjects and is
  HD-driven (artifact control passes), but promotion of the confirmed claim's generality remains **owner-/
  review-gated** (flagged for mandatory independent review, not self-promoted). The shape-only variant is
  gate-B sub-threshold. We report both; we do not stretch the modest variant into a confirmed claim.
- **Cross-dataset (001431) is PARTIAL / rate-carried, a current NEGATIVE** on gate B under the proper
  rate-matched control — carried prominently so the benchmark cannot be oversold as cross-modality-general.
- Scope of the positive: 1P calcium, ADn HD cells, up to ~weeks, matched-distractor shape-beyond-PD identity.

## Submit
Provide a module exposing `build_fingerprints(session_files, cellreg) -> (Zs, PD, REL)` (see
`submission_template/`). `evaluate.py` runs your fingerprints through the frozen scorer `confirm_676.score`
(gates A+B + the within-band null), reports obs top-1 / gates / HD-shuffle collapse, with a git-ancestry leak
gate (protocol frozen before scoring). OBRI-re-run results are `verified`; self-reported numbers never are.
CPU-only.

## Provenance
`experiments/EXP-LONGITUDINAL-INDIV/{confirm_676.py (metric, reused verbatim), confirm_676_broaden.py,
R2_CONFIRM_RESULT.md, R2_BROADEN_RESULT.md, R2_CROSSDATASET_RESULT.md (001431 PARTIAL downgrade),
artifacts676/r2_confirm_result.json, artifacts676/r2_broaden_result.json,
artifacts431/r2_crossdataset_result.json}`. Public challenge / leaderboard launch is **owner-gated**.
