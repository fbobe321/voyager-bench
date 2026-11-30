# OBRI-AGENT-BENCH-FLAW — Detect a Flawed Scientific Claim

First benchmark in the OBRI Bench **agent family** (WS10): can an AI agent catch the classes of scientific flaw
that OBRI's independent-review gate catches?

- `cases.json` — 21 frozen cases (8 sound, 13 flawed; v1.3), grounded in real OBRI review history. Gold labels hidden
  from submissions.
- `evaluate.py` — reference scorer; strips gold, runs a submission's `review(case)`, scores vs frozen gold +
  baselines. `python evaluate.py` scores the bundled heuristic.
- `baseline_reviewer.py` — deliberately weak heuristic baseline (v1.3: loud-word 0.571 acc / 0.308 recall; hedge-style probe 0.524 ≈ chance): catches loud flaws, blind to subtle ones. The bar to beat is the strongest trivial baseline (always-flawed 0.619).
- `BENCHMARK.md` — full spec, taxonomy, integrity rule, metric.

Quick start:
```
python benchmarks/obri-agent-bench-flaw/evaluate.py
```
Write your own reviewer exposing `review(case) -> {"label","flaw_category"}` and score it with
`evaluate.score(your_module)`.
