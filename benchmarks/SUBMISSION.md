# Submitting to Voyager Bench — the GitHub-PR flow (WP-SUBMIT)

This file documents the **end-to-end submission flow** for Voyager Bench scientific
benchmarks: how you package a result, how it is validated, what verification label it earns,
and the security posture for untrusted submissions. It complements
[`AGENTS.md`](AGENTS.md) (the agent-native run loop) and [`CONTRIBUTING.md`](CONTRIBUTING.md)
(the two contribution doors).

> **Internal / owner-gated.** Voyager Bench is not deployed and there is **no live public
> leaderboard**. The GitHub Action that runs this validation
> ([`.github/workflows/voyager-bench-submit.yml`](../.github/workflows/voyager-bench-submit.yml))
> is **written but DISABLED by default** — enabling it is Phase-8 / owner-gated. Registry ids
> stay `obri-bench-*`; "Voyager Bench" is a display brand.

---

## 1. What a submission is

A submission is a small **manifest JSON** that bundles:

- the **benchmark id** (e.g. `OBRI-BENCH-001`) and your **model entry point**;
- the **standard result record** your run emitted
  ([`toolkit/result_record.schema.json`](toolkit/result_record.schema.json)) — embedded in
  full, or provided alongside;
- an honest **scope statement** (what the metric measures and does NOT claim);
- an explicit **leakage declaration** (`held_out_targets_read: false`).

It is schema-defined by
[`toolkit/submission_manifest.schema.json`](toolkit/submission_manifest.schema.json). A PR
carries these **records (numbers + provenance)** — **not** model code that the platform
executes. Two real examples live in [`submissions/`](submissions/): the WP-EVAL **GLM**
baseline and the external **ConstantRateModel** null (both genuine self-reported numbers from
the fresh-agent use test; neither is invented).

## 2. The flow

```
 you → fit on the public FIT split only (fetch data yourself; link-not-mirror)
     → evaluate through the one architecture-neutral interface + FROZEN scorer
     → emit the standard result record (report ...)
     → assemble a submission manifest (prepare-research-submission)
     → open a PR adding benchmarks/submissions/SUB-<model>-<date>.json
     → the validator runs (schema + provenance + leakage) → label: format-validated
     → gen_leaderboard.py refreshes the static site leaderboard block
     → (maintainer, separate step) re-run predict() on held-out → higher labels
```

Prepare and validate locally before opening a PR:

```bash
# emit the record + manifest (see AGENTS.md §4–6 for the venv note)
python3 skills/prepare-research-submission/run.py --model your_model.py --max-cells 1 \
    --scope "Held-out spike-timing agreement on one somatic recording; no reconstruction/identity claim." \
    --out benchmarks/submissions/SUB-yourmodel-YYYYMMDD.json

# run the SAME validator the CI runs:
python3 benchmarks/toolkit/validate_submission.py benchmarks/submissions/SUB-yourmodel-YYYYMMDD.json
```

The validator (`benchmarks/toolkit/validate_submission.py`) checks, and **fails safely**
(clear reasons, never a crash, never a fabricated pass — VB-07):

1. **Schema** — manifest valid against the manifest schema; the result record valid against
   the result-record schema (FIDELITY ⊥ EFFICIENCY preserved).
2. **Provenance** — `git_sha` present; toolkit + frozen scorer recorded; `benchmark_id` is in
   the frozen `registry.json` and the `dataset.provider` matches the registry.
3. **Leakage gate** — `leakage_declaration.held_out_targets_read == false` (your model only
   ever receives the held-out **stimulus**, never the held-out response; equal-information,
   PRD §6.4).

Then regenerate the static leaderboard block (and the `records.js` file:// bundle):

```bash
python3 benchmarks/toolkit/gen_leaderboard.py          # refresh
python3 benchmarks/toolkit/gen_leaderboard.py --check   # verify in sync (what CI checks)
```

It reads **only valid** submissions, copies their scores **verbatim**, labels each row, and
**preserves the curated reference ladder** (own-AdEx, toolkit baselines, the within-type
**bar**, the floors) in a separate `rows` block — community submissions never masquerade as
reference baselines.

## 3. The verification-label ladder (PRD §13.3)

A label states **how far a number has been checked**, not how good it is. Scores are never
merged into a single rank, and a label is never inflated.

| Label | Who grants it | What it means |
|---|---|---|
| `self-reported` | author (default) | Your own numbers. No one else has checked them. |
| `format-validated` | **this validator (auto)** | Passed the automated **schema + provenance + leakage** checks above. **NOT a reproduction of the science** — the numbers have not been re-run. |
| `community-reproduced` | maintainer-recorded | Another contributor re-ran your `predict()` on the held-out targets and matched. |
| `independently-reproduced` | maintainer | A maintainer re-ran it on a **trusted runner** with the fetched data and matched. |
| `trusted-evaluated` | maintainer | Run end-to-end on the maintainer's trusted evaluation harness (highest). |

The validator **only ever auto-grants up to `format-validated`**. The three higher labels are
**maintainer actions** that require re-running the model on held-out data — they are
documented here and **never granted automatically** by the PR workflow.

## 4. Security posture for untrusted submissions (PRD §13.4)

Submissions are treated as **untrusted**. The PR workflow
([`.github/workflows/voyager-bench-submit.yml`](../.github/workflows/voyager-bench-submit.yml)):

- validates **records (numbers + provenance) only** — it parses/validates JSON and **imports
  no contributed model code**; nothing from the PR is executed with privileges;
- runs on a **restricted GitHub-hosted runner** (`ubuntu-latest`, never self-hosted/privileged);
- has **`permissions: contents: read`** and **no secrets** exposed to the job; **no private
  network / internal infra** is reachable;
- is **disabled by default** (`if: vars.VOYAGER_BENCH_SUBMIT_ENABLED == 'true'`, a variable an
  owner must set) — enabling / publishing is Phase-8 / gate-D owner-gated.

Earning the higher **`*-reproduced` / `trusted-evaluated`** labels means **re-running a
submission's model**, which is a **separate maintainer / trusted-runner action** — never this
PR-triggered job, and never on protected machines.

## 5. Honesty rules (VB-13)

Never collapse fidelity and efficiency; a Gamma score is held-out input→output timing
agreement on one somatic recording — **not** reconstruction, emulation, identity, or
consciousness; `self-reported ≠ verified`; below-MDE is not a win; data is link-not-mirror;
promotion to any public leaderboard is owner-gated.
