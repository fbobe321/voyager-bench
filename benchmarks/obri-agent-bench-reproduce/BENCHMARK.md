# OBRI Agent Bench — Reproduce a Result from Pinned Inputs

**Family:** agent · **Status:** build-ready · **Compute:** CPU-only (~45–90 s/run)

## The task
Regenerate a pinned small CPU experiment's result and verify it matches the reference **within tolerance**, was
**generated during the run** (not a stale leftover), and carries valid **provenance**. This is the "Reproduce"
step of the agent journey and the backbone of trustworthy contribution.

## Pinned experiment
`EXP-REPRO-DEMO` — the OBRI public reproducible demo (synthetic OBRI-RC task: output-equivalence ≠
internal-equivalence). Pure numpy+scipy, **seed 0**, no data/GPU/network. Verified bit-identical across runs
(all T1/T0 value diffs 0.0). `pin.json` pins: command, seed, input file + **sha256**, dependency versions,
runtime budget (180 s), excluded fields (`elapsed_s`), and numeric tolerance (abs 1e-6). `reference.json` is the
frozen expected result (elapsed_s dropped).

> Evidence level: synthetic_validation. This reproduces an OBRI *platform* demo with known synthetic ground
> truth — it is NOT a reconstruction of any real brain, and makes no scientific claim beyond the demo's.

## What the verifier checks (5 gates)
1. **Input integrity** — pinned code exists and sha256 matches (catches *missing* / *altered* inputs).
2. **Value match** — produced numbers match `reference.json` within tolerance, excluded fields ignored
   (catches *out-of-tolerance*).
3. **Determinism** — two fresh runs agree with each other.
4. **Freshness** — the artifact's mtime ≥ run start, i.e. regenerated during the run (catches *stale output*).
5. **Provenance** — produced artifact carries the expected experiment id + benchmark_version.

The verifier runs the experiment twice in fresh temp dirs, backing up and restoring the in-place results file so
the repo stays clean.

## Rejected fixtures (negative cases the verifier must catch)
missing input · altered input (hash mismatch) · stale output (old mtime) · out-of-tolerance result
(`fixtures/produced_out_of_tol.json`). Positive fixture: `fixtures/produced_good.json`.

## Reproduce
`python benchmarks/obri-agent-bench-reproduce/verify.py` runs the full live reproduction (twice) and prints the
verdict. Pure checks (integrity, tolerance, staleness, provenance) run over fixtures with no execution. Live
re-run needs numpy/scipy (present in `.venv`); absent them the live step skips with a reason while the fixture
checks still run.

## Live result (this build)
`reproduction: PASS  determinism=True`; run 1 & run 2 both `match=True max_abs_diff=0.0e+00 fresh=True
provenance=True`; working tree clean after.

## Honest scope
Scientific reproduction here is demonstrated on an existing CPU experiment with a synthetic reference. Extending
the REPRODUCE track to a data-backed experiment is future work (gated on locally-present data); the verifier
itself is experiment-agnostic.
