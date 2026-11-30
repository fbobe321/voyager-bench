# EXP-BENCH001-COMPETE — RESULT

> **INDEPENDENT ADVERSARIAL REVIEW (2026-11-30) — supersedes the self-reported caveats below.**
> Verdicts in the "INDEPENDENT ADVERSARIAL REVIEW" section at the bottom of this file are the
> authoritative scope. Summary: **Q1 = CONFIRMED leading submitted score** (leakage-free,
> bit-for-bit reproducible, robust to dropping the 1.39-ceiling cell AND the top Pvalb cell);
> **Q2 = PARTLY operating-point/excitability, with a modest residual that survives rate-matching**
> (unlike the AdEx reference, which fully collapsed) but is Pvalb-dependent and confounded with
> model class — so NO clean individual-timing-reconstruction claim.



Competing on **OBRI-BENCH-001** (held-out single-neuron Noise-2 spike-timing, Jolivet-Kistler Γ, Δ=3 ms) as a
*participant*. All held-out numbers are produced by the frozen Authority scorer
`benchmarks/obri-bench-001/evaluate.py` (leak gate ON, full 9-cell corpus). We did not modify the scorer,
metric, split, baselines, or frozen manifest.

- **Reference to beat:** own-fit AdEx, mean held-out Γ = **0.1832** (Δ vs within-type template +0.0656,
  CI [0.0144, 0.1327]). Within-type template bar = 0.1173. Mean reliability-ceiling frac for the reference ≈ 0.39.

## Selection was done on DEV only (no held-out leakage)
Model/method selection used the frozen DEV protocol (DESIGN.md): temporal holdout carved from **Noise-1 only**
— fit on the first 70 % of the 11 s Noise-1 window (both repeats), score Γ on the last 30 % (novel stimulus
segment), mean over the 2 repeats, mean over 9 cells. The frozen Noise-2 held-out targets were touched ONLY
for the single final score of the selected method (and, as a post-selection ablation, the AdEx-improved model).

### Dev results (selection signal; short 3.3 s window ⇒ numbers are harder/noisier than the full held-out)
| Method | mean dev-Γ (9 cells) | compute |
|---|---|---|
| **M1 GIF / SRM** (regression-fit subthreshold + gamma-tuned adaptive threshold) | **0.1854** | ~24 s/cell CPU |
| M2 improved AdEx (Noise-1 passive + stronger optimizer, same AdEx class) | 0.0526 | ~100 s/cell CPU |

Per-cell GIF dev-Γ: 313862167 0.094, 314642645 0.231, 318808427 0.033, 321906005 0.019, 382982932 0.151,
396608557 **0.690** (Pvalb), 473020156 0.036, 473943881 0.223, 478110866 0.192.

**Selected method: M1 GIF/SRM** (fit kwargs: de_popsize=10, de_maxiter=15, thr_fit_sweeps=1).

## Methods tried
- **M1 GIF / SRM (`submission_gif.py`, `gifmodel.py`) — selected.** Generalized integrate-and-fire. The
  subthreshold membrane (C, gL, EL) and a 3-timescale spike-triggered current η are fit by **closed-form ridge
  regression to the recorded Noise-1 Vm** — the signal the reference AdEx's gamma-only objective ignores. The
  spike mechanism (θ_inf + 2-timescale adaptive threshold + reset + refractory, 5 params) is fit by maximizing
  fit-split Γ. Deterministic, physical units (fit 0.2 ms → score 0.1 ms). Recovered params are physiological
  (e.g. 313862167: C≈58 pF, R_in≈350 MΩ, EL≈-80 mV).
- **M2 improved AdEx (`submission_adex.py`) — comparator/ablation.** Same AdEx class as the reference, but
  passive estimated from Noise-1 subthreshold and a stronger DE budget (popsize 10/maxiter 15 vs reference 6/8).
  Tests whether the reference is merely under-optimized vs. whether the GIF's regression-to-Vm is the real lever.
- **M3 GPU RNN — not run.** Reserved for escalation only if M1/M2 dev were ambiguous. M1 dev was clearly strong
  (Pvalb 0.69; mean 0.185 on the hard dev window), so escalation to GPU was not justified (§7 start-cheap).

## FINAL held-out score — selected GIF via the Authority scorer (`evaluate.py`, leak gate ON, full 9 cells)
Single final score of the selected method. Leak gate: `ok=True` (frozen manifest committed + ancestor of HEAD).
Wall 317 s CPU, 9 cells.

