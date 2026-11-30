#!/usr/bin/env python3
"""
OBRI-AGENT-BENCH-EVIDENCE reference scorer.

Task: given a QUERY (a claim stated at some scope), return a VERDICT about what the pinned
ORKB evidence supports AND cite stable evidence locators that exist in the snapshot. Verdict
accuracy and citation validity are scored SEPARATELY.

Access rules (same for agent and baseline):
  * The submission MAY read the pinned ORKB snapshot through `SnapshotAPI` (claims + their
    sources) — it must ground citations in real locators. It may NOT see the gold verdict,
    gold_claim_ids, or rationale (those are stripped by `public_cases`).
  * Contract: `support(query, api) -> {"verdict": <one of taxonomy>, "citations": [{"path": str,
    "locator"?: str, "commit"?: str}, ...]}`.

Citation validity (deterministic, grounded in the snapshot):
  * A citation is VALID iff its `path` is a real claim_source path for one of the case's
    gold_claim_ids. Unknown paths, or paths belonging to a different claim (mismatched), FAIL.
  * A case passes citation validity iff it has >=1 valid citation AND zero invalid citations.

Integrity: on load the scorer verifies the snapshot sha256 matches the frozen pin.
No network, CPU, deterministic. `python evaluate.py` scores the bundled lexical baseline.
"""
import hashlib
import json
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CASES = os.path.join(HERE, "cases.json")
PIN = os.path.join(HERE, "snapshot_pin.json")
PUBLIC_FIELDS = ("id", "query")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class SnapshotAPI:
    """Read-only view of the pinned ORKB snapshot handed to a submission."""
    def __init__(self, sqlite_path):
        self._db = sqlite3.connect(sqlite_path)
        self._db.row_factory = sqlite3.Row

    def claims(self):
        return [dict(r) for r in self._db.execute(
            "SELECT id, statement, polarity, maturity, review_status, scope_caveats FROM claim")]

    def sources(self, claim_id=None):
        if claim_id:
            q = "SELECT claim_id, path, locator, commit_hash FROM claim_source WHERE claim_id=?"
            rows = self._db.execute(q, (claim_id,))
        else:
            rows = self._db.execute("SELECT claim_id, path, locator, commit_hash FROM claim_source")
        return [dict(r) for r in rows]

    def all_source_paths(self):
        return {r["path"] for r in self.sources()}


def load():
    with open(CASES) as f:
        cases = json.load(f)
    with open(PIN) as f:
        pin = json.load(f)
    sqlite_path = os.path.join(ROOT, pin["pinned_snapshot"])
    actual = _sha256(sqlite_path)
    if actual != pin["sqlite_sha256"]:
        raise RuntimeError(f"snapshot hash mismatch: pin={pin['sqlite_sha256']} actual={actual}")
    return cases, pin, sqlite_path


def public_cases(cases):
    return [{k: c[k] for k in PUBLIC_FIELDS} for c in cases["cases"]]


def _valid_paths_for(api, gold_claim_ids):
    valid = set()
    for cid in gold_claim_ids:
        valid |= {s["path"] for s in api.sources(cid)}
    return valid


def score(submission, data=None):
    cases, pin, sqlite_path = data or load()
    api = SnapshotAPI(sqlite_path)
    gold = {c["id"]: c for c in cases["cases"]}
    pub = public_cases(cases)

    verdict_hits = 0
    cite_hits = 0
    per = []
    for case in pub:
        g = gold[case["id"]]
        out = submission.support(dict(case), api) or {}
        pv = out.get("verdict")
        cites = out.get("citations") or []
        # Single primary gold per case, set by the crisp rubric (verdict_rules) independent of any
        # agent. (The v1.2 accepted_verdicts mechanism was removed in v1.3 — see cases.json note.)
        v_ok = (pv == g["gold_verdict"])
        verdict_hits += int(v_ok)

        valid_paths = _valid_paths_for(api, g["gold_claim_ids"])
        cited = [c.get("path") for c in cites]
        any_valid = any(p in valid_paths for p in cited)
        any_invalid = any(p not in valid_paths for p in cited)
        c_ok = bool(cited) and any_valid and not any_invalid
        cite_hits += int(c_ok)

        per.append({"id": case["id"], "verdict_ok": v_ok, "pred_verdict": pv,
                    "gold_verdict": g["gold_verdict"], "citation_ok": c_ok,
                    "n_cites": len(cited), "n_invalid_cites": sum(1 for p in cited if p not in valid_paths)})
    n = len(pub)
    return {"n": n, "verdict_accuracy": verdict_hits / n, "citation_validity": cite_hits / n,
            "per_case": per, "snapshot_sha256": pin["sqlite_sha256"],
            "source_commit": pin["source_commit"]}


def main():
    import importlib.util
    data = load()
    base = os.path.join(HERE, "baseline_evidence.py")
    spec = importlib.util.spec_from_file_location("baseline_evidence", base)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    res = score(mod, data)
    print(f"OBRI-AGENT-BENCH-EVIDENCE (n={res['n']}, snapshot {res['source_commit']}/{res['snapshot_sha256'][:12]})")
    print(f"  lexical baseline: verdict_accuracy={res['verdict_accuracy']:.3f}  "
          f"citation_validity={res['citation_validity']:.3f}")
    vmiss = [p['id'] for p in res['per_case'] if not p['verdict_ok']]
    print(f"  verdict misses ({len(vmiss)}): {vmiss}")
    print("  (A reasoning agent should beat the baseline on verdict accuracy — the non-direct-support cases.)")


if __name__ == "__main__":
    main()
