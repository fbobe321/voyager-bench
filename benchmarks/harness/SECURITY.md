# Voyager Bench — untrusted-submission execution: threat model & isolation

**Scope:** the shared harness in `benchmarks/harness/`, used by `benchmarks/voyager-ibl-recon/` and
`benchmarks/voyager-msi/` to run a submission's `fit`/`predict` while scoring it on held-out data.

**Posture:** a PUBLIC submission is **ADVERSARIAL**. It may try to win without reconstructing
anything, or to read the eval labels, or to exhaust/attack the host. The scorer holds the eval
labels and runs in the **TRUSTED parent**; the submission runs **UNTRUSTED** and never receives
the held-out test targets.

> **Auto-execution is DISABLED.** No code path in these benchmarks runs an external submission
> automatically. The isolated path is gated behind the explicit env opt-in
> `VOYAGER_ALLOW_UNTRUSTED_EXEC=1` **and** is intended for use only after an independent **security
> review** signs off on running third-party code on a given runner. `validate_submission.py`
> (the PR gate) performs schema/provenance/leakage checks only and **executes no submission code**.

## What a fresh object (build_fn, 96f9b8b) fixed, and what it did NOT
Building a fresh model per fold stopped an **in-process object instance** from carrying state
across folds. It did **not** stop a submission from persisting information across folds/calls via:
module-level globals, a filesystem/tmp/HOME cache, `/dev/shm`, a spawned subprocess, or a network
service. Each CV fold's test trials appear as `y_train` in the other folds, so any cross-fold
channel reconstructs the held-out targets (reviewer demo: Δ +0.49, CI-separated, zero
reconstruction). Closing those channels is what this harness adds.

## Trusted vs untrusted boundary
| Path | Who | How it runs | Entry |
|------|-----|-------------|-------|
| **Trusted** | local reference / already-reviewed model | in-process, fast, **byte-identical** to the frozen scorer | `evaluate.py --submission`, `score_submission(build_fn=…)` |
| **Untrusted** | external / public submission | **isolated subprocess per unit** via `benchmarks.harness` | `evaluate.py --submission-untrusted` (gated), `score_submission(fold_runner=…)` |

One isolation **unit** = one IBL CV fold, or one MSI track scoring. A fresh interpreter per unit
means module-level state, in-process caches and anything the submission opened cannot survive to
the next unit.

## ENFORCED NOW (in-process, no root required)
Implemented in `isolation.py` (parent) + `_child.py` (child), applied to every untrusted unit:

1. **Fresh interpreter per unit** — a new `python -E -P` subprocess per fold/track. Module-level
   globals and any in-process cache are gone between units. *(Defeats: module-level-state memorizer.)*
2. **Wiped per-unit temp dir** — `cwd`, `HOME`, `TMPDIR`/`TMP`/`TEMP` all point at a fresh
   `mkdtemp` dir that is `rmtree`'d after the unit. A relative-path, `tempfile`, or `~`-based cache
   therefore dies with the unit. *(Defeats: filesystem/tmp/HOME-cache memorizer.)*
3. **Scrubbed dataset env** — the child starts from a minimal env with
   `IBL_RECON_DATA_DIR` / `OBRI_DATA_DIR` / `SYNPHYS_DIR` **removed**, so untrusted code cannot
   locate the on-disk cache to read the eval labels. *(Defeats: attempted-label-access.)*
4. **`resource.setrlimit`** — `RLIMIT_CPU` (SIGXCPU), `RLIMIT_AS` (address space), `RLIMIT_FSIZE`
   (max file write), `RLIMIT_NOFILE` (open fds). *(Bounds: memory/fd/disk exhaustion.)*
5. **Wall-clock timeout + `killpg`** — the parent kills the whole process **group** (`os.setsid` +
   `os.killpg`) on timeout, taking same-group children with it. *(Defeats: resource-exhaustion
   infinite loop; subprocess-persistence within the group.)*
6. **Network block (child)** — `socket.socket` / `create_connection` / `create_server` raise, so
   pure-Python egress (urllib/requests/http) fails. *(Defeats: network exfiltration/retrieval.)*
7. **`allow_pickle=False` on return** — the submission's output comes back only as numeric
   `.npz`; the parent never unpickles child bytes, so the child cannot execute code in the parent.
8. **Invalid-prediction flooring** (`sanitize.py`, applied in the scorers) — NaN/inf/missing/
   wrong-shape predictions are replaced by the per-case **null/floor** (IBL: per-neuron mean-rate
   null → co-bps 0; MSI: type prior `mu_type`; Track C: ranked last), never dropped. *(Defeats:
   selective-omission gaming, where returning NaN on hard cases would otherwise drop them from the
   bootstrap and compute the metric on a favourable subset.)*

## ENGAGED WHEN THE HOST ALLOWS IT (production)
When unprivileged **user namespaces** are available, `isolation.py` prepends a **bubblewrap**
profile (`--unshare-net --unshare-pid --unshare-ipc`, read-only rootfs, **private `/tmp`**,
bind-mounted work dir) — real filesystem + network + pid-namespace isolation, no root. This is
auto-detected (`VOYAGER_SANDBOX_BWRAP`, default `auto`; `bwrap_available()` probes it). It closes
the residual gaps below. On hosts where user namespaces are disabled (e.g. a nested/hardened
container — the case in the current dev environment) the probe fails and only the in-process
hardening applies; the residual gaps are then real and are why auto-execution stays review-gated.

## RESIDUAL GAPS → require OS-level isolation (container / namespaces)
The in-process layer alone does **not** fully stop a determined attacker from:
- writing to an **absolute path** outside the per-unit dir (e.g. `/dev/shm/x`, `/var/tmp/x`) to
  carry state across units;
- **double-forking a daemon** that escapes the process group to outlive `killpg`;
- making a network call via a **raw syscall** (`ctypes`) that bypasses the Python `socket` layer.

**Production requirement (before enabling auto-execution):** run each unit in a container / set of
namespaces with: network namespace `--net=none`; a **read-only** root filesystem with only a
private writable `tmpfs` work dir; a **pid namespace**; a `seccomp` profile; and a cgroup
`pids`/`memory`/`cpu` cap. The bubblewrap profile above provides net+fs+pid namespaces unprivileged
where the kernel permits; a Docker/cgroup equivalent (`docker run --rm --network=none
--read-only --tmpfs /work --pids-limit=64 --memory=2g --cpus=1 --security-opt no-new-privileges`)
is the rootful fallback. Independent security review of the chosen profile is required before any
untrusted submission is executed automatically.

## Regression suite
`benchmarks/harness/test_adversarial.py` runs one real attack submission per surface through the
isolated path and asserts each does **not** win (and invalid output is penalized, not dropped),
with a sensitivity leg proving the synthetic data is memorizable in-process (so the isolated passes
are non-vacuous). `benchmarks/voyager-ibl-recon/test_no_memorization.py` remains as the original
per-fold-fresh regression. Both are CPU-only and need no real data.