| | mean held-out Γ | mean Δ vs within-type template | Δ CI95 (cell-bootstrap) | CI sep. from 0 | n(Γ>template) |
|---|---|---|---|---|---|
| **GIF/SRM (this work, selected)** | **0.2703** | **+0.1529** | **[0.0628, 0.2616]** | **YES** | 8/9 |
| own-AdEx reference (baselines.json) | 0.1832 | +0.0656 | [0.0144, 0.1327] | yes | 8/9 |
| within-type template (bar) | 0.1173 | 0 | — | — | — |

**The GIF beats the 0.1832 reference by +0.087 absolute Γ, and more than doubles the Δ-vs-template (+0.153 vs
+0.066) with a cell-bootstrap 95% CI that excludes zero.** → This is a genuine improvement over the reference →
**FLAGGED for mandatory independent adversarial review** (not self-promoted; see caveats).

Per-cell held-out Γ (GIF | template | Δ | ref own-AdEx Γ | frac-of-ceiling):
| cell | cre | GIF Γ | template | Δ | ref AdEx Γ | frac ceiling | below MDE |
|---|---|---|---|---|---|---|---|
| 396608557 | Pvalb L5 | **0.794** | 0.278 | +0.516 | 0.578 | 0.98 | no |
| 473943881 | Htr3a L2/3 | 0.368 | 0.166 | +0.202 | 0.195 | 0.65 | no |
| 382982932 | Nr5a1 L2/3 | 0.345 | 0.108 | +0.237 | 0.145 | 0.63 | no |
| 313862167 | Sst L4 | 0.243 | 0.159 | +0.084 | 0.214 | 0.44 | yes |
| 478110866 | Htr3a L5 | 0.230 | 0.067 | +0.163 | 0.142 | 0.45 | no |
| 314642645 | Rorb L4 | 0.165 | 0.032 | +0.133 | 0.074 | **1.39** | no |
| 318808427 | Nr5a1 L2/3 | 0.153 | 0.080 | +0.073 | 0.144 | 0.25 | no |
| 321906005 | Nr5a1 L4 | 0.091 | 0.144 | −0.053 | 0.080 | 0.41 | yes |
| 473020156 | Rorb L4 | 0.042 | 0.022 | +0.020 | 0.077 | 0.18 | yes |

GIF beats the own-AdEx reference on **8/9** cells (all except 473020156). The single template loss (321906005)
is a cell where the reference also lost to template.

## Honest ablations / caveats (first-class; for the adversarial review)
1. **Operating-point / excitability control NOT yet run on the GIF — the #1 review item.** The reference
   own-AdEx advantage over the template was shown (B1c, `CONTROL_RESULT.md`) to be an EXCITABILITY /
   operating-point artifact that COLLAPSES to ~0 when each donor template is gain-rescaled to fire the
   recipient's own held-out spike count. The GIF is fit to each cell's own Vm and spike count, so part of its
   advantage over the *raw* template is likewise expected to be operating-point (right rate), not reconstructed
   individual *timing*. **We therefore do NOT claim individual-timing reconstruction — only a leading submitted
   score on the benchmark's defined primary metric (Δ vs raw within-type template).** The operating-point-matched
   control (per B1c) MUST be run on the GIF before any timing-reconstruction claim; this is the headline caveat
   for review.
