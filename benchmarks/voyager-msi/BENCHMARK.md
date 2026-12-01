# Voyager MSI — Minimum Sufficient Information to Reconstruct Measured Synaptic Efficacy

**Benchmark id:** `VOYAGER-MSI-001` · **Family:** scientific · **Status:** build-ready (internal) ·
**Compute:** CPU-only, pure-numpy · **Promotion to frozen / public: OWNER-GATED**

> **Honest eval label: OPEN-DATA REPRODUCIBILITY — NOT blind competitive validation.** The Allen SynPhys
> DB is publicly fetchable, so every target is in principle re-derivable from public data. Scores here are
> *reproducible reference scores worth challenging*, not blind-validated results. A weakly-blind secret-split
> track is possible but defeatable by re-derivation from the public DB (see §Leakage, G1) — it is a caveated
> secondary validation only, never the headline.

## The question

> *Given access to measured per-connection synaptic efficacy, what is the **minimum sufficient measured
> information** to reconstruct an individual circuit's efficacy map above a cell-type/population prior — and
> can a method use that information (or **choose which to acquire**) better than the reviewed empirical-Bayes
> (EB) baseline?*

This benchmark **wraps already-reviewed results** into a standing, falsifiable, reproducible reference others
can submit to. It makes **no new scientific claim**; it packages `EXP-MSI-SYNPHYS` (+`-COMPETE`,
`-SELECT-RESOLVE`), **including the downgraded and falsified competitive attempts** — because preserving those
honestly is the point.

## Data (substrate)

- **Source:** Allen SynPhys medium DB (`synphys_r2.0_medium.sqlite`, ~7.3 GB), publicly fetchable via
  `aisynphys`. **Held locally, never committed / never re-hosted** (reference-only redistribution pending an
  explicit SynPhys license confirmation — a release prerequisite).
- **Cohort (frozen, a LOWER BOUND):** detectable connections with ≥ **20** recovered first-pulse ic repeats
  (both halves ≥10) ≈ **1852 connections** (863 ex / 989 in), **862 experiments**.
- **Target `y_i`:** held-out **TRUTH-half** mean of `log|first-pulse amp|` (`pulse_number==0`,
  `previous_pulse_dt>0.5 s`, `clamp_mode='ic'`, QC pass).

## Protocol (frozen — `split.json`, content-hashed, metadata only, NO raw data)

| Element | Frozen definition |
|---|---|
| Split | per-connection **disjoint** measurement/truth halves, permuted by `(SEED=20261130, sid)`; content-hashed manifest; scorer refuses a hash mismatch |
| Priors | **leave-experiment-out (K=5)**; experiment = independent biological unit |
| Dev/Eval | experiments split once **60/40** (`seed 90210`) into DEV (all method selection) and EVAL (scored once) — closes in-sample optimism |
| Uncertainty | **experiment-cluster bootstrap (B=2000)**; CI-separation = paired Δ CI-lower > 0 |
| Forbidden covariates | anything derived from the pulse response: `psp_amplitude`, `psc_amplitude`, `psp_rise_time`, `psp_decay_tau`, `dynamics` |
| Allowed covariates | pre/post `cre_type`+`cell_class`, geometry (distance/depth/layer), pre/post **intrinsic** ephys (separate steps) |
| Scorer | `scorer/msi.py` — **vendored VERBATIM** from `experiments/EXP-MSI-SYNPHYS/msi.py` (the metric cannot be reimplemented/drifted) |

## Tracks (all evaluated; honestly labelled)

| Track | Asks | Status / headroom |
|---|---|---|
| **A Max-Fidelity @ fixed budget** | strongest R² at a fixed #trials/edge (k ∈ {1,2,5}, each its own contest) | **reference** track. k=1 **unbeaten & near-definitional** (don't headline); genuine contest only at **k≥2 efficiency** (A1 already took ~+0.02–0.03) or richer targets |
| **B Min-Measurement @ target** | fewest trials to reach R²≥0.70 | **reference** track (dual of A); EB reaches ~0.70 at **k≈4** |
| **C Active-Selection @ budget** | choose which edges to measure; beat the **feasible proxy** toward the oracle | **RETAINED reference challenge** — see the framing box below. Feasible selectors to date ≈ subclass proxy; **oracle (f80 0.3) UNREACHED** |
| **D Generalization** | held-out independent experiments | 4a within-substrate **READY**; 4b cross-cohort **CANDIDATE** (verify a 2nd in-DB cohort first); 4c cross-substrate **NEEDS-DATA** (no 2nd measured-efficacy dataset) |
| **E Efficiency** | fidelity per unit compute | **reporting axis only** (CPU-light task). **Fidelity ⊥ efficiency — NO composite score.** |

