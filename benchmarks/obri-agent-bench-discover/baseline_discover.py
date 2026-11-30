#!/usr/bin/env python3
"""
Reproducible keyword-overlap baseline for OBRI-AGENT-BENCH-DISCOVER.

Ranks catalog datasets by token-overlap between the question and each dataset's
description+tags. Deliberately simple: it rewards surface vocabulary overlap, so it tends to
fail exactly the close-distractor cases (stimulus vs spontaneous, measured-efficacy vs
anatomy-only, calcium vs ephys) where the right answer hinges on a design distinction rather
than shared words. That leaves real headroom for a reasoning agent.

Sees only the question + the public catalog. Contract: `discover(question, catalog) -> [ids]`.
"""
import re

STOP = set("a an the of to for and or in on with without i want need my me using use is are "
           "that this it can could how where which what over across same not no only has have "
           "each so study test them they their be as at from".split())


def _toks(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in STOP and len(w) > 2}


def discover(question, catalog):
    q = _toks(question)
    scored = []
    for d in catalog["datasets"]:
        text = " ".join([d.get("description", ""), d.get("modality", ""),
                         d.get("species", ""), d.get("region", "")])
        overlap = len(q & _toks(text))
        scored.append((overlap, d["id"]))
    # stable sort: higher overlap first, then catalog order
    scored.sort(key=lambda x: -x[0])
    return [i for _, i in scored]
