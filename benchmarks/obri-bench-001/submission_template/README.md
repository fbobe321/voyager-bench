# OBRI Bench 001 — Submission contract

You submit a small Python module that exposes **two functions**. OBRI's `evaluate.py` imports
it, fits it on the **Noise-1** epoch, runs it on the **held-out Noise-2 stimulus**, and scores it
with the frozen Γ metric. **You never see the Noise-2 spike targets.**

```python
def fit(fit_epoch) -> model:
    ...

def simulate(model, stimulus) -> prediction:
    ...
```

## What `fit` receives
`fit_epoch` is a dict describing the cell's **Noise-1 recording** (the fit split — you are allowed
to see this):

| key | meaning |
|---|---|
| `cell_id`, `cre`, `layer` | cell identity + cre-line / cortical layer |
| `epoch_s` | the scored epoch `[10.0, 21.0]` s |
| `noise1_sweeps` | list of sweeps, each with `i_pA`, `t_s`, `v_mV`, `spk_t_s`, `spk_t_ms`, `dt_s`, `dt_ms`, `t_total_s` |

Return any `model` object you like — it is passed straight back to `simulate`.

## What `simulate` receives
`stimulus` is **one held-out Noise-2 sweep, STIMULUS ONLY** — no voltage, no spike targets:

| key | meaning |
|---|---|
| `sweep` | Allen sweep number |
| `i_pA` | injected current (pA) over the scored epoch |
| `t_s`, `dt_s`, `dt_ms` | time base |
| `t_total_s` | epoch duration (s) |

## What `simulate` must return (`prediction`)
Any one of:
- a 1-D array/list of **spike times in milliseconds**, or
- `{"spike_times_ms": [...]}` or `{"spike_times_s": [...]}`, or
- `{"voltage_mV": [...], "dt_ms": <dt>}` — OBRI detects spikes at the frozen threshold
  (−20 mV, 2 ms refractory).

## How it is scored
- Primary metric: held-out Noise-2 **gamma coincidence factor** (Jolivet–Kistler, Δ=3 ms,
  chance-normalized) of your spikes vs the real recorded spikes.
- Headline: **Δ = Γ_you − Γ_within-type-template**, with a **cell-bootstrap 95% CI**.
- Cells where `|Δ| < MDE` (per-cell minimum detectable effect from the reliability ceiling) are
  flagged **below-detection** and excluded from the headline win/loss.
- The bar to beat is the **within-type template**, not the trivial null. See `../baselines.json`.
- OBRI re-runs your model; your self-reported number is never shown as `verified`.

## Leakage rules (enforced)
- The held-out split is **frozen in git before scoring** — `evaluate.py` refuses to score unless
  `frozen_manifest_full.json`'s commit is an ancestor of HEAD.
- Your `simulate` only ever receives the Noise-2 **stimulus**; the targets are loaded separately.
- Honest scope: beating the within-type template *and surviving the operating-point-matched
  control* is the open problem. Individual spike-**timing** reconstruction beyond cell type is a
  measured **NEGATIVE** at the reduced-AdEx resolution (see `../baselines.json` → `honest_scope`).

## Run it
```bash
# live scoring needs the pinned allensdk/NEURON venv + the Allen raw data
experiments/EXP-MAMM-NEURON01/external/venv/bin/python benchmarks/obri-bench-001/evaluate.py --self-test
# score a whole submission across all primary-eligible cells:
experiments/EXP-MAMM-NEURON01/external/venv/bin/python benchmarks/obri-bench-001/evaluate.py \
    --submission benchmarks/obri-bench-001/submission_template/example_submission.py
```

`example_submission.py` is the **trivial-null** reference baseline (replay the Noise-1 spike
train as the Noise-2 prediction). It is intentionally weak — it demonstrates the pipeline end to
end and reproduces the committed `trivial-null` numbers. Replace `fit`/`simulate` with your real
model (e.g. an AdEx or biophysical reconstruction) to attack the within-type-template headroom.
