# OBRI-AGENT-BENCH-CONTRIBUTE — Prepare a Valid Submission Locally

Fifth OBRI Bench agent-family benchmark (WS10). Prepare a research contribution that passes local validation;
submissions stay local (ORKB acceptance is owner-gated).

- `submission_schema.json` — the contribution contract (claim + citations + dataset_ids + test_evidence + scope_statement).
- `validator.py` — deterministic 6-rule validator; names the failing rule; resolves citations/datasets against
  the pinned ORKB snapshot + DISCOVER catalog.
- `fixtures/` — accepted.json + 4 rejects (missing provenance R2, broken reference R3, duplicate identity R5,
  unsupported expansion R6), each tripping exactly one rule.

Quick start:
```
python benchmarks/obri-agent-bench-contribute/validator.py
```
