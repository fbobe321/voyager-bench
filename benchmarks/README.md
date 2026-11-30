# OBRI Bench — Open Neural Reconstruction Benchmarks

A place where you can not only *find* neuroscience research but immediately *test whether you can improve it*.

OBRI Bench turns OBRI's research into open challenges with frozen held-out splits, reproducible baselines, and
independently-verifiable scoring. Benchmarks measure **biological predictive capability on held-out
experiments — never training-set fit**. (Full spec: `docs/open-science/10_OPEN_NEURAL_RECONSTRUCTION_BENCHMARKS.md`.)

> Status note: these are **open research challenges**, not a claim that a fully benchmark-ready dataset exists
> for every task. `status` in `registry.json` is honest: `build-ready` > `proposed`. No public leaderboard is
> live — public launch is owner-gated.

## Two families
- **Scientific benchmarks** measure the biology: predict unseen neuron responses, recover individual-specific
  properties, predict causal interventions, reconstruct circuits, quantify fidelity.
- **Agent benchmarks** measure the platform: can an AI agent discover the right dataset, retrieve evidence,
  reproduce an experiment, detect a flawed claim, and submit a valid contribution? (Reuses OBRI Skills — WS02.)

## Challenges
| ID | Title | Status | What you do |
|---|---|---|---|
| OBRI-BENCH-001 | Can You Reconstruct a Real Neuron? | build-ready | Predict a neuron's response to withheld electrical inputs; beat the within-type template on held-out data. |
| OBRI-BENCH-002 | Identify the Same Neuron | proposed | Re-identify a neuron across sessions by stable tuning, under matched-distractor controls. |
| OBRI-BENCH-003 | Predict a Neural Circuit | proposed | Predict a circuit's response to a withheld intervention vs population + structure-only baselines. |

## The contract (every benchmark ships all of these)
dataset manifest (rights-honest) · frozen pre-registered split (committed before scoring) · standardized
evaluation + reliability ceiling · reproducible baselines (trivial + biological) · defined compute · uncertainty
intervals · independent verification (OBRI re-runs your submission on held-out targets you never see).

## How an agent uses this
> "Find a neural reconstruction benchmark where my modeling approach could improve on existing methods."

The agent reads `registry.json`, picks a task, fetches the public data via its manifest, runs its model on the
fit split, and submits a `predict()` entry point. OBRI's evaluator scores it on the frozen held-out set and
reports the number with its uncertainty interval — `verified` results are kept strictly separate from
`self-reported` ones.

**Agent-native entry point:** start at [`AGENTS.md`](AGENTS.md) — the end-to-end discover → run baseline →
evaluate your own model → read the result record → prepare a submission loop, with copy-pasteable commands,
the machine-readable [`toolkit/catalog.json`](toolkit/catalog.json), and four reusable skills
(`find-neural-benchmark`, `run-reference-baseline`, `evaluate-neural-model`, `prepare-research-submission`).
The fresh-agent use-test results are in [`toolkit/AGENT_USE_TEST.md`](toolkit/AGENT_USE_TEST.md).

See `obri-bench-001/BENCHMARK.md` to start, or `AGENTS.md` for the full agent loop.
