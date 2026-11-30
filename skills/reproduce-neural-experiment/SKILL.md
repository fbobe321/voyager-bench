---
name: reproduce-neural-experiment
description: >-
  Run OBRI's self-contained reproducible demo (EXP-REPRO-DEMO) and verify it reproduces
  the expected result: that output/functional equivalence does NOT imply internal
  (mechanistic) equivalence, on a fully synthetic task. Use when you need to confirm the
  repo's reproducibility claim end-to-end offline, or to demonstrate the "a model can
  match every measurement yet have the wrong internals" lesson with real numbers.
---

# reproduce-neural-experiment

## Purpose
Execute the committed release-candidate reproduction and compare its three-level
scorecard to the expected envelope. The demo rebuilds a small hidden recurrent network,
measures it the way the benchmark does (pooled, noisy, HRF-blurred), asks a blind method
to reconstruct it, and scores E1 output / E2 functional / E3 mechanistic **separately,
never collapsed into one number**. Headline: near-perfect output recovery with markedly
weaker internal recovery.

## Inputs
- `--full` (optional): heavier fit (~3-4 min) instead of fast (~45-60 s).
- `--seed` (optional, default 0).
- `--json` (optional).

## Outputs
- Observed `E1_output_corr`, `E1_null_corr`, `E3_W_corr`, and `output - internal` gap.
- A `comparison` of five booleans (all checks pass, result is PASS, E1/W within tolerance
  of the committed baseline, dissociation present) and a single `reproduced` verdict.
- Exit code 0 iff reproduced.

## Required tools
- Python 3.10+, numpy, scipy (pinned core deps). No GPU, no network, no downloaded data.
- Reuses `scripts/obri_cli.py` → `experiments/EXP-REPRO-DEMO/run_demo.py`.

## Data dependencies
- None external. The synthetic generator is self-contained in `obri_rc/`.

## Compute
- CPU-only. Fast mode ~45-60 s; `--full` ~3-4 min. <500 MB RAM.

## Permissions
- Runs local compute only. Writes `experiments/EXP-REPRO-DEMO/results_demo.json` (the
  demo's own artifact). No network, no credentials.

## Failure conditions
- If the reconstruction does not clear the thresholds (E1≥0.90, beats null by ≥0.50,
  output−internal≥0.20, no parameter leakage) or drifts outside tolerance → `reproduced=False`,
  exit code 1.
- Missing numpy/scipy → ImportError.

## Example usage
```bash
python skills/reproduce-neural-experiment/run.py
python skills/reproduce-neural-experiment/run.py --full --json
```

## Scientific limitations
- **Synthetic validation only.** The reference is a synthetic generator with known
  ground truth; this is **NOT** a reconstruction of any real brain, and E3 is scorable
  ONLY because truth is synthetic.
- The dissociation (output recovered, mechanism not) is a property of the MEASUREMENT
  (pooled/noisy/blurred), demonstrated by the T0 contrast where richer measurement
  recovers more mechanism. It is a methodological lesson, not a biological result.
