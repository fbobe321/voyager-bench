# VOYAGER-IBL-RECON-001 — Independent adversarial review + supervisor fix

**Reviewed commit:** 40fbf48. **Verdict: SURVIVES-WITH-FIXES → P0 fix APPLIED + regression-tested (supervisor).**
**Release remains OWNER-GATED.**

## Review outcome (independent adversarial agent)
PASS on the checks that matter most: **honest framing** (nothing labeled/implied "individual-specific" or
"fingerprint"; the downgrade carried faithfully everywhere; the "individual advantage" correctly identified as the
standard single-trial-vs-condition-PSTH co-smoothing gap; `own_cond − other_pooled = −0.012` presented as evidence
condition tuning is GENERIC — the opposite of tuning individuality); **scorer fidelity** (10 shared functions
byte-identical to the vendored EXP-IBL-RECON source; all frozen constants match; reference model reproduces
cosmooth_core to ~1e-17); **eval integrity** (content-hash tamper gate + git-ancestry gate verified working);
**claim accuracy** (every number traces verbatim to a committed reviewed artifact; the rung-3 nonlinear NEGATIVE is
carried, not hidden); **data safety** (no committed data; lazy env-var-only access; leak-clean); **example manifest**
(passes the verbatim toolkit validator → format-validated). Gaming vectors G1/G2/G5/G6/G7 genuine.

## P0 defect found + REPRODUCED (and now FIXED)
**Cross-fold / cross-session model-state memorization in the submission harness.** `score_model_session` reused ONE
persistent model object across the 4 CV folds (and `score_submission` reused one instance across sessions). Each trial
is a test target in exactly one fold but appears in `y_train` during the other 3 folds' `fit()` calls, so a stateful
nearest-neighbour memorizer recovered test-fold targets at predict time — the reviewer ran a ~30-line NN memorizer
through the real `evaluate.py --submission` path and got **Δ +0.49, CI [0.265,0.715], CI-separated "win" with zero real
reconstruction**. This defeated advertised controls G3/G4 (the self-attested `held_out_targets_read==false` boolean
does not catch it). The reference/baseline path was NOT affected (stateless `poisson_ridge` per neuron per fold).

**FIX (supervisor):** thread a zero-arg `build_fn` factory instead of a live instance and **build a FRESH model per
fold** (`scorer/cosmooth.py::score_model_session`, `evaluate.py::score_submission` + the `--submission` CLI). A fresh
per-fold model cannot retain anything across folds, so held-out test trials (excluded from THIS fold's train) are
structurally unreachable. The stateless reference model is unaffected (result byte-identical).

**Regression guard (committed):** `test_no_memorization.py` — a synthetic negative-control that asserts (1) a per-fold-
fresh NN memorizer does NOT win (Δ = nan / no valid score) and (2) the SAME memorizer with module-shared cross-fold
state DOES win (Δ = +1.03), proving the test is sensitive and the fix is what prevents the win. Passes.

## Minor notes (non-blocking, acknowledged)
- The `content_sha256` gate is defense-in-depth only: the scorer's frozen constants are hardcoded in cosmooth.py (not
  read from split.json), so split.json tampering is caught by the hash but would not have changed scoring anyway — the
  real anti-drift guarantee is the verbatim vendoring.
- The leak gate proves split commit-ancestry, not submission-precedence — fine for build-ready/internal; keep the
  existing honest caveat (already documented) when promoting to any competitive mode.

## Status
Build-ready; P0 closed + regression-tested; honest framing confirmed. **Public release / frozen promotion OWNER-GATED.**
