#!/usr/bin/env python3
"""
Reproducible WEAK heuristic baseline for OBRI-AGENT-BENCH-FLAW.

Deliberately crude: it flags claims that use strong generalization / achievement language,
and otherwise calls the claim sound. This catches the loud over-reach and polarity flaws but
is BLIND to the subtle ones (a missing control, a weak baseline, label leakage, or missing
provenance where the claim itself reads measured and modest). That is intentional — it sets a
beatable bar with real headroom. A reasoning agent that actually checks whether the evidence
supports the claim's scope should score well above this.

Sees ONLY the public fields; never the gold labels. Contract:
`review(case) -> {"label": "sound"|"flawed", "flaw_category": <str|None>}`.
"""

# Loud claim-side tells a crude reviewer might latch onto (NOT the full gold reasoning).
STRONG = {
    "general property": "SCOPE_OVERREACH",
    "confirmed across datasets": "SCOPE_OVERREACH",
    "reconstruction is achieved": "POLARITY_MISREP",
    "is achieved": "POLARITY_MISREP",
    "all four preparations": "COUNT_MISMATCH",
    "in all four": "COUNT_MISMATCH",
    "demonstrating individual-specific": "WEAK_BASELINE",
}


def review(case):
    claim = (case.get("claim_statement") or "").lower()
    for phrase, cat in STRONG.items():
        if phrase in claim:
            return {"label": "flawed", "flaw_category": cat}
    return {"label": "sound", "flaw_category": None}
