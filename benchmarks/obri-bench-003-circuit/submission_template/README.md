# OBRI Bench 003 — submission contract

A submission is a Python module exposing one function:

```python
def predict_condition(session, held_col_idx) -> per-cell scores:
    # session:      loaded session dict (analyze.load_session) -- act (N x C binary activation),
    #               cents (N x 3 ROI centroids), cur (C currents), ch (C channel labels),
    #               epos (electrode positions), rid (N roi_id_source).
    #               The held-out column act[:, held_col_idx] must NOT be used (no leakage).
    # held_col_idx: column index of the withheld (channel, current) condition.
    # returns:      length-N float scores (higher = more likely active in the held-out condition).
    ...
```

## How it is scored
`evaluate.py` runs the **frozen leave-one-condition-out protocol**: for each held-out condition it calls your
`predict_condition`, scores the per-cell scores with `analyze.auc` (Mann-Whitney ROC-AUC) against the true
activation labels, averages over conditions (`analyze.mean_auc`), and compares your model to the **three
mandatory baselines** (reused verbatim from `analyze.py`):
- **M_generic** — current-spread field (logistic on ROI spatial features),
- **M_rate** — population-excitability (marginal activation rate),
- **rate-matched shuffle null** — cell-identity shuffle within marginal-rate quintile strata.

Paired-bootstrap 95% CIs on each delta (`analyze.paired_bootstrap`) + the shuffle null (`analyze.shuffle_null`)
decide the frozen positive rule. CellReg/`roi_id_source` is a **label** only (LOSO matching), never a feature.

## Example
`example_submission.py` reproduces the committed `M_individual` (own causal map = mean response to the same
electrode at the other currents) → it reproduces the committed per-session AUCs (primary 0.868). Replace
`predict_condition` with your own recruitment model.

## Scope reminder (do not oversell)
The positive is **bounded**: within-session, already-probed-electrode current-interpolation. It does **not**
extend to a **novel electrode** (leave-whole-channel-out ≈ chance) or **across sessions** (≈ chance). See
`../BENCHMARK.md`.

## Run
```
.venv/bin/python benchmarks/obri-bench-003-circuit/evaluate.py --submission path/to/your_submission.py
```
Requires the DANDI:001868 `sub-ICMS43` NWBs under `$OBRI_DATA_DIR` (default `data/raw/dandi/001868`, in the
`sub-ICMS43` subfolder; see `../fetch_data.sh`); raw NWB is never committed. CPU-only, pure numpy.
