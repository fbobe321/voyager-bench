# VOYAGER-IBL-RECON — submission template

A submission is a Python module exposing **`build() -> ReconModel`** (see `../ibl_recon_model.py` for
the interface and `example_submission.py` for a concrete, passing reference — the reviewed reduced-rank
Poisson baseline).

**Honest framing (binding):** the task is **co-smoothing** — **population / single-trial neural
reconstruction**. It is **NOT individual-specific reconstruction** and **NOT an individual
fingerprint** (that claim was **DOWNGRADED** by adversarial review; see `../BENCHMARK.md`).

## The interface (`ReconModel`)

```python
class ReconModel:
    architecture: str          # "reduced-rank-poisson" / "lfads" / "transformer" / ...
    training_method: str
    def fit(self, pop_train, y_train):   # pop_train: (ntr*N_BINS, n_held_in) z-scored smoothed
        ...                              #   held-in population; y_train: (ntr*N_BINS, n_held_out)
                                         #   held-out neurons' spike counts on TRAIN trials.
    def predict_rates(self, pop_test):   # pop_test: (nte*N_BINS, n_held_in)
        ...                              #   -> (nte*N_BINS, n_held_out) non-negative Poisson rates
```

`N_BINS = 30` (the frozen [−0.5, +1.0] s @ 50 ms window). Rows are blocked as `n_trials × n_bins`, so
a temporal model can reshape to `(n_trials, N_BINS, …)` for recurrent context. The scorer re-fits your
model **per trial-CV fold** and pools co-bps over held-out neurons × bins.

## Leakage contract (hard gates)

- **Never** read a held-out neuron's **TEST** spike counts (the target): `held_out_targets_read ==
  false`, `held_out_test_counts_read == false`. The scorer never hands them to `predict_rates`.
- **Never** put held-out neurons into the latent input: `held_out_neurons_in_latent == false`. `pop_*`
  contains the **held-in** population only.
- Fit readouts on **TRAIN trials only** (`readouts_train_trials_only == true`); scored on the disjoint
  held-out fold.

## Run

```bash
# self-test + reviewed reference table (no data needed to see the baselines)
python3 benchmarks/voyager-ibl-recon/evaluate.py --self-test

# score your submission (needs a local IBL cache via IBL_RECON_DATA_DIR)
IBL_RECON_DATA_DIR=<local cache dir> \
  python3 benchmarks/voyager-ibl-recon/evaluate.py --submission path/to/your_submission.py
```

The cache is the gitignored per-session `.npz` built by `experiments/EXP-IBL-RECON/hardening.py
--extract 26` (streams DANDI:000409 over HTTP byte-range; **nothing is committed/re-hosted** —
submitters fetch from DANDI).

## Where the open headroom is (honest)

- **Beat the k=8 reduced-rank Poisson baseline** (~**0.256** co-bps, N=26) **toward the full-rank
  linear ceiling** (~**0.292**; k=8 already reaches 88% of it). IBL BWM has **no existing co-smoothing
  leaderboard** — this sets the bar on a 139-mouse open substrate.
- **Nonlinear/temporal:** the rung-3 GPU pilot (LFADS-lite GRU) found **NO headroom above the LINEAR
  ceiling** on this 50 ms-binned stimulus-locked metric (`GRU − ceiling = −0.026 [−0.056, −0.0005]`, a
  documented **negative**). A different temporal prior / raw unsmoothed spikes is an **untested axis**,
  not a promised win. Published IBL/Maze co-bps (~0.3–0.4) exceed linear baselines via nonlinear
  dynamics — your opportunity, but the honest prior is that this binning/metric is near-saturated.
- **An individual claim is currently ABSENT** (not the task): cross-session same-animal transfer
  beating cross-animal would be a real fingerprint, but the design is one session/mouse (untested), and
  individual *tuning* differences do **not** survive alignment (condition tuning is generic across mice).

A valid manifest earns at most `format-validated` (automated schema + provenance + leakage). A real
score requires a **maintainer re-run**; public publication is **owner-gated** and labelled **open-data
reproducibility**.
