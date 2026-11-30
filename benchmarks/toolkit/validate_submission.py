#!/usr/bin/env python3
"""
Voyager Bench submission VALIDATOR (WP-SUBMIT / VB-07).

Given a submission manifest (and the standard result record it carries or points to),
this performs the *automated* part of the submission gate that runs on a GitHub PR:

  1. SCHEMA        -- manifest valid against submission_manifest.schema.json
                      and the result record valid against result_record.schema.json
  2. PROVENANCE    -- git_sha present; toolkit + scorer recorded; benchmark id and
                      dataset provider match the frozen registry (registry.json)
  3. LEAKAGE GATE  -- leakage_declaration.held_out_targets_read == false
                      (the model only ever sees the held-out STIMULUS, never the target)

If and only if ALL of the above pass, the submission is assigned the verification
LABEL `format-validated` (PRD 13.3). Otherwise it stays the author default
`self-reported`. The HIGHER labels -- `community-reproduced`, `independently-reproduced`,
`trusted-evaluated` -- are MAINTAINER actions (a trusted re-run of predict() on the
held-out targets); this validator documents them but NEVER auto-grants them.

Design (VB-07): fail SAFELY. A malformed / incomplete / leaking submission produces a
clean structured FAIL with reasons -- never an uncaught crash, and never a fabricated
pass. Stdlib-first: uses `jsonschema` when importable, else a minimal built-in check so
the validator runs in a bare environment (same contract as result_record.validate).

CLI:
    python3 benchmarks/toolkit/validate_submission.py <manifest.json> [--record <record.json>] [--json]

Exit code 0 => PASS (format-validated); 1 => FAIL; 2 => usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Mapping, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
MANIFEST_SCHEMA = os.path.join(HERE, "submission_manifest.schema.json")
RECORD_SCHEMA = os.path.join(HERE, "result_record.schema.json")
REGISTRY_PATH = os.path.join(HERE, "..", "registry.json")

# --- verification-label ladder (PRD 13.3). Order = increasing trust. --------------
#   self-reported          : author's own numbers (default; no maintainer action)
#   format-validated       : passed THIS validator (schema + provenance + leakage).
#                            Auto-granted. NOT a reproduction of the science.
#   community-reproduced    : another contributor re-ran predict() on held-out and matched.
#   independently-reproduced: a maintainer re-ran on a trusted runner with fetched data.
#   trusted-evaluated       : maintainer's end-to-end trusted evaluation harness (highest).
# Labels above format-validated are MAINTAINER actions -- documented, never auto-granted.
LABEL_LADDER = [
    "self-reported",
    "format-validated",
    "community-reproduced",
    "independently-reproduced",
    "trusted-evaluated",
]
AUTO_GRANTABLE = {"self-reported", "format-validated"}


# ------------------------------------------------------------------ schema helpers
def _schema_check(obj: Any, schema_path: str, label: str) -> tuple[bool, str]:
    """Validate `obj` against the JSON schema at `schema_path`. jsonschema if present,
    else a minimal required-key fallback. Never raises."""
    try:
        with open(schema_path, encoding="utf-8") as fh:
            schema = json.load(fh)
    except Exception as e:  # pragma: no cover - IO
        return False, f"{label}: cannot load schema ({e})"
    try:
        import jsonschema  # type: ignore
        try:
            jsonschema.validate(obj, schema)
            return True, f"{label}: jsonschema valid"
        except jsonschema.ValidationError as e:
            where = "/".join(str(p) for p in e.absolute_path) or "<root>"
            return False, f"{label}: schema error at {where}: {e.message}"
    except ImportError:
        pass
    except Exception as e:  # any other jsonschema failure -> fall through to builtin
        return False, f"{label}: validator error ({e})"
    # ---- stdlib fallback: top-level required keys only
    if not isinstance(obj, Mapping):
        return False, f"{label}: builtin-check: not a JSON object"
    required = schema.get("required", [])
    missing = [k for k in required if k not in obj]
    if missing:
        return False, f"{label}: builtin-check: missing required keys {missing}"
    return True, f"{label}: builtin-check: required keys present (jsonschema absent)"


def _load_json(path: str) -> Any:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _looks_like_full_record(obj: Any) -> bool:
    """A full result record has all 8 top-level required keys; a manifest 'summary'
    only carries record_version/metrics/verification."""
    if not isinstance(obj, Mapping):
        return False
    return all(k in obj for k in ("benchmark", "dataset", "model", "environment", "provenance"))


# ------------------------------------------------------------------ the validator
def validate_submission(
    manifest_path: str,
    record_path: Optional[str] = None,
    registry_path: str = REGISTRY_PATH,
) -> dict:
    """Validate ONE submission. Returns a structured dict (never raises for a bad
    submission; only truly exceptional IO is caught and reported as a FAIL check)."""
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    result = {
        "submission": manifest_path,
        "pass": False,
        "verification_label": "self-reported",  # default until all checks pass
        "checks": checks,
        "reasons": [],
    }

    # -- load manifest (fail safely) -------------------------------------------------
    try:
        manifest = _load_json(manifest_path)
    except Exception as e:
        add("manifest_loads", False, f"cannot read manifest JSON: {e}")
        result["reasons"] = ["manifest did not load as JSON"]
        return result
    add("manifest_loads", True, "manifest parsed as JSON")

    # -- 1. manifest schema ----------------------------------------------------------
    ok, detail = _schema_check(manifest, MANIFEST_SCHEMA, "manifest_schema")
    add("manifest_schema", ok, detail)

    # -- resolve the result record (separate file wins; else manifest-embedded) ------
    record: Any = None
    if record_path:
        try:
            record = _load_json(record_path)
            add("result_record_loads", True, f"loaded record from {record_path}")
        except Exception as e:
            add("result_record_loads", False, f"cannot read record JSON: {e}")
    elif isinstance(manifest, Mapping) and isinstance(manifest.get("result_record"), Mapping):
        record = manifest["result_record"]
        if _looks_like_full_record(record):
            add("result_record_loads", True, "using full result record embedded in manifest")
        else:
            add("result_record_loads", False,
                "manifest.result_record is only a summary (not a full record); "
                "embed a full result record or pass --record")
    else:
        add("result_record_loads", False, "no result record found (embedded or via --record)")

    # -- 2. result-record schema -----------------------------------------------------
    if record is not None and _looks_like_full_record(record):
        ok, detail = _schema_check(record, RECORD_SCHEMA, "result_record_schema")
        add("result_record_schema", ok, detail)
    else:
        add("result_record_schema", False, "no full result record to validate")

    # -- 3. provenance ---------------------------------------------------------------
    prov = record.get("provenance", {}) if isinstance(record, Mapping) else {}
    git_sha = str(prov.get("git_sha", "")).strip()
    if git_sha and git_sha.lower() not in ("unknown", "none", "null"):
        add("provenance_git_sha", True, f"git_sha present ({git_sha[:12]})")
    else:
        add("provenance_git_sha", False, "provenance.git_sha missing/empty/unknown")

    toolkit = str(prov.get("toolkit", "")).strip()
    scorer = str(prov.get("scorer", "")).strip()
    add("provenance_toolkit", bool(toolkit), f"toolkit='{toolkit or 'MISSING'}'")
    add("provenance_scorer", bool(scorer), f"scorer='{scorer or 'MISSING'}'")

    # -- benchmark + dataset match the frozen registry -------------------------------
    try:
        registry = _load_json(registry_path)
        reg_by_id = {b.get("id"): b for b in registry.get("benchmarks", []) if isinstance(b, Mapping)}
    except Exception as e:
        reg_by_id = {}
        add("registry_loads", False, f"cannot read registry.json: {e}")
    else:
        add("registry_loads", True, f"registry.json loaded ({len(reg_by_id)} scientific benchmarks)")

    rec_bench = record.get("benchmark", {}) if isinstance(record, Mapping) else {}
    rec_bench_id = rec_bench.get("id")
    man_bench_id = manifest.get("benchmark_id") if isinstance(manifest, Mapping) else None

    # manifest id and record id must agree
    if man_bench_id and rec_bench_id and man_bench_id == rec_bench_id:
        add("benchmark_id_consistent", True, f"manifest and record agree: {rec_bench_id}")
    else:
        add("benchmark_id_consistent", False,
            f"manifest benchmark_id={man_bench_id!r} != record benchmark.id={rec_bench_id!r}")

    reg_entry = reg_by_id.get(rec_bench_id)
    if reg_entry is None:
        add("benchmark_in_registry", False,
            f"benchmark id {rec_bench_id!r} not in registry.json")
    else:
        add("benchmark_in_registry", True, f"{rec_bench_id} is a registered benchmark")
        # dataset provider must match the registry's frozen provider
        reg_provider = str(reg_entry.get("data", {}).get("provider", "")).strip().upper()
        rec_provider = str(
            (record.get("dataset", {}) if isinstance(record, Mapping) else {}).get("provider", "")
        ).strip().upper()
        if reg_provider and rec_provider == reg_provider:
            add("dataset_provider_matches", True, f"dataset provider '{rec_provider}' matches registry")
        else:
            add("dataset_provider_matches", False,
                f"dataset provider '{rec_provider or 'MISSING'}' != registry '{reg_provider or 'UNKNOWN'}'")
        # benchmark version: registry may not pin one; if it does, require a match.
        reg_version = reg_entry.get("version")
        if reg_version:
            rec_version = rec_bench.get("version")
            add("benchmark_version_matches", rec_version == reg_version,
                f"record version {rec_version!r} vs registry {reg_version!r}")

    # -- 4. LEAKAGE GATE (the hard safety gate) --------------------------------------
    leak = manifest.get("leakage_declaration", {}) if isinstance(manifest, Mapping) else {}
    held_read = leak.get("held_out_targets_read", "MISSING")
    if held_read is False:
        add("leakage_gate", True, "held_out_targets_read == false (no held-out target leakage)")
    else:
        add("leakage_gate", False,
            f"held_out_targets_read == {held_read!r} (MUST be boolean false)")

    # -- scope statement present (honesty) -------------------------------------------
    scope = manifest.get("scope_statement", "") if isinstance(manifest, Mapping) else ""
    add("scope_statement", bool(str(scope).strip()) and len(str(scope).strip()) >= 10,
        "scope statement present" if scope else "scope_statement missing/too short")

    # -- verdict ---------------------------------------------------------------------
    failing = [c for c in checks if not c["ok"]]
    passed = len(failing) == 0
    result["pass"] = passed
    result["reasons"] = [f"{c['name']}: {c['detail']}" for c in failing]
    # Auto-grant ONLY format-validated; higher labels are maintainer actions.
    result["verification_label"] = "format-validated" if passed else "self-reported"
    result["label_note"] = (
        "format-validated = passed automated schema+provenance+leakage checks; "
        "NOT a reproduction of the science. Higher labels "
        "(community-reproduced / independently-reproduced / trusted-evaluated) are "
        "maintainer actions and are never auto-granted."
    )
    return result


# ------------------------------------------------------------------ CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Validate a Voyager Bench submission manifest (WP-SUBMIT / VB-07).")
    ap.add_argument("manifest", help="path to the submission manifest JSON")
    ap.add_argument("--record", default=None,
                    help="path to the standard result record JSON (else read from manifest)")
    ap.add_argument("--registry", default=REGISTRY_PATH, help="path to registry.json")
    ap.add_argument("--json", action="store_true", help="emit the full structured result as JSON")
    args = ap.parse_args(argv)

    try:
        res = validate_submission(args.manifest, record_path=args.record, registry_path=args.registry)
    except Exception as e:  # last-resort safety net: never crash, never fabricate a pass
        res = {"submission": args.manifest, "pass": False,
               "verification_label": "self-reported",
               "checks": [], "reasons": [f"internal validator error: {e}"]}

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        verdict = "PASS" if res["pass"] else "FAIL"
        print(f"[{verdict}] {res['submission']}  ->  verification_label: {res['verification_label']}")
        for c in res["checks"]:
            print(f"  {'ok ' if c['ok'] else 'XX '} {c['name']}: {c['detail']}")
        if not res["pass"]:
            print("FAIL reasons:")
            for r in res["reasons"]:
                print(f"  - {r}")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