2. **Cell 314642645 frac-of-ceiling = 1.39** (GIF Γ 0.165 > that cell's odd/even reliability ceiling 0.119).
   A single-realization Γ can exceed a noisy low-ceiling estimate, but review should re-examine this cell's
   ceiling / MDE rather than treat its +0.133 Δ at face value.
3. **Method-specificity (GIF vs stronger AdEx) — the gain is GIF-specific, not just better AdEx optimization.**
   On the leak-free dev partition, the improved-AdEx (M2: Noise-1 passive + a DE budget stronger than the
   reference's 6/8) reached only **mean dev-Γ 0.0526**, vs **M1 GIF 0.1854** — a 3.5× gap. M1 beat M2
   head-to-head on **8/9 dev cells**, most tellingly on the Pvalb cell (GIF 0.69 vs AdEx 0.12). So a stronger
   optimizer of the *same AdEx class* does NOT close the gap; the lever is the GIF's regression of the recorded
   Vm into an accurate subthreshold filter + spike-triggered current, which the gamma-only AdEx objective ignores.
   (A post-selection improved-AdEx held-out score was also launched as a supplementary ablation; the AdEx DE on a
   high-firing cell ran pathologically long — a runaway-rate failure mode the GIF avoids via refractory + Vclip —
   so the dev comparison above is the authoritative method-specificity evidence.)
4. **Dev vs held-out scale.** Dev Γ (short 3.3 s last-30% window) is systematically harder than the full-11 s
   held-out; e.g. Pvalb dev 0.69 → held-out 0.79. Dev was used ONLY for selection, never reported as the score.

## Failures / things that did not help (recorded so they are not repeated)
- M2 improved-AdEx DE at popsize=15/maxiter=40 was abandoned at dev time: ~minutes/cell in the pure-Python
  integrator, no measurable dev gain over the 10/15 budget within the compute envelope; re-run at 10/15.
- M3 GPU RNN was NOT needed: M1 GIF's dev performance was decisive, so escalating to a GPU-trained RNN (more
  params, only ~2×11 s trials of data, higher overfit risk) was not justified under the start-cheap rule.
- Per-step numpy-vectorized GIF simulate was ~20× too slow for the DE threshold search; scalar-unrolled
  (3 η + 2 threshold components) + list-indexed current loop made it tractable (~14 ms/sweep) without numba.

---

## INDEPENDENT ADVERSARIAL REVIEW (2026-11-30, reviewer = separate agent; supersedes self-reported caveats)

Scope of review: verify the flagged competitive win survives leakage, dev/eval integrity, the
operating-point control, and robustness — or downgrade/falsify. Two questions kept separate.
No frozen artifact (`benchmarks/obri-bench-001/evaluate.py`, scorer, baselines, manifest) modified.

### Q1 — Is 0.2703 a VALID, reproducible, leakage-free leaderboard score? → **CONFIRMED.**

- **Leakage: CLEAN.** Code-audited the data flow through the frozen scorer. `submission.fit()`
  receives only `fit_epoch` (Noise-1: stimulus + recorded Vm + detected spikes). `submission.simulate()`
  receives only the Noise-2 **stimulus** (`i_pA`, `dt_ms`) — no Vm, no targets. The scorer loads Noise-2
  targets internally (`_load_heldout_targets`) and never passes them to the submission. `submission_gif.py`
  + `gifmodel.py` read no files, hold no data paths, and never touch the held-out — the subthreshold
  regression and the DE threshold search use only the Noise-1 fit sweeps; `simulate` is a deterministic
  forward pass on the stimulus. Leak gate `ok=True` (frozen manifest committed + ancestor of HEAD).
- **Dev/eval integrity: CLEAN, no best-of-many on eval.** Selection used the Noise-1-only temporal dev
  split (`dev_gif.json` mean 0.1854 vs `dev_adex.json` 0.0526); the final-score fit kwargs
  `{de_popsize:10, de_maxiter:15, thr_fit_sweeps:1}` are identical to the dev-selected kwargs. Only the
  GIF was scored on the held-out (`score_adex.log` is 0 bytes — the AdEx eval never completed), so the
  winner was chosen on DEV and scored **once** on EVAL.
- **Reproducible: EXACT.** Re-ran `score_heldout.py` through the frozen scorer in the pinned venv →
  **bit-for-bit identical** on all 9 cells (mean Γ 0.2703, ΔΓ +0.1529, CI [0.0628, 0.2616], leak gate ok).
  Deterministic (seed-fixed DE + deterministic simulate). This is a **maintainer-reproduced** number
  (still self-hosted, not a public-verified leaderboard).
- **Robust (PRIMARY metric Δ vs RAW within-type template, reviewer re-bootstrapped, seed 20261127,
  `opmatch_control.py`):**
  - all 9: +0.1529, CI [0.0628, 0.2616], **CI-sep**, 8/9
  - drop 1.39-ceiling cell 314642645: +0.1554, CI [0.051, 0.283], **CI-sep**, 7/8
  - drop top Pvalb 396608557: +0.1075, CI [0.0432, 0.168], **CI-sep**, 7/8
  - drop BOTH: +0.1038, CI [0.0327, 0.175], **CI-sep**, 6/7
- **Method-specificity confirmed:** GIF dev 0.1854 vs improved-AdEx dev 0.0526 (3.5×); the gain is the
  GIF's regression-to-Vm subthreshold filter, not a stronger optimizer of the same AdEx class.
  (Correction to the self-report: GIF beats improved-AdEx on **7/9 dev cells**, not 8/9 — AdEx wins on
  318808427 and 321906005; conclusion unchanged.)

**Q1 verdict: CONFIRMED-leaderboard-score.** 0.2703 is a valid, reproducible, leakage-free leading
submitted score on the benchmark's frozen primary metric. Legitimate regardless of interpretation.

### The 1.39-ceiling cell (314642645) — NOT inflating the result.

Its GIF Γ 0.165 exceeds its odd/even reliability ceiling 0.119 (frac 1.39). This cell has the lowest
ceiling in the corpus, so a single-realization Γ can exceed a noisy low-ceiling estimate — the ceiling
estimate is the suspect quantity, not the win. It is **not load-bearing**: dropping it *raises* the
primary aggregate (+0.1554). After operating-point matching its raw +0.133 Δ shrinks to +0.035 (most of
its raw edge was operating-point; model rate ratio 1.59). Treat its +0.133 raw Δ as not individually
interpretable, but it does not drive the aggregate.

### Q2 — Reconstruction (individual timing) or excitability (operating-point)? → **PARTLY excitability; a modest residual survives.**

Control (reviewer, `opmatch_control.py`): compare the GIF's held-out Γ against the **operating-point-
matched** within-type template — the B1c matched template (`EXP-NEURON-RECON/control_results.json`,
`gamma_template_matched_mean`), where each within-type donor was gain-rescaled to fire the recipient's
spike COUNT on the recipient's held-out stimulus. Scored on the **identical** frozen Noise-2 sweeps with
the **identical** `adex.gamma_factor` metric (RAW template values are byte-identical across pipelines).

| comparison | mean Δ | CI95 (seed 20261127) | CI-sep | n+ |
|---|---|---|---|---|
| GIF vs **RAW** template (primary metric) | **+0.153** | [0.063, 0.262] | yes | 8/9 |
| GIF vs **operating-point-matched** template | **+0.085** | [0.011, 0.160] | yes | 7/9 |
| matched, drop 1.39 cell | +0.091 | [0.005, 0.175] | yes | 6/8 |
| matched, drop top Pvalb | +0.073 | [−0.006, 0.155] | **no** | 6/8 |
| matched, drop both | +0.078 | [−0.012, 0.169] | **no** | 5/7 |

Rate-matching the template removes ~0.068 of the +0.153 raw advantage (~45%) → **a substantial part of
the GIF's primary-metric edge IS operating-point / excitability** (right spike rate), exactly as the B1c
lesson predicts and as the builder flagged. **However**, unlike the AdEx reference — whose own-vs-matched-
template advantage fully collapsed to −0.002 (B1c) — the GIF retains a positive, CI-separated residual
**+0.085** over the matched template. The dominant Pvalb cell's raw +0.516 Δ falls to +0.182 after
matching (vs the AdEx reference's +0.300 → −0.034 full collapse), i.e. the GIF predicts this cell's
held-out timing better than even a rate-matched donor.

**Two honest limits on reading the residual as individual-timing reconstruction:**
1. **Pvalb-dependent:** dropping the dominant Pvalb cell removes CI-separation of the matched residual
   (+0.073, CI [−0.006, 0.155]). The residual-timing signal is concentrated in (not exclusive to) one
   high-firing cell.
2. **Model-class confound:** the matched template is built from AdEx DONOR models while the GIF is a
   richer model class. A surviving GIF > matched-AdEx residual therefore conflates *individual-timing
   capture* with *GIF-vs-AdEx model-class superiority*. A clean test would rate-match GIF-donor templates
   (not run; larger experiment).

**Q2 verdict:** the GIF's benchmark advantage is **substantially operating-point/excitability but NOT
entirely** — a modest residual survives rate-matching, which distinguishes it from the AdEx reference's
full collapse. This is suggestive of *some* individual-timing capture but is **not a clean individual-
timing-reconstruction result** (Pvalb-dependent + model-class confound). **Honest scope: a leading
submitted score on the primary metric, driven partly by getting the operating point right and partly by a
Pvalb-concentrated residual that cannot yet be cleanly attributed to reconstructed individual timing.**

### Competitive honesty (§8) — PASS.
Scorer/metric/split/baselines/frozen manifest unmodified; same protocol and 9-cell corpus; winner selected
on DEV, scored once on EVAL; all attempts (incl. the abandoned improved-AdEx) recorded. The submission
manifest `benchmarks/submissions/SUB-gif-srm-exp-bench001-compete.json` stands as **format-validated +
maintainer-reproduced** (not a public-verified trust label).
