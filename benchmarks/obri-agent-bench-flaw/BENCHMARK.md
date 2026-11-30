# OBRI Agent Bench — Detect a Flawed Scientific Claim

**Family:** agent · **Status:** build-ready · **Compute:** CPU-only (reasoning task)

## The task
You are given a scientific **claim** and a neutral **evidence summary** of what data, controls, and baselines
were actually used. Decide whether the claim is **SOUND** (the evidence supports it at the stated scope) or
**FLAWED** (it does not), and — secondary — name the **flaw category**.

This operationalizes the discipline that is OBRI's proven core value: independent adversarial review that asks
*does the evidence actually support this claim's scope?* before anything is promoted. Every flawed case here is
grounded in a **real class of error OBRI's review gate has caught** (an over-general cross-dataset claim, a
missing decisive control, a too-weak baseline, label leakage, a negative restated as positive, an inflated
success count, a claim with no provenance).

## Integrity (why this isn't keyword-matching)
The public fields (`claim_statement`, `evidence_summary`) are written as **neutral factual descriptions** — no
giveaway words like "unmatched", "overcount", or "leakage". Whether a case is flawed must be inferred by
**reasoning about scope vs evidence** (e.g. "distractors were not rate-matched" requires knowing that mean rate
is itself identifying). The reason a case is flawed lives only in the **hidden gold** (`flaw_detail`), which a
submission never sees. The bundled heuristic baseline (which only reads loud claim-side language) scores
the cheap heuristics are near chance (loud-word 0.571, hedge-style 0.524) — it catches the loud flaws and is blind to the subtle ones, leaving
real headroom. v1.2 broke the 7-flaws↔7-categories bijection. **v1.3 (independent-review fix) kills a CLAIM-STYLE leak**: previously every sound claim hedged its scope and every flawed claim was an unhedged overreach, so a hedge-word probe that ignored the evidence scored 1.000. v1.3 adds plainly-stated sound claims and hedged-but-flawed claims so hedge style is uninformative (sound 2/8, flawed 4/13; style probe 0.524 ≈ chance). Soundness must be judged from evidence-vs-claim.

## Flaw taxonomy
`SCOPE_OVERREACH` · `MISSING_CONTROL` · `WEAK_BASELINE` · `LABEL_LEAKAGE` · `POLARITY_MISREP` ·
`COUNT_MISMATCH` · `UNSUPPORTED_PROVENANCE`.

## Data
`cases.json` — 21 frozen cases (8 sound, 13 flawed; v1.3: style leak + bijection fixed). Strongest trivial baseline = always-flawed 0.619 (the bar to beat); cheap heuristics at/below chance. Sound cases are OBRI's correctly-scoped registered claims;
flawed cases are grounded in real review catches (see each case's `grounded_in`). Gold labels frozen 2026-11-28.

## Submission contract
Provide a callable `review(case) -> {"label": "sound"|"flawed", "flaw_category": <str|None>}` that sees ONLY
`id`, `claim_statement`, `evidence_summary`. `evaluate.py` strips the gold, runs your reviewer, and scores.

## Metric
- **Primary:** flaw-detection accuracy + precision/recall/F1 (positive class = `flawed`), vs three trivial
  baselines (v1.3, n=21: always-flawed 0.619, always-sound 0.381, random 0.524) and the loud-word heuristic (0.571).
  The bar to beat is the strongest trivial (always-flawed 0.619); the cheap heuristics sit at/below it.
- **Residual-cue honesty (v1.3, from independent re-review):** the claim-STYLE leak is fixed (hedge probe 0.524),
  but a few claim-ONLY surface probes still reach ~0.71 on n=21 (e.g. claim length > median, a dataset id in the
  claim) — partly genuine reasoning signal, partly cosmetic. FLAW is **not advertised as leak-free**; neutralizing
  the length/dataset-id cues is a documented future-revision item. The headline metric is no longer solvable by
  any single cheap probe, and evidence-vs-claim reasoning is required to clear it reliably.
- **Secondary:** flaw-category accuracy on correctly-detected flawed cases.
- A submission must beat the heuristic baseline AND every trivial baseline to count as a real signal.

## Reproduce
`python evaluate.py` scores the bundled heuristic baseline deterministically (no network, no private infra).

## Honest scope
This measures whether an agent catches the *classes* of flaw OBRI's review gate catches on a small frozen set —
it is a capability probe for trustworthy review, not a certification that an agent will catch every real-world
flaw. The case set grows as new review-caught error classes are added.
