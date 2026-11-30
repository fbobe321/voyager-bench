---
name: evaluate-neural-model
description: >-
  Evaluate YOUR OWN model against a Voyager Bench scientific benchmark through the
  architecture-neutral interface, and optionally emit the standard result record. Point it
  at a Python module implementing the NeuralModel contract (fit/predict/save/load; any
  architecture — biophysical, GLM, RNN, transformer, lookup); it is fit on the public fit
  epoch and scored on the held-out target by the FROZEN scorer, exactly like the reference
  baselines. Use when an agent has a candidate model and wants a schema-valid, honest score.
---

# evaluate-neural-model

## Purpose
Run an arbitrary external `NeuralModel` through the same adapter + frozen scorer as the
bundled baselines (architecture-neutral; PRD VB-04), and optionally write a schema-valid
result record (FIDELITY separate from EFFICIENCY). Thin wrapper over `voyager-bench
evaluate` / `report`.

## Inputs
- `--model <path.py>` or `<path.py:ClassName>` — your module. Either expose `build() ->
  NeuralModel` or a `NeuralModel` subclass with a no-arg constructor. Contract:
  `benchmarks/toolkit/neural_model.py` (single-neuron ephys I/O).
- `--synthetic` (optional): offline wiring smoke (NOT a biological score).
- `--max-cells N` (optional): real-data path, score at most N available cells.
- `--record <path>` (optional): also emit the standard result record JSON here (`report`).
- `--python <interp>` (optional): CLI interpreter; defaults to the pinned venv if present.
- `--benchmark <id>` (default `OBRI-BENCH-001`; the only NeuralModel-wired bench today).

## Outputs
- The `evaluate` block (FIDELITY / EFFICIENCY / verification); with `--record`, a result
  record validated against `result_record.schema.json` (`verification.status:self-reported`).
- Exit code mirrors the CLI (nonzero on schema-invalid record).

## Required tools
- Python 3.10+; the pinned venv (scipy+allensdk) for the real-data path, or `--synthetic` offline.
- Reuses `benchmarks/toolkit/cli.py`, `scorer_adapter.py`, `result_record.py`, the frozen `evaluate.py`.

## Compute
- CPU-only. Cost is your model's fit/predict cost; GLM-class ~2 s/cell, AdEx-class ~75 s/cell.

## Permissions
- Imports and runs YOUR module locally (untrusted-code posture: review it first). No network.

## Failure conditions
- Model path missing / no `build()`/`:Class` → clear CLI error, exit nonzero.
- Model returns an unaccepted prediction form → the frozen normalizer rejects it (fix predict()).
- Real data absent → clean skip (no fabricated score); use `--synthetic` to prove the wiring.

## Example usage
```bash
# offline wiring on an external model:
python skills/evaluate-neural-model/run.py --model benchmarks/toolkit/examples/constant_rate_model.py --synthetic
# real Allen data (pinned venv auto), 1 cell, and emit a result record:
python skills/evaluate-neural-model/run.py \
    --model benchmarks/toolkit/examples/constant_rate_model.py --max-cells 1 --record /tmp/record.json
```

## Scientific limitations
- Gamma Δ-vs-template is held-out input→output spike-timing agreement on one somatic
  recording — NOT reconstruction, identity, emulation, or consciousness. `self-reported`
  numbers are never `verified`; a maintainer re-runs `predict()` on held-out targets you
  never see. Beating the within-type template (above the per-cell MDE) is the open problem.

## Codex / MCP compatibility (by design, not runtime-tested here)
Claude Agent Skills frontmatter; a plain CLI. Wrappable as an MCP tool / Codex function
(`model_path`, `synthetic`, `max_cells`, `record` → stdout + optional file). Only the
Claude Code path is executed in this repo's tests.
