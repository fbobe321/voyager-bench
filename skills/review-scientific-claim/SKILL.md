---
name: review-scientific-claim
description: >-
  For an OBRI claim, surface its controls, scope caveats, the parent experiment's key
  limitation and verdict, and any independent-review records, offline from the DB-free
  snapshot. Use when you must judge how far a neuroscience claim can be trusted — what it
  does NOT establish, which controls were run, and whether it passed independent review —
  before citing or building on it.
---

# review-scientific-claim

## Purpose
The honesty-guardrail view of a claim. Rather than just returning the claim, it
foregrounds the **limitations**: scope caveats, the parent experiment's `key_limitation`
and `verdict` (including negatives), review verdicts and reviewer notes, and any
`superseded_by` pointer. Designed to make it hard to over-read a scoped or negative
result.

## Inputs
- Positional: a claim id (e.g. `CLM-PYLORIC-CONNECTOME-SUFFICIENCY-NEGATIVE`) or a topic
  (nearest claim is used).
- `--json` (optional).

## Outputs
- `statement`, `evidence_label`, `polarity`, `review_status`, `scope_caveats`,
  `superseded_by`; the parent `experiment` (`verdict`, `status`, `key_limitation`); and a
  list of `reviews` (verdict, reviewer, note).
- `evidence_status`: `ok` | `not_found`.

## Required tools
- Python 3.10+ (stdlib only). No network, no PostgreSQL.
- Reuses `scripts/obri_cli.py` → `orkb/portable/snapshot_query.py`.

## Data dependencies
- Committed portable ORKB snapshot (`orkb/portable/snapshot/`).

## Compute
- Milliseconds; CPU-only.

## Permissions
- Read-only. No writes, no credentials.

## Failure conditions
- No matching claim → exit 1, `evidence_status="not_found"`, nothing invented.

## Example usage
```bash
python skills/review-scientific-claim/run.py CLM-PYLORIC-CONNECTOME-SUFFICIENCY-NEGATIVE
python skills/review-scientific-claim/run.py "connectome sufficiency" --json
```

## Scientific limitations
- `review_status` is OBRI's **internal** independent-review process, not journal peer
  review. A `negative` verdict is a genuine scientific result and is preserved as such —
  it is not a failure to be hidden.
- Scope caveats are authored by the experiment owners; treat them as the claim's declared
  boundary, not an exhaustive list of every possible confound. No reconstruction/identity/
  consciousness conclusions are drawn.
