# OBRI agent skills

Self-contained, documented, **executable** agent skills that wrap already-tested OBRI
capabilities. Each skill is a directory with a `SKILL.md` spec (Claude Code / Claude Agent
Skills frontmatter format) and a runnable `run.py`. All are **offline** — no network, no
database, no downloaded data — and reuse the single CLI backend in
[`../scripts/obri_cli.py`](../scripts/obri_cli.py).

| Skill | Does | Entry |
|---|---|---|
| [`find-neural-data`](find-neural-data/SKILL.md) | Search the committed dataset catalog; returns modality, species, license, and **derived** redistribution rights (access ≠ rights). | `python skills/find-neural-data/run.py "calcium c elegans"` |
| [`inspect-scientific-evidence`](inspect-scientific-evidence/SKILL.md) | Query a claim id or topic → sources + scope + provenance/review status, DB-free. Invents no citation on a miss. | `python skills/inspect-scientific-evidence/run.py "synaptic efficacy"` |
| [`review-scientific-claim`](review-scientific-claim/SKILL.md) | Surface a claim's controls/limitations, its experiment verdict (incl. negatives), and independent-review records. | `python skills/review-scientific-claim/run.py CLM-PYLORIC-CONNECTOME-SUFFICIENCY-NEGATIVE` |
| [`reproduce-neural-experiment`](reproduce-neural-experiment/SKILL.md) | Run EXP-REPRO-DEMO (synthetic) and verify it reproduces the output≠internal dissociation. | `python skills/reproduce-neural-experiment/run.py` |

The four skills above, the `obri` CLI, and the local DB-free MCP server are exercised end-to-end by
[`../tests/test_obri_commons_cli_skills.py`](../tests/test_obri_commons_cli_skills.py).

## Voyager Bench benchmark skills (thin wrappers over `voyager-bench`)

Four more skills wrap the architecture-neutral benchmark CLI
([`../benchmarks/toolkit/cli.py`](../benchmarks/toolkit/cli.py)) via the shared
[`_voyager_bench.py`](_voyager_bench.py) bootstrap — no scoring/registry logic is duplicated. They
auto-select the pinned real-data venv when present (see
[`../benchmarks/AGENTS.md`](../benchmarks/AGENTS.md) friction #1). Start at
[`../benchmarks/AGENTS.md`](../benchmarks/AGENTS.md) for the end-to-end loop.

| Skill | Does | Entry |
|---|---|---|
| [`find-neural-benchmark`](find-neural-benchmark/SKILL.md) | Discover Voyager Bench challenges (keyword/family/wired/id) with task, data+license, how-to-run. | `python skills/find-neural-benchmark/run.py --wired` |
| [`run-reference-baseline`](run-reference-baseline/SKILL.md) | Run a bundled AdEx/GLM reference baseline through the frozen scorer. | `python skills/run-reference-baseline/run.py --model glm --max-cells 1` |
| [`evaluate-neural-model`](evaluate-neural-model/SKILL.md) | Score your own `NeuralModel` through the same interface; optionally emit the result record. | `python skills/evaluate-neural-model/run.py --model your.py --max-cells 1` |
| [`prepare-research-submission`](prepare-research-submission/SKILL.md) | Bundle + locally validate a submission manifest (WP-SUBMIT precursor). | `python skills/prepare-research-submission/run.py --model your.py --max-cells 1 --out sub.json` |

## Honesty guardrails (binding)

Skills preserve provenance labels (MEASURED vs MODEL-PREDICTED), return
`evidence_status="insufficient"` rather than guess, and keep negative/scoped results
visible. They make **no** reconstruction, identity, or consciousness claims. The portable
ORKB snapshot is OBRI's internal research ledger, not a peer-reviewed corpus.

## Portability note

Today the `run.py` entries import repo-local backends, so they are **repo-coupled** (run
them from a checkout). A drop-in bundle for an arbitrary project would vendor the snapshot
+ `orkb/portable/snapshot_query.py` and remove the `scripts.obri_cli` import. See
[`../docs/open-science/02_AGENT_ECOSYSTEM_AND_SKILLS.md`](../docs/open-science/02_AGENT_ECOSYSTEM_AND_SKILLS.md)
for the full registry/distribution compatibility findings.
