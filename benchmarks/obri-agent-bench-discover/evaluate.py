#!/usr/bin/env python3
"""
OBRI-AGENT-BENCH-DISCOVER reference scorer.

Task: given a research NEED (question) and the public catalog, return a ranked list of
dataset ids. Measures whether an agent maps a scientific purpose to the right dataset,
including when a close distractor shares surface vocabulary.

Independent-verification discipline:
  * Gold (gold_dataset_ids, rationale) is FROZEN in cases.json and NEVER handed to a submission;
    `public_cases()` exposes only id + question. The catalog (catalog.json) IS public.
  * A submission is a callable `discover(question, catalog) -> [dataset_id, ...]` (ranked best-first).
  * Scored: top-1 accuracy, recall@3, MRR (first gold hit). Gold may be a set; top-1 is correct if
    the first returned id is in the gold set.

No network, no private infra, CPU, deterministic. `python evaluate.py` scores the bundled keyword baseline.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CASES = os.path.join(HERE, "cases.json")
CATALOG = os.path.join(HERE, "catalog.json")
PUBLIC_FIELDS = ("id", "question")


def load():
    with open(CASES) as f:
        cases = json.load(f)
    with open(CATALOG) as f:
        catalog = json.load(f)
    return cases, catalog


def public_cases(cases):
    return [{k: c[k] for k in PUBLIC_FIELDS} for c in cases["cases"]]


def _metrics(ranked, gold):
    gold = set(gold)
    top1 = 1.0 if ranked and ranked[0] in gold else 0.0
    rec3 = 1.0 if any(r in gold for r in ranked[:3]) else 0.0
    mrr = 0.0
    for i, r in enumerate(ranked, 1):
        if r in gold:
            mrr = 1.0 / i
            break
    return top1, rec3, mrr


def score(submission, data=None):
    cases, catalog = data or load()
    gold = {c["id"]: c["gold_dataset_ids"] for c in cases["cases"]}
    pub = public_cases(cases)
    cat_public = catalog  # catalog is public by construction
    per, t1s, r3s, mrrs = [], [], [], []
    valid_ids = {d["id"] for d in catalog["datasets"]}
    for case in pub:
        ranked = submission.discover(case["question"], cat_public) or []
        ranked = [r for r in ranked if r in valid_ids]  # ignore hallucinated ids
        t1, r3, mrr = _metrics(ranked, gold[case["id"]])
        t1s.append(t1); r3s.append(r3); mrrs.append(mrr)
        per.append({"id": case["id"], "top1": t1, "recall@3": r3, "mrr": round(mrr, 3),
                    "predicted_top": ranked[0] if ranked else None, "gold": gold[case["id"]]})
    n = len(pub)
    return {"n": n,
            "top1_accuracy": sum(t1s) / n, "recall_at_3": sum(r3s) / n, "mrr": sum(mrrs) / n,
            "per_case": per}


def main():
    import importlib.util
    data = load()
    base = os.path.join(HERE, "baseline_discover.py")
    spec = importlib.util.spec_from_file_location("baseline_discover", base)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    res = score(mod, data)
    print(f"OBRI-AGENT-BENCH-DISCOVER (n={res['n']})")
    print(f"  keyword baseline: top1={res['top1_accuracy']:.3f}  recall@3={res['recall_at_3']:.3f}  MRR={res['mrr']:.3f}")
    miss = [p['id'] for p in res['per_case'] if p['top1'] == 0.0]
    print(f"  baseline top-1 misses ({len(miss)}): {miss}")
    print("  (A reasoning agent should beat this, especially on the close-distractor cases.)")


if __name__ == "__main__":
    main()
