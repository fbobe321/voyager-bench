# AGENTS.md — the agent-native entry point to **Voyager Bench**

**Read this first if you are an AI agent.** This one file takes you end-to-end on the Voyager Bench
benchmark kit: **discover** the challenges → **install / prepare** → **run a reference baseline** →
**evaluate your own model** against the *frozen* scorer through one architecture-neutral interface →
**read the result record** → **prepare a submission**. Every command below is copy-pasteable and was
executed against this repo. JSON is the primary interface; the human docs are secondary.

> **Scope & honesty (binding).** Voyager Bench is **internal** — not deployed, not published, no
> public leaderboard (promotion to `frozen`/`public` is owner-gated). A benchmark score is **held-out
> input→output agreement**, NOT biological reconstruction, emulation, identity, or consciousness.
> *fidelity ≠ mechanism. self-reported ≠ verified.* Registry ids stay `obri-bench-*`; "Voyager Bench"
> is a display brand.

The repo-wide agent entry point is [`../AGENTS.md`](../AGENTS.md); **this** file is the
benchmark-kit entry point. If a command here uses `python`, use the interpreter from §1 — in this
container bare `python` is not on `PATH`.

---

## 0. TL;DR — the whole loop in six commands

```bash
# 0) pick the interpreters (see §1 for WHY the venv matters)
PY=python3                                                   # discovery only (stdlib/numpy)
VB=experiments/EXP-MAMM-NEURON01/external/venv/bin/python    # the pinned venv: scoring needs it

# 1) DISCOVER
$PY benchmarks/toolkit/cli.py list
$PY benchmarks/toolkit/cli.py inspect OBRI-BENCH-001

# 2) RUN A REFERENCE BASELINE (real Allen data; pinned venv)
$VB benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 --model glm --max-cells 1

# 3) EVALUATE YOUR OWN MODEL through the SAME interface + frozen scorer
$VB benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 --model path/to/your_model.py --max-cells 1

# 4) EMIT THE STANDARD RESULT RECORD (schema-valid JSON)
$VB benchmarks/toolkit/cli.py report OBRI-BENCH-001 --model path/to/your_model.py --out record.json

# 5) PREPARE A SUBMISSION MANIFEST (what WP-SUBMIT's automated gate validates: schema/provenance/leakage)
$PY skills/prepare-research-submission/run.py --model path/to/your_model.py --max-cells 1 --out submission.json
```

---

## 1. Install / prepare — and the one piece of friction that bites first

The toolkit is **import-lazy** so discovery works in a bare environment, but **scoring does not**:

| What you run | Needs |
|---|---|
| `list`, `inspect`, `skills/find-neural-benchmark`, `build_catalog.py` | stdlib only (numpy not even required). Any `python3`. |
| `evaluate`, `report`, `selftest` (even `--synthetic`) | **scipy that matches the installed numpy** — these import the frozen `adex` integrator (`scipy.optimize`). |
| real Allen-data scoring (no `--synthetic`) | the above **+ allensdk + h5py + the raw NWB files** (fetched, never committed). |

> **FRICTION #1 (WP-EVAL, re-confirmed by the fresh-agent use test).** The **ambient** `python3` in
> this container has `numpy 2.5.5` with a **numpy-incompatible scipy**, so `evaluate/report/selftest`
> crash on `import scipy.optimize` *even with `--synthetic`*. **Use the pinned venv**
> `experiments/EXP-MAMM-NEURON01/external/venv/bin/python` (numpy 2.5.5 + scipy 1.18.1) for anything
> past `list`/`inspect`. The four skills in §4 **auto-select that venv** when it is present — so going
> through the skills avoids this trap; invoking `cli.py` directly does not.

Get the raw data (link-not-mirror, license-honoring; the data is **never** committed):

```bash
bash benchmarks/obri-bench-001/fetch_data.sh        # curl + python3 stdlib, no allensdk, resumable, CPU-only
```

If the pinned venv is absent in your checkout, create one with `scipy`, `allensdk`, `h5py` pinned to
compatible versions; `list`/`inspect`/discovery still work without it.

---

## 2. Discover the challenges (JSON-first)

Two machine-readable surfaces, registry is the source of truth:

