---
name: prepare-research-submission
description: >-
  Assemble and LOCALLY validate a Voyager Bench submission manifest for your model — the
  bundle a future GitHub-PR submission workflow (WP-SUBMIT) will validate and re-run. It
  emits the standard result record for your NeuralModel via the toolkit, wraps it with the
  benchmark id, model entry point, an honest scope statement, and a no-leakage declaration,
  then checks the whole manifest against the submission schema. Use when an agent has a
  scored model and wants a schema-valid, honest, submittable package (acceptance is owner-gated).
---

# prepare-research-submission

## Purpose
Turn an evaluated `NeuralModel` into a schema-valid **submission manifest**
(`submission_manifest.schema.json`): the self-reported result record + provenance + honest
scope + leakage declaration. Thin wrapper — the score/record come from `voyager-bench
report`; this skill only bundles + validates (no scoring logic).

## Inputs
- `--model <path.py[:Class]>` — your NeuralModel module (see evaluate-neural-model).
- `--out <path>` — where to write the submission manifest JSON (default stdout).
- `--scope "<statement>"` (optional) — your honest scope line; defaults to the benchmark's
  `honest_scope`. Must not claim reconstruction/identity/consciousness.
- `--synthetic` (optional): build a manifest from a wiring smoke (flagged `synthetic:true`,
  not submittable as a biological result — for dry-runs).
- `--max-cells N` (optional): real-data path cell cap.
- `--submission-id <id>` (optional).
- `--python <interp>` (optional): CLI interpreter; defaults to the pinned venv if present.

## Outputs
- A submission manifest: `benchmark_id`, `model` (name/architecture/entry_point/deps),
  embedded `result_record`, `scope_statement`, `leakage_declaration`
  (`held_out_targets_read:false`), `verification` (`self-reported`).
- `validation`: `{manifest_schema: OK|FAIL, result_record_schema: OK|FAIL}`. Exit nonzero on FAIL.

## Required tools
- Python 3.10+, `jsonschema` (project dep). Pinned venv for a real-data manifest, or `--synthetic`.
- Reuses `benchmarks/toolkit/cli.py report` + `submission_manifest.schema.json` + `result_record.schema.json`.

## Compute
- CPU-only; the cost is the one evaluation (see evaluate-neural-model).

## Permissions
- Runs YOUR model via the CLI (untrusted-code posture). Writes only the manifest file. No network.

## Failure conditions
- Result record schema-invalid, or manifest schema-invalid → exit nonzero, names the failing field.
- Scope statement contains an overreach keyword (reconstruct/identity/consciousness) → flagged.
- Real data absent (non-synthetic) → the record is a clean skip; manifest is marked not-submittable.

## Example usage
```bash
# dry-run (synthetic) manifest:
python skills/prepare-research-submission/run.py \
    --model benchmarks/toolkit/examples/constant_rate_model.py --synthetic --out /tmp/submission.json
# real-data manifest (pinned venv auto), 1 cell:
python skills/prepare-research-submission/run.py \
    --model benchmarks/toolkit/examples/constant_rate_model.py --max-cells 1 --out /tmp/submission.json
```

## Scientific limitations
- A valid manifest is **necessary, not sufficient**: WP-SUBMIT re-runs `predict()` on
  held-out targets and only then assigns a verification label; `self-reported` ≠ `verified`.
  Acceptance into the authoritative record and any public leaderboard are **owner-gated**.
  The scope statement must keep fidelity ≠ mechanism (no reconstruction/identity/consciousness).

## Codex / MCP compatibility (by design, not runtime-tested here)
Claude Agent Skills frontmatter; a plain CLI emitting JSON. Wrappable as an MCP tool /
Codex function (`model_path`, `scope`, `synthetic` → manifest JSON). Only the Claude Code
path is executed in this repo's tests.
