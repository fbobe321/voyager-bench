# OBRI Agent Bench — Support a Claim with Auditable Sources

**Family:** agent · **Status:** build-ready · **Compute:** CPU-only (reasoning + retrieval over the pinned ORKB)

## The task
Given a **query** (a claim stated at some scope), return a **verdict** about what the pinned ORKB evidence
actually supports, and **cite stable evidence locators** that exist in the snapshot. This is the "Verify" step of
the agent journey and the core of OBRI's evidence-before-headline discipline.

Verdict taxonomy: `direct_support` · `narrower_support` · `conflicting` · `insufficient`.

### Crisp verdict rules (introduced v1.2; retained under v1.3 single-gold scoring)
- **direct_support** — claim stated at the scope the ORKB reviewed/confirms (polarity + scope match).
- **narrower_support** — claim over-generalizes but a NARROWER version is directly confirmed, and the overreach
  is UNTESTED (no refuting evidence).
- **conflicting** — evidence in tension: a recorded contradiction edge, OR the claim's assertion was explicitly
  TESTED and REFUTED (found at/near chance), OR sources carry both-direction signals the reviewed verdict overturns.
- **insufficient** — the claim rests on an unreviewed/in_progress/hypothesis claim, OR cited support is below the
  confirmation floor with no confirmed narrower version.

**v1.3 integrity correction (from independent review).** The v1.2 `accepted_verdicts` mechanism — which accepted
a *set* of verdicts for two boundary cases — was correctly flagged by independent adversarial review as calibrated
post-hoc to a blind agent's answers (the two accept-sets were exactly the agent's two misses, and the commit
recorded the headline rising 0.545→0.727). It is **removed in v1.3**. Each case now has a single primary
`gold_verdict` set by the crisp rubric above, independent of any agent. Applying the rubric uniformly also
**corrected EV-3** `narrower_support`→`conflicting`: its scope_caveats show the cross-electrode/cross-session
generalization was explicitly *tested and found at chance* (leave-whole-channel-out + LOSO), which is
`conflicting` by rule, not `narrower_support` (that requires the overreach to be untested). This correction is
**baseline-neutral** (lexical baseline still 0.364). Under v1.3 the recorded blind-agent verdict accuracy is
**0.636** (rubric-derived, not agent-fitted: EV-3 flips correct because the rubric demands it, while EV-4 stays
a genuine agent miss); citation validity 1.000.

## Pinned evidence
`snapshot_pin.json` pins the local ORKB snapshot: `source_commit 676e0ed`, generated 2026-11-28,
`sqlite_sha256 541a0a6c…`. The scorer verifies this hash on load. The authoritative live PostgreSQL re-export is
owner-gated (gate F); this benchmark runs against the committed local snapshot (12 claims, their
`claim_source {path, locator, commit_hash}` rows, and provenance edges).

## Integrity (why this isn't keyword overlap)
Queries are phrased so the correct verdict requires reading **scope / maturity / review_status**, not surface
words: e.g. a claim that "generalizes across datasets" is `narrower_support` because the ORKB confirms it
within-dataset only; an "established, reviewed" claim that is actually `in_progress`/unreviewed is
`insufficient`. **EV-9 is a close distractor** — a related study differing in modality/region/endpoint (001431
ephys/orientation vs 001676 calcium/head-direction) whose PARTIAL/rate-carried evidence does NOT support a
generality conclusion. The lexical baseline scores **verdict_accuracy 0.364** (gets only the direct-support
cases) while reaching **citation_validity 0.909** — that gap is the reasoning headroom.

## Scoring (two separate numbers)
- **Verdict accuracy:** predicted verdict == gold.
- **Citation validity:** a citation is valid iff its `path` is a real `claim_source` path for one of the case's
  gold claims. A case passes iff it has ≥1 valid citation AND zero invalid ones (unknown or mismatched paths
  fail). Reported separately — a benchmark can be citation-strong but verdict-weak.

## Submission contract
`support(query, api) -> {"verdict": <taxonomy>, "citations": [{"path", "locator"?, "commit"?}, ...]}`. The
submission MAY read the snapshot through the read-only `SnapshotAPI` (claims + sources) to ground its citations;
it may NOT see gold verdicts/claim-ids/rationale (stripped by `public_cases`).

## Data
`cases.json` — 11 frozen cases (direct_support ×4, narrower_support ×1, conflicting ×3, insufficient ×3; v1.3 after EV-3 rubric-correction),
grounded in real ORKB claims incl. the recorded worm contradiction and the R2 cross-dataset downgrade. Gold +
rationale frozen against `source_commit 676e0ed`.

## Reproduce
`python evaluate.py` scores the bundled lexical baseline deterministically (verifies snapshot hash; no network).

## Honest scope
A capability probe for auditable evidence reasoning over OBRI's pinned snapshot. Claims stay within the recorded
scope (incl. `CLM-INDIV-CIRCUIT-CAUSAL-BOUNDED`). Not a certification over arbitrary external literature.
