---
name: run-reference-baseline
description: >-
  Run a bundled Voyager Bench reference baseline (AdEx biophysical-ODE or GLM
  statistical) on the flagship single-neuron benchmark through the architecture-neutral
  scorer, as a sanity check before writing your own model. Use when an agent wants to see
  a known-good model flow end-to-end and reproduce the reference fidelity/efficiency
  numbers — on synthetic wiring data offline, or on real Allen data with the pinned venv.
---

# run-reference-baseline

## Purpose
Execute one of the two bundled reference baselines (`adex` = biophysical-ODE, `glm` =
statistical) against `OBRI-BENCH-001` and print its FIDELITY (held-out Gamma Δ-vs-template)
and EFFICIENCY (param count, latency, wall time), kept separate. Thin wrapper over
`voyager-bench evaluate`.

## Inputs
- `--model adex|glm` (default `glm`).
- `--synthetic` (optional): offline interface-wiring smoke — NOT a biological score.
- `--max-cells N` (optional, real-data path): score at most N available cells (quick check).
- `--python <interp>` (optional): interpreter for the CLI; defaults to the pinned venv if
  present, else the current one. Real-data scoring needs the pinned venv (scipy+allensdk).

## Outputs
- The CLI's `evaluate` block: benchmark, model + architecture class, FIDELITY, EFFICIENCY,
  and the verification object (`self-reported`; `synthetic`/`data_present` flags).
- Exit code mirrors the CLI.

## Required tools
- Python 3.10+. Offline (`--synthetic`, numpy) OR the pinned venv for real Allen data.
- Reuses `benchmarks/toolkit/cli.py` → `benchmarks/obri-bench-001/evaluate.py` (frozen scorer).

## Compute
- CPU-only. GLM synthetic: < 1 s. AdEx real: ~75 s/cell (differential evolution; use `--max-cells`).

## Permissions
- Local compute only. No network. Raw data is fetched separately (fetch_data.sh); never committed.

## Failure conditions
- Real-data path with data absent → clean skip (no fabricated score), exit 0, points you at
  `--synthetic` / fetch_data.sh.
- Missing scipy on a bare interpreter for the real-data path → use `--synthetic` or `--python <pinned venv>`.

## Example usage
```bash
python skills/run-reference-baseline/run.py --model glm --synthetic
python skills/run-reference-baseline/run.py --model glm --max-cells 1          # real data, pinned venv auto
python skills/run-reference-baseline/run.py --model adex --max-cells 1
```

## Scientific limitations
- Synthetic Gamma is a wiring check only (`synthetic:true`), never a biological number.
- Reference baselines honor equal-information (PRD §6.4): the AdEx estimates passive params
  from the fit epoch's subthreshold samples, so it can trail the frozen own-AdEx — a
  documented consequence, not a bug. A score is held-out agreement, not reconstruction.

## Codex / MCP compatibility (by design, not runtime-tested here)
Claude Agent Skills frontmatter; a plain CLI with a fixed flag set. Wrappable as an MCP
tool / Codex function (`model`, `synthetic`, `max_cells` → stdout). Only the Claude Code
path is executed in this repo's tests.
