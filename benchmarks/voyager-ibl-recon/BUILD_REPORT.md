# VOYAGER-IBL-RECON — BUILD_REPORT.md

**Benchmark id:** `VOYAGER-IBL-RECON-001` · **Date:** 2026-11-30 · **Status:** build-ready (internal),
**OWNER-GATED** for frozen/public · **Compute:** CPU-only · Mirrors the `benchmarks/voyager-msi/` structure.

## Honest framing statement (binding)

This is an **open-data POPULATION / SINGLE-TRIAL neural-reconstruction benchmark** (held-out-neuron
co-smoothing bits/spike) on the IBL Brain-Wide Map (DANDI:000409). **It is NOT "individual-specific
reconstruction" and carries NO individual-fingerprint claim.** The individual-specificity claim was
**DOWNGRADED by adversarial review** (`CLM-IBL-CROSSMOUSE-OWNPOP-REQUIRED-SINGLETRIAL-SURVIVES-DOWNGRADED`):
the "individual advantage" IS the standard single-trial-vs-condition-PSTH co-smoothing gap, which is
definitionally own-animal; **condition/stimulus tuning is GENERIC across mice** (a pooled, strongly-aligned
donor model meets-or-beats a target's own condition means). Genuine value: **(1)** IBL BWM had **no
existing co-smoothing/reconstruction leaderboard** → Voyager sets the bar on a 139-mouse open substrate;
**(2)** it ships the scoped **measurement-requirement** finding as a documented **secondary diagnostic**.
The downgrade and the rung-3 **nonlinear-does-not-beat-the-linear-ceiling negative** are preserved faithfully.

## What is implemented

| Component | File | Status |
|---|---|---|
| Honest task spec (co-smoothing; population/single-trial; downgrade + measurement-requirement carried) | `BENCHMARK.md`, `README.md` | ✅ |
| **Frozen scorer, vendored VERBATIM** (co-smoothing core from `experiments/EXP-IBL-RECON/hardening.py` + `baseline.py` primitives; lazy `IBL_RECON_DATA_DIR`-only access; no `/data3` paths) | `scorer/cosmooth.py` | ✅ |
| Reviewed baselines (traced, no number invented) | `baselines.json` | ✅ |
| Frozen protocol (content-hashed; metadata only, NO raw data) | `split.json` + `make_split.py` | ✅ (sha256 `179ebf80…`) |
| Submission interface + reference example | `ibl_recon_model.py` (`ReconModel`, `ReducedRankPoissonModel`) | ✅ |
| Submission schema (mirrors the toolkit manifest; hard leakage field) | `ibl_recon_submission.schema.json` | ✅ |
| Submission template + passing example | `submission_template/` | ✅ |
| Passing example submission manifest | `../submissions/SUB-rrpoisson-reference-iblrecon.json` | ✅ (`format-validated`) |
| Orchestrator `--self-test` (no data) / `--reference` / `--submission` | `evaluate.py` | ✅ |
| Registry + discoverability + catalog | `../registry.json`, `../AGENTS.md`, `../toolkit/catalog.json` | ✅ (rebuilt, in sync) |

### Leakage controls (gaming vectors guarded)

- **Held-out-neuron exclusion from the latent** (`held_out_neurons_in_latent == false`): the k=8 latent is
  built from held-in units only; the held-out neurons are never part of `pop_*`.
- **No test-target access** (`held_out_targets_read == false`, the toolkit validator's hard gate): the
  scorer never hands the held-out neurons' TEST counts to `predict_rates`.
- **Train-trials-only readouts**, scored on a disjoint 4-fold; re-fit per fold (in-sample optimism closed).
- **Metric cannot drift**: computed by the vendored verbatim `cosmooth.py` (same per-fold held-in
  representation, same CBPS_SANITY blow-up drop, same ≥8-spike floor, same pooled `(LL/spikes·ln2)`
  reduction). `evaluate.py` content-hashes `split.json` and git-ancestry-gates it before scoring.

### Verification performed

- `evaluate.py --self-test` passes **without data** (prints leak gate, content hash, scorer-reused=True,
  the reviewed reference table, the honest framing, and the secondary diagnostic). ✅
- Submission path smoke-tested on a **synthetic (uncommitted) cache**: the reference `ReducedRankPoissonModel`
  reproduces the frozen `cosmooth_core` own-population co-bps to **~1e-17** (Δ submission−baseline ≈ 0),
  confirming the adapter reuses the identical latent + readout and the pooling is leakage-clean. ✅
- Example submission manifest passes the **verbatim** `toolkit/validate_submission.py` →
  `verification_label: format-validated` (schema + provenance + leakage + registry/provider match). ✅
- `toolkit/build_catalog.py --check` → in sync. ✅
- No data committed: `.gitignore` guards `*.npz/*.nwb/cache/`; `git status` verified clean of data.

## What is release-gated (NOT done here, by design)

- **Promotion build-ready → frozen** and **any public leaderboard** are **OWNER-GATED**.
- A **maintainer live re-run** of `--reference` / `--submission` against the real (uncommitted) IBL cache
  is required to upgrade any score beyond `self-reported`/`format-validated` (the committed numbers are the
  reviewed reference table, extracted verbatim; `data_present: false`).
- Public data redistribution: **link-not-mirror** only — DANDI:000409 is CC-BY and streamed; nothing is
  committed/re-hosted (submitters fetch from DANDI).

## Independent-review checklist (for the flagged adversarial review)

1. **Leakage** — held-out neurons truly excluded from the latent; test counts never reach the model;
   train/test trial disjointness; per-fold re-fit. (Trace `scorer/cosmooth.py::score_model_session`.)
2. **Eval integrity** — content-hash + git-ancestry gate on `split.json`; bootstrap-over-mice CI; the
   reference `ReducedRankPoissonModel` reproducing `cosmooth_core` to numerical noise.
3. **Gaming vectors** — G1–G7 (see `BENCHMARK.md`); especially metric-reimplementation (vendored verbatim)
   and cohort cherry-picking (frozen QC).
4. **Claim accuracy** — every baseline number traces verbatim to a committed, reviewed EXP-IBL-RECON
   artifact (`HARDENING.md` N=26, `gpu/PILOT_RESULT.md`, `CROSSMOUSE_REVIEW.md`); the rung-3 nonlinear
   **negative** is carried, not hidden.
5. **Honest framing (CRITICAL)** — confirm **nothing** is labeled "individual-specific" or an "individual
   fingerprint"; the downgrade is the headline; the measurement-requirement result is scoped as a secondary
   diagnostic and explicitly NOT a leaderboard metric.

## Provenance

All numbers extracted verbatim from committed, independently-reviewed `EXP-IBL-RECON` artifacts
(`HARDENING.md` + `results_hardened.json`, `FEASIBILITY.md` + `results.json`, `gpu/PILOT_RESULT.md` +
`gpu/results_gpu.json`, `CROSSMOUSE.md` + `CROSSMOUSE_REVIEW.md` + `results_crossmouse.json`). No number is
recomputed or invented in this benchmark directory.
