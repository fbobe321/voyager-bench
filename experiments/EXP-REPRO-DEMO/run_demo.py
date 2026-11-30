"""EXP-REPRO-DEMO — OBRI public reproducible demo: *output equivalence is not internal
equivalence* (the TC03b lesson), on a fully SYNTHETIC OBRI-RC task.

This is the self-contained release-candidate reproduction. It needs NO downloaded data, NO
connectome, NO GPU — only numpy + scipy (both pinned permissive deps of this project). It
rebuilds a small hidden recurrent network with a hidden calcium timescale, measures it the
way the benchmark does (pooled, noisy, HRF-blurred "BOLD"), and asks a blind reconstruction
method to recover it. It then scores the reconstruction on THREE INDEPENDENT LEVELS that are
never collapsed into one number:

  E1 output      — reproduce withheld (held-out-stimulus) observations
  E2 functional  — behave correctly under a novel perturbation
  E3 mechanistic — recover the hidden connectivity W and calcium timescale tau_Ca
                   (scorable here ONLY because the reference is synthetic, so truth is known)

Headline (reproduced below): the reconstruction matches the measured OUTPUT almost perfectly
(E1 high, far above the null) yet recovers the INTERNAL mechanism only weakly (E3 much lower).
A digital model can reproduce every achievable measurement while having the wrong internal
machinery. Compare the T0 "sanity" task (near-full, low-noise observation), where more of the
mechanism IS recovered — the dissociation is a property of the MEASUREMENT, not a bug.

Evidence level: synthetic_validation. This is NOT a reconstruction of any real brain; the
reference is a synthetic generator with known ground truth. See README.md.

Run (one command):
    python experiments/EXP-REPRO-DEMO/run_demo.py            # fast (~30-60 s)
    python experiments/EXP-REPRO-DEMO/run_demo.py --full     # heavier fit (~3-4 min)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from obri_rc import VERSION, leakage  # noqa: E402
from obri_rc.baselines import NullReconstructor, OBRIReconstructor  # noqa: E402
from obri_rc.task import HiddenStateTask, SanityTask  # noqa: E402

# Headline acceptance thresholds (the qualitative claim, made quantitative + falsifiable).
E1_MIN = 0.90          # reconstruction must reproduce the held-out OUTPUT well
E1_BEATS_NULL = 0.50   # ... and clear the train-mean null by a wide margin
GAP_MIN = 0.20         # output score must exceed internal (W) score by this much on T1
T0_RECOVERS_MORE = 0.0 # near-full observation (T0) must recover W at least as well as pooled T1


def _run(task, candidate):
    card = task.evaluate(candidate)
    ok, reason = leakage.check_no_param_leakage(task)
    return card, ok, reason


def main(argv=None):
    ap = argparse.ArgumentParser(description="OBRI output!=internal reproducible demo")
    ap.add_argument("--full", action="store_true",
                    help="heavier reconstruction (restarts=2, maxiter=40); default is fast")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)

    restarts, maxiter = (2, 40) if args.full else (1, 25)
    start = time.time()

    # T1 — the headline: pooled, noisy, HRF-blurred measurement.
    task_t1 = HiddenStateTask(seed=args.seed)
    t1_null, t1_null_leak, _ = _run(task_t1, NullReconstructor())
    t1_rec, t1_leak, t1_leak_reason = _run(
        task_t1, OBRIReconstructor(restarts=restarts, maxiter=maxiter))

    # T0 — contrast: near-full, low-noise observation (same generator, richer measurement).
    task_t0 = SanityTask(seed=args.seed)
    t0_rec, t0_leak, _ = _run(task_t0, OBRIReconstructor(restarts=restarts, maxiter=maxiter))

    elapsed = time.time() - start

    e1 = t1_rec["E1_output"]["corr"]
    e1_null = t1_null["E1_output"]["corr"]
    e2 = t1_rec["E2_functional"]["corr"]
    w_corr = t1_rec["E3_mechanistic"]["W"]["corr"]
    tauca_relerr = t1_rec["E3_mechanistic"]["tau_Ca"]["rel_err"]
    t0_w_corr = t0_rec["E3_mechanistic"]["W"]["corr"]
    gap = e1 - w_corr

    # ---- report -------------------------------------------------------------
    print(f"OBRI reproducible demo — benchmark {VERSION['benchmark']}, "
          f"evaluator {VERSION['evaluator']}")
    print(f"config: {'full' if args.full else 'fast'} "
          f"(restarts={restarts}, maxiter={maxiter}), seed={args.seed}, "
          f"elapsed={elapsed:.1f}s\n")
    print("Three-level scorecard (never collapsed into one number):")
    print(f"  {'task':<24}{'E1 output':>12}{'E2 funct.':>12}{'E3 W_corr':>12}")
    print(f"  {'-'*60}")
    print(f"  {'T1 null (train-mean)':<24}{e1_null:>12.3f}{'n/a':>12}{'not_eval':>12}")
    print(f"  {'T1 obri-reconstruct':<24}{e1:>12.3f}{e2:>12.3f}{w_corr:>12.3f}")
    print(f"  {'T0 obri-reconstruct':<24}{t0_rec['E1_output']['corr']:>12.3f}"
          f"{t0_rec['E2_functional']['corr']:>12.3f}{t0_w_corr:>12.3f}")
    print()
    print("Quantitative comparison (T1, pooled/noisy measurement):")
    print(f"  output E1           = {e1:.3f}   (null = {e1_null:.3f}; "
          f"beats null by {e1 - e1_null:.3f})")
    print(f"  internal  W_corr    = {w_corr:.3f}   tau_Ca rel.err = {tauca_relerr:.3f}")
    print(f"  output - internal   = {gap:.3f}  <-- output recovered far better than mechanism")
    print(f"  T0 W_corr           = {t0_w_corr:.3f}  (richer measurement recovers more mechanism)")
    print(f"  leakage check       = {'PASS' if t1_leak and t1_null_leak and t0_leak else 'FAIL'}"
          f"  (candidate never reads hidden truth)")

    checks = {
        "E1_above_min": e1 >= E1_MIN,
        "E1_beats_null": (e1 - e1_null) >= E1_BEATS_NULL,
        "output_exceeds_internal": gap >= GAP_MIN,
        "T0_recovers_at_least_as_much_W_as_T1": (t0_w_corr - w_corr) >= T0_RECOVERS_MORE,
        "no_parameter_leakage": bool(t1_leak and t1_null_leak and t0_leak),
    }
    passed = all(checks.values())
    print("\nHeadline verdict (output equivalence != internal equivalence):")
    for k, v in checks.items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    print(f"\nRESULT: {'PASS' if passed else 'FAIL'} — "
          f"{'reproduced' if passed else 'did NOT reproduce'} the expected dissociation.")

    artifact = {
        "experiment": "EXP-REPRO-DEMO",
        "benchmark_version": VERSION,
        "evidence_level": "synthetic_validation",
        "claim": ("Output/functional equivalence does not imply internal equivalence "
                  "(OBRI-RC T1; TC03b lesson). Synthetic reference, NOT a real brain."),
        "config": {"mode": "full" if args.full else "fast",
                   "restarts": restarts, "maxiter": maxiter, "seed": args.seed},
        "elapsed_s": round(elapsed, 2),
        "T1": {"E1_output_corr": e1, "E1_null_corr": e1_null,
               "E2_functional_corr": e2, "E3_W_corr": w_corr,
               "E3_tauCa_rel_err": tauca_relerr},
        "T0": {"E1_output_corr": t0_rec["E1_output"]["corr"],
               "E3_W_corr": t0_w_corr},
        "thresholds": {"E1_MIN": E1_MIN, "E1_BEATS_NULL": E1_BEATS_NULL,
                       "GAP_MIN": GAP_MIN},
        "checks": checks,
        "result": "PASS" if passed else "FAIL",
        "leakage_reason": t1_leak_reason,
    }
    out = os.path.join(os.path.dirname(__file__), "results_demo.json")
    with open(out, "w") as fh:
        json.dump(artifact, fh, indent=2, default=float)
    print(f"\nwrote {os.path.relpath(out, ROOT)}")
    print("status=completed" if passed else "status=failed")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
