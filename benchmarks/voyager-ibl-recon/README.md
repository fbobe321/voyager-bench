# Voyager IBL-RECON benchmark (`VOYAGER-IBL-RECON-001`)

**IBL Brain-Wide Map population / single-trial neural reconstruction** — held-out-neuron **co-smoothing
bits/spike** (DANDI:000409, open CC-BY, streamed, never committed). Build-ready, internal; **promotion to
frozen / public is OWNER-GATED.** No data is committed.

> **Honest framing (binding):** this is **population / single-trial reconstruction, NOT
> individual-specific.** The individual-specificity claim was **DOWNGRADED by adversarial review** — the
> "individual advantage" is the standard single-trial-vs-condition-PSTH co-smoothing gap (definitionally
> own-animal); **condition tuning is generic across mice.** Its genuine value: (1) the first co-smoothing
> bar on a 139-mouse open substrate; (2) it ships the scoped **measurement-requirement** finding (own
> simultaneous recording required; no other-animal/pooled prior substitutes) as a **secondary
> diagnostic.** See [`BENCHMARK.md`](BENCHMARK.md).

This directory turns the **reviewed** `EXP-IBL-RECON` body into a standing benchmark others can submit to.
It makes **no new scientific claim** and preserves the **downgrade** and the rung-3 **nonlinear negative**
faithfully — honesty is a feature.

| File | What |
|---|---|
| [`BENCHMARK.md`](BENCHMARK.md) | full transparent spec: task, frozen protocol, baselines, measurement-requirement diagnostic, gaming-vector mitigations, scope |
| [`baselines.json`](baselines.json) | the reviewed reference numbers (N=26 co-bps table; rung-3 LFADS-lite negative; DOWNGRADED measurement-requirement diagnostic) |
| [`split.json`](split.json) | the frozen protocol (content-hashed; **metadata only, NO raw data**) — generate with `make_split.py` |
| [`scorer/cosmooth.py`](scorer/cosmooth.py) | the frozen scorer, **vendored VERBATIM** from `experiments/EXP-IBL-RECON/hardening.py` (+ `baseline.py` primitives) |
| [`evaluate.py`](evaluate.py) | orchestrator: leak gate + content-hash + data-presence + ReconModel scoring, reusing the frozen scorer |
| [`ibl_recon_model.py`](ibl_recon_model.py) | the `ReconModel` submission interface (+ `ReducedRankPoissonModel` example) |
| [`ibl_recon_submission.schema.json`](ibl_recon_submission.schema.json) | submission manifest schema (validated verbatim by `../toolkit/validate_submission.py`) |
| [`submission_template/`](submission_template/) | `build() -> ReconModel` template + example (the reduced-rank Poisson reference) |

## Quick start

```bash
# self-test + reviewed reference table (no data needed to SEE the baselines)
python3 benchmarks/voyager-ibl-recon/evaluate.py --self-test

# with a local IBL cache (IBL_RECON_DATA_DIR), reproduce the co-bps table live:
IBL_RECON_DATA_DIR=<local cache dir> python3 benchmarks/voyager-ibl-recon/evaluate.py --reference

# score your submission
IBL_RECON_DATA_DIR=<local cache dir> \
  python3 benchmarks/voyager-ibl-recon/evaluate.py --submission path/to/your_submission.py
```

The cache is the gitignored per-session `.npz` built by `experiments/EXP-IBL-RECON/hardening.py --extract
26` (streams DANDI:000409 over byte-range; **nothing committed/re-hosted** — fetch from DANDI).

## Honest eval label

**OPEN-DATA REPRODUCIBILITY, not blind competitive validation.** DANDI:000409 is public CC-BY, so targets
are re-derivable; scores are reproducible reference numbers.

## Scope (binding)

Population / single-trial neural reconstruction (co-smoothing) on IBL BWM, 50 ms-binned stimulus-locked
windows, reduced-rank linear latent regime, no connectome/weights (FwoW). **NOT individual-specific, NOT a
persistent individual fingerprint, NOT new biology / identity / consciousness.** Nonlinear modeling shows
no headroom above the linear ceiling on this metric (a documented negative).
