#!/usr/bin/env python3
"""obri — OBRI Open Scientific Commons command-line interface.

A small, OFFLINE, stdlib-only CLI that WRAPS already-tested OBRI capabilities so an
agent (or a person) can act on the commons from one entry point:

  catalog search <query>      search the committed dataset catalog (rights-aware)
  dataset inspect <id>        show one dataset, adapted to the manifest schema + validated
  claim show <id>             show one ORKB claim by id (sources, scope, review) DB-free
  claim evidence <query>      query claims for a topic (DB-free portable ORKB snapshot)
  experiment reproduce        run EXP-REPRO-DEMO and compare to the expected dissociation
  validate                    run the federated dataset-manifest schema validator

Every subcommand actually runs against committed artifacts — no network, no private
infra, no PostgreSQL. Add ``--json`` for machine-readable output.

Honesty contract (inherited from the wrapped tools): results carry persistent ids,
``provenance_type`` / ``review_status`` / a MEASURED-vs-MODEL-PREDICTED label, and say
``evidence_status="insufficient"`` with NO invented citation when nothing matches. The
reproduce demo is SYNTHETIC validation — it is NOT a reconstruction of any real brain.

Design: thin dispatcher. Each ``cmd_*`` returns a JSON-able dict (reused by skills/tests);
``render_*`` prints the human form. Single source of truth for the wrapped backends.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
from contextlib import redirect_stdout
from typing import Any, Dict, List, Optional

# --------------------------------------------------------------------------- #
# Locate the repo + the backends we wrap (set once, absolute paths).
# --------------------------------------------------------------------------- #
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_PORTABLE = os.path.join(ROOT, "orkb", "portable")
_SCHEMA = os.path.join(ROOT, "data-manifests", "schema")
_REPRO = os.path.join(ROOT, "experiments", "EXP-REPRO-DEMO")
REGISTRY_PATH = os.path.join(ROOT, "experiments", "data_acquisition", "datasets_to_register.json")

for _p in (ROOT, _PORTABLE, _SCHEMA, _REPRO):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _snapshot_query():
    import snapshot_query  # noqa: E402  (orkb/portable on path)
    return snapshot_query


def _adapters():
    import adapters  # noqa: E402  (data-manifests/schema on path)
    return adapters


# --------------------------------------------------------------------------- #
# Dataset catalog (datasets_to_register.json) helpers
# --------------------------------------------------------------------------- #
def _load_registry() -> List[Dict[str, Any]]:
    with open(REGISTRY_PATH) as fh:
        return json.load(fh)["datasets"]


def _rights(rec: Dict[str, Any]) -> Dict[str, Any]:
    """Derive rights-aware fields via the manifest adapter (no fabrication)."""
    ad = _adapters()
    adapted = ad.adapt_registry_record(rec)
    return {
        "license": adapted.get("license"),
        "license_name": adapted.get("license_name"),
        "redistribution_status": adapted.get("redistribution_status"),
        "redistribution_rationale": adapted.get("redistribution_rationale"),
        "recording_modality": adapted.get("recording_modality"),
        "species": adapted.get("species"),
    }


def _registry_blob(rec: Dict[str, Any]) -> str:
    return " ".join(str(rec.get(k) or "") for k in
                    ("id", "name", "modality", "species_strain", "license",
                     "access_conditions", "evidence_ref")).lower()


# --------------------------------------------------------------------------- #
# catalog search
# --------------------------------------------------------------------------- #
def cmd_catalog_search(query: str, limit: int = 20) -> Dict[str, Any]:
    q = (query or "").lower().strip()
    terms = [t for t in q.split() if t]
    rows: List[Dict[str, Any]] = []
    for rec in _load_registry():
        blob = _registry_blob(rec)
        if terms and not all(t in blob for t in terms):
            continue
        rights = _rights(rec)
        rows.append({
            "id": rec.get("id"),
            "name": rec.get("name"),
            "species_strain": rec.get("species_strain"),
            "modality": rec.get("modality"),
            "availability": rec.get("availability"),
            "repo_url": rec.get("repo_url"),
            "primary_pub_doi": rec.get("primary_pub_doi"),
            **rights,
        })
        if len(rows) >= limit:
            break
    return {"command": "catalog search", "query": query, "count": len(rows),
            "source": "experiments/data_acquisition/datasets_to_register.json",
            "evidence_status": "insufficient" if not rows else "ok",
            "note": None if rows else "No dataset in the catalog matches; none invented.",
            "datasets": rows}


def render_catalog_search(res: Dict[str, Any]) -> None:
    print(f"catalog search: '{res['query']}' -> {res['count']} dataset(s) "
          f"[{res['evidence_status']}]")
    for d in res["datasets"]:
        print(f"\n  {d['id']}")
        print(f"    {d['name']}")
        print(f"    modality   : {d.get('recording_modality') or d.get('modality')}")
        print(f"    species    : {d.get('species') or d.get('species_strain')}")
        print(f"    license    : {d.get('license_name') or d.get('license')} "
              f"-> redistribution: {d.get('redistribution_status')}")
        print(f"    availability: {d.get('availability')}")
    if res.get("note"):
        print(f"  note: {res['note']}")


# --------------------------------------------------------------------------- #
# dataset inspect
# --------------------------------------------------------------------------- #
def cmd_dataset_inspect(dataset_id: str) -> Dict[str, Any]:
    ad = _adapters()
    rec = next((r for r in _load_registry() if r.get("id") == dataset_id), None)
    if rec is None:
        ids = [r.get("id") for r in _load_registry()]
        return {"command": "dataset inspect", "id": dataset_id, "found": False,
                "evidence_status": "not_found",
                "note": f"No dataset with id '{dataset_id}' in the catalog.",
                "available_ids": ids}
    adapted = ad.adapt_registry_record(rec)
    errors = ad.validate_record(adapted)
    return {"command": "dataset inspect", "id": dataset_id, "found": True,
            "schema_valid": not errors, "schema_errors": errors,
            "raw_record": rec, "manifest": adapted}


def render_dataset_inspect(res: Dict[str, Any]) -> None:
    if not res.get("found"):
        print(f"dataset inspect: {res['id']} -> NOT FOUND")
        print("  available ids:")
        for i in res.get("available_ids", []):
            print(f"    - {i}")
        return
    m = res["manifest"]
    print(f"dataset inspect: {res['id']}  (schema_valid={res['schema_valid']})")
    for k in ("citation", "source_provider", "source_identifier", "recording_modality",
              "species", "strain", "license", "license_name", "redistribution_status",
              "redistribution_rationale", "primary_pub_doi", "total_size", "evidence_ref"):
        print(f"    {k:22}: {m.get(k)}")
    if res["schema_errors"]:
        print("    schema_errors:")
        for e in res["schema_errors"]:
            print(f"      - {e}")


# --------------------------------------------------------------------------- #
# claim show / claim evidence (DB-free portable ORKB snapshot)
# --------------------------------------------------------------------------- #
def cmd_claim_show(claim_id: str) -> Dict[str, Any]:
    sq = _snapshot_query()
    ev = sq.get_evidence(claim_id, limit=1)
    exact = [c for c in ev.get("claims", []) if c.get("id") == claim_id]
    claim = exact[0] if exact else (ev["claims"][0] if ev.get("claims") else None)
    trace = sq.trace_claim(claim_id) if (claim and claim.get("id") == claim_id) else None
    return {"command": "claim show", "claim_id": claim_id,
            "found": claim is not None and claim.get("id") == claim_id,
            "evidence_status": ev.get("evidence_status"),
            "note": ev.get("note"),
            "claim": claim, "provenance_trace": trace}


def render_claim_show(res: Dict[str, Any]) -> None:
    if not res.get("found"):
        print(f"claim show: {res['claim_id']} -> {res['evidence_status']}")
        if res.get("note"):
            print(f"  {res['note']}")
        if res.get("claim"):
            print(f"  nearest match: {res['claim'].get('id')}")
        return
    c = res["claim"]
    print(f"claim show: {c['id']}")
    print(f"    statement     : {c.get('statement')}")
    print(f"    label         : {c.get('evidence_label')}  [{c.get('evidence_status')}]")
    print(f"    provenance    : {c.get('provenance_type')}  polarity={c.get('polarity')}")
    print(f"    review_status : {c.get('review_status')}  maturity={c.get('maturity')}")
    print(f"    scope_caveats : {c.get('scope_caveats')}")
    print(f"    sources:")
    for s in c.get("source_refs", []):
        loc = f" :: {s['locator']}" if s.get("locator") else ""
        commit = f" @{s['commit_hash']}" if s.get("commit_hash") else ""
        print(f"      - {s.get('path')}{commit}{loc}")
    tr = res.get("provenance_trace") or {}
    if tr.get("found"):
        print(f"    provenance_trace: {tr.get('terminal_label') or 'walked'} "
              f"({len(tr.get('nodes', []))} node(s))")


def cmd_claim_evidence(query: str, limit: int = 10) -> Dict[str, Any]:
    sq = _snapshot_query()
    ev = sq.get_evidence(query, limit=limit)
    ev["command"] = "claim evidence"
    return ev


def render_claim_evidence(res: Dict[str, Any]) -> None:
    print(f"claim evidence: '{res.get('query')}' -> {res.get('count')} claim(s) "
          f"[{res.get('evidence_status')}]")
    if res.get("note"):
        print(f"  {res['note']}")
    for c in res.get("claims", []):
        print(f"\n  {c['id']}  [{c.get('evidence_label')}]")
        print(f"    {c.get('statement')}")
        print(f"    polarity={c.get('polarity')} review={c.get('review_status')} "
              f"scope={c.get('scope_caveats')}")
        for s in c.get("source_refs", []):
            print(f"    src: {s.get('path')}")


# --------------------------------------------------------------------------- #
# review-shaped view (controls / limitations / verdict) — reused by a skill
# --------------------------------------------------------------------------- #
def cmd_claim_review(claim_id: str) -> Dict[str, Any]:
    """Surface a claim's review verdict + its experiment's limitation/controls."""
    sq = _snapshot_query()
    snap = sq.snapshot()
    claim = snap.claim(claim_id)
    if claim is None:
        ev = sq.get_evidence(claim_id, limit=1)
        claim = ev["claims"][0] if ev.get("claims") else None
    if claim is None:
        return {"command": "claim review", "claim_id": claim_id, "found": False,
                "evidence_status": "not_found",
                "note": "No matching claim in the ORKB snapshot; nothing invented."}
    cid = claim["id"]
    annotated = sq._annotate(dict(claim))
    exp = snap._exp_by_id.get(claim.get("experiment_id")) if claim.get("experiment_id") else None
    reviews = [r for r in snap.reviews if r.get("subject_id") == cid]
    return {
        "command": "claim review", "claim_id": cid, "found": True,
        "evidence_status": "ok",
        "statement": claim.get("statement"),
        "evidence_label": annotated.get("evidence_label"),
        "provenance_type": claim.get("provenance_type"),
        "polarity": claim.get("polarity"),
        "review_status": claim.get("review_status"),
        "review_note": claim.get("review_note"),
        "scope_caveats": claim.get("scope_caveats"),
        "superseded_by": claim.get("superseded_by"),
        "experiment": None if exp is None else {
            "id": exp.get("id"), "title": exp.get("title"),
            "question": exp.get("question"), "verdict": exp.get("verdict"),
            "status": exp.get("status"), "key_limitation": exp.get("key_limitation"),
            "review_status": exp.get("review_status")},
        "reviews": [{"id": r.get("id"), "verdict": r.get("verdict"),
                     "reviewer": r.get("reviewer"), "note": r.get("note")}
                    for r in reviews],
    }


def render_claim_review(res: Dict[str, Any]) -> None:
    if not res.get("found"):
        print(f"claim review: {res['claim_id']} -> {res['evidence_status']}")
        if res.get("note"):
            print(f"  {res['note']}")
        return
    print(f"claim review: {res['claim_id']}")
    print(f"    statement    : {res.get('statement')}")
    print(f"    label        : {res.get('evidence_label')}")
    print(f"    polarity     : {res.get('polarity')}  review_status={res.get('review_status')}")
    print(f"    scope_caveats: {res.get('scope_caveats')}")
    if res.get("superseded_by"):
        print(f"    superseded_by: {res['superseded_by']}")
    exp = res.get("experiment")
    if exp:
        print(f"    experiment   : {exp['id']} — {exp.get('title')}")
        print(f"      verdict        : {exp.get('verdict')}  ({exp.get('status')})")
        print(f"      key_limitation : {exp.get('key_limitation')}")
    for r in res.get("reviews", []):
        print(f"    review {r['id']}: {r.get('verdict')} — {r.get('note')}")


# --------------------------------------------------------------------------- #
# experiment reproduce (EXP-REPRO-DEMO)
# --------------------------------------------------------------------------- #
# Expected envelope for the committed demo (fast mode, seed 0). The demo already
# encodes falsifiable thresholds; here we additionally check the headline numbers
# land near the committed baseline (results_demo.json), within a tolerance.
_EXPECTED = {
    "E1_output_corr": 0.9477, "E1_null_corr": 0.0,
    "E3_W_corr": 0.6039, "gap_min": 0.20, "e1_min": 0.90,
}
_TOL = 0.08


def cmd_experiment_reproduce(full: bool = False, seed: int = 0) -> Dict[str, Any]:
    import run_demo  # noqa: E402  (experiments/EXP-REPRO-DEMO on path)
    argv = (["--full"] if full else []) + ["--seed", str(seed)]
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = run_demo.main(argv)
    with open(os.path.join(_REPRO, "results_demo.json")) as fh:
        artifact = json.load(fh)
    t1 = artifact["T1"]
    e1 = t1["E1_output_corr"]
    gap = e1 - t1["E3_W_corr"]
    comparison = {
        "all_checks_pass": all(artifact["checks"].values()),
        "result_is_pass": artifact["result"] == "PASS",
        "E1_within_tolerance": abs(e1 - _EXPECTED["E1_output_corr"]) <= _TOL,
        "W_within_tolerance": abs(t1["E3_W_corr"] - _EXPECTED["E3_W_corr"]) <= _TOL,
        "dissociation_present": gap >= _EXPECTED["gap_min"],
    }
    matched = all(comparison.values())
    return {"command": "experiment reproduce", "experiment": "EXP-REPRO-DEMO",
            "return_code": rc, "reproduced": matched,
            "evidence_level": artifact.get("evidence_level"),
            "claim": artifact.get("claim"),
            "config": artifact.get("config"),
            "observed": {"E1_output_corr": e1, "E1_null_corr": t1["E1_null_corr"],
                         "E3_W_corr": t1["E3_W_corr"], "output_minus_internal": gap},
            "expected_envelope": _EXPECTED,
            "comparison": comparison,
            "demo_stdout": buf.getvalue()}


def render_experiment_reproduce(res: Dict[str, Any]) -> None:
    print(f"experiment reproduce: {res['experiment']} "
          f"({res['config'].get('mode')}, seed={res['config'].get('seed')})")
    print(f"  evidence_level: {res['evidence_level']}")
    o = res["observed"]
    print(f"  E1 output  = {o['E1_output_corr']:.3f} (null {o['E1_null_corr']:.3f})")
    print(f"  E3 W_corr  = {o['E3_W_corr']:.3f}")
    print(f"  output - internal = {o['output_minus_internal']:.3f}  (dissociation)")
    for k, v in res["comparison"].items():
        print(f"    [{'OK ' if v else 'XX '}] {k}")
    print(f"  REPRODUCED: {res['reproduced']}")


# --------------------------------------------------------------------------- #
# validate (federated dataset-manifest schema validator)
# --------------------------------------------------------------------------- #
def cmd_validate() -> Dict[str, Any]:
    ad = _adapters()
    report = ad.build_report()
    reg = report["registry"]
    man = report["manifests"]
    refs = report["references"]
    report["summary"] = {
        "command": "validate",
        "schema_version": ad.SCHEMA_VERSION,
        "registry_valid": sum(1 for r in reg if r["valid"]),
        "registry_total": len(reg),
        "manifests_valid": sum(1 for m in man if m["valid"]),
        "manifests_total": len(man),
        "references_valid": sum(1 for r in refs if r["valid"]),
        "references_total": len(refs),
        "all_references_valid": all(r["valid"] for r in refs),
    }
    return report


def render_validate(res: Dict[str, Any]) -> None:
    s = res["summary"]
    print(f"validate (manifest schema {s['schema_version']}):")
    print(f"  registry   : {s['registry_valid']}/{s['registry_total']} validate")
    print(f"  manifests  : {s['manifests_valid']}/{s['manifests_total']} validate")
    print(f"  references : {s['references_valid']}/{s['references_total']} validate "
          f"(T06 modality-retention)")
    for r in res["registry"]:
        if not r["valid"]:
            print(f"    [FAIL] registry {r['id']}: {r['errors']}")
    for r in res["references"]:
        print(f"    [{'OK ' if r['valid'] else 'XX '}] ref {r['name']}")


# --------------------------------------------------------------------------- #
# dispatcher
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="obri", description=__doc__.splitlines()[0])
    p.add_argument("--json", action="store_true", help="machine-readable JSON output")
    sub = p.add_subparsers(dest="group", required=True)

    cat = sub.add_parser("catalog", help="dataset catalog").add_subparsers(dest="action", required=True)
    cs = cat.add_parser("search", help="search the committed dataset catalog")
    cs.add_argument("query", nargs="*", help="search terms (all must match)")
    cs.add_argument("--limit", type=int, default=20)

    ds = sub.add_parser("dataset", help="single dataset").add_subparsers(dest="action", required=True)
    di = ds.add_parser("inspect", help="adapt one dataset to the manifest schema + validate")
    di.add_argument("id")

    cl = sub.add_parser("claim", help="ORKB claims (DB-free snapshot)").add_subparsers(dest="action", required=True)
    csh = cl.add_parser("show", help="show one claim by id")
    csh.add_argument("id")
    ce = cl.add_parser("evidence", help="query claims for a topic")
    ce.add_argument("query", nargs="*")
    ce.add_argument("--limit", type=int, default=10)
    cr = cl.add_parser("review", help="surface a claim's controls/limitations/verdict")
    cr.add_argument("id")

    ex = sub.add_parser("experiment", help="reproducible experiments").add_subparsers(dest="action", required=True)
    er = ex.add_parser("reproduce", help="run EXP-REPRO-DEMO + compare to expected")
    er.add_argument("--full", action="store_true")
    er.add_argument("--seed", type=int, default=0)

    sub.add_parser("validate", help="run the dataset-manifest schema validator")
    return p


def dispatch(args: argparse.Namespace) -> Dict[str, Any]:
    g, a = args.group, getattr(args, "action", None)
    if g == "catalog" and a == "search":
        return cmd_catalog_search(" ".join(args.query), limit=args.limit)
    if g == "dataset" and a == "inspect":
        return cmd_dataset_inspect(args.id)
    if g == "claim" and a == "show":
        return cmd_claim_show(args.id)
    if g == "claim" and a == "evidence":
        return cmd_claim_evidence(" ".join(args.query), limit=args.limit)
    if g == "claim" and a == "review":
        return cmd_claim_review(args.id)
    if g == "experiment" and a == "reproduce":
        return cmd_experiment_reproduce(full=args.full, seed=args.seed)
    if g == "validate":
        return cmd_validate()
    raise SystemExit(f"unknown command: {g} {a}")


_RENDER = {
    ("catalog", "search"): render_catalog_search,
    ("dataset", "inspect"): render_dataset_inspect,
    ("claim", "show"): render_claim_show,
    ("claim", "evidence"): render_claim_evidence,
    ("claim", "review"): render_claim_review,
    ("experiment", "reproduce"): render_experiment_reproduce,
    ("validate", None): render_validate,
}


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    res = dispatch(args)
    if args.json:
        print(json.dumps(res, indent=2, default=str))
    else:
        _RENDER[(args.group, getattr(args, "action", None))](res)
    # exit nonzero on a clean "nothing found" / failed-reproduce so scripts can gate
    if res.get("evidence_status") in ("insufficient", "not_found"):
        return 1
    if res.get("command") == "experiment reproduce" and not res.get("reproduced"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
