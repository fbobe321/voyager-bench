"""
Standard Voyager Bench result record -- builder, (optional) validator, emitter.

One record = one NeuralModel evaluated against one benchmark. FIDELITY (held-out
prediction quality) is kept strictly separate from EFFICIENCY (latency / memory / param
count) per PRD 8 -- they are never collapsed into a single number.

Stdlib-first: validation uses `jsonschema` if importable, else a minimal built-in
required-key check (so the toolkit runs in a bare env).
"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from typing import Any, Mapping, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SCHEMA_PATH = os.path.join(HERE, "result_record.schema.json")
RECORD_VERSION = "1.0.0"


def git_provenance() -> dict:
    def _run(args):
        try:
            return subprocess.run(["git", "-C", REPO] + args,
                                  capture_output=True, text=True).stdout.strip()
        except Exception:
            return ""
    sha = _run(["rev-parse", "HEAD"]) or "unknown"
    status = _run(["status", "--porcelain"])
    return {"git_sha": sha, "git_dirty": bool(status),
            "toolkit": "benchmarks/toolkit",
            "scorer": "benchmarks/obri-bench-001/evaluate.py (frozen)"}


def hardware_string() -> str:
    try:
        cores = os.cpu_count() or "?"
    except Exception:
        cores = "?"
    return f"CPU-only; {platform.machine()}; {cores} cores"


def build_record(
    *,
    benchmark: Mapping[str, Any],
    dataset: Mapping[str, Any],
    model: Mapping[str, Any],
    fidelity: Mapping[str, Any],
    efficiency: Mapping[str, Any],
    runtime_s: Optional[float],
    seeds,
    verification: Mapping[str, Any],
    key_deps: Optional[Mapping[str, Any]] = None,
) -> dict:
    """Assemble a schema-conformant result record. Caller supplies the measured numbers;
    environment + provenance are filled in here."""
    return {
        "record_version": RECORD_VERSION,
        "benchmark": dict(benchmark),
        "dataset": dict(dataset),
        "model": dict(model),
        "metrics": {"fidelity": dict(fidelity), "efficiency": dict(efficiency)},
        "environment": {
            "hardware": hardware_string(),
            "python": sys.version.split()[0],
            "key_deps": dict(key_deps or {}),
            "runtime_s": runtime_s,
            "seeds": list(seeds),
        },
        "provenance": git_provenance(),
        "verification": dict(verification),
    }


def load_schema() -> dict:
    with open(SCHEMA_PATH) as f:
        return json.load(f)


def validate(record: Mapping[str, Any]) -> tuple[bool, str]:
    """Validate against the JSON schema. Uses jsonschema if present, else a minimal
    required-key / separation check. Returns (ok, detail)."""
    try:
        import jsonschema  # type: ignore
        try:
            jsonschema.validate(record, load_schema())
            return True, "jsonschema: valid"
        except jsonschema.ValidationError as e:  # pragma: no cover - message passthrough
            return False, f"jsonschema: {e.message}"
    except Exception:
        pass
    # ---- stdlib fallback: check top-level required keys + fidelity/efficiency separation
    required = ["record_version", "benchmark", "dataset", "model", "metrics",
                "environment", "provenance", "verification"]
    missing = [k for k in required if k not in record]
    if missing:
        return False, f"builtin-check: missing keys {missing}"
    m = record.get("metrics", {})
    if "fidelity" not in m or "efficiency" not in m:
        return False, "builtin-check: metrics must contain BOTH fidelity and efficiency (kept separate)"
    if not isinstance(record["verification"].get("status"), str):
        return False, "builtin-check: verification.status required"
    return True, "builtin-check: required keys present; fidelity/efficiency separated"


def emit(record: Mapping[str, Any], path: Optional[str] = None) -> str:
    """Serialize the record (and write it if `path` given). Returns the JSON text."""
    text = json.dumps(record, indent=2, default=float)
    if path:
        with open(path, "w") as f:
            f.write(text + "\n")
    return text
