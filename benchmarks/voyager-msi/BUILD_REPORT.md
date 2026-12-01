# VOYAGER-MSI — BUILD REPORT

**Date 2026-11-30 · Phase-10 §3 (owner-authorized MSI reference benchmark) · build + internal-review stage.**
**Promotion to frozen / any public release remains OWNER-GATED.** No data committed (verified).

## What is implemented

A complete, self-contained benchmark directory `benchmarks/voyager-msi/` that wraps the **reviewed** MSI
results into a submittable reference, mirroring the Voyager Bench structure (WP-RC vendoring pattern of
`obri-bench-003`). It introduces **no new scientific claim**; it packages reviewed numbers, **including the
downgraded and falsified competitive attempts**.

| Deliverable | File | Notes |
|---|---|---|
| Benchmark definition / transparent docs | `BENCHMARK.md`, `README.md` | tracks A–E, frozen protocol, baselines, gaming-vector table, Track-C "negative baseline = open challenge" framing, binding scope |
| Frozen scorer (vendored VERBATIM) | `scorer/msi.py` | 10 core functions byte-identical to `experiments/EXP-MSI-SYNPHYS/msi.py` (verified by AST diff); only change = lazy `OBRI_DATA_DIR` data access + an additive, default-off `extra_order` hook in `subset_selection` for submission scoring. No metric drift. |
| Reference baselines | `baselines.json` | reviewed numbers: EB fidelity (type +0.118 / k1 +0.418 / k5 +0.748 / ceiling +0.864); Track-C selection (random/feasible/oracle); **A1 DOWNGRADED** (k≥2 efficiency-only); **B1 FALSIFIED** (ties the feasible proxy); SELECT-RESOLVE "effectively closed"; honest negatives first-class |
| Submission interface | `msi_model.py` | `MSIModel` ABC (`fit`/`predict_efficacy`/`select_order`) + `EBReferenceModel` example; frozen forbidden-covariate list |
| Orchestrator | `evaluate.py` | leak gate (git-ancestry) + content-hash + data-presence + Track-A/Track-C submission scoring reusing the frozen scorer; `--self-test`, `--reference`, `--submission` |
| Frozen split | `split.json` (+ `make_split.py`) | content-hashed frozen protocol; **metadata only — NO raw data, NO targets, NO DB rows** |
| Submission schema + validator | `msi_submission.schema.json` + reuse of `../toolkit/validate_submission.py` (verbatim) | top level mirrors the toolkit manifest (so the verbatim validator passes); MSI track/budget_k nested in `model`; leakage gate `held_out_targets_read == false` |
| Submission template | `submission_template/` | `build() -> MSIModel` template + example |
| Example submission (gate demo) | `../submissions/SUB-eb-reference-msi-trackA-k5.json` | **PASS → `format-validated`** under the verbatim validator; also valid against the MSI schema |
| Registry entry | `../registry.json` → `VOYAGER-MSI-001` | family scientific, status build-ready, tracks, baselines (incl. downgraded/falsified), honest scope, eval label, owner-gate note |

## Tracks (all evaluated; honestly labelled)

