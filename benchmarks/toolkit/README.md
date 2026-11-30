# WP-EVAL — Voyager Bench evaluation toolkit (architecture-neutral)

> **Agent entry point:** for the end-to-end discover → run baseline → evaluate your own model → read
> the result record → prepare a submission loop, start at [`../AGENTS.md`](../AGENTS.md). Machine-readable
> challenge index: [`catalog.json`](catalog.json) (regenerate with `build_catalog.py`). Submission
> manifest schema (WP-SUBMIT precursor): [`submission_manifest.schema.json`](submission_manifest.schema.json).
> Fresh-agent use-test results: [`AGENT_USE_TEST.md`](AGENT_USE_TEST.md). Minimal external model example:
> [`examples/constant_rate_model.py`](examples/constant_rate_model.py).

Standardized, **architecture-neutral** evaluator for the Voyager Bench flagship —
**Voyager Bench 001: Biological Neural Response Prediction** (single-neuron Allen ephys).
It lets a researcher implement **any** model architecture against one interface and be scored
through the **frozen** bench-001 scoring rule (held-out spike-timing Gamma vs the within-type
template, reliability-ceiling gated). **INTERNAL only** — not deployed, published, or pushed.

This package **wraps** the existing harness; it does **not** reimplement scoring, gold, or
splits. The metric, leak gate, split, reliability gating, and baseline ladder live in
`benchmarks/obri-bench-001/` + `experiments/EXP-NEURON-RECON/` and are reused verbatim.

## What's here
| File | Role |
|---|---|
| `neural_model.py` | `NeuralModel` adapter ABC (`fit`/`predict`/`save`/`load`) + the precise single-neuron ephys I/O contract |
| `scorer_adapter.py` | bridges a `NeuralModel` to the **frozen** `obri-bench-001/evaluate.py` scorer (no scoring logic here) |
| `baselines/adex_model.py` | reference baseline **(a)** — AdEx **biophysical** model (wraps the frozen `adex` integrator/fitter) |
| `baselines/glm_model.py` | reference baseline **(b)** — linear-nonlinear / GLM **statistical** model (pure NumPy) |
| `result_record.py` + `.schema.json` | standard result record: FIDELITY separate from EFFICIENCY, provenance, verification |
| `cli.py` + `voyager-bench` | the `voyager-bench` CLI: `list` / `inspect` / `evaluate` / `report` / `selftest` |
| `synthetic_smoke.py` | offline interface-wiring smoke on synthetic data (labeled; **never** a biological score) |

## The `NeuralModel` interface (architecture-neutral)
```python
class NeuralModel(abc.ABC):
    architecture: str        # e.g. "biophysical-ode", "statistical-glm", "recurrent-nn"
    training_method: str
    def fit(self, training_data): ...            # the cell's fit (Noise-1) epoch
    def predict(self, inputs, metadata): ...     # held-out injected current -> predicted response
    def save(self, path): ...
    @classmethod
    def load(cls, path): ...
    def n_params(self) -> int: ...               # optional, for the efficiency record
```

### Single-neuron ephys I/O contract (precise)
- **`fit(training_data)`** receives the cell's fit recording: `noise1_sweeps`, each with the
  **injected current** `i_pA` (picoamperes), recorded `v_mV` (millivolts), time base `t_s`/`dt_s`
  (seconds) / `dt_ms`, detected `spk_t_s`/`spk_t_ms`, and `t_total_s`. Sampling rate = `1/dt_s`
  (bench-001 fit dt ≈ 0.2 ms). Full schema in the `neural_model.py` module docstring.
- **`predict(inputs, metadata)`** receives `inputs` = the **held-out** injected-current waveform
  (pA) and `metadata` (`dt_ms`, `dt_s`, `t_s`, `t_total_s`, units). The model **never** sees the
  held-out response. It returns one of:
  - `{"spike_times_s": [...]}` (preferred) or `{"spike_times_ms": [...]}`,
  - `{"voltage_mV": [...], "dt_ms": dt}` — the frozen scorer detects spikes at the frozen
    threshold (−20 mV, 2 ms refractory),
  - a bare 1-D array = spike times in milliseconds.
