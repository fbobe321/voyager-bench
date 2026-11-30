#!/usr/bin/env python3
"""find-neural-benchmark — discover Voyager Bench challenges from the agent-facing catalog.

Thin wrapper: builds the catalog in-memory from benchmarks/registry.json (via
benchmarks/toolkit/build_catalog.py) and filters it. No benchmark logic is duplicated.

Usage:
    python skills/find-neural-benchmark/run.py neuron ephys
    python skills/find-neural-benchmark/run.py --family scientific --wired
    python skills/find-neural-benchmark/run.py --id OBRI-BENCH-001
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import _voyager_bench as vb  # noqa: E402


def _load_catalog() -> dict:
    sys.path.insert(0, os.path.join(vb.REPO_ROOT, "benchmarks", "toolkit"))
    import build_catalog  # noqa: E402  (the single source of truth for the catalog shape)
    return build_catalog.build()


def search(terms, family=None, wired=False, bench_id=None) -> dict:
    cat = _load_catalog()
    rows = cat["challenges"]
    if bench_id:
        hit = [c for c in rows if c["id"].upper() == bench_id.upper()]
        if not hit:
            return {"status": "not_found", "available_ids": [c["id"] for c in rows]}
        return {"status": "ok", "match": hit[0]}
    out = []
    for c in rows:
        if family and c.get("family") != family:
            continue
        if wired and not c.get("wired_into_neuralmodel_scorer"):
            continue
        hay = " ".join(str(c.get(k, "")) for k in ("id", "title", "task", "metric")).lower()
        if all(t.lower() in hay for t in terms):
            out.append(c)
    return {"status": "ok" if out else "no_match", "n": len(out),
            "honesty": cat["honesty"], "matches": out}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="discover Voyager Bench challenges")
    ap.add_argument("terms", nargs="*")
    ap.add_argument("--family", choices=["scientific", "agent"])
    ap.add_argument("--wired", action="store_true")
    ap.add_argument("--id", dest="bench_id")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = search(a.terms, a.family, a.wired, a.bench_id)
    print(json.dumps(res, indent=2))
    return 0 if res["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
