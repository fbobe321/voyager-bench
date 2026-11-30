---
name: inspect-scientific-evidence
description: >-
  Query the OBRI research knowledge base (ORKB) for a scientific claim or topic and
  return its sources, scope/caveats, and review status, entirely offline from a
  committed DB-free snapshot. Use when you need to check what evidence exists for a
  neuroscience claim before relying on it, trace a claim to its source files, or
  confirm whether a MEASURED fact or a MODEL-PREDICTED result backs a statement.
---

# inspect-scientific-evidence

## Purpose
Act on the OBRI commons without a database: given a claim id or a topic, surface the
matching ORKB claims with their **provenance label** (MEASURED vs MODEL-PREDICTED),
**review status**, **scope caveats**, and **source file references**. Enforces the
honesty contract in the tool itself — nothing matches ⇒ `evidence_status="insufficient"`
and **no citation is invented**.

## Inputs
- A single positional argument: either an exact claim id (e.g. `CLM-SYNPHYS-RECOVERY-RECON`)
  or a free-text topic (e.g. `"synaptic efficacy"`).
- `--json` (optional) for machine-readable output.

## Outputs
- Human table or JSON. For an exact id: the claim statement, evidence label, provenance
  type, review status, scope caveats, `source_refs` (path + locator + commit), and a
  provenance trace. For a topic: up to N matching claims each with the same fields.
- `evidence_status`: `ok` | `insufficient` | `not_found`.

## Required tools
- Python 3.10+ (stdlib only). No network, no PostgreSQL.
- Reuses `scripts/obri_cli.py` → `orkb/portable/snapshot_query.py`.

## Data dependencies
- Committed portable ORKB snapshot: `orkb/portable/snapshot/orkb_snapshot.sqlite`
  (or `.json`). No private infra.

## Compute
- Milliseconds; CPU-only; <50 MB RAM.

## Permissions
- Read-only. No writes, no SQL path, no credentials. Safe to run unattended.

## Failure conditions
- No match → exit code 1, `evidence_status="insufficient"`/`"not_found"`, no fabricated
  citation.
- Missing snapshot file → Import/IO error (snapshot must be present in the checkout).

## Example usage
```bash
python skills/inspect-scientific-evidence/run.py "synaptic efficacy"
python skills/inspect-scientific-evidence/run.py CLM-SYNPHYS-RECOVERY-RECON --json
```

## Scientific limitations
- The snapshot is OBRI's **internal** research ledger, not a peer-reviewed corpus.
  `review_status` reflects OBRI's own independent-review process, not journal review.
- MODEL-PREDICTED claims are model outputs, **not** measured facts; the label is
  preserved so a prediction is never laundered into a measurement.
- Absence of a matching claim is **not** evidence of absence in the literature — only
  that OBRI's ledger has nothing on it. No reconstruction/identity/consciousness claims
  are made or implied.
