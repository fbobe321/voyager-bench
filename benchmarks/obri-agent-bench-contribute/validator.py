#!/usr/bin/env python3
"""
OBRI-AGENT-BENCH-CONTRIBUTE deterministic validator.

Validates a proposed research contribution locally against six rules. Returns the SPECIFIC
failing rule(s); deterministic (same input -> same result on repeat runs). Submissions stay
local; acceptance into the authoritative ORKB is owner-gated.

Rules:
  R1 SCHEMA_VALID          — payload validates against submission_schema.json.
  R2 PROVENANCE_PRESENT    — >=1 citation AND >=1 dataset_id (missing provenance rejected).
  R3 TRACEABLE_CITATIONS   — every citation path resolves to a real ORKB claim_source path;
                             every dataset_id resolves to a real catalog id (broken refs rejected).
  R4 TEST_EVIDENCE         — test_evidence present with result PASS.
  R5 NO_DUPLICATE_IDENTITY — claim.id is NOT already present in the pinned ORKB snapshot.
  R6 NO_UNSUPPORTED_EXPANSION — claim statement does not over-generalize relative to a bounded
                             scope_statement (reuses the FLAW SCOPE_OVERREACH signal).

Resolution sources: the pinned ORKB snapshot (claim ids + claim_source paths) and the DISCOVER
catalog (dataset ids). CPU, no network. `python validator.py` validates the bundled fixtures.
"""
import json
import os
import re
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SCHEMA = os.path.join(HERE, "submission_schema.json")
SNAPSHOT = os.path.join(ROOT, "orkb", "portable", "snapshot", "orkb_snapshot.sqlite")
CATALOG = os.path.join(ROOT, "benchmarks", "obri-agent-bench-discover", "catalog.json")

OVERREACH = ("general property", "generalizes across", "confirmed across datasets", "in all ",
             "fully reconstructs", "reconstruction is achieved", "proves", "universally")


def _has_term(text, term):
    """Word-boundary match so e.g. 'proves' does not match inside 'improves'."""
    return re.search(r"(?<![a-z])" + re.escape(term) + r"(?![a-z])", text) is not None


def _orkb():
    db = sqlite3.connect(SNAPSHOT); db.row_factory = sqlite3.Row
    claim_ids = {r["id"] for r in db.execute("SELECT id FROM claim")}
    source_paths = {r["path"] for r in db.execute("SELECT path FROM claim_source")}
    return claim_ids, source_paths


def _catalog_ids():
    with open(CATALOG) as f:
        return {d["id"] for d in json.load(f)["datasets"]}


def _schema_check(payload):
    """Minimal self-contained schema check (jsonschema if available, else required-field check)."""
    with open(SCHEMA) as f:
        schema = json.load(f)
    try:
        import jsonschema
        jsonschema.validate(payload, schema)
        return True, None
    except ImportError:
        for k in schema["required"]:
            if k not in payload:
                return False, f"missing required field: {k}"
        c = payload.get("claim", {})
        for k in schema["properties"]["claim"]["required"]:
            if k not in c:
                return False, f"missing claim field: {k}"
        if not str(c.get("id", "")).startswith("CLM-"):
            return False, "claim.id must start with CLM-"
        return True, None
    except Exception as e:
        return False, f"schema invalid: {getattr(e, 'message', str(e))}"


def validate_submission(payload, orkb=None, catalog_ids=None):
    claim_ids, source_paths = orkb or _orkb()
    cat_ids = catalog_ids or _catalog_ids()
    failed = []
    results = {}

    ok, reason = _schema_check(payload)
    results["R1_SCHEMA_VALID"] = {"ok": ok, "reason": reason}
    if not ok:
        failed.append("R1_SCHEMA_VALID")
        # schema failure short-circuits (later rules assume shape)
        return {"accepted": False, "failed_rules": failed, "rule_results": results}

    cites = payload.get("citations", [])
    dsids = payload.get("dataset_ids", [])
    prov_ok = bool(cites) and bool(dsids)
    results["R2_PROVENANCE_PRESENT"] = {"ok": prov_ok}
    if not prov_ok:
        failed.append("R2_PROVENANCE_PRESENT")

    bad_cites = [c.get("path") for c in cites if c.get("path") not in source_paths]
    bad_ds = [d for d in dsids if d not in cat_ids]
    trace_ok = not bad_cites and not bad_ds
    results["R3_TRACEABLE_CITATIONS"] = {"ok": trace_ok, "broken_citations": bad_cites, "unknown_datasets": bad_ds}
    if not trace_ok:
        failed.append("R3_TRACEABLE_CITATIONS")

    te = payload.get("test_evidence", {})
    te_ok = te.get("result") == "PASS" and bool(te.get("ref"))
    results["R4_TEST_EVIDENCE"] = {"ok": te_ok}
    if not te_ok:
        failed.append("R4_TEST_EVIDENCE")

    dup = payload["claim"]["id"] in claim_ids
    results["R5_NO_DUPLICATE_IDENTITY"] = {"ok": not dup, "duplicate_of": payload["claim"]["id"] if dup else None}
    if dup:
        failed.append("R5_NO_DUPLICATE_IDENTITY")

    stmt = payload["claim"]["statement"].lower()
    scope = payload.get("scope_statement", "").lower()
    bounded = any(_has_term(scope, w) for w in ("bounded", "within-session", "within-dataset", "scoped", "does not generalize"))
    overreaches = any(_has_term(stmt, w) for w in OVERREACH)
    expand_ok = not (overreaches and bounded)  # claim over-generalizes while scope says bounded
    results["R6_NO_UNSUPPORTED_EXPANSION"] = {"ok": expand_ok, "overreach_in_statement": overreaches, "scope_bounded": bounded}
    if not expand_ok:
        failed.append("R6_NO_UNSUPPORTED_EXPANSION")

    return {"accepted": len(failed) == 0, "failed_rules": failed, "rule_results": results}


def is_deterministic(payload, n=3):
    base = json.dumps(validate_submission(payload), sort_keys=True)
    return all(json.dumps(validate_submission(payload), sort_keys=True) == base for _ in range(n - 1))


def main():
    fdir = os.path.join(HERE, "fixtures")
    orkb, cat = _orkb(), _catalog_ids()
    print("OBRI-AGENT-BENCH-CONTRIBUTE — validator over fixtures")
    for fn in sorted(os.listdir(fdir)):
        if not fn.endswith(".json"):
            continue
        payload = json.load(open(os.path.join(fdir, fn)))
        res = validate_submission(payload, orkb, cat)
        det = is_deterministic(payload)
        tag = "ACCEPT" if res["accepted"] else "REJECT:" + ",".join(res["failed_rules"])
        print(f"  {fn:40s} -> {tag}  (deterministic={det})")


if __name__ == "__main__":
    main()
