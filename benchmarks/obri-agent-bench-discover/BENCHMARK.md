# OBRI Agent Bench — Discover the Right Dataset

**Family:** agent · **Status:** build-ready · **Compute:** CPU-only (retrieval + reasoning)

## The task
Given a research **need** stated by scientific purpose/design, return a ranked list of dataset ids from the
public `catalog.json` that satisfy it. This is the entry point of the agent research journey
(Find → Understand → Verify → Reproduce → Extend → Contribute) and directly supports OBRI's flagship milestone:
a blind agent discovering the right data for a question it was handed, unaided.

## Integrity (why this isn't just retrieval)
Questions are phrased by purpose/design with the datasets' uniquely-identifying vocabulary **stripped**, and
several cases have a **close distractor** in the catalog that shares surface words but differs on a design
property that decides the answer:
- optical imaging vs electrode recordings (DISC-1 vs DISC-2: DANDI:001676 / 001431)
- measured functional drive-strength vs anatomy-only connectivity (DISC-4 / DISC-5: SynPhys / MICRONS)
- an actively delivered cue vs resting activity (DISC-9: DANDI:000981 vs the spontaneous 000692)
- raw source recordings vs shipped fitted models (DISC-7 vs DISC-6: 000294 / confirm30)
- species / temperature companions (DISC-8, DISC-11)

A keyword-overlap baseline scores **top1 = 0.545, recall@3 = 0.909, MRR = 0.705** — it gets the easy half and
fails exactly the design-distinction cases. That is the headroom a reasoning agent must claim.

## Data
`catalog.json` — 14 real OBRI datasets (public DANDI/Allen/MICRONS/Zenodo facts; no internal infra), each with a
neutral description + modality/species/region. `cases.json` — 11 frozen needs with gold dataset id(s); the
`rationale` is hidden from submissions.

## Submission contract
Provide `discover(question, catalog) -> [dataset_id, ...]` (ranked best-first), seeing only the question + the
public catalog. `evaluate.py` scores top-1 accuracy, recall@3, and MRR against the frozen gold; hallucinated ids
not in the catalog are dropped.

## Reproduce
`python evaluate.py` scores the bundled keyword baseline deterministically (no network, no private infra).

## Honest scope
A capability probe for dataset discovery over OBRI's catalog, concentrated on the close-distractor cases that
require design reasoning. It does not certify discovery over arbitrary external corpora. The case + catalog sets
grow as the federated catalog grows.