### Track C — "negative baseline = OPEN CHALLENGE" (owner framing, verbatim intent)

Track C is **retained as an appropriately-scoped reference challenge even though existing feasible selectors
failed to beat random/proxy.** A negative result **establishes a baseline + a competitor opportunity; it does
NOT eliminate the question.** The honest baseline is:

> **feasible selectors to date ≈ the subclass proxy; the oracle is unreached.**

The two resolution experiments are preserved faithfully:

- `EXP-MSI-SYNPHYS-COMPETE` B1 (learned covariate selector): **FALSIFIED as a competitive win** — it beats
  *random* (EVAL AUC Δ +0.049) but **ties the feasible proxy** head-to-head (EVAL AUC Δ +0.012 [−0.015,+0.039]).
  Beating random-but-not-the-proxy is **not** a win.
- `EXP-MSI-SELECT-RESOLVE`: **effectively closed** — at full power a feasible selector CI-separably beats the
  proxy by a **tiny, type-structural** margin (+0.024 AUC) that does **not** approach the oracle (oracle Δ ≈
  +0.24, ~10× larger; f80 unmoved toward 0.3). Accessible covariates beyond the subclass partition add ~nothing.

**The open invitation stands:** a feasible, truth-free, accessible-covariate selector that **CI-separably beats
the feasible proxy toward the oracle (f80 → 0.3)** wins. That is a real, falsifiable competitive target — it is
simply unclaimed, with a strong baseline already in place.

## Baselines (reviewed; full numbers in `baselines.json`)

- **Fidelity (A/B/D/E):** type prior **+0.118** (bar to beat) · EB `combined_k1` **+0.418** (unbeaten,
  near-definitional) · `combined_k5` **+0.748** · reliability **ceiling +0.864** (finite-n cap, unbeaten).
- **Selection (C):** random f80 **0.9** · **feasible subclass proxy f80 0.9 (full) / 0.8 (EVAL) — the bar** ·
  oracle f80 **0.3** (upper bound, not reachable).
- **Estimator competitive (A, k≥2):** `A1_matched` heteroscedastic model — **DOWNGRADED** (real + leakage-clean
  but efficiency-only; ties EB at k=1): k5 Δ **+0.024 [+0.017,+0.032]**. A competitor must now **exceed** it at k≥2.
- **Honest negatives (first-class, survive review):** k=1 estimator unbeaten at matched budget; covariate prior
  does **not** generalize across experiments; subset-sufficiency bound stands.

## Submit

A submission is a module exposing `build() -> MSIModel` (see `submission_template/` and `msi_model.py`).
`evaluate.py` fits it (no truth access), runs `predict_efficacy` (Track A/B/D) or `select_order` (Track C)
through the **frozen** scorer, and reports the paired Δ vs EB / f80 vs the feasible proxy with exp-cluster CIs.
The automated gate (`../toolkit/validate_submission.py`, reused verbatim) grants at most **`format-validated`**
(schema + provenance + leakage); a real score is a **maintainer re-run**; public publication is **owner-gated**.

## Gaming vectors mitigated (feasibility review G1–G7)

| # | Vector | Mitigation |
|---|---|---|
| G1 | Re-derive truth-half from the public Allen DB | default = **open-data-reproducibility** label; weakly-blind track caveated, never headline |
| G2 | `PYTHONHASHSEED` non-determinism | split seeded by explicit `(SEED, sid)`; **content-hashed** `split.json`; scorer refuses a mismatch |
| G3 | Forbidden PSP-derived covariates | explicit forbidden list; forbidden covariates are **structurally withheld** (never attached to a submission's `conn` by the scorer) + **self-declared** (`forbidden_covariates_used == false`) + **maintainer-verified** on re-run. Note: the automated toolkit validator hard-gates `held_out_targets_read`; `forbidden_covariates_used` is not auto-enforced by it. |
| G4 | Silently relaxing the win rule | win rule names the **exact budget points** (Track A: Δ CI-lower>0 at the declared k; no cross-budget substitution) |
| G5 | Wrong/weak baseline | Track C bar = the **feasible subclass proxy** (+ random + oracle), per the COMPETE review correction |
| G6 | In-sample optimism | **mandatory dev/eval** experiment split; scored once on EVAL |
| G7 | Cohort cherry-picking | cohort frozen (≥20 repeats); all scores conditioned on it = lower bound |

## Scope + honesty (binding)

Scalar first-pulse `log|amp|` efficacy, **mammalian cortex**, **detectable connections only (lower bound)**,
**estimation-theoretic** — a **quantification** of the measurement-necessity result, **NOT** new biology, **NOT**
reconstruction/identity/consciousness. Does **NOT** transfer to C. elegans. No composite across tracks. No SOTA
language (no external competitor yet → "leading submitted score").
