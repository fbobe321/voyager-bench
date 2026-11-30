#!/usr/bin/env python3
"""find-neural-data — search the committed dataset catalog with rights info.

Searches ``datasets_to_register.json`` (all terms must match) and returns, per
dataset, its modality, species, license, and DERIVED redistribution status (via the
manifest adapter — "publicly accessible" is NOT treated as "redistributable"; rights
come from the license/terms). Optionally inspect one dataset id against the manifest
schema.

Usage:
    python skills/find-neural-data/run.py "calcium c elegans"
    python skills/find-neural-data/run.py --inspect DANDI:000981 --json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from _common import obri_cli  # noqa: E402


def run(query: str = "", inspect: str = None) -> dict:
    cli = obri_cli()
    if inspect:
        return cli.cmd_dataset_inspect(inspect)
    return cli.cmd_catalog_search(query)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="search the dataset catalog (rights-aware)")
    ap.add_argument("query", nargs="*")
    ap.add_argument("--inspect", help="inspect one dataset id against the manifest schema")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = run(query=" ".join(args.query), inspect=args.inspect)
    cli = obri_cli()
    if args.json:
        print(json.dumps(res, indent=2, default=str))
    elif res.get("command") == "dataset inspect":
        cli.render_dataset_inspect(res)
    else:
        cli.render_catalog_search(res)
    return 1 if res.get("evidence_status") in ("insufficient", "not_found") else 0


if __name__ == "__main__":
    raise SystemExit(main())
