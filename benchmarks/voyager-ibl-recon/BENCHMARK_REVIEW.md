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

## Phase-11 ISOLATION hardening (owner directive S3, P0) — 2026-11-30
The fresh-object-per-fold fix (96f9b8b) closed the in-process **object-instance** channel, but a
malicious submission could still carry test-fold targets across folds via module-level globals, a
filesystem/tmp/HOME cache, `/dev/shm`, a spawned subprocess, or a network service (each fold's test
trials are `y_train` in the other folds). Public submissions are now treated as **adversarial** and
run through a shared isolation harness.

**Shared harness:** `benchmarks/harness/` (used by voyager-ibl-recon **and** voyager-msi).
**ENFORCED now (in-process, no root):** each untrusted unit (one CV fold / one MSI track) runs in a
**fresh interpreter subprocess** (so module-level state cannot cross units) with a **wiped per-unit
temp dir** (`cwd`/`HOME`/`TMPDIR` pointed there → relative/tempfile/`~` caches die with the unit),
**scrubbed dataset env** (`IBL_RECON_DATA_DIR`/`OBRI_DATA_DIR`/`SYNPHYS_DIR` removed → child cannot
read eval labels off disk), **`resource.setrlimit`** (CPU/AS/FSIZE/NOFILE), **wall-clock timeout +
`killpg`**, a **network block**, and **`allow_pickle=False`** on the returned predictions. Invalid
predictions (NaN/inf/missing/wrong-shape) are **floored to the per-case null** (IBL: mean-rate null
→ co-bps 0; MSI: `mu_type`), never dropped — selective omission cannot help.
**DOCUMENTED for production:** absolute-path FS writes, double-fork daemons and raw-syscall network
need OS-level isolation; the harness auto-engages a **bubblewrap** net+fs+pid-namespace profile when
the host allows unprivileged user namespaces, else these residual gaps are real → auto-execution
stays **review-gated**. Full matrix: `benchmarks/harness/SECURITY.md`.

**Trusted vs untrusted:** the local reference runs **trusted/in-process** (byte-identical:
isolated reference reproduces trusted Δ to 0.0 on synthetic). External submissions run **untrusted**
through the harness via `evaluate.py --submission-untrusted` / `score_submission(fold_runner=…)`,
gated behind `VOYAGER_ALLOW_UNTRUSTED_EXEC=1`. `--submission` stays trusted-only.

**Regression guard (committed):** `benchmarks/harness/test_adversarial.py` runs one real attack per
surface through the isolated path — module-state · fs/tmp/HOME cache · subprocess-persistence · NaN
selective-omission · wrong-shape · resource-exhaustion (killed) · attempted-label-access · network ·
MSI omission — and asserts **each attack does NOT win** (Δ = nan or < +0.10) and invalid output is
penalized not dropped; a sensitivity leg confirms the same memorizer **does** win in-process (Δ≈+1.0)
so the passes are non-vacuous. The original `test_no_memorization.py` still passes.

## Status
Build-ready; P0 closed + regression-tested; Phase-11 isolation ENFORCED (in-process) +
DOCUMENTED (container); honest framing confirmed; auto-execution of external submissions remains
**DISABLED pending independent security review**. **Public release / frozen promotion OWNER-GATED.**
