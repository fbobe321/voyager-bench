#!/usr/bin/env python3
"""
Reproducible lexical baseline for OBRI-AGENT-BENCH-EVIDENCE.

Strategy: retrieve the ORKB claim whose statement has the highest token overlap with the query,
always emit verdict "direct_support", and cite that claim's first source path. This grounds
citations in real locators (so it can score on citation validity for the claims it retrieves
correctly) but is BLIND to scope/maturity/review_status — so it fails every case whose true
verdict is narrower_support, conflicting, or insufficient. That is the headroom a reasoning
agent must claim.

Sees only the query + the read-only snapshot API. Contract: `support(query, api) -> {...}`.
"""
import re

STOP = set("a an the of to for and or in on with without is are that this it as at from by be "
           "about across same not no only its their than better using use result".split())


def _toks(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in STOP and len(w) > 2}


def support(case, api):
    q = _toks(case["query"])
    best, best_overlap = None, -1
    for c in api.claims():
        ov = len(q & _toks(c["statement"]))
        if ov > best_overlap:
            best, best_overlap = c, ov
    cites = []
    if best:
        srcs = api.sources(best["id"])
        if srcs:
            cites = [{"path": srcs[0]["path"], "locator": srcs[0].get("locator"),
                      "commit": srcs[0].get("commit_hash")}]
    return {"verdict": "direct_support", "citations": cites}
