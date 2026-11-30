# OBRI Bench 002 — submission contract

A submission is a Python module exposing one function:

```python
def build_fingerprints(session_files, cellreg) -> (Zs, PD, REL):
    # session_files: sorted list of this cohort's NWB paths (earlier -> later)
    # cellreg:       global-ROI x session identity LABEL table (int; -1 = absent) -- LABEL ONLY
    # returns:
    #   Zs : (n_global_cells, n_sessions, NB) PD-removed, z-scored SHAPE tensor (NaN = absent)
    #   PD : (n_global_cells, n_sessions) preferred direction (radians)
    #   REL: (n_global_cells, n_sessions) reliability (tuning mean vector length)
    ...
```

## How it is scored
`evaluate.py` feeds `(Zs, PD, REL)` to the **frozen metric** `confirm_676.score` (imported verbatim from
`experiments/EXP-LONGITUDINAL-INDIV`): PD-matched-distractor (±45°) tie-fair top-1 identification on the
PD-removed SHAPE, predict-later-from-earlier, vs a within-band shuffled-identity null. It reports:
- **Gate A:** obs top-1 > null_mean + 5·null_SD
- **Gate B:** bootstrap-95%-CI lower bound ≥ 1.5 × within-band chance
- **HD-shuffle artifact control:** identity must collapse toward chance when the fingerprint is rebuilt from
  ΔF/F binned by a circularly time-shifted head-direction.

A submission is CONFIRMED-positive on a cohort only if it clears **both** gates **and** collapses under
HD-shuffle. CellReg is a **label only** — never a feature (cross-session reliability is excluded as leakage).

## Example
`example_submission.py` reuses the committed reference extractor `confirm_676.extract_cohort` verbatim, so it
reproduces the committed reference gate numbers. Replace `build_fingerprints` with your own descriptor to try to
beat gate B under the matched distractor.

## Run
```
.venv/bin/python benchmarks/obri-bench-002-sameneuron/evaluate.py --submission path/to/your_submission.py sub-A0668
```
Requires the DANDI:001676 NWBs under `$OBRI_DATA_DIR` (default `data/raw/dandi/001676`; see `../fetch_data.sh`);
raw NWB is never committed. CPU-only (heavy: loads many NWBs). See `../BENCHMARK.md` for the full honesty framing
and limits.
