# Contributing to Voyager Bench / OBRI Bench

This file is the **contribution template** for external researchers and agents. There are two
distinct things you can contribute, and they go through different doors:

1. **A submission** — you have a model/method and want it scored on an *existing* benchmark's
   frozen held-out split.
2. **A new benchmark case or challenge** — you want to *propose* a new held-out biological
   prediction task (or a new case for an existing agent benchmark).

Registry ids are preserved verbatim (`obri-bench-*` / `obri-agent-bench-*`); the Voyager name is a
display brand only. No public leaderboard is live — promotion to `frozen`/`public` is owner-gated.

---

## 1. Submitting to an existing benchmark

Every scientific benchmark ships a `submission_template/` with a `README.md` (the contract) and an
`example_submission.py` that reproduces the committed reference. The pattern is always:

- Your submission is a **Python module** exposing a small, fixed entry point (`fit`/`predict`,
  `predict_condition`, …; see that bench's `submission_template/README.md`).
- You fetch the public data yourself via the bench's `fetch_data.sh` (data is **never committed**;
  licenses are honored fetch-not-rehost).
- You run your model only on the **fit** split. The **held-out** targets in `split.json` /
  `frozen_manifest_*.json` must never be read by your code — the evaluator enforces a git-ancestry
  leak gate and (where applicable) a per-file SHA-256 check.
- You run `evaluate.py --submission path/to/your_module.py`. The evaluator scores you with the
  **frozen scorer** (reused verbatim from the source experiment — no metric is rewritten per
  submission), reports the headline metric with a bootstrap uncertainty interval, and compares you
  against the mandatory baselines.

**A submission is only meaningful if it beats the *strong* baseline, not the trivial floor.** Read
the bench's `baselines.json`: the "bar to beat" is the within-type / per-patient / generic-structure
baseline, not the global-mean or chance floor. `self-reported` numbers are kept strictly separate
from `verified` numbers (OBRI re-runs your `predict()` on held-out targets you never see).

### Submission checklist
- [ ] Module exposes exactly the entry point in `submission_template/README.md`.
- [ ] No read of held-out columns / held-out patients / held-out conditions (no leakage).
- [ ] Runs CPU-only unless the bench states otherwise; declares its venv/deps.
- [ ] `evaluate.py --submission` runs clean and prints `deterministic=True` where the bench is
      deterministic.
- [ ] Claim scope matches what the metric measures (no overreach; see each bench's "do not oversell"
      note).

---

## 2. Proposing a new benchmark case or challenge

New challenges are welcome but must clear the same integrity bar the existing nine cleared. **Open a
proposal (issue / PR to `benchmarks/`) containing the fields below.** A proposal is reviewed against
a mandatory prior-art gate and an independent-review gate before it can reach `build-ready`, and the
`proposed → build-ready → frozen → public` promotion is owner-gated.

### Required proposal fields (the contract)

| Field | What it must state |
|---|---|
| **Title + one-line question** | The held-out biological (or agent) prediction, in one sentence. |
| **Held-out endpoint** | The exact quantity predicted and *what is withheld* (which seeds / sessions / patients / conditions / cells). Prediction of **held-out biology, never training-set fit.** |
| **Data + rights** | Dataset DOI/accession, license, and redistribution posture. Prefer CC0 / CC-BY. Data is fetched-not-rehosted (provide a `fetch_data.sh`), never committed. |
| **Frozen split** | A pre-registered, committed split (`split.json` with a `content_sha256` over the ordered keys) so split↔data correspondence is verifiable **without committing data**. The grouping must defeat the obvious leak (e.g. group-by-patient when offsets are per-patient). |
| **Trivial floor + STRONG baseline** | At minimum a chance/global-mean floor **and** a strong nontrivial baseline (within-type template, generic-structure, population-rate, …). State the number. **A benchmark where the strong baseline already maxes the attainable ceiling is uninformative and will be rejected.** |
| **Reliability ceiling / headroom** | The per-unit reliability ceiling (or the attainable ceiling under the leak-free split) so a reader can see there is real headroom between the strong baseline and the ceiling. If the attainable ceiling is ~null (a falsification/null challenge), say so explicitly. |
| **Mandatory controls** | The nuisance-matched control(s) that must hold (matched distractors, rate-matched shuffle null, artifact/shuffle collapse, grouped holdout). State what a cheap surface/style/leak probe scores — it must be ≤ the trivial baseline. |
| **Scorer** | The scoring function, **reused verbatim** from a committed source experiment (no bespoke per-submission metric). Uncertainty = bootstrap CI. |
| **Honest scope** | What a win does and does **not** mean. Carry negatives prominently. Flagged/unconfirmed positives must be labeled exploratory/review-pending — never presented as confirmed. |
| **Provenance** | The `experiments/EXP-*` (or review commit) the numbers come from, so every figure is regenerable. |

### Proposal self-test (do this before you open it)
1. **Leak probe.** Write the cheapest possible cheating baseline (style word, length, keyword overlap,
   session/patient offset). If it beats your strong baseline, your split or controls leak — fix before
   proposing.
2. **Headroom check.** Confirm the strong baseline is well below the reliability ceiling (or state the
   null-ceiling honestly).
3. **Offline/clean-env check.** Your `evaluate.py` must *import* and `--self-test` **without** the raw
   data and **without** heavy deps present — degrade to a clean "DATA NOT PRESENT" / "DEP NOT PRESENT"
   message, never an uncaught traceback. Guard optional deps (`numpy`, `pandas`, `h5py`, NEURON) lazily
   inside the data-gated path.
4. **No infra leakage.** No absolute host paths, internal IPs, or local DB ports in committed files.

Agent-benchmark cases (FLAW / DISCOVER / EVIDENCE / REPRODUCE / CONTRIBUTE) follow the same spirit:
single crisp gold per case under a stated rubric (no post-hoc accept-sets calibrated to an agent's
answers), grounded in a real review catch, with the trivial baseline reported.

---

*Contributions are reviewed for scientific integrity, not just correctness. The nine current
benchmarks each passed an independent review and a freeze audit; new ones are held to the same bar.*
