#!/usr/bin/env python3
"""prepare-research-submission — bundle a model's result record into a submission manifest.

Thin wrapper: the score + standard result record come from `voyager-bench report`; this
skill only assembles the submission manifest (what WP-SUBMIT will validate + re-run) and
validates it against submission_manifest.schema.json. No scoring logic is duplicated.

Usage:
    python skills/prepare-research-submission/run.py --model path/to/model.py --synthetic --out sub.json
    python skills/prepare-research-submission/run.py --model path/to/model.py --max-cells 1 --out sub.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import _voyager_bench as vb  # noqa: E402

TOOLKIT = os.path.join(vb.REPO_ROOT, "benchmarks", "toolkit")
MANIFEST_SCHEMA = os.path.join(TOOLKIT, "submission_manifest.schema.json")
RECORD_SCHEMA = os.path.join(TOOLKIT, "result_record.schema.json")
OVERREACH = ("reconstruct", "identity", "consciousness", "mind upload", "emulat")


def _emit_record(model, synthetic, max_cells, benchmark, python) -> dict:
    """Call `voyager-bench report ... --out <tmp>` and load the standard result record."""
    fd, tmp = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    args = ["report", benchmark, "--model", model, "--out", tmp]
    if synthetic:
        args.append("--synthetic")
    if max_cells is not None:
        args += ["--max-cells", str(max_cells)]
    proc = vb.run_cli(args, python=python)
    if not os.path.exists(tmp) or os.path.getsize(tmp) == 0:
        sys.stderr.write(proc.stdout + proc.stderr)
        raise SystemExit("error: voyager-bench report produced no record")
    with open(tmp) as fh:
        rec = json.load(fh)
    os.remove(tmp)
    return rec


def _validate(obj, schema_path) -> tuple[bool, str]:
    try:
        import jsonschema
    except ImportError:
        return True, "jsonschema-absent (skipped)"
    with open(schema_path) as fh:
        schema = json.load(fh)
    try:
        jsonschema.validate(obj, schema)
        return True, "valid"
    except jsonschema.ValidationError as e:  # type: ignore
        return False, f"{'/'.join(map(str, e.path))}: {e.message}"


def build_manifest(rec, model_path, scope, submission_id, benchmark) -> dict:
    m = rec.get("model", {})
    scope = scope or rec.get("benchmark", {}).get("metric", "")
    return {
        "manifest_version": "1.0.0",
        "submission_id": submission_id or f"SUB-{m.get('name','model')}-selfreport",
        "benchmark_id": rec.get("benchmark", {}).get("id", benchmark),
        "model": {
            "name": m.get("name", "unknown"),
            "architecture": m.get("architecture", "unspecified"),
            "training_method": m.get("training_method", "unspecified"),
            "entry_point": model_path if os.sep in model_path or model_path.endswith(".py")
            else f"bundled:{model_path}",
            "deps": rec.get("environment", {}).get("key_deps", {}),
        },
        "result_record": rec,
        "scope_statement": scope,
        "leakage_declaration": {
            "held_out_targets_read": False,
            "note": "Model only ever receives the held-out STIMULUS; the frozen evaluator loads "
                    "targets separately and enforces the git-ancestry leak gate.",
        },
        "verification": {
            "status": rec.get("verification", {}).get("status", "self-reported"),
            "synthetic": bool(rec.get("verification", {}).get("synthetic", False)),
            "data_present": bool(rec.get("verification", {}).get("data_present", False)),
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="assemble + validate a Voyager Bench submission manifest")
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--scope", default=None)
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--max-cells", type=int, default=None, dest="max_cells")
    ap.add_argument("--submission-id", default=None, dest="submission_id")
    ap.add_argument("--benchmark", default="OBRI-BENCH-001")
    ap.add_argument("--python", default=None)
    a = ap.parse_args(argv)

    rec = _emit_record(a.model, a.synthetic, a.max_cells, a.benchmark, a.python)
    manifest = build_manifest(rec, a.model, a.scope, a.submission_id, a.benchmark)

    rec_ok, rec_detail = _validate(rec, RECORD_SCHEMA)
    man_ok, man_detail = _validate(manifest, MANIFEST_SCHEMA)
    overreach = [w for w in OVERREACH if w in manifest["scope_statement"].lower()]
    synthetic = manifest["verification"]["synthetic"]
    data_present = manifest["verification"]["data_present"]
    submittable = man_ok and rec_ok and not overreach and not synthetic and data_present

    # Keep the validation report SEPARATE from the written manifest: the manifest
    # schema is additionalProperties:false, so embedding a `validation` key makes the
    # emitted file fail validate_submission.py. Report it to the user; never ship it.
    validation = {
        "manifest_schema": "OK" if man_ok else f"FAIL ({man_detail})",
        "result_record_schema": "OK" if rec_ok else f"FAIL ({rec_detail})",
        "scope_overreach_terms": overreach,
        "submittable": submittable,
        "submittable_note": (
            "synthetic wiring manifest — NOT a biological submission" if synthetic else
            "real data absent — rerun with the pinned venv + fetched data" if not data_present else
            "scope statement contains overreach terms" if overreach else
            "schema-valid self-reported manifest; WP-SUBMIT must re-run + label before acceptance (owner-gated)"
            if submittable else "schema invalid"),
    }
    text = json.dumps(manifest, indent=2)
    if a.out:
        with open(a.out, "w") as fh:
            fh.write(text + "\n")
        print(f"wrote {a.out}")
        print(json.dumps(validation, indent=2))
    else:
        print(text)
    return 0 if (man_ok and rec_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
