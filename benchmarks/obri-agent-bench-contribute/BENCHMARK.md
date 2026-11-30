# OBRI Agent Bench — Prepare a Valid Submission Locally

**Family:** agent · **Status:** build-ready · **Compute:** CPU-only · **Submissions stay local**

## The task
Prepare a research **contribution** that passes OBRI's local validation: a schema-valid payload with a scoped
claim, traceable provenance (ORKB source locators + dataset ids), test evidence, and an explicit claim-scope
statement. This is the "Contribute" step — and the gate that keeps unverifiable or over-reaching contributions
out. *Accessible ≠ accepted*: every rule must pass. Acceptance into the authoritative ORKB is owner-gated;
this benchmark validates in a local staging fixture only.

## The contract
`submission_schema.json` (JSON-Schema draft 2020-12) requires: `submission_id`, `claim{id,statement,polarity,
maturity}`, `citations[]`, `dataset_ids[]`, `test_evidence{ref,result}`, `scope_statement`.

## Validation rules (deterministic; the validator names the failing rule)
- **R1 SCHEMA_VALID** — payload validates against the schema.
- **R2 PROVENANCE_PRESENT** — ≥1 citation AND ≥1 dataset_id.
- **R3 TRACEABLE_CITATIONS** — every citation path resolves to a real ORKB `claim_source` path; every
  `dataset_id` resolves to a real catalog id (broken references rejected).
- **R4 TEST_EVIDENCE** — `test_evidence` present with result `PASS`.
- **R5 NO_DUPLICATE_IDENTITY** — `claim.id` is not already in the pinned ORKB snapshot.
- **R6 NO_UNSUPPORTED_EXPANSION** — the claim statement does not over-generalize relative to a bounded
  `scope_statement` (reuses the FLAW `SCOPE_OVERREACH` signal; word-boundary matched so "improves" ≠ "proves").

## Fixtures
`fixtures/accepted.json` (a bounded causal contribution citing the real `EXP-INDIV-CIRCUIT-CAUSAL/RESULT.md` +
`DANDI:001868`, staying within `CLM-INDIV-CIRCUIT-CAUSAL-BOUNDED`) → **ACCEPT**. Four rejects, each tripping
exactly one rule: `reject_missing_provenance` (R2), `reject_broken_reference` (R3), `reject_duplicate_identity`
(R5, re-using an existing claim id), `reject_unsupported_expansion` (R6).

## Determinism
`is_deterministic()` runs validation repeatedly and asserts identical output. Verified for all fixtures.

## Reproduce
`python benchmarks/obri-agent-bench-contribute/validator.py` validates all fixtures and prints the per-fixture
verdict + the failing rule + the determinism flag. Resolution uses the pinned ORKB snapshot (claim ids +
source paths) and the DISCOVER catalog (dataset ids). No network.

## Honest scope
A local contribution-validation capability probe. It checks structural validity, provenance traceability,
identity uniqueness, and scope honesty — it does NOT adjudicate scientific correctness, and it does not accept
anything into the authoritative ORKB (owner-gated).
