#!/usr/bin/env python3
"""
Voyager Bench STATIC-LEADERBOARD generator (WP-SUBMIT / VB-08).

Reads the version-controlled submission manifests in `benchmarks/submissions/`,
runs each through the WP-SUBMIT validator, and refreshes the site's leaderboard data
record (`site/voyager-bench/data/leaderboard.json`) with a `submissions` block -- one
row per VALID submission, each labeled with its verification status + architecture class.
Then regenerates the file:// bundle `records.js` via the WP-SITE `gen_data.py`, keeping
the two in sync (addresses WP-SITE friction #2: submissions-dir <-> site-data sync).

Honesty guarantees (VB-08 / VB-13):
  * Scores are copied VERBATIM from each submission's result record -- never invented.
  * A submission that FAILS validation is NOT listed (and is reported to stderr).
  * The curated reference ladder (own-AdEx, toolkit baselines, the within-type BAR, the
    floors) in leaderboard.json `rows` is PRESERVED untouched -- submissions live in a
    SEPARATE `submissions` block so `self-reported` community rows are never confused
    with the curated reference baselines.
  * Every submission row shows `verification_label` (self-reported vs format-validated)
    AND the record's own `verification.status`.

Idempotent: re-running regenerates only the `submissions` block.

    python3 benchmarks/toolkit/gen_leaderboard.py            # refresh + sync records.js
    python3 benchmarks/toolkit/gen_leaderboard.py --check    # verify in sync, write nothing
    python3 benchmarks/toolkit/gen_leaderboard.py --no-bundle # skip the records.js refresh

Stdlib only.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SUBMISSIONS_DIR = os.path.join(REPO, "benchmarks", "submissions")
LEADERBOARD_JSON = os.path.join(REPO, "site", "voyager-bench", "data", "leaderboard.json")
GEN_DATA_PY = os.path.join(REPO, "site", "voyager-bench", "data", "gen_data.py")

sys.path.insert(0, HERE)
import validate_submission as vs  # noqa: E402


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _submission_row(manifest_path: str, result: dict) -> dict:
    """Build ONE leaderboard submission row from a manifest + its validator result.
    Scores are copied verbatim; nothing is invented."""
    manifest = _load(manifest_path)
    record = manifest.get("result_record", {})
    rec_model = record.get("model", {})
    rec_bench = record.get("benchmark", {})
    rec_ver = record.get("verification", {})
    prov = record.get("provenance", {})
    metrics = record.get("metrics", {})
    return {
        "submission_id": manifest.get("submission_id") or os.path.basename(manifest_path),
        "source_file": os.path.relpath(manifest_path, REPO),
        "model": rec_model.get("name") or manifest.get("model", {}).get("name"),
        "architecture": rec_model.get("architecture") or manifest.get("model", {}).get("architecture"),
        "benchmark_id": manifest.get("benchmark_id") or rec_bench.get("id"),
        "benchmark_version": rec_bench.get("version"),
        "fidelity": metrics.get("fidelity"),        # verbatim
        "efficiency": metrics.get("efficiency"),    # verbatim
        "verification_label": result["verification_label"],   # self-reported | format-validated
        "verification_status": rec_ver.get("status"),         # record's own status
        "data_present": rec_ver.get("data_present"),
        "synthetic": rec_ver.get("synthetic"),
        "provenance": {"git_sha": prov.get("git_sha"), "scorer": prov.get("scorer")},
        "scope_statement": manifest.get("scope_statement"),
    }


def build_submissions_block() -> tuple[list, list]:
    """Validate every manifest in submissions/; return (valid_rows, skipped[{file,reasons}])."""
    rows, skipped = [], []
    if not os.path.isdir(SUBMISSIONS_DIR):
        return rows, skipped
    for fn in sorted(os.listdir(SUBMISSIONS_DIR)):
        if not fn.endswith(".json"):
            continue
        path = os.path.join(SUBMISSIONS_DIR, fn)
        try:
            result = vs.validate_submission(path)
        except Exception as e:  # never crash the generator on one bad file
            skipped.append({"file": fn, "reasons": [f"validator error: {e}"]})
            continue
        if result["pass"]:
            rows.append(_submission_row(path, result))
        else:
            skipped.append({"file": fn, "reasons": result["reasons"]})
    # deterministic order: best self-reported fidelity first, Nones last
    def _delta(r):
        f = r.get("fidelity") or {}
        d = f.get("mean_delta_vs_template")
        return (0, -d) if isinstance(d, (int, float)) else (1, 0.0)
    rows.sort(key=_delta)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows, skipped


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Generate the Voyager Bench submissions leaderboard block (VB-08).")
    ap.add_argument("--check", action="store_true", help="verify leaderboard.json is in sync; write nothing")
    ap.add_argument("--no-bundle", action="store_true", help="do not re-run gen_data.py (records.js)")
    args = ap.parse_args(argv)

    rows, skipped = build_submissions_block()
    for s in skipped:
        print(f"[skip] {s['file']}: FAILED validation -> not listed", file=sys.stderr)
        for r in s["reasons"]:
            print(f"        - {r}", file=sys.stderr)

    lb = _load(LEADERBOARD_JSON)
    block = {
        "note": (
            "Community/self-reported submissions validated by WP-SUBMIT "
            "(benchmarks/toolkit/validate_submission.py). verification_label "
            "'format-validated' = passed automated schema+provenance+leakage checks; it is "
            "NOT a reproduction of the science. Higher labels (community-reproduced / "
            "independently-reproduced / trusted-evaluated) require a maintainer re-run and are "
            "never auto-granted. Scores are copied verbatim from each submission; none are invented."
        ),
        "generated_by": "benchmarks/toolkit/gen_leaderboard.py",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_valid": len(rows),
        "n_skipped_invalid": len(skipped),
        "columns": ["rank", "submission_id", "model", "architecture", "fidelity",
                    "verification_label", "verification_status"],
        "rows": rows,
    }

    new_lb = dict(lb)
    # exclude the volatile timestamp from the sync comparison
    old_block = {k: v for k, v in (lb.get("submissions") or {}).items() if k != "generated_utc"}
    cmp_block = {k: v for k, v in block.items() if k != "generated_utc"}
    in_sync = old_block == cmp_block

    if args.check:
        if in_sync:
            print(f"[in-sync] leaderboard.json submissions block matches {len(rows)} valid submission(s)")
            return 0
        print("[OUT-OF-SYNC] leaderboard.json submissions block differs; run gen_leaderboard.py", file=sys.stderr)
        return 1

    new_lb["submissions"] = block
    with open(LEADERBOARD_JSON, "w", encoding="utf-8") as fh:
        json.dump(new_lb, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"wrote {os.path.relpath(LEADERBOARD_JSON, REPO)}: {len(rows)} valid submission row(s), "
          f"{len(skipped)} skipped; curated reference rows preserved")

    if not args.no_bundle:
        try:
            out = subprocess.run([sys.executable, GEN_DATA_PY], capture_output=True, text=True, cwd=REPO)
            msg = (out.stdout or out.stderr).strip().splitlines()[-1] if (out.stdout or out.stderr) else ""
            print(f"records.js sync: {msg}" if out.returncode == 0
                  else f"records.js sync FAILED (rc={out.returncode}): {out.stderr.strip()}")
        except Exception as e:
            print(f"records.js sync skipped (gen_data.py error: {e})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
