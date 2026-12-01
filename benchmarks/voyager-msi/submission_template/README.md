# VOYAGER-MSI — submission template

A submission is a Python module exposing **`build() -> MSIModel`** (see `../msi_model.py` for the
interface and `example_submission.py` for a concrete, passing reference — the reviewed
empirical-Bayes baseline).

## The interface (`MSIModel`)

```python
class MSIModel:
    architecture: str          # "empirical-bayes" / "gbrt" / "hierarchical" / ...
    training_method: str
    def fit(self, train):                 # train = enriched connection dicts for TRAIN connections
        ...                               #   allowed covariates + measurement-half repeats + the
                                          #   frozen leave-exp-out EB components (mu_type/tau2/sw2/
                                          #   subclass_resid_var). NO truth-half target is present.
    def predict_efficacy(self, conn, k):  # Track A/B/D: yhat for conn from its own first-k meas trials
        ...
    def select_order(self, conns):        # Track C: truth-free score per connection (higher=earlier)
        ...
```

## Leakage contract (hard gates)

- **Never** read a held-out TRUTH-half target (`held_out_targets_read == false`, `truth_half_read == false`).
  The scorer attaches the measurement half only; the target is never in your `conn` dict.
- **Never** use a forbidden covariate derived from the pulse response:
  `psp_amplitude`, `psc_amplitude`, `psp_rise_time`, `psp_decay_tau`, `dynamics`
  (`forbidden_covariates_used == false`). Allowed: pre/post `cre_type` + `cell_class`, geometry
  (distance/depth/layer), pre/post **intrinsic** ephys (separate current steps).
- Respect **dev/eval separation**: EVAL experiments never enter method selection.

## Run

```bash
# self-test + reviewed reference table (no data needed to see the baselines)
python3 benchmarks/voyager-msi/evaluate.py --self-test

# score your submission (needs a local Allen SynPhys cache via OBRI_DATA_DIR)
python3 benchmarks/voyager-msi/evaluate.py --submission path/to/your_submission.py A 5   # Track A, k=5
python3 benchmarks/voyager-msi/evaluate.py --submission path/to/your_submission.py C     # Track C
```

## Where the open headroom is (honest)

- **Track A @ k=1**: near-saturated / unbeaten (`combined_k1 ≈ 0.40` is near-definitional). Not an open contest.
- **Track A @ k≥2**: a modest efficiency regime — the reviewed `A1_matched` heteroscedastic model already
  takes ~+0.02–0.03 R² (DOWNGROADED to efficiency-only; it ties EB at k=1). Beat it CI-separably at a declared k.
- **Track C (active selection)**: the retained open challenge. Feasible selectors to date ≈ the subclass
  proxy; the **oracle (f80 = 0.3) is UNREACHED**. A feasible, truth-free selector that CI-separably beats the
  **feasible proxy** (not merely random) toward the oracle wins. Beating random-but-not-the-proxy is NOT a win
  (that was the FALSIFIED B1 claim).

A valid manifest earns at most `format-validated` (automated schema+provenance+leakage). A real score
requires a maintainer re-run; public publication is **owner-gated** and labelled **open-data reproducibility**.