- **Target / metric**: held-out Noise-2 spike timing, scored by the frozen Jolivet–Kistler
  **Gamma** (Δ = 3 ms), reported as **Δ = Γ_model − Γ_within-type-template** with a cell-bootstrap
  95% CI, gated against the per-cell reliability ceiling (MDE).

## Architecture-neutrality (PRD VB-04) — two classes, one interface, identical scoring
Two reference baselines of **different architecture classes** both implement `NeuralModel` and
are scored through the **identical** adapter → frozen-scorer path:

| baseline | class | how it predicts |
|---|---|---|
| `AdExModel` (`--model adex`) | **biophysical-ode** | wraps the frozen AdEx integrator + differential-evolution Gamma fit |
| `GLMModel` (`--model glm`) | **statistical-glm** | ridge-regression linear filter + rate-calibrated threshold (LN), pure NumPy |

**Equal information (PRD §6.4 — no unequal-information comparisons):** both baselines receive
exactly the same inputs — the noise fit epoch (current + recorded spikes) and, at prediction,
the held-out current only. In particular the AdEx baseline estimates its passive constants
(`C,gL,EL`) from the fit epoch's **subthreshold noise samples**, *not* from extra hyperpolarizing
long-square steps (which the frozen OBRI own-AdEx reference used but which are **not** part of the
submission fit epoch). So neither class gets information the other lacks.

## Standard result record (FIDELITY ≠ EFFICIENCY, PRD §8)
`result_record.schema.json` (+ `build_record`/`validate`/`emit`) produces one record per
evaluation. Fidelity and efficiency are **separate sub-objects** and are never collapsed:
- `metrics.fidelity` — held-out Gamma / Δ-vs-template / CI / frac-of-ceiling (the biology).
- `metrics.efficiency` — `param_count`, `predict_latency_ms_per_sweep`, `fit_wall_s`,
  `peak_rss_mb` (the cost; measured on CPU).
- plus `benchmark`/`dataset`/`model` versions, `environment` (hardware/python/deps/seeds),
  `provenance` (git SHA + dirty flag + the frozen scorer path), and `verification.status`
  (default **`self-reported`**; only a maintainer re-run is `re-run-internal`/`public-verified`).

## CLI
```bash
# offline (numpy only) — no raw data, no scipy needed:
python benchmarks/toolkit/cli.py list
python benchmarks/toolkit/cli.py inspect OBRI-BENCH-001

# interface-wiring smoke on synthetic data (clearly labeled; NOT a biological score):
python benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 --model glm  --synthetic
python benchmarks/toolkit/cli.py report   OBRI-BENCH-001 --model adex --synthetic --out /tmp/rec.json

# real Allen data present (pinned venv): score N available cells through the FROZEN scorer:
experiments/EXP-MAMM-NEURON01/external/venv/bin/python \
    benchmarks/toolkit/cli.py report OBRI-BENCH-001 --model glm --max-cells 1

# full offline self-test of the whole toolkit:
experiments/EXP-MAMM-NEURON01/external/venv/bin/python benchmarks/toolkit/cli.py selftest
```
When the Allen raw data / allensdk is absent, the real-data path **cleanly skips** (no fabricated
biological score) and points you at `--synthetic`. The synthetic smoke uses the **frozen** Gamma
metric + frozen prediction normalizer, so it exercises the real wiring end to end.

## Scientific honesty (VB-13): fidelity ≠ mechanism
A Gamma score measures **held-out input→output spike-timing agreement** on one somatic recording.
It is **not** a claim of biological reconstruction, emulation, identity, consciousness, or
mechanism. "Model-class" reconstructability of excitability is confirmed in the source experiment;
reconstructing an individual cell's spike **timing beyond its cell type** (above the per-cell MDE
and surviving the operating-point-matched control) is an open, measurable **negative** — that is
the headroom the benchmark rewards. Synthetic-smoke Gamma numbers are wiring checks only and are
flagged `verification.synthetic = true`. See `benchmarks/obri-bench-001/baselines.json → honest_scope`.

## Writing your own model
Implement `NeuralModel` (or expose a module-level `build() -> NeuralModel`) and run
`report OBRI-BENCH-001 --model path/to/your_model.py`. See `baselines/glm_model.py` for a minimal
pure-NumPy example and `baselines/adex_model.py` for wrapping an existing simulator.
```
