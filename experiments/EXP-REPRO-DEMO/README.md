# EXP-REPRO-DEMO — the OBRI public reproducible demo

**One self-contained experiment you can run in under a minute on an ordinary laptop** — no
downloaded data, no connectome, no GPU. It demonstrates OBRI's central methodological
finding on a fully synthetic benchmark task:

> **Output / functional equivalence does not imply internal equivalence.**
> A reconstructed model can reproduce almost every achievable *measurement* while recovering
> the system's *internal mechanism* only weakly. (This is the TC03b result on the
> [scoreboard](../../docs/SCOREBOARD.md), reduced to a seconds-scale, data-free demo.)

The demo uses the **OBRI Reconstruction Challenge (OBRI-RC)** benchmark (`obri_rc/`,
spec in [`docs/OBRI_RC_SPEC.md`](../../docs/OBRI_RC_SPEC.md)). Every task scores **three
independent levels that are never collapsed into one number**:

| level | what it measures |
|---|---|
| **E1 output** | reproduce *withheld* (held-out-stimulus) observations |
| **E2 functional** | behave correctly under a *novel perturbation* |
| **E3 mechanistic** | recover hidden connectivity `W` and the calcium timescale `tau_Ca` — scorable here **only because the reference is synthetic** and the truth is known |

## Evidence level — read first

`synthetic_validation`. The reference is a **synthetic generator with known ground truth**,
not a recording of any real brain. This demo shows that a reconstruction method can be
fooled by output metrics — it makes **no** biological claim. Where a hidden mechanism is not
independently known, E3 is reported `not_evaluable`, never 0 or 1.

## Supported environment / pinned deps

- **Python** ≥ 3.10 (verified on 3.12.3)
- **numpy** ≥ 1.24 (verified on 2.5.4) and **scipy** ≥ 1.10 (verified on 1.18.1) — the only
  runtime dependencies. No torch, Brian2, GPU, or network access.
- Dev/test: **pytest** ≥ 7 (verified on 9.2).

## Install

```bash
git clone <this-repo> obri && cd obri
python -m venv .venv && .venv/bin/pip install -e .[dev]   # installs numpy, scipy, pytest
```

## Sample data

None to download — the task **generates its own synthetic reference** (a small recurrent
rate network with a hidden calcium state) at a fixed seed. The "measurement" is produced by
pooling, adding noise, and HRF-blurring the network's activity, exactly as the benchmark
does. The reconstruction method (`OBRIReconstructor`, the project's reference blind-fit
baseline) never sees the hidden parameters — a leakage guard checks this on every run.

## One reproduction command

```bash
python experiments/EXP-REPRO-DEMO/run_demo.py            # fast,  ~30-60 s
python experiments/EXP-REPRO-DEMO/run_demo.py --full     # heavier fit, ~3-4 min
```

Deterministic (`--seed`, default 0). Writes `results_demo.json`.

## Expected output

Fast config (`restarts=1, maxiter=25`, seed 0) reproduces (small numeric drift across
BLAS/platforms is expected; the **dissociation** is the robust, falsifiable claim):

```
Three-level scorecard (never collapsed into one number):
  task                       E1 output   E2 funct.   E3 W_corr
  ------------------------------------------------------------
  T1 null (train-mean)           0.000         n/a    not_eval
  T1 obri-reconstruct            0.948       0.871       0.604
  T0 obri-reconstruct            0.995       0.986       0.642

Quantitative comparison (T1, pooled/noisy measurement):
  output E1           = 0.948   (null = 0.000; beats null by 0.948)
  internal  W_corr    = 0.604   tau_Ca rel.err = 0.680
  output - internal   = 0.344  <-- output recovered far better than mechanism
RESULT: PASS — reproduced the expected dissociation.
```

**Quantitative comparison / headline (the point of the demo).** On the pooled, noisy T1
measurement the reconstruction reproduces the held-out **output** almost perfectly
(E1 ≈ 0.95, far above the null's 0.00) but recovers the hidden **connectivity** only weakly
(`W_corr` ≈ 0.60) and the calcium timescale poorly (`tau_Ca` rel.err ≈ 0.68). The
**output-minus-internal gap ≈ 0.34** is the finding. The `T0` sanity task (near-full,
low-noise observation of the *same* generator) recovers at least as much of `W` — so the gap
is a property of the **measurement**, not a broken fit.

The script prints a **PASS/FAIL verdict** against explicit thresholds (E1 ≥ 0.90; beats null
by ≥ 0.50; output − internal ≥ 0.20; leakage guard passes) and exits non-zero on FAIL, so it
doubles as a regression check.

## Tests

```bash
python -m pytest experiments/EXP-REPRO-DEMO/test_repro_demo.py -q
```

Four fast, data-free tests assert the output floor + null margin (E1), the output>internal
dissociation (E3), the leakage guard, and that the scorecard keeps three separate levels
with no global score.

## Limitations (honest scope)

- **Synthetic only.** Known-truth generator; `synthetic_validation`. This demonstrates a
  *reconstruction-methodology* hazard, not a reconstruction of biology. Do not read E1 as
  evidence about any real brain.
- **Identifiability, not failure.** Weak E3 under pooled measurement reflects what that
  measurement can *constrain*, not a bug — the T0 contrast makes this explicit.
- **One instance / one generator.** The suite-level result (`experiments/EXP-BM01/`) runs
  multiple seeds and tiers (T0/T1/T3) for uncertainty; this demo is the minimal entry point.
- **Reference method is a baseline**, not a tuned state-of-the-art reconstructor; the claim
  is about the *measurement-to-mechanism gap*, which a stronger fitter does not close on
  pooled data (see TC03b and TC05 on the scoreboard).
- The complementary **learning** lesson (a correct-stationary-but-wrong-*learning* model is
  exposed only by a forgetting-curve probe — TC06) is in the full suite as task **T3**.
