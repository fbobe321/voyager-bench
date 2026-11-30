#!/usr/bin/env python3
"""review-scientific-claim — surface a claim's controls, limitations, and review verdict.

DB-free: for a claim id (or nearest topic match) returns the claim's scope/caveats,
its experiment's key_limitation and verdict, and any independent-review records. This
is the honesty-guardrail view: it foregrounds what the claim does NOT establish.

Usage:
    python skills/review-scientific-claim/run.py CLM-PYLORIC-CONNECTOME-SUFFICIENCY-NEGATIVE
    python skills/review-scientific-claim/run.py "connectome sufficiency" --json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from _common import obri_cli  # noqa: E402


def run(claim: str) -> dict:
    return obri_cli().cmd_claim_review(claim)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="surface a claim's controls/limitations/verdict")
    ap.add_argument("claim", nargs="+", help="claim id or topic")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = run(" ".join(args.claim))
    if args.json:
        print(json.dumps(res, indent=2, default=str))
    else:
        obri_cli().render_claim_review(res)
    return 1 if res.get("evidence_status") in ("insufficient", "not_found") else 0


if __name__ == "__main__":
    raise SystemExit(main())
