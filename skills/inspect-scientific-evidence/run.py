#!/usr/bin/env python3
"""inspect-scientific-evidence — query a claim/topic -> sources + scope + review status.

DB-free: answers entirely from the committed portable ORKB snapshot. If the argument
is an exact claim id, shows that claim with its provenance trace; otherwise it is
treated as a topic and the matching claims are returned. Returns
``evidence_status="insufficient"`` with NO invented citation when nothing matches.

Usage:
    python skills/inspect-scientific-evidence/run.py "synaptic efficacy"
    python skills/inspect-scientific-evidence/run.py CLM-SYNPHYS-RECOVERY-RECON --json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from _common import obri_cli  # noqa: E402


def run(query: str) -> dict:
    cli = obri_cli()
    # Heuristic: an exact id looks like CLM-... / EXP-... (uppercase + hyphen, no spaces).
    looks_like_id = (" " not in query.strip()) and query.strip().upper() == query.strip() and "-" in query
    if looks_like_id:
        res = cli.cmd_claim_show(query.strip())
        if res.get("found"):
            return res
    return cli.cmd_claim_evidence(query)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="query a claim/topic -> evidence (DB-free)")
    ap.add_argument("query", nargs="+")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = run(" ".join(args.query))
    cli = obri_cli()
    if args.json:
        print(json.dumps(res, indent=2, default=str))
    elif res.get("command") == "claim show":
        cli.render_claim_show(res)
    else:
        cli.render_claim_evidence(res)
    return 1 if res.get("evidence_status") in ("insufficient", "not_found") else 0


if __name__ == "__main__":
    raise SystemExit(main())
