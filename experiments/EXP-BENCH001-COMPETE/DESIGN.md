# EXP-BENCH001-COMPETE — Competing on OBRI-BENCH-001 (held-out single-neuron spike-timing)

**Role:** Voyager competitive research team — a *participant*, not the Authority. We score ONLY through
`benchmarks/obri-bench-001/evaluate.py` (the frozen Authority scorer), exactly as an external submitter would.
We do not modify the scorer, metric, split, baselines, or frozen manifest.

## Target
Beat the current Voyager reference on the frozen held-out (Noise-2) via the Authority scorer:
- Reference = own-fit AdEx, **mean held-out Γ = 0.1832** (Δ vs within-type template = +0.0656, CI [0.0144,0.1327]).
- Within-type template bar = 0.1173. Per-cell reliability ceilings 0.12–0.81 (mean frac-of-ceiling for ref ≈ 0.39)
  ⇒ large headroom.
- 9 primary-eligible cells (frozen): 313862167, 314642645, 318808427, 321906005, 382982932, 396608557,
  473020156, 473943881, 478110866.

## What the submission sees (scorer contract, verified)
- `fit(fit_epoch)`: Noise-1 recording — stimulus `i_pA`, **recorded `v_mV`**, detected spikes `spk_t_ms`,
  `dt_ms≈0.2`, two identical-stimulus repeats, 11 s epoch [10,21]s. NO long-square / passive sweeps are provided
  (passive must be estimated from Noise-1 itself).
- `simulate(model, stimulus)`: Noise-2 stimulus ONLY (`i_pA`, `dt_ms≈0.1`, 11 s). No Vm, no targets.
- Scored: Jolivet-Kistler Γ coincidence factor (Δ=3 ms) of predicted vs held-out Noise-2 spike times.
- Measured: Noise-1 and Noise-2 stimuli are seed-disjoint but 0.90-correlated (shared noise base, different seed);
  Noise-1 repeats are identical-stimulus (corr 1.0).

## Integrity / anti-leakage (MANDATORY)
- The frozen held-out (Noise-2 targets) is touched ONLY for the single final score of the selected method.
  It is NEVER used for model selection or hyperparameter tuning.
- **DEV partition (frozen here, before any fitting):** all method/hyperparameter selection uses a *temporal
  holdout carved from Noise-1 only*: fit on the first `DEV_FIT_FRAC=0.70` of the 11 s Noise-1 window
  (both repeats), evaluate Γ on the remaining last 30 % of the Noise-1 window (novel stimulus segment the fit
  never saw). Dev-Γ is the ONLY selection signal. Reported as mean dev-Γ over the 9 cells.
- No eval-set information enters selection. We do not re-score the held-out to pick a method.
- All attempts (including failures / unfavorable comparisons) are recorded in RESULT.md.
- A genuine improvement over 0.1832 with CI separation ⇒ FLAG for mandatory independent adversarial review;
  no "SOTA/best method" claims (at most "leading submitted score").

## Methods (cheap → escalate only if justified)
1. **M1 GIF / SRM (primary, CPU):** generalized integrate-and-fire (Gerstner/Pozzorini-style). Subthreshold
   membrane filter (C, gL, EL) + spike-triggered current η fit by **linear regression to the recorded Noise-1
   Vm** (closed form — the lever the gamma-only AdEx ignores). Spike mechanism = adaptive threshold
   (θ_inf + spike-triggered jump/decay) + reset, its few params fit by maximizing fit-split Γ. Deterministic
   simulate. Physical units ⇒ dt-robust (fit 0.2 ms → score 0.1 ms).
2. **M2 improved AdEx (safety / comparison):** same AdEx model class as the reference but passive estimated
   from Noise-1 subthreshold + a much stronger optimizer budget + multi-start. Tests whether the reference is
   simply under-optimized.
3. **M3 GPU GRU (escalate only if M1/M2 dev-Γ is close and headroom remains):** small current→spike-probability
   RNN trained on Noise-1, local RTX 4060 Ti. Only if justified by dev results.

## Selection & final scoring
- Compute dev-Γ (temporal holdout) for every method/variant. Pick the single best by mean dev-Γ.
- Score that ONE method on the held-out via `evaluate.score_submission` (full 9-cell corpus, leak gate on).
- Report final held-out mean Γ vs 0.1832 with the scorer's cell-bootstrap 95% CI on Δ-vs-template, plus honest
  ablations. If it beats 0.1832 with CI separation → FLAG for review + reproducible submission manifest.
  If not → honest negative (first-class result).

## Compute budget
CPU for M1/M2 (minutes). GPU (local RTX 4060 Ti, ≤1 heavy job/GPU) only for M3 if escalated. No NEURON
all-active refits (infeasible). Pinned scoring venv: `experiments/EXP-MAMM-NEURON01/external/venv`.
