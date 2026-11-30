---
name: find-neural-benchmark
description: >-
  Discover Voyager Bench / OBRI Bench challenges — scientific (held-out biological
  prediction) and agent (platform) benchmarks — filtered by keyword, family, compute, or
  maturity, and get each one's task, inputs, target, metric, baselines, data access +
  license, and the exact how-to-run command. Use when an agent must pick a neuroscience
  benchmark to attack and needs to know, up front, what it measures, whether its data is
  redistributable, and whether it is runnable through the architecture-neutral scorer.
---

# find-neural-benchmark

## Purpose
Front door for an unfamiliar agent: project the benchmark registry into the agent-facing
`catalog.json` and filter it. Thin wrapper over `voyager-bench list` + the catalog
(`benchmarks/toolkit/build_catalog.py` output). No logic is duplicated — the registry is
the source of truth.

## Inputs
- Positional search terms (ALL must substring-match title/task/metric/id), e.g. `neuron ephys`.
- `--family scientific|agent` (optional).
- `--wired` (optional): only challenges runnable through the NeuralModel scorer (flagship).
- `--id <BENCH-ID>` (optional): print one challenge's full catalog record.
- `--json` (optional; default pretty JSON already).

## Outputs
Per matching challenge: `id`, `family`, `title`, `maturity`, `task`, `inputs`, `target`,
`metric`, `baselines`, `data` (provider/access/license_redistribution), `compute`,
`wired_into_neuralmodel_scorer`, `honest_scope`, and `how_to_run` (copy-pasteable commands).

## Required tools
- Python 3.10+ (stdlib only for this skill). No network, no raw data.
- Reuses `benchmarks/toolkit/build_catalog.py` + `benchmarks/registry.json`.

## Compute
- Milliseconds; CPU-only.

## Permissions
- Read-only metadata. No downloads, no credentials.

## Failure conditions
- No challenge matches → exit 1, `{"status":"no_match"}`, nothing invented.
- `--id` unknown → exit 1 with the list of available ids.

## Example usage
```bash
python skills/find-neural-benchmark/run.py neuron
python skills/find-neural-benchmark/run.py --family scientific --wired
python skills/find-neural-benchmark/run.py --id OBRI-BENCH-001
```

## Scientific limitations
- The catalog indexes OBRI's own benchmarks, not an exhaustive index of neuroscience
  benchmarks. `maturity` is the registry status (`build-ready` here; none are `public`).
  A score is held-out input→output agreement, NOT reconstruction/identity/consciousness.

## Codex / MCP compatibility (by design, not runtime-tested here)
The SKILL.md frontmatter is the Claude Agent Skills format. The skill is a plain CLI
(`run.py` + JSON out), so it is wrappable as an MCP tool or an OpenAI/Codex function by
declaring one string arg (`query`) → stdout JSON. Only the Claude Code path is executed in
this repo's tests; Codex/MCP wrapping is documented, not claimed runtime-verified.