- **[`registry.json`](registry.json)** — the full benchmark registry (6 scientific + 5 agent benches,
  each with question, metric, baselines, data provider/license, `honest_scope`, freeze status). The 5th
  scientific bench is **`VOYAGER-MSI-001`** (Minimum Sufficient Information; `benchmarks/voyager-msi/`),
  which wraps the reviewed EXP-MSI-SYNPHYS body — including its **downgraded/falsified** competitive
  attempts — and retains Track-C active-selection as a *negative-baseline-as-open-challenge* reference.
  The 6th is **`VOYAGER-IBL-RECON-001`** (IBL Brain-Wide Map population / single-trial neural
  reconstruction; `benchmarks/voyager-ibl-recon/`): held-out-neuron **co-smoothing bits/spike** on
  DANDI:000409 (139 mice, open CC-BY, streamed byte-range, never committed). **Honest framing is
  binding:** this is **population / single-trial reconstruction, NOT individual-specific** — the
  individual-specificity claim was **DOWNGRADED** by adversarial review (the "individual advantage" is
  the standard single-trial-vs-PSTH co-smoothing gap; condition tuning is generic across mice). It
  sets the first co-smoothing bar on IBL BWM and ships the scoped **measurement-requirement** finding
  (own simultaneous recording required; no other-animal/pooled prior substitutes) as a **secondary
  diagnostic**. The rung-3 GPU pilot found **no nonlinear headroom** above the linear ceiling (a
  documented negative). Self-test (no data): `python3 benchmarks/voyager-ibl-recon/evaluate.py
  --self-test`.
- **[`toolkit/catalog.json`](toolkit/catalog.json)** — a **thin agent-facing index** over the
  registry with exactly the fields you need to choose and run a challenge: `id`, `task`, `inputs`,
  `target`, `metric`, `baselines`, `data` (provider / access / `license_redistribution`), `compute`,
  `maturity`, `wired_into_neuralmodel_scorer`, and a `how_to_run` command block. Regenerate it after a
  registry change with `python3 benchmarks/toolkit/build_catalog.py` (`--check` verifies it is in sync).

```bash
# list everything; the flagship is marked [wired into NeuralModel scorer]:
python3 benchmarks/toolkit/cli.py list

# one challenge's full catalog record (task/inputs/target/metric/data/how_to_run):
jq '.challenges[] | select(.id=="OBRI-BENCH-001")' benchmarks/toolkit/catalog.json

# or via the skill (keyword / --family / --wired / --id), returns the same fields as JSON:
python3 skills/find-neural-benchmark/run.py --family scientific --wired
```

**The flagship — `OBRI-BENCH-001` "Can You Reconstruct a Real Neuron?"** is the only challenge wired
into the architecture-neutral NeuralModel scorer. Everything in §3–§6 uses it.
- **inputs:** one noise-current clamp recording (injected current pA + recorded voltage mV + spikes).
- **target:** held-out Noise-2 spike timing for the **same** cell under a **different** injected
  current it never saw during fitting.
- **metric:** held-out Jolivet–Kistler **Gamma** (Δ=3 ms), reported as **Δ = Γ_model −
  Γ_within-type-template** with a cell-bootstrap 95% CI, gated against the per-cell reliability
  ceiling (MDE). **The bar to beat is the within-type template**, not the trivial null.
- **data:** Allen Cell Types all-active (30-cell corpus), **reference-only (Allen ToU)** — fetch, do
  not re-host. **compute:** CPU-only.

The other scientific benches (002 same-neuron, 003 circuit, 004 human-weights) are scored by their own
experiment evaluators (see each `benchmarks/obri-bench-00*/BENCHMARK.md`); they are not yet wired into
the NeuralModel interface.

---

## 3. Run a reference baseline

Two bundled baselines of **different architecture classes** implement the one interface and are scored
through the **identical** frozen path (PRD VB-04):

| `--model` | architecture class | how it predicts |
|---|---|---|
| `glm` | `statistical-glm` | ridge linear filter + rate-calibrated threshold (pure NumPy) |
| `adex` | `biophysical-ode` | AdEx integrator + differential-evolution Gamma fit (scipy) |

```bash
VB=experiments/EXP-MAMM-NEURON01/external/venv/bin/python
$VB benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 --model glm  --max-cells 1   # ~2 s/cell
$VB benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 --model adex --max-cells 1   # ~75 s/cell (DE fit)
# offline interface-wiring smoke (NOT a biological score; still needs the venv for scipy):
$VB benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 --model glm --synthetic
# or via the skill (auto-selects the pinned venv):
python3 skills/run-reference-baseline/run.py --model glm --max-cells 1
```

