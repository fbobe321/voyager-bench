# Voyager Bench

**Open Benchmarks for Biological Neural Response Prediction**

🌐 **Live site: https://voyager-bench.pages.dev**

Can your model predict how a real biological neuron responds to an input it has never seen?
Voyager Bench provides standardized, reproducible challenges where you **train on real neural
recordings, predict held-out biological responses, and compete against reproducible baselines** —
each scored against the data's own reliability ceiling.

- **Architecture-neutral** — bring any model class (biophysical, SNN, RNN, transformer, …).
- **Held-out biological prediction**, never training-set fit.
- **Fidelity reported separately from efficiency** — no single conflated score.
- **Provenance-first** — real, version-controlled results; negatives and flagged/unconfirmed
  positives are shown as prominently as wins.

> A benchmark score measures held-out input→output agreement on recorded data. It is **not** a
> claim of biological reconstruction, identity, continuity, or consciousness. Voyager Bench is part
> of the **Project V** research program, whose *long-term goal* is faithful biological neural
> reconstruction — but what each benchmark *measures* is held-out prediction.

## Benchmarks

**Scientific** (`benchmarks/obri-bench-00{1..4}`): 001 single-neuron response prediction (flagship,
real Allen Cell Types data) · 002 same-neuron identity · 003 circuit recruitment · 004 human
synaptic weights.
**Scientific — reference / build-ready** (data-reproducibility benchmarks, scores are reproducible
reference numbers rather than blind competitive validation; not on the flagship leaderboard):
`benchmarks/voyager-msi` (**VOYAGER-MSI-001** — minimum sufficient information to reconstruct measured
synaptic efficacy on Allen SynPhys; ships its own **downgraded/falsified** competitive attempts and
keeps Track-C active-selection as a *negative-baseline-as-open-challenge*) ·
`benchmarks/voyager-ibl-recon` (**VOYAGER-IBL-RECON-001** — IBL Brain-Wide Map held-out-neuron
**co-smoothing bits/spike** on DANDI:000409, CC-BY). Honest framing is binding: VOYAGER-IBL-RECON-001
is **population / single-trial reconstruction, NOT individual-specific** — the individual-specificity
claim was **downgraded** by adversarial review (condition tuning is generic across mice); it ships the
scoped measurement-requirement result as a *secondary diagnostic*.
**Agent** (`benchmarks/obri-agent-bench-*`): FLAW · DISCOVER · EVIDENCE · REPRODUCE · CONTRIBUTE.

See the per-benchmark `BENCHMARK.md` for the frozen split, baselines, metric, and reliability ceiling,
and `docs/voyager/` for the cross-benchmark **Reconstruction Budget** synthesis and a plain-language
findings summary.

## Dual-role disclosure

Voyager operates as **both** the neutral benchmark **Authority** (definitions, frozen metrics/splits,
scorer integrity, submission validation, the leaderboard) **and** an active **competitive participant**
(the Voyager Research Team). Any Voyager Research Team entry competes under the same published rules as
any external submission, with **no scoring privileges, no hidden-test access, and no exemptions**. The
Authority and the Research Team are firewalled roles on one codebase. Submissions are **PR-based and
maintainer-reproduced**: automatic execution of untrusted submissions is **disabled** (the CI submit
workflow under `ci/` is not enabled on this repository).

## Quickstart (flagship 001)

```bash
# 1. list / inspect
python3 benchmarks/toolkit/cli.py list
python3 benchmarks/toolkit/cli.py inspect OBRI-BENCH-001

# 2. fetch the data (Allen Cell Types — referenced, not re-hosted)
bash benchmarks/obri-bench-001/fetch_data.sh       # OBRI_DATA_DIR controls where

# 3. implement a model against benchmarks/toolkit/neural_model.py (NeuralModel ABC),
#    then evaluate it through the frozen scorer:
python3 benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 --model your_model.py
```

Live scoring of the single-neuron flagship needs a numpy-compatible scientific Python env
(numpy + scipy + allensdk + h5py); `list`/`inspect` and the agent benchmarks run on a bare install.
See `benchmarks/AGENTS.md` for the full agent-native workflow and `benchmarks/SUBMISSION.md` for how
submissions are validated and labeled (`self-reported` → `format-validated` → maintainer-reproduced).

## Data & licensing

- **Code:** MIT (see `LICENSE`).
- **Data is referenced, not re-hosted.** The flagship uses the **Allen Cell Types Database** under
  the Allen Institute Terms of Use (research/non-commercial, attribution; fetched from Allen, never
  redistributed here). Other datasets are CC-BY / CC0 and linked at their origin repositories.
  Raw data is never committed.

## Status

Pre-release preview (working title *Voyager*). CI validation of submissions is provided under `ci/`
and is not yet enabled on this repository. Contributions, reproductions, better baselines, and
scientific corrections are welcome — see `benchmarks/CONTRIBUTING.md`.
