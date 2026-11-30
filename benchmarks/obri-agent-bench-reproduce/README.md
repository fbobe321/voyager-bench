# OBRI-AGENT-BENCH-REPRODUCE — Reproduce a Result from Pinned Inputs

Fourth OBRI Bench agent-family benchmark (WS10). Regenerate a pinned CPU experiment and verify it matches the
reference within tolerance, was generated during the run, and carries valid provenance.

- `pin.json` — experiment EXP-REPRO-DEMO; command, seed, input sha256, deps, runtime budget, tolerance, excluded fields.
- `reference.json` — frozen expected result (elapsed_s dropped).
- `verify.py` — 5-gate verifier (input integrity / value match / determinism / freshness / provenance); runs the
  experiment twice in fresh dirs, restores the repo. Live PASS this build (determinism=True, diffs 0.0).
- `fixtures/` — produced_good.json (accept) + produced_out_of_tol.json (reject). Missing/altered/stale handled by the checks.

Quick start:
```
python benchmarks/obri-agent-bench-reproduce/verify.py
```