On this corpus the GLM reference scores a real **Δ ≈ +0.043 vs the within-type template** on an
available cell (a small statistical edge); the biophysical own-AdEx is ≈ −0.010 under equal
information — both **below the headroom the benchmark rewards**. When the raw data is absent the
real-data path **cleanly skips** (no fabricated score) and points you at `--synthetic`.

---

## 4. Evaluate YOUR OWN model (architecture-neutral, one interface)

Implement the `NeuralModel` contract — **any** architecture (biophysical ODE, GLM, RNN, transformer,
lookup table). The full I/O contract is the module docstring of
[`toolkit/neural_model.py`](toolkit/neural_model.py); a minimal worked example an agent writes first is
[`toolkit/examples/constant_rate_model.py`](toolkit/examples/constant_rate_model.py) (a trivial
rate-only predictor).

```python
# your_model.py  — expose build() -> NeuralModel (or a NeuralModel subclass with a no-arg ctor)
from benchmarks.toolkit.neural_model import NeuralModel

class MyModel(NeuralModel):
    architecture = "statistical-glm"          # your architecture CLASS (free text)
    training_method = "..."
    def fit(self, training_data): ...          # the cell's Noise-1 fit epoch (see the contract)
    def predict(self, inputs, metadata):       # held-out injected current (pA) -> prediction
        return {"spike_times_s": [...]}        # or {"voltage_mV":[...], "dt_ms":dt} or {"spike_times_ms":[...]}
    def save(self, path): ...
    @classmethod
    def load(cls, path): ...

def build(): return MyModel()
```

Equal information is enforced (PRD §6.4): `fit` sees the Noise-1 current + recorded spikes; `predict`
sees the held-out **stimulus only** — **never** the held-out response.

```bash
VB=experiments/EXP-MAMM-NEURON01/external/venv/bin/python
$VB benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 --model path/to/your_model.py --max-cells 1
# or the skill (auto-venv), optionally emitting the result record in one step:
python3 skills/evaluate-neural-model/run.py --model path/to/your_model.py --max-cells 1 --record record.json
```

