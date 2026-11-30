# Voyager Bench — fresh-agent USE TEST (VB-09, Component F / Phase 5)

**What this is.** The key validation for WP-AGENT: acting as an **unfamiliar agent relying only on
the docs** (`benchmarks/AGENTS.md` + the toolkit READMEs — *not* insider knowledge), run the whole
in-repo loop (discover → run baseline → implement an external model → evaluate → emit record →
prepare submission) and record **PASS / friction per step**, measuring **failure as well as success**.

**Honesty (VB-15).** This does **not** re-run the full blind EXTERNAL web-discovery test — that was
already answered **FAIL** (external findability is owner-gated: no public URL/DOI/SEO; Phase-8). This
report covers only the **in-repo agent-USE path** that WP-EVAL now enables. No
consciousness/identity/complete-reconstruction claims (VB-13). All numbers below are real output from
this container; the raw Allen data is present here, so the biological scores are genuine (not
fabricated). Where data is absent, the pipeline cleanly skips.

**Environment.** Repo checkout; `python` is NOT on `PATH` (used `python3`); ambient `python3` =
numpy 2.5.5 with a numpy-incompatible scipy; pinned venv
`experiments/EXP-MAMM-NEURON01/external/venv/bin/python` = numpy 2.5.5 + scipy 1.18.1 + allensdk.

---

## Step-by-step result

| # | Step | Verdict | Evidence |
|---|---|---|---|
| 1 | Discover the flagship in-repo | **PASS** | `cli.py list` marks `OBRI-BENCH-001 [wired into NeuralModel scorer]`; `find-neural-benchmark --wired` returns exactly it |
| 2 | Run a reference baseline through the toolkit | **PASS** (real data) | GLM: Δ=+0.0426 vs template, Γ=0.0746, cell 314642645; synthetic smoke also runs (flagged, non-biological) |
| 3 | Implement a trivial EXTERNAL `NeuralModel` + evaluate via the SAME interface | **PASS** (real data) | `ConstantRateModel` (rate-only null): Δ=**−0.05** vs template — a correct NEGATIVE, below the template, as a rate-only null should be |
| 4 | Emit a standard result record (schema-valid) | **PASS** | `report ... --record` → `result_record.schema.json` **valid**; FIDELITY ⊥ EFFICIENCY preserved |
| 5 | Prepare a submission manifest (WP-SUBMIT precursor) | **PASS** | `prepare-research-submission` → `submission_manifest.schema.json` **valid**, `submittable:true`, leakage `held_out_targets_read:false` |

**The trivial external model genuinely scored through the one interface** on real biological data
(Step 3), proving architecture-neutrality end-to-end: a model written from *outside* the toolkit,
knowing only the documented `NeuralModel` contract, flows through the identical adapter + frozen
scorer as the bundled baselines.

### Exact commands run (reproducible)
```bash
PY=python3
VB=experiments/EXP-MAMM-NEURON01/external/venv/bin/python

# 1 discover
$PY benchmarks/toolkit/cli.py list
$PY skills/find-neural-benchmark/run.py --family scientific --wired

# 2 reference baseline (real Allen data)
$VB benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 --model glm --max-cells 1
# -> FIDELITY mean_delta_vs_template=0.0426, mean_gamma=0.0746, scored_cells=["314642645"]

# 3 external trivial model through the SAME interface
$VB benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 \
    --model benchmarks/toolkit/examples/constant_rate_model.py --max-cells 1
# -> FIDELITY mean_delta_vs_template=-0.05 (correct NEGATIVE for a rate-only null)

# 4 standard result record
$VB benchmarks/toolkit/cli.py report OBRI-BENCH-001 \
    --model benchmarks/toolkit/examples/constant_rate_model.py --max-cells 1 --out record.json
# -> schema validation: OK

# 5 submission manifest
$PY skills/prepare-research-submission/run.py \
    --model benchmarks/toolkit/examples/constant_rate_model.py --max-cells 1 --out submission.json
# -> manifest_schema OK, result_record_schema OK, submittable true
```

---

## Where an unfamiliar agent hits friction

1. **TOP friction — the scoring interpreter (WP-EVAL friction #1, re-confirmed).** The ambient
   `python3` has a scipy that is **incompatible with its numpy**, so `evaluate`/`report`/`selftest`
   crash on `import scipy.optimize` — **even with `--synthetic`** (the synthetic path still imports
   the frozen `adex` integrator). A fresh agent that copy-pastes `python benchmarks/toolkit/cli.py
   evaluate …` with the ambient interpreter fails immediately. *Mitigations shipped:* (a) `AGENTS.md`
   §1 states this up front with the exact venv path; (b) the four skills **auto-select the pinned
   venv** when present, so the skill path sidesteps it; (c) `list`/`inspect`/`find-neural-benchmark`
   are genuinely ambient-safe. *Residual:* if the pinned venv is absent from a checkout, the agent
   must build a numpy-compatible scipy/allensdk env itself — documented but unavoidable.

2. **`python` not on `PATH`.** Docs that say `python` need `python3` (or the venv). Noted in `AGENTS.md`.

3. **Real-data scoring is gated on fetched data + allensdk.** With data absent the pipeline *cleanly
   skips* (no fabricated score) and points at `--synthetic` / `fetch_data.sh` — good failure behavior,
   but an agent expecting a number must run `fetch_data.sh` first (Allen ToU: reference-only, ~minutes).

4. **AdEx cost.** The biophysical baseline is ~75 s/cell (differential evolution); without the
   `--max-cells` knob a full-corpus run looks hung. The knob is documented; a first-time agent may not
   reach for it.

5. **Default submission scope is the metric string.** `prepare-research-submission` defaults
   `scope_statement` to the benchmark metric when `--scope` is omitted. It is honest (no overreach) but
   generic — an agent should pass an explicit `--scope`. Documented in the skill.

---

## Honest discoverability caveat (VB-15)

The in-repo USE path **PASSES**: given the repo, the docs alone carry an unfamiliar agent through the
whole loop. **External web discovery remains a FAIL / owner-gated**: there is no public URL, DOI, or
dataset card to find Voyager Bench cold — DOI minting, a public site, and SEO are Phase-8 and not
done. WP-AGENT closes *in-repo usability*, not *external findability*; the two must not be conflated.
