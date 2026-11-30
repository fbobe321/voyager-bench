# OBRI-AGENT-BENCH-DISCOVER — Discover the Right Dataset

Second benchmark in the OBRI Bench **agent family** (WS10). Given a research need, find the dataset that fits —
the entry point of the Find→Understand→Verify→Reproduce→Extend→Contribute journey.

- `catalog.json` — 14 real OBRI datasets (public facts; neutral descriptions + tags).
- `cases.json` — 11 frozen needs → gold dataset id(s); hidden rationale. Questions strip giveaway vocabulary and
  include close distractors so retrieval alone is insufficient.
- `evaluate.py` — scores a submission's `discover(question, catalog)` (top-1 / recall@3 / MRR) vs frozen gold.
- `baseline_discover.py` — keyword-overlap baseline (top1 0.545 / recall@3 0.909): the bar to beat with reasoning.

Quick start:
```
python benchmarks/obri-agent-bench-discover/evaluate.py
```
