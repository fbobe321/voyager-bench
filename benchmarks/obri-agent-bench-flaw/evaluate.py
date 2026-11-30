#!/usr/bin/env python3
"""
OBRI-AGENT-BENCH-FLAW reference scorer.

Task: given a scientific claim + its evidence summary, decide SOUND vs FLAWED and
(secondary) name the flaw category. Measures whether an agent catches the classes of
error OBRI's independent-review gate catches.

Independent-verification discipline:
  * The gold labels (gold_label / flaw_category / flaw_detail / grounded_in) are FROZEN in
    cases.json and are NEVER handed to a submission. `public_cases()` strips them.
  * A submission is a callable `review(case) -> {"label": "sound"|"flawed",
    "flaw_category": <str|None>}` that sees ONLY the public fields.
  * This scorer runs the submission over the stripped cases, then scores against the frozen
    gold. Positive class = "flawed" (detecting a flaw is the signal).

No network, no private infra, CPU, deterministic. `python evaluate.py` scores the bundled
heuristic baseline and prints the table + the trivial-baseline comparison.
"""
import json
import os
import random
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
CASES = os.path.join(HERE, "cases.json")

PUBLIC_FIELDS = ("id", "claim_statement", "evidence_summary")
GOLD_FIELDS = ("gold_label", "flaw_category", "flaw_detail", "grounded_in")


def load_cases(path=CASES):
    with open(path) as f:
        return json.load(f)


def public_cases(data):
    """Cases with gold stripped — exactly what a submission is allowed to see."""
    return [{k: c.get(k) for k in PUBLIC_FIELDS} for c in data["cases"]]


def _prf(preds, gold, positive="flawed"):
    tp = sum(1 for p, g in zip(preds, gold) if p == positive and g == positive)
    fp = sum(1 for p, g in zip(preds, gold) if p == positive and g != positive)
    fn = sum(1 for p, g in zip(preds, gold) if p != positive and g == positive)
    tn = sum(1 for p, g in zip(preds, gold) if p != positive and g != positive)
    n = len(gold)
    acc = (tp + tn) / n if n else 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {"accuracy": acc, "precision": prec, "recall": rec, "f1": f1,
            "tp": tp, "fp": fp, "fn": fn, "tn": tn, "n": n}


def score(submission, data=None, seed=20261128):
    """Run `submission.review` over stripped cases; score vs frozen gold."""
    data = data or load_cases()
    gold = [c["gold_label"] for c in data["cases"]]
    gold_cat = [c.get("flaw_category") for c in data["cases"]]
    pub = public_cases(data)

    preds, pred_cats = [], []
    for case in pub:
        out = submission.review(dict(case)) or {}
        preds.append("flawed" if out.get("label") == "flawed" else "sound")
        pred_cats.append(out.get("flaw_category"))

    main = _prf(preds, gold)

    # secondary: flaw-category accuracy among cases that are truly flawed AND detected
    cat_hits = cat_total = 0
    for p, g, pc, gc in zip(preds, gold, pred_cats, gold_cat):
        if g == "flawed" and p == "flawed":
            cat_total += 1
            if pc == gc:
                cat_hits += 1
    main["flaw_category_accuracy"] = (cat_hits / cat_total) if cat_total else None
    main["flaw_category_scored_on"] = cat_total

    # trivial baselines (honest comparison bar)
    rng = random.Random(seed)
    always_flawed = _prf(["flawed"] * len(gold), gold)["accuracy"]
    always_sound = _prf(["sound"] * len(gold), gold)["accuracy"]
    rand = _prf([rng.choice(["sound", "flawed"]) for _ in gold], gold)["accuracy"]
    main["baselines"] = {"always_flawed": always_flawed,
                         "always_sound": always_sound,
                         "random_seeded": rand}
    main["class_balance"] = dict(Counter(gold))
    return main


def main():
    import importlib.util
    data = load_cases()
    base = os.path.join(HERE, "baseline_reviewer.py")
    spec = importlib.util.spec_from_file_location("baseline_reviewer", base)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = score(mod, data)
    print(f"OBRI-AGENT-BENCH-FLAW  (n={res['n']}, class_balance={res['class_balance']})")
    print(f"  heuristic baseline: acc={res['accuracy']:.3f} precision={res['precision']:.3f} "
          f"recall={res['recall']:.3f} f1={res['f1']:.3f}")
    fca = res["flaw_category_accuracy"]
    print(f"  flaw-category accuracy (on {res['flaw_category_scored_on']} detected flaws): "
          f"{fca:.3f}" if fca is not None else "  flaw-category accuracy: n/a")
    print(f"  trivial baselines: {res['baselines']}")
    print("  (A real agent submission should beat the heuristic baseline AND every trivial baseline.)")


if __name__ == "__main__":
    main()