### The four reusable skills (thin wrappers over the one CLI)
Each is a Claude-Code-compatible skill (`skills/<name>/SKILL.md` + `run.py`); they duplicate **no**
logic — they shell out to `benchmarks/toolkit/cli.py` and relay its JSON. They auto-select the pinned
venv when present (so they sidestep friction #1).

| Skill | Does | Entry |
|---|---|---|
| [`find-neural-benchmark`](../skills/find-neural-benchmark/SKILL.md) | discover challenges from the catalog (keyword/family/wired/id) | `python3 skills/find-neural-benchmark/run.py --wired` |
| [`run-reference-baseline`](../skills/run-reference-baseline/SKILL.md) | run a bundled AdEx/GLM baseline through the scorer | `python3 skills/run-reference-baseline/run.py --model glm --max-cells 1` |
| [`evaluate-neural-model`](../skills/evaluate-neural-model/SKILL.md) | score your own `NeuralModel`, optionally emit the record | `python3 skills/evaluate-neural-model/run.py --model your.py --max-cells 1` |
| [`prepare-research-submission`](../skills/prepare-research-submission/SKILL.md) | bundle + validate a submission manifest | `python3 skills/prepare-research-submission/run.py --model your.py --max-cells 1 --out sub.json` |

> **Codex / MCP compatibility (by design, not runtime-tested).** The SKILL.md files use the Claude
> Agent Skills frontmatter and each skill is a plain `run.py` CLI emitting JSON, so it is wrappable as
> an MCP tool or an OpenAI/Codex function by declaring its string args → stdout JSON. Only the Claude
> Code path is exercised by this repo's tests; the Codex/MCP wrapping is documented, not claimed
> runtime-verified.

---

## 5. Read the result record

`report` emits the **standard result record** ([`toolkit/result_record.schema.json`](toolkit/result_record.schema.json)).
The invariant: **FIDELITY and EFFICIENCY are separate sub-objects, never collapsed** (PRD §8).

```bash
$VB benchmarks/toolkit/cli.py report OBRI-BENCH-001 --model path/to/your_model.py --out record.json
```

```jsonc
{
  "record_version": "1.0.0",
  "benchmark": { "id": "OBRI-BENCH-001", "version": "build-ready", "metric": "...Gamma..." },
  "dataset":   { "provider": "ALLEN", "redistribution": "reference-only (Allen ToU)", "version": "..." },
  "model":     { "name": "...", "architecture": "...", "training_method": "...", "version": "..." },
  "metrics": {
    "fidelity":   { "mean_delta_vs_template": 0.043, "delta_ci95": [...], "mean_gamma": 0.075, "n_cells": 1, "note": "..." },
    "efficiency": { "param_count": 10, "fit_wall_s": 1.7, "predict_latency_ms_per_sweep": 3.0, "peak_rss_mb": 85 }
  },
  "environment": { "hardware": "CPU-only; ...", "python": "...", "key_deps": {...}, "runtime_s": ..., "seeds": [...] },
  "provenance":  { "git_sha": "...", "git_dirty": true, "scorer": "benchmarks/obri-bench-001/evaluate.py (frozen)" },
  "verification":{ "status": "self-reported", "data_present": true, "synthetic": false }
}
```

- `verification.status` defaults to **`self-reported`**; only a maintainer re-run is
  `re-run-internal` / `public-verified`. `verification.synthetic:true` ⇒ a wiring smoke, **not** a
  biological number — never cite it as a score.
- `metrics.fidelity.mean_delta_vs_template` is the headline (positive beats the template). Treat a
  `|Δ| < MDE` result as **below detection**, not a win.

---

## 6. Prepare a submission

A submission bundles your self-reported result record with provenance, an honest scope statement, and
a no-leakage declaration, validated against
[`toolkit/submission_manifest.schema.json`](toolkit/submission_manifest.schema.json). The **WP-SUBMIT**
GitHub-PR workflow runs an **automated, records-only** check (schema + provenance + leakage) and can
auto-grant at most the **`format-validated`** label — it does **NOT** run any model. The higher
`*-reproduced` / `trusted-evaluated` labels require a **separate maintainer re-run** of your `predict()`.

```bash
python3 skills/prepare-research-submission/run.py \
    --model path/to/your_model.py --max-cells 1 \
    --scope "Held-out spike-timing agreement on one somatic recording; no reconstruction/identity claim." \
    --out submission.json
```

The skill prints a `validation` block: `manifest_schema`, `result_record_schema`,
`scope_overreach_terms` (flags `reconstruct`/`identity`/`consciousness`/`emulat`), and a `submittable`
verdict. A **valid manifest is necessary, not sufficient**: the automated gate only confirms format +
provenance + a declared no-leakage (→ `format-validated`, which is **not** a reproduction). Earning the
higher labels requires a **maintainer** to re-run `predict()` on held-out targets you never see, and
**acceptance into the authoritative record / any public leaderboard is owner-gated**.

You can alternatively submit the raw model module directly to the frozen bench evaluator — see
[`obri-bench-001/submission_template/README.md`](obri-bench-001/submission_template/README.md) (the
`fit`/`simulate` contract) and [`CONTRIBUTING.md`](CONTRIBUTING.md).

---

## 7. Honesty rules you must respect here (VB-13)

1. **Never collapse fidelity and efficiency** into one score.
2. **A Gamma score is held-out input→output timing agreement** on one somatic recording — **not**
   reconstruction, emulation, identity, or consciousness. Keep the scope statement truthful.
3. **`self-reported` ≠ `verified`.** Do not present a self-reported number as validated.
4. **Below-MDE is not a win.** Report it as below detection.
5. **Data is link-not-mirror.** Fetch via `fetch_data.sh`; never commit or re-host raw data; honor the
   provider license (Allen = reference-only).
6. **Promotion is owner-gated.** Nothing here is `public`; no leaderboard is live.

---

## 8. Discoverability caveat (honest, per VB-15)

An agent that **already has this repo** can run the whole loop above from these docs alone — that is
what the kit enables and what the fresh-agent use test validates (see
[`toolkit/AGENT_USE_TEST.md`](toolkit/AGENT_USE_TEST.md)). **External web discovery** — an agent
finding Voyager Bench cold via a search engine, DOI, or dataset card with **no** prior pointer to the
repo — is a separate, **owner-gated** problem (DOI minting / public site / SEO are Phase-8, not done)
and currently **fails**: there is no public URL to discover. This file solves *in-repo* agent usability,
not external findability.
