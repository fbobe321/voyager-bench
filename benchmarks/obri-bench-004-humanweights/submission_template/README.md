# OBRI Bench 004 — submission contract

A submission is a Python module exposing two functions:

```python
def fit(train_rows) -> model:
    # train_rows: list of dicts, one per TRAINING edge, each with keys:
    #   row_index, cellid_pre, cellid_post, patientid, clusterid, sliceid, distance, amp_mV
    # amp_mV is the measured EPSP amplitude (mV) target -- present ONLY in train_rows.
    ...

def predict(model, heldout_rows) -> list[float]:
    # heldout_rows: same dicts but WITHOUT amp_mV (held-out targets are never shown).
    # Return one predicted amplitude (mV) per held-out row, in the SAME order.
    ...
```

## How it is scored
`evaluate.py` runs your module under the **frozen grouped-by-patient 5-fold split** (`split.json`): for each
fold it calls `fit()` on the other four folds and `predict()` on the held-out fold, pools the predictions, and
computes the held-out R² (leave-whole-patient-out). It reports your R² against:
- the **leak-free global-mean floor** (R² ≈ −0.021 — the floor a cross-patient model must beat),
- the **per-patient reference bar** (R² ≈ 0.039) and **per-session reference ceiling** (R² ≈ 0.074), which are
  within-group oracles and are **not** reachable with whole patients held out.

Beating the leak-free floor with a bootstrap CI above 0 = genuine cross-patient transferable structure (an open,
currently-negative problem). See `../BENCHMARK.md` for the full honesty framing and limits.

## Example
`example_submission.py` predicts the training-set mean amplitude for every held-out edge. Under the
grouped-by-patient split this is exactly the leak-free floor (R² ≈ −0.021) — it demonstrates the pipeline and
the honest point that whole-patient holdout leaves no session/patient offset to exploit.

## Run
```
.venv/bin/python benchmarks/obri-bench-004-humanweights/evaluate.py --submission path/to/your_submission.py
```
Requires the CC0 CSVs in `data/raw/dryad_t76hdr87b/` (see `../fetch_data.sh`). CPU-only.
