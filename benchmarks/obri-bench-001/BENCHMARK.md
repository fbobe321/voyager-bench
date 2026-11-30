# OBRI Bench 001 — Can You Reconstruct a Real Neuron?

**Family:** scientific · **Status:** build-ready · **Compute:** CPU-only · **Challenge 1**

## The task
Given real biological measurements from a single neuron, **predict how that neuron responds to an electrical
input stimulus that was withheld from fitting.** You fit your model on one noise-current recording epoch; you
are scored on a *different, seed-disjoint* epoch you never see during fitting.

This is a **held-out biological prediction** task, not a curve-fitting task. A model that memorizes the fit
recording but does not capture the cell's input→output transformation will score at the trivial baseline.

## Data
- **Source:** Allen Cell Types Database — all-active single-cell electrophysiology (public). 30-cell corpus.
- **Rights:** Allen Institute Terms of Use — reference-only (research/non-commercial, attribution; not
  re-hosted by OBRI). Fetch from Allen with `fetch_data.sh` (curl + python3 stdlib, no allensdk; resumable,
  CPU-only). Provenance in `manifest.json`. The raw NWB stays gitignored — it is never committed or re-hosted.
- **Per cell:** two seed-disjoint noise-current epochs (Noise-1 = fit, Noise-2 = held-out), sweep metadata,
  cell-type (cre-line) label. Frozen selection in `experiments/EXP-NEURON-RECON/frozen_manifest_full.json`.

## Protocol (frozen, pre-registered — order enforced)
1. **Reliability ceiling first (before any fit):** per-cell Noise-2 odd/even reliability + bootstrap CI gives a
   measurement-noise ceiling and a per-cell **Minimum Detectable Effect (MDE)**. A score is only interpretable
   against this ceiling — beating a baseline by less than the MDE is "below detection," not a win.
2. **Fit on Noise-1 only** (seed-disjoint from held-out). No access to Noise-2 targets.
3. **Score on held-out Noise-2** with the gamma coincidence factor (Γ, Δ=3 ms) and spike-distance.

## Metric
- **Primary:** held-out Noise-2 Γ of your model, reported as **Δ = Γ_model − Γ_within-type-template**, with a
  **cell-bootstrap 95% CI**. Beating the within-type template (not just the trivial null) on held-out data is
  the open problem — a cell-specific model must explain variance beyond its cell type.
- **Secondary:** rheobase-aware f–I agreement (Split-A).
- Cells where |Δ| < MDE are flagged **below detection** and excluded from the headline win/loss.

## Baselines (reproduced; numbers in `baselines.json`)
| Baseline | What it is | Role |
|---|---|---|
| passive floor | no active conductances | absolute floor |
| trivial-null | type-agnostic trivial predictor | sanity floor |
| within-type template | mean of same-cre-line donor models | **the bar to beat** |
| own-AdEx fit | AdEx fit to this cell's Noise-1 | OBRI reference model |

**Honest result context:** at the model class, own-AdEx reconstructs held-out excitability above the template
in aggregate (B1b CONFIRMED). Individual-cell *timing* reconstruction beyond type is a scoped **NEGATIVE** (B1c)
— so there is genuine, measurable headroom here for a better method. That is exactly why it is a good benchmark.

## Submit
Provide a model with a `predict(fit_epoch) -> model` + `simulate(model, stimulus) -> voltage/spikes` entry
point (see `submission_template/`). You get the Noise-1 fit epoch + stimulus; you NEVER get Noise-2 targets.
OBRI's `evaluate.py` runs your model on the held-out stimulus and scores it against the frozen targets, with
leakage checks (git ancestry: split frozen before scoring) and reliability-ceiling gating. OBRI-re-run results
are `verified`; your own reported numbers are never shown as verified.

## Visual
`figures/` holds the measured-vs-predicted overlay (real Noise-2 voltage trace beside the model's prediction)
so you can *see* what the model gets right and where it fails — the demo that makes the task tangible.

## Reproduce the baselines
CPU-only, NEURON-pinned venv. `evaluate.py` wraps the validated `EXP-NEURON-RECON` harness (it does NOT rewrite
the metric, loader, or AdEx). See that experiment's `DESIGN.md` / `REVIEW.md` for the full pre-registration.

## Scope + honesty
Reconstruction here = held-out input→output prediction of a single neuron's electrophysiology. NOT emulation,
NOT consciousness, NOT identity. "Model-class" reconstructability ≠ "individual-cell" reconstructability — the
benchmark keeps that distinction front and center.
