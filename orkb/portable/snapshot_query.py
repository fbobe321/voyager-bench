#!/usr/bin/env python3
"""DB-free ORKB query backend — the 6 read-only tools answered from the SNAPSHOT.

This is a drop-in for ``orkb/service/tools.py`` / ``orkb/service/fixture_tools.py``:
it exposes the SAME callables (``search_research``, ``get_evidence``,
``trace_claim``, ``find_contradictions``, ``find_datasets``, ``get_research_status``
+ the ``get_research_context`` package) with the SAME documented JSON shapes, but
answers entirely from the portable snapshot (SQLite or JSON) with NO PostgreSQL
and NO network. Select it in the service via ``ORKB_TOOLS_MODULE=snapshot_tools``
(a thin shim in orkb/service/ re-exports this module).

Loading: by default the SQLite snapshot at ``orkb/portable/snapshot/orkb_snapshot.sqlite``
(override with env ``ORKB_SNAPSHOT_SQLITE`` or ``ORKB_SNAPSHOT_JSON``). The SQLite
file is opened READ-ONLY (``mode=ro``). The same in-memory record shape is produced
from either form, so the JSON and SQLite paths answer identically.

Honesty contract (unchanged from the live tools): persistent ids, preserved
``provenance_type`` / ``review_status`` / ``maturity`` / ``polarity`` / scope, the
MEASURED-vs-MODEL-PREDICTED label, and ``evidence_status="insufficient"`` with NO
invented citation when nothing matches.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from typing import Any, Dict, List, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SQLITE = os.path.join(HERE, "snapshot", "orkb_snapshot.sqlite")
DEFAULT_JSON = os.path.join(HERE, "snapshot", "orkb_snapshot.json")


# ---------------------------------------------------------------------------
# Snapshot container
# ---------------------------------------------------------------------------
class Snapshot:
    def __init__(self, data: Dict[str, Any]):
        self.meta = {"schema_version": data.get("schema_version"),
                     "generated_at": data.get("generated_at"),
                     "source_commit": data.get("source_commit")}
        self.claims: List[Dict[str, Any]] = data.get("claims", [])
        self.datasets: List[Dict[str, Any]] = data.get("datasets", [])
        self.experiments: List[Dict[str, Any]] = data.get("experiments", [])
        self.reviews: List[Dict[str, Any]] = data.get("reviews", [])
        self.publications: List[Dict[str, Any]] = data.get("publications", [])
        self.mechanisms: List[Dict[str, Any]] = data.get("mechanisms", [])
        self.open_questions: List[Dict[str, Any]] = data.get("open_questions", [])
        self.contradictions: List[Dict[str, Any]] = data.get("contradictions", [])
        self.edges: List[Dict[str, Any]] = data.get("provenance_edges", [])
        self._claim_by_id = {c["id"]: c for c in self.claims}
        self._exp_by_id = {e["id"]: e for e in self.experiments}

    def claim(self, cid: str) -> Optional[Dict[str, Any]]:
        return self._claim_by_id.get(cid)


def load_from_json(path: str = DEFAULT_JSON) -> Snapshot:
    with open(path) as f:
        return Snapshot(json.load(f))


def load_from_sqlite(path: str = DEFAULT_SQLITE) -> Snapshot:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    def rows(sql: str) -> List[Dict[str, Any]]:
        cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]

    claims = []
    src_by_claim: Dict[str, List[Dict[str, Any]]] = {}
    for s in rows("SELECT * FROM claim_source"):
        src_by_claim.setdefault(s["claim_id"], []).append(
            {"path": s["path"], "locator": s["locator"], "commit_hash": s["commit_hash"]})
    for c in rows("SELECT * FROM claim"):
        c["sources"] = src_by_claim.get(c["id"], [])
        claims.append(c)

    exp_claims: Dict[str, List[str]] = {}
    for r in rows("SELECT * FROM experiment_claim"):
        exp_claims.setdefault(r["experiment_id"], []).append(r["claim_id"])
    exp_datasets: Dict[str, List[str]] = {}
    for r in rows("SELECT * FROM experiment_dataset"):
        exp_datasets.setdefault(r["experiment_id"], []).append(r["dataset_id"])
    experiments = []
    for e in rows("SELECT * FROM experiment"):
        e["claims"] = exp_claims.get(e["id"], [])
        e["datasets"] = exp_datasets.get(e["id"], [])
        experiments.append(e)

    datasets = []
    for d in rows("SELECT * FROM dataset"):
        try:
            d["measurements"] = json.loads(d.get("measurements") or "[]")
        except (ValueError, TypeError):
            d["measurements"] = []
        datasets.append(d)

    meta = {m["key"]: m["value"] for m in rows("SELECT * FROM meta")}
    data = {
        "schema_version": meta.get("schema_version"),
        "generated_at": meta.get("generated_at"),
        "source_commit": meta.get("source_commit"),
        "claims": claims, "datasets": datasets, "experiments": experiments,
        "reviews": rows("SELECT * FROM review"),
        "publications": rows("SELECT * FROM publication"),
        "mechanisms": rows("SELECT * FROM mechanism"),
        "open_questions": rows("SELECT * FROM open_question"),
        "contradictions": rows("SELECT * FROM contradiction"),
        "provenance_edges": rows("SELECT * FROM provenance_edge"),
    }
    conn.close()
    return Snapshot(data)


# Default snapshot — lazy, env-overridable, SQLite preferred (the query substrate).
_SNAP: Optional[Snapshot] = None


def snapshot() -> Snapshot:
    global _SNAP
    if _SNAP is None:
        _SNAP = _load_default()
    return _SNAP


def _load_default() -> Snapshot:
    json_env = os.environ.get("ORKB_SNAPSHOT_JSON")
    sqlite_env = os.environ.get("ORKB_SNAPSHOT_SQLITE")
    if json_env:
        return load_from_json(json_env)
    if sqlite_env:
        return load_from_sqlite(sqlite_env)
    if os.path.exists(DEFAULT_SQLITE):
        return load_from_sqlite(DEFAULT_SQLITE)
    return load_from_json(DEFAULT_JSON)


def set_snapshot(snap: Snapshot) -> None:
    """Point the tool functions at a specific loaded snapshot (used by tests)."""
    global _SNAP
    _SNAP = snap


# ---------------------------------------------------------------------------
# Evidence-label helpers (same contract as tools.py / fixture_tools.py)
# ---------------------------------------------------------------------------
def _label(pt: Optional[str], rs: Optional[str]) -> str:
    pt = (pt or "UNKNOWN").upper()
    rs = rs or ""
    reviewed = "reviewed" in rs.lower()
    if pt == "MEASURED":
        return "MEASURED (published/biological)"
    if pt == "MODEL-PREDICTED":
        return "MODEL-PREDICTED (OBRI, reviewed)" if reviewed else "MODEL-PREDICTED (OBRI, UNREVIEWED)"
    if pt == "INFERRED":
        return "INFERRED (OBRI derivation)"
    if pt == "LITERATURE-INTERPRETED":
        return "LITERATURE-INTERPRETED (reading of a source)"
    if pt == "SPECULATIVE":
        return "SPECULATIVE (OBRI, not evidence)"
    return pt


def _annotate(c: Dict[str, Any]) -> Dict[str, Any]:
    pt, rs = c.get("provenance_type"), c.get("review_status")
    c["evidence_status"] = pt
    c["evidence_label"] = _label(pt, rs)
    c["is_model_prediction"] = (pt or "").upper() == "MODEL-PREDICTED"
    c["is_unreviewed_obri_prediction"] = (
        c["is_model_prediction"] and "reviewed" not in (rs or "").lower())
    return c


def _terms(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) > 1]


def _blob_match(blob: str, query: str) -> bool:
    toks = _terms(query)
    low = blob.lower()
    return any(t in low for t in toks)


def _claim_blob(c: Dict[str, Any]) -> str:
    return " ".join(str(c.get(k) or "") for k in
                    ("statement", "id", "classification", "scope_caveats"))


# ---------------------------------------------------------------------------
# Tool 1 — search_research
# ---------------------------------------------------------------------------
_SEARCH_KINDS = ("claim", "experiment", "publication", "mechanism", "dataset", "document")


def search_research(query: str, filters: Optional[Dict[str, Any]] = None,
                    limit: int = 20) -> Dict[str, Any]:
    filters = filters or {}
    kind = filters.get("kind")
    snap = snapshot()
    out: List[Dict[str, Any]] = []
    if kind in (None, "claim"):
        for c in snap.claims:
            if not _blob_match(_claim_blob(c), query):
                continue
            if filters.get("provenance_type") and c.get("provenance_type") != filters["provenance_type"]:
                continue
            if filters.get("polarity") and c.get("polarity") != filters["polarity"]:
                continue
            if filters.get("review_status") and c.get("review_status") != filters["review_status"]:
                continue
            r = _annotate({k: c.get(k) for k in
                           ("id", "statement", "provenance_type", "review_status",
                            "maturity", "polarity", "experiment_id", "publication_id")})
            r["kind"] = "claim"
            r["title"] = c.get("statement")
            out.append(r)
    if kind in (None, "experiment"):
        for e in snap.experiments:
            if _blob_match(" ".join(str(e.get(k) or "") for k in
                                    ("id", "title", "question", "program")), query):
                out.append({"kind": "experiment", "id": e["id"], "title": e.get("title"),
                            "question": e.get("question"), "program": e.get("program"),
                            "status": e.get("status"), "verdict": e.get("verdict"),
                            "key_limitation": e.get("key_limitation"),
                            "carries_verdict": e.get("verdict") is not None})
    if kind in (None, "mechanism"):
        for m in snap.mechanisms:
            if _blob_match(str(m.get("name", "")) + " " + str(m.get("id", "")), query):
                out.append({"kind": "mechanism", "id": m["id"], "title": m.get("name"),
                            "species": m.get("species"),
                            "status_representation": m.get("status_representation"),
                            "identifiability": m.get("identifiability")})
    if kind in (None, "dataset"):
        for d in snap.datasets:
            if _blob_match(" ".join(str(d.get(k) or "") for k in
                                    ("source", "id", "modality", "species_strain")), query):
                out.append({"kind": "dataset", "id": d["id"], "title": d.get("source"),
                            "modality": d.get("modality"), "availability": d.get("availability"),
                            "license": d.get("license"), "species_strain": d.get("species_strain")})
    if kind in (None, "publication"):
        for p in snap.publications:
            if _blob_match(str(p.get("id", "")) + " " + str(p.get("doi") or ""), query):
                out.append({"kind": "publication", "id": p["id"], "title": p["id"],
                            "doi": p.get("doi"), "url": p.get("url")})
    out = out[:limit]
    return {"tool": "search_research", "query": query, "filters": filters, "count": len(out),
            "evidence_status": "insufficient" if not out else "ok", "results": out}


# ---------------------------------------------------------------------------
# Tool 2 — get_evidence
# ---------------------------------------------------------------------------
def get_evidence(claim_or_topic: str, limit: int = 10) -> Dict[str, Any]:
    snap = snapshot()
    hit = snap.claim(claim_or_topic)
    if hit:
        matched = [hit]
    else:
        matched = [c for c in snap.claims if _blob_match(_claim_blob(c), claim_or_topic)]
    claims = []
    for c in matched[:limit]:
        a = _annotate({k: c.get(k) for k in
                       ("id", "statement", "provenance_type", "evidence_class",
                        "review_status", "maturity", "polarity", "scope_caveats",
                        "experiment_id", "publication_id", "superseded_by")})
        a["source_refs"] = [
            {"path": s.get("path"), "locator": s.get("locator"),
             "commit_hash": s.get("commit_hash"), "content_hash": None}
            for s in c.get("sources", [])
        ]
        claims.append(a)
    if not claims:
        return {"tool": "get_evidence", "query": claim_or_topic, "count": 0,
                "evidence_status": "insufficient",
                "note": "No claim in ORKB matches this topic. No citation is invented.",
                "claims": []}
    return {"tool": "get_evidence", "query": claim_or_topic, "count": len(claims),
            "evidence_status": "ok", "claims": claims}


# ---------------------------------------------------------------------------
# Tool 3 — trace_claim (edge-walk over provenance_edges; labels by node provenance)
# ---------------------------------------------------------------------------
_MEASURED_PROV = {"MEASURED"}
_INHERITED_PROV = {"INFERRED", "LITERATURE-INTERPRETED"}
_MODEL_PROV = {"MODEL-PREDICTED", "SPECULATIVE"}


def trace_claim(claim_id: str, max_depth: int = 8) -> Dict[str, Any]:
    snap = snapshot()
    root = snap.claim(claim_id)
    if root is None:
        return {"tool": "trace_claim", "claim_id": claim_id, "found": False,
                "evidence_status": "not_found", "note": "No such claim id in ORKB."}
    root_a = _annotate({k: root.get(k) for k in
                        ("id", "statement", "provenance_type", "review_status",
                         "maturity", "polarity")})
    edges_from: Dict[str, List[Dict[str, Any]]] = {}
    for e in snap.edges:
        edges_from.setdefault((e["from_type"], e["from_id"]), []).append(e)

    steps: List[Dict[str, Any]] = []
    measured, inherited, model = [], [], []
    rests_on_inferred = False
    visited = {("claim", root["id"])}
    frontier = [("claim", root["id"], 0)]
    while frontier:
        ftype, fid, depth = frontier.pop(0)
        if depth >= max_depth:
            continue
        for e in edges_from.get((ftype, fid), []):
            rel = e["relation"]
            if rel not in ("evidenced_by", "cites", "uses", "primary_source",
                           "supersedes", "depends_on"):
                continue
            to_type, to_id = e["to_type"], e["to_id"]
            to_prov, to_stmt = None, None
            if to_type == "claim":
                tc = snap.claim(to_id)
                if tc:
                    to_prov, to_stmt = tc.get("provenance_type"), tc.get("statement")
            is_history = (rel == "supersedes")
            kind = "SUPERSEDED-HISTORY" if is_history else _classify(to_type, to_prov)
            step = {"from": {"type": ftype, "id": fid},
                    "to": {"type": to_type, "id": to_id, "statement": to_stmt,
                           "provenance_type": to_prov},
                    "relation": rel, "dependency_kind": kind,
                    "evidence_ref": e.get("evidence_ref"), "depth": depth + 1}
            steps.append(step)
            if is_history:
                continue
            if (to_prov or "").upper() in _INHERITED_PROV:
                rests_on_inferred = True
            if kind == "MEASURED":
                measured.append(step["to"])
            elif kind == "INHERITED-ASSUMPTION":
                inherited.append(step["to"])
            elif kind == "MODEL-PREDICTED":
                model.append(step["to"])
            key = (to_type, to_id)
            if key not in visited:
                visited.add(key)
                frontier.append((to_type, to_id, depth + 1))

    measured = _uniq(measured)
    inherited = _uniq(inherited)
    model = _uniq(model)
    if model:
        floor = "MODEL-PREDICTED"
    elif rests_on_inferred:
        floor = "INFERRED"
    elif measured:
        floor = "MEASURED"
    else:
        floor = root.get("provenance_type") or "UNKNOWN"
    reaches_measured = bool(measured) and not rests_on_inferred
    return {"tool": "trace_claim", "claim_id": root["id"], "found": True,
            "evidence_status": "ok", "root_claim": root_a, "n_steps": len(steps),
            "reaches_measured_source": reaches_measured,
            "rests_on_inferred_step": rests_on_inferred, "provenance_floor": floor,
            "measured_endpoints": measured, "inherited_assumptions": inherited,
            "model_predicted_steps": model, "trace": steps}


def _classify(to_type: str, to_prov: Optional[str]) -> str:
    prov = (to_prov or "").upper()
    if to_type in ("publication", "dataset", "document"):
        return "MEASURED"
    if prov in _MEASURED_PROV:
        return "MEASURED"
    if prov in _INHERITED_PROV:
        return "INHERITED-ASSUMPTION"
    if prov in _MODEL_PROV:
        return "MODEL-PREDICTED"
    if to_type == "experiment":
        return "EXPERIMENT"
    return "DERIVED"


def _uniq(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen, out = set(), []
    for n in nodes:
        if n["id"] in seen:
            continue
        seen.add(n["id"])
        out.append(n)
    return out


# ---------------------------------------------------------------------------
# Tool 4 — find_contradictions
# ---------------------------------------------------------------------------
def find_contradictions(topic: str, limit: int = 20) -> Dict[str, Any]:
    snap = snapshot()
    matched = {c["id"] for c in snap.claims if _blob_match(_claim_blob(c), topic)}
    conflicts = []
    for e in snap.contradictions:
        if {e.get("from_id"), e.get("to_id")} & matched:
            fr, to = snap.claim(e.get("from_id")), snap.claim(e.get("to_id"))
            conflicts.append({
                "relationship_id": e.get("id"), "relation": "contradicts",
                "from": _annotate(dict(fr)) if fr else {"id": e.get("from_id")},
                "to": _annotate(dict(to)) if to else {"id": e.get("to_id")},
                "evidence_ref": e.get("evidence_ref")})
        if len(conflicts) >= limit:
            break
    return {"tool": "find_contradictions", "topic": topic, "count": len(conflicts),
            "evidence_status": "insufficient" if not conflicts else "ok",
            "note": None if conflicts else "No contradiction edges match this topic; none invented.",
            "contradictions": conflicts}


# ---------------------------------------------------------------------------
# Tool 5 — find_datasets
# ---------------------------------------------------------------------------
def find_datasets(topic: str, limit: int = 20) -> Dict[str, Any]:
    snap = snapshot()
    rows = []
    for d in snap.datasets:
        blob = " ".join(str(d.get(k) or "") for k in
                        ("source", "id", "modality", "species_strain")) \
            + " " + " ".join(d.get("measurements") or [])
        if _blob_match(blob, topic):
            rows.append({
                "id": d["id"], "name": d.get("source"), "repo_url": d.get("url"),
                "species_strain": d.get("species_strain"), "modality": d.get("modality"),
                "availability": d.get("availability"),
                "access_conditions": d.get("access_conditions"),
                "license": d.get("license"),
                "redistribution_status": d.get("redistribution_status"),
                "primary_pub_doi": d.get("primary_pub_doi"),
                "measurements": d.get("measurements"),
                "measurement_limitations": {
                    "availability": d.get("availability"),
                    "access_conditions": d.get("access_conditions"),
                    "modality": d.get("modality"), "license": d.get("license")}})
        if len(rows) >= limit:
            break
    return {"tool": "find_datasets", "topic": topic, "count": len(rows),
            "evidence_status": "insufficient" if not rows else "ok",
            "note": None if rows else "No dataset matches this topic; none invented.",
            "datasets": rows}


# ---------------------------------------------------------------------------
# Tool 6 — get_research_status
# ---------------------------------------------------------------------------
def get_research_status(topic: str, limit: int = 20) -> Dict[str, Any]:
    snap = snapshot()

    def m(txt: str) -> bool:
        return _blob_match(txt or "", topic)

    reviewed = [{"id": e["id"], "title": e.get("title"), "verdict": e.get("verdict"),
                 "status": e.get("status"), "key_limitation": e.get("key_limitation"),
                 "review_status": e.get("review_status")}
                for e in snap.experiments
                if (e.get("review_status") and "reviewed" in (e["review_status"] or "").lower())
                and m(str(e.get("title")) + " " + str(e.get("question") or "") + " " + e["id"])]
    reviewed_claims = [_annotate({k: c.get(k) for k in
                                  ("id", "statement", "provenance_type", "review_status", "polarity")})
                       for c in snap.claims
                       if "reviewed" in (c.get("review_status") or "").lower()
                       and _blob_match(_claim_blob(c), topic)][:limit]
    running = [{"id": e["id"], "title": e.get("title"), "status": e.get("status"),
                "key_limitation": e.get("key_limitation"), "verdict": None,
                "note": "running / not concluded -- carries no verdict"}
               for e in snap.experiments
               if e.get("verdict") in (None, "", "unknown")
               and m(str(e.get("title")) + " " + str(e.get("question") or "") + " " + e["id"])]
    open_qs = [dict(q) for q in snap.open_questions if m(q.get("text", ""))]
    has_any = bool(reviewed or reviewed_claims or running or open_qs)
    return {"tool": "get_research_status", "topic": topic,
            "evidence_status": "ok" if has_any else "insufficient",
            "reviewed_conclusions": reviewed, "reviewed_claims": reviewed_claims,
            "running_no_verdict": running, "open_questions": open_qs}


# ---------------------------------------------------------------------------
# Capability — get_research_context (token-budgeted package)
# ---------------------------------------------------------------------------
def get_research_context(mechanism: str, token_budget: int = 2000) -> Dict[str, Any]:
    budget = max(200, int(token_budget))
    sections: Dict[str, List[Any]] = {"supporting_papers": [], "results": [],
                                      "contradictions": [], "open_questions": []}
    spent = len(mechanism) // 4 + 20
    truncated = False

    def add(sec: str, item: Any, text: str) -> None:
        nonlocal spent, truncated
        cost = len(text) // 4 + 1
        if spent + cost > budget:
            truncated = True
            return
        sections[sec].append(item)
        spent += cost

    snap = snapshot()
    for c in snap.claims:
        if _blob_match(_claim_blob(c), mechanism):
            a = _annotate(dict(c))
            add("results", {"id": c["id"], "statement": c.get("statement"),
                            "evidence_label": a["evidence_label"],
                            "evidence_status": a["evidence_status"],
                            "polarity": c.get("polarity"), "review_status": c.get("review_status"),
                            "sources": [(s.get("path") or "") +
                                        (":" + s["locator"] if s.get("locator") else "")
                                        for s in c.get("sources", [])]},
                c.get("statement") or "")
    for con in find_contradictions(mechanism).get("contradictions", []):
        add("contradictions", {"from": con["from"].get("id"),
                               "from_statement": con["from"].get("statement"),
                               "to": con["to"].get("id"),
                               "to_statement": con["to"].get("statement"),
                               "evidence_ref": con["evidence_ref"]},
            (con["from"].get("statement") or "") + (con["to"].get("statement") or ""))
    for q in snap.open_questions:
        if _blob_match(q.get("text", ""), mechanism):
            add("open_questions", {"id": q["id"], "text": q.get("text")}, q.get("text") or "")
    return {"tool": "get_research_context", "mechanism": mechanism, "token_budget": budget,
            "sections": sections, "truncated": truncated, "approx_tokens_used": spent,
            "evidence_status": "insufficient" if not any(sections.values()) else "ok",
            "counts": {k: len(v) for k, v in sections.items()}}


# ---------------------------------------------------------------------------
# §7.4 offline evidence queries — structured sources + limitations, not prose
# ---------------------------------------------------------------------------
# Each canonical question maps to the tool(s) that answer it from the snapshot.
def ask(question: str) -> Dict[str, Any]:
    """Answer one of the ORKB §7.4 natural-language questions offline, returning
    structured evidence (sources + scope/limitations), never bare prose."""
    q = question.lower()
    if "support" in q and ("individual" in q or "tuning" in q):
        ev = get_evidence("persistent individual neural tuning fingerprint head-direction")
        return _wrap(question, "evidence_supports", ev,
                     [c for c in ev.get("claims", []) if (c.get("polarity") or "").startswith("positive")])
    if "fail" in q and ("electrophysiolog" in q or "individual-specific" in q or "parameter" in q):
        ev = get_evidence("individual single-neuron reconstructable spike timing excitability")
        neg = [c for c in ev.get("claims", []) if c.get("polarity") == "negative"]
        return _wrap(question, "experiments_failed_to_recover", ev, neg)
    if "dataset" in q and ("synaptic efficacy" in q or "synaptic" in q or "efficacy" in q):
        ds = find_datasets("synaptic efficacy strength plasticity connection")
        # Honest filter: only datasets whose OWN modality is a measured FUNCTIONAL
        # synaptic-efficacy measurement (tag), not structural EM or loose "measured".
        focus = [d for d in ds["datasets"]
                 if "measured_synaptic_efficacy" in (d.get("measurements") or [])]
        rows = focus if focus else ds["datasets"]
        return {"question": question, "intent": "datasets_with_measured_synaptic_efficacy",
                "count": len(rows), "evidence_status": "ok" if rows else "insufficient",
                "datasets": rows}
    if "control" in q and ("invalidat" in q or "reconstruction" in q or "improvement" in q):
        ev = get_evidence("operating-point matched control shuffled-connectome null collapse")
        invalidating = [c for c in ev.get("claims", []) if c.get("polarity") == "negative"]
        return _wrap(question, "controls_that_invalidated_apparent_improvements", ev, invalidating)
    # fallback: generic topic search
    ev = get_evidence(question)
    return _wrap(question, "topic_evidence", ev, ev.get("claims", []))


def _wrap(question: str, intent: str, ev: Dict[str, Any],
          focus: List[Dict[str, Any]]) -> Dict[str, Any]:
    answers = [{
        "id": c["id"], "statement": c["statement"], "polarity": c.get("polarity"),
        "evidence_label": c.get("evidence_label"), "review_status": c.get("review_status"),
        "scope_caveats": c.get("scope_caveats"),
        "sources": c.get("source_refs", [])} for c in focus]
    return {"question": question, "intent": intent,
            "evidence_status": "ok" if answers else "insufficient",
            "count": len(answers), "answers": answers}


_Q74 = [
    "what evidence supports persistent individual neural tuning?",
    "which experiments failed to recover individual-specific electrophysiological parameters?",
    "which datasets contain measured synaptic efficacy?",
    "what controls invalidated apparent reconstruction improvements?",
]


# ---------------------------------------------------------------------------
# Tiny offline CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    snap = snapshot()
    if len(sys.argv) >= 2 and sys.argv[1] == "--q74":
        for qn in _Q74:
            print("=" * 78)
            print("Q:", qn)
            print(json.dumps(ask(qn), indent=2, default=str))
        sys.exit(0)
    if len(sys.argv) >= 2 and sys.argv[1] == "ask":
        print(json.dumps(ask(" ".join(sys.argv[2:])), indent=2, default=str))
        sys.exit(0)
    tool = sys.argv[1] if len(sys.argv) > 1 else "search_research"
    arg = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else "individual tuning"
    fn = {"search_research": lambda: search_research(arg),
          "get_evidence": lambda: get_evidence(arg),
          "trace_claim": lambda: trace_claim(arg),
          "find_contradictions": lambda: find_contradictions(arg),
          "find_datasets": lambda: find_datasets(arg),
          "get_research_status": lambda: get_research_status(arg),
          "get_research_context": lambda: get_research_context(arg, 1500)}.get(tool)
    if fn is None:
        print("unknown tool:", tool)
        sys.exit(2)
    print(json.dumps(fn(), indent=2, default=str))
