# benchmarks/harness — shared untrusted-submission isolation harness

Public Voyager-Bench submissions are treated as **adversarial**. This package runs each isolation
unit (one IBL CV fold, one MSI track) in a **fresh hardened subprocess** so no in-process /
module-level / filesystem / network channel can carry the held-out targets across units, and
coerces invalid predictions to the scorer floor so selective omission cannot help. The scorer holds
the eval labels and runs in the **trusted parent**; the submission never sees the test targets.

**Auto-execution is off.** The benchmarks route a submission through here only behind the explicit
env opt-in `VOYAGER_ALLOW_UNTRUSTED_EXEC=1`, and only after independent security review. See
[`SECURITY.md`](SECURITY.md) for the full threat model and the enforced-vs-documented matrix.

## Files
- `isolation.py` — parent-side runner: `IsolationLimits`, `run_isolated(...)`, `IsolatedIBLFoldRunner`,
  `isolated_msi_predict/select`, optional bubblewrap (`bwrap_available()`). rlimit + wall-clock
  timeout + killpg + network block + wiped temp dir + scrubbed dataset env; `allow_pickle=False` return.
- `_child.py` — the hardened child entrypoint (sets rlimits, blocks sockets, chdir temp, loads the
  submission, runs a driver, writes a numeric response).
- `drivers.py` — trusted drivers executed in the child: `ibl_fold`, `msi_predict`, `msi_select`.
- `sanitize.py` — invalid-prediction flooring used by the scorers (`coerce_matrix`,
  `floor_scalar_vector`, `floor_order_vector`).
- `test_adversarial.py` — adversarial regression suite (one attack per surface).

## Use (untrusted scoring)
```python
from benchmarks.harness import IsolatedIBLFoldRunner, IsolationLimits
runner = IsolatedIBLFoldRunner(submission_path, limits=IsolationLimits(), syspath=(bench_dir, scorer_dir))
result = cosmooth.score_model_session(counts, cond, held_in, held_out, folds, fold_runner=runner)
```
The trusted reference path (`build_fn=…`, in-process) is unchanged and byte-identical.

Run the suite: `python3 benchmarks/harness/test_adversarial.py` (CPU, no data needed).
