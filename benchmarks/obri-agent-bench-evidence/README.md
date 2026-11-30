# OBRI-AGENT-BENCH-EVIDENCE — Support a Claim with Auditable Sources

Third benchmark in the OBRI Bench agent family (WS10). Given a claim, return a verdict about what the pinned
ORKB evidence supports and cite real evidence locators.

- `snapshot_pin.json` — pins the local ORKB snapshot (source_commit 676e0ed, sha256 verified on load).
- `cases.json` — 11 frozen cases across direct_support / narrower_support / conflicting / insufficient; close
  distractor EV-9; gold + rationale hidden from submissions.
- `evaluate.py` — scores verdict accuracy + citation validity SEPARATELY; validates citations against the
  snapshot's real claim_source paths (unknown/mismatched fail).
- `baseline_evidence.py` — lexical baseline (verdict 0.364 / citation 0.909): the bar to beat on verdict reasoning.

Quick start:
```
python benchmarks/obri-agent-bench-evidence/evaluate.py
```