- **A Max-Fidelity @ fixed budget** — reference track; k=1 unbeaten + near-definitional (not headlined);
  genuine contest only at k≥2 efficiency (must exceed A1's ~+0.02–0.03) or richer targets.
- **B Min-Measurement @ target** — reference track (dual of A); EB hits R²≈0.70 at k≈4.
- **C Active-Selection** — **retained reference challenge**; see framing below.
- **D Generalization** — 4a within-substrate READY; 4b cross-cohort CANDIDATE (verify a 2nd in-DB cohort);
  4c cross-substrate NEEDS-DATA (no 2nd measured-efficacy dataset; Dryad 1rn8pk129 ineligible).
- **E Efficiency** — reporting axis only; **fidelity ⊥ efficiency, NO composite**.

## Track-C honest framing used (owner intent, verbatim)

**NEGATIVE BASELINE = OPEN CHALLENGE.** Track C is retained as an appropriately-scoped reference challenge
*even though existing feasible selectors failed to beat random/proxy.* The honest baseline is **"feasible
selectors to date ≈ the subclass proxy; the oracle (f80 0.3) is unreached."** The reviewed `-COMPETE` B1
(FALSIFIED: beats random but ties the feasible proxy, EVAL AUC Δ +0.012 [−0.015,+0.039]) and `-SELECT-RESOLVE`
(effectively closed: a tiny +0.024 AUC *type-structural* beat at full power that does not approach the oracle)
are preserved in full. A negative result establishes the baseline + the competitor opportunity; it does **not**
eliminate the question. The open, falsifiable invitation stands: CI-separably beat the **feasible proxy** (not
merely random) toward the oracle.

## Gaming vectors mitigated (feasibility review G1–G7)

G1 open-data-reproducibility default label (weakly-blind only as caveated secondary) · G2 deterministic
`(SEED, sid)` split + content-hashed `split.json` (scorer refuses a mismatch) · G3 forbidden-covariate hard
gate · G4 win rule names the exact budget points (no cross-budget substitution) · G5 Track-C bar = the
feasible subclass proxy (+ random + oracle) · G6 mandatory dev/eval separation · G7 frozen cohort (no
per-submission redefinition).

## Verification done in this build

- `evaluate.py --self-test`: PASS (leak gate correctly reports "uncommitted" pre-commit → will pass post-commit;
  content-hash OK; scorer-reuse OK; prints the reviewed reference table incl. downgraded/falsified).
- Vendored-scorer fidelity: 10 core scoring functions **byte-identical** to the source (AST diff).
- Example submission manifest: **`format-validated`** under the verbatim toolkit validator; dual-valid against
  the MSI schema.
- `registry.json` parses; `VOYAGER-MSI-001` present (5 scientific benches).
- **No data committed** — verified: `git status` shows only code + md + JSON metadata; `split.json` is
  metadata-only; `.gitignore` covers `data/raw/`; no `.sqlite`/`.pkl`/cache tracked.

## What remains RELEASE-GATED (owner)

- Promotion `build-ready → frozen`, and any **public leaderboard / publication** (owner-gated).
- **SynPhys redistribution license** confirmation (reference-only vs CC-BY) before any public data posture.
- **Live baseline reproduction** needs a local Allen SynPhys cache (`OBRI_DATA_DIR`) — not present in this
  container; the committed `baselines.json` numbers are the reviewed-experiment numbers, not re-run here.
- Track-D 4b cross-cohort (verify a 2nd in-DB cohort) and 4c cross-substrate (needs a 2nd measured-efficacy
  dataset); richer-than-scalar (STP-dynamics) target — all future design work.
- A weakly-blind secret-split track — optional, caveated, owner-decision.

## Independent adversarial review — OUTCOME (2026-11-30)

An independent reviewer (not the builder, not calibrated to this build) was launched with charter "try to
break it" across leakage / eval-integrity / gaming-vectors / claim-accuracy. **Verdict: FIX-before-finalize**
(not freeze-ready; not reject). Axis 1 LEAKAGE **PASS** (no truth path; gates work). Axis 4 CLAIM ACCURACY
**PASS** (numbers verbatim; DOWNGRADED/FALSIFIED preserved faithfully; Track-C honest; scope on every surface).
Axes 2 and 3 **FIX-REQUIRED** — two genuine enforcement gaps where the shipped scorer did not enforce its own
advertised guarantees. **All FIX-REQUIRED items were then applied** (commit after 5ee4b72):

1. **Budget `k` now ENFORCED** — `score_submission_track_A` physically truncates the predicted connection's
   measurement half to `k` (`c_k["meas"] = meas[:k]`) before `predict_efficacy`; Track-C `select_order`
   trial access is capped at `select_trial_budget` (default 0). Removes the honor-system hole that let a model
   read all trials at low k or build a near-oracle `|mean(full meas) − mu_type|` selection surrogate.
2. **Dev/eval (G6) now IMPLEMENTED** — `dev_eval_masks` partitions experiments 60/40 (seed 90210); submissions
   `fit()` on DEV and are scored ONCE on held-out EVAL (Tracks A and C). Closes in-sample optimism; makes
   submission numbers the honest EVAL comparison.
3. **G3 "hard gate" reworded** to "structurally withheld + self-declared + maintainer-verified" (the automated
   validator hard-gates `held_out_targets_read` only).
4. **Track-A result object** now carries a `regime` field and `beats_EB_at_this_k_ci_sep` (replacing the
   fidelity/efficiency-conflating `win_by_frozen_rule`), labelling any k≥2 beat as efficiency-only.
5. **Labels** — `per_sign_bars` provenance corrected to "deterministic results.json"; leak-gate docstring
   softened to "committed to git history" (not "frozen before scoring").

Residual (owner / future, not blockers to the fix): the git-ancestry leak gate proves "committed," not
"pre-dates a submission" (fine pre-launch, no live submissions); full-cohort fidelity baselines coexist with
EVAL-cut competitive numbers in `baselines.json` (documented; submission scoring is now EVAL-cut like-for-like).

## Independent-review checklist (axes the adversarial review covered)

1. **Leakage:** truth-half never attached to `conn`; `_enrich` passes measurement-half only; forbidden-covariate
   list enforced; split content-hash tamper gate; git-ancestry leak gate.
2. **Eval integrity:** dev/eval separation (G6); EVAL scored once; CI = exp-cluster bootstrap; win rules name
   exact budget points; no composite across tracks.
3. **Gaming vectors:** confirm G1–G7 mitigations hold; probe the vendored scorer for drift vs source.
4. **Claim accuracy:** baselines.json numbers match the reviewed experiment markdown verbatim; the DOWNGRADED
   (A1) and FALSIFIED (B1) verdicts are represented faithfully and not quietly upgraded; Track-C framed as an
   open challenge with an honest negative baseline, not oversold as a live competition.
5. **Scope honesty:** scalar first-pulse efficacy / mammalian cortex / detectable-only lower bound /
   estimation-theoretic / no C. elegans transfer carried on every surface; eval label = open-data-reproducibility.

*Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>*
