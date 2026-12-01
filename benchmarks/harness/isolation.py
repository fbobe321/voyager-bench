#!/usr/bin/env python3
"""Isolated runner for UNTRUSTED Voyager-Bench submissions (shared by voyager-ibl-recon + voyager-msi).

PUBLIC submissions are treated as ADVERSARIAL. Fresh-model-per-fold (committed 96f9b8b) stopped
an in-process object from carrying state across folds, but a malicious submission could still
persist information across folds/calls via module-level state, a filesystem/tmp cache, shared
memory, a subprocess it spawned, a network round-trip, or an external service. This runner closes
those channels by executing each isolation UNIT (one IBL CV fold, or one MSI track) in a FRESH
INTERPRETER (subprocess), so no in-process or module-level state survives, with:

  ENFORCED NOW (in-process, no root needed):
    * fresh interpreter per unit         -> module-level / in-process caches cannot cross units
    * per-unit temp working dir (wiped)  -> cwd/HOME/TMPDIR point here; relative/tempfile caches
                                            die with the unit; dataset-pointer env vars are SCRUBBED
                                            so the child cannot locate the data cache to read labels
    * resource.setrlimit                 -> CPU seconds (SIGXCPU), address space, file size, fds
    * wall-clock timeout + killpg        -> an infinite loop / hang is killed; the whole process
                                            group dies, taking same-group children with it
    * network block (child)              -> socket.socket/create_connection raise -> no pure-Python
                                            network egress
    * allow_pickle=False on the way back -> the submission's returned bytes cannot execute code in
                                            the trusted parent

  ENGAGED WHEN THE HOST ALLOWS IT (production):
    * bubblewrap profile (net+fs+pid namespaces, private /tmp, read-only rootfs) is prepended when
      an unprivileged-user-namespace probe succeeds (VOYAGER_SANDBOX_BWRAP, default auto). This is
      what closes the residual absolute-path-FS / double-fork-daemon / raw-syscall-network gaps.

  DOCUMENTED-FOR-PRODUCTION (needs root / container; see SECURITY.md):
    * full filesystem + network + pid namespace isolation and a cgroup pids/memory cap, for hosts
      where unprivileged user namespaces are unavailable.

Nothing here AUTO-EXECUTES external code: the benchmarks only route a submission through this
runner behind an explicit, env-gated opt-in, and only after independent SECURITY REVIEW (SECURITY.md).
"""
from __future__ import annotations

import dataclasses
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_CHILD = os.path.join(HERE, "_child.py")

# env vars that point at the (uncommitted) dataset caches -- SCRUBBED from the child so an
# untrusted submission cannot locate the held-out data on disk and read the eval labels.
_DATA_ENV_VARS = ("IBL_RECON_DATA_DIR", "OBRI_DATA_DIR", "SYNPHYS_DIR")


@dataclasses.dataclass(frozen=True)
class IsolationLimits:
    cpu_seconds: int = 120
    address_space_bytes: int = 2 * 1024 ** 3
    wall_clock_seconds: float = 180.0
    fsize_bytes: int = 256 * 1024 ** 2
    nofile: int = 256

    def as_dict(self):
        return dataclasses.asdict(self)


@dataclasses.dataclass
class IsolationResult:
    ok: bool
    reason: str
    arrays: dict
    returncode: int = 0
    stdout: str = ""
    stderr: str = ""


# ------------------------------------------------------------------ bubblewrap (optional, prod)
_BWRAP_OK = None


def bwrap_available():
    """True iff `bwrap` exists AND unprivileged user namespaces actually work here (cached)."""
    global _BWRAP_OK
    if _BWRAP_OK is not None:
        return _BWRAP_OK
    if os.environ.get("VOYAGER_SANDBOX_BWRAP", "auto") == "0" or not shutil.which("bwrap"):
        _BWRAP_OK = False
        return _BWRAP_OK
    try:
        p = subprocess.run(
            ["bwrap", "--unshare-user", "--unshare-net", "--ro-bind", "/", "/",
             "--tmpfs", "/tmp", "--proc", "/proc", "--dev", "/dev", "/bin/true"],
            capture_output=True, timeout=10)
        _BWRAP_OK = (p.returncode == 0)
    except Exception:
        _BWRAP_OK = False
    return _BWRAP_OK


def _wrap_sandbox(cmd, work):
    """Prepend a bubblewrap net+fs+pid-namespace profile when available; else return cmd as-is
    (the in-process hardening in _child.py still applies)."""
    if not bwrap_available():
        return cmd
    return [
        "bwrap", "--unshare-user", "--unshare-net", "--unshare-pid", "--unshare-ipc",
        "--die-with-parent", "--ro-bind", "/", "/",
        "--tmpfs", "/tmp", "--bind", work, work, "--proc", "/proc", "--dev", "/dev",
        "--chdir", work,
    ] + cmd


def _minimal_env(work):
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": work,
        "TMPDIR": work,
        "TMP": work,
        "TEMP": work,
        "LC_ALL": "C.UTF-8",
        "LANG": "C.UTF-8",
        "OMP_NUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
        "MKL_NUM_THREADS": "2",
        "VOYAGER_ISOLATED": "1",
    }
    # explicitly DO NOT inherit dataset-pointer vars (defence even though we start from {} anyway)
    for k in _DATA_ENV_VARS:
        env.pop(k, None)
    return env


def _killpg(proc):
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.kill()
        except Exception:
            pass


# ------------------------------------------------------------------ the runner
def run_isolated(driver, submission_path, arrays, meta, limits=None, *,
                 build_name="build", syspath=()):
    """Execute `driver` over the submission at `submission_path` in a hardened subprocess.

    arrays : dict[str, np.ndarray] passed to the child via arrays.npz (allow_pickle=False).
    meta   : JSON-serializable dict (driver-specific payload: conns, k, ...).
    Returns an IsolationResult; result.arrays holds the response arrays (empty on any failure).
    A failure (crash / timeout / rlimit kill / bad output) is reported, never raised, so the
    scorer can PENALIZE it to the floor rather than drop the case.
    """
    limits = limits or IsolationLimits()
    work = tempfile.mkdtemp(prefix="voyager_iso_")
    try:
        if arrays:
            np.savez(os.path.join(work, "arrays.npz"), **{k: np.asarray(v) for k, v in arrays.items()})
        req = {
            "driver": driver,
            "submission_path": os.path.abspath(submission_path),
            "build_name": build_name,
            "syspath": [os.path.abspath(p) for p in syspath],
            "limits": limits.as_dict(),
            "meta": meta or {},
        }
        with open(os.path.join(work, "request.json"), "w") as fh:
            json.dump(req, fh)

        cmd = _wrap_sandbox([sys.executable, "-E", "-P", "-u", _CHILD, work], work)
        try:
            proc = subprocess.Popen(
                cmd, cwd=work, env=_minimal_env(work),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                preexec_fn=os.setsid)
        except Exception as e:  # pragma: no cover - spawn failure
            return IsolationResult(False, f"spawn failed: {e}", {})

        try:
            out, err = proc.communicate(timeout=limits.wall_clock_seconds)
        except subprocess.TimeoutExpired:
            _killpg(proc)
            try:
                out, err = proc.communicate(timeout=10)
            except Exception:
                out, err = b"", b""
            return IsolationResult(False, "wall-clock timeout (killed)", {}, -9,
                                   _dec(out), _dec(err))

        status = {}
        sp = os.path.join(work, "status.json")
        if os.path.exists(sp):
            try:
                with open(sp) as fh:
                    status = json.load(fh)
            except Exception:
                status = {}
        if not status.get("ok"):
            reason = status.get("error") or (f"child exited {proc.returncode} without a status "
                                             f"(likely rlimit/kill)")
            return IsolationResult(False, reason, {}, proc.returncode, _dec(out), _dec(err))

        resp = {}
        rp = os.path.join(work, "response.npz")
        if os.path.exists(rp):
            with np.load(rp, allow_pickle=False) as z:  # allow_pickle=False: no code exec from child
                resp = {k: z[k] for k in z.files}
        return IsolationResult(True, "ok", resp, proc.returncode, _dec(out), _dec(err))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _dec(b):
    try:
        return b.decode(errors="replace")[-4000:]
    except Exception:
        return ""


# ------------------------------------------------------------------ IBL fold runner (convenience)
class IsolatedIBLFoldRunner:
    """Callable(Zc_tr, Y_tr, Zc_te) -> predicted rate matrix (or None on failure), each call a
    fresh isolated subprocess. Plug into cosmooth.score_model_session(..., fold_runner=runner).
    `syspath` must include the bench dir so the submission's own imports resolve."""

    def __init__(self, submission_path, limits=None, *, build_name="build", syspath=()):
        self.path = submission_path
        self.limits = limits or IsolationLimits()
        self.build_name = build_name
        self.syspath = tuple(syspath)
        self.failures = []

    def __call__(self, Zc_tr, Y_tr, Zc_te):
        res = run_isolated("ibl_fold", self.path,
                           {"Zc_tr": np.asarray(Zc_tr, float),
                            "Y_tr": np.asarray(Y_tr, float),
                            "Zc_te": np.asarray(Zc_te, float)},
                           {}, self.limits, build_name=self.build_name, syspath=self.syspath)
        if not res.ok:
            self.failures.append(res.reason)
            return None
        return res.arrays.get("lam")


def isolated_msi_predict(submission_path, dev_conns, eval_conns, k, limits=None, *,
                         build_name="build", syspath=()):
    """Run an MSIModel's fit()+predict_efficacy() loop in one isolated subprocess.
    Returns (yhat ndarray | None, reason)."""
    res = run_isolated("msi_predict", submission_path, {},
                       {"dev_conns": _jsonable(dev_conns), "eval_conns": _jsonable(eval_conns),
                        "k": int(k)},
                       limits, build_name=build_name, syspath=syspath)
    return (res.arrays.get("yhat"), res.reason) if res.ok else (None, res.reason)


def isolated_msi_select(submission_path, dev_conns, eval_conns, limits=None, *,
                        build_name="build", syspath=()):
    """Run an MSIModel's fit()+select_order() in one isolated subprocess.
    Returns (order ndarray | None, reason)."""
    res = run_isolated("msi_select", submission_path, {},
                       {"dev_conns": _jsonable(dev_conns), "eval_conns": _jsonable(eval_conns)},
                       limits, build_name=build_name, syspath=syspath)
    return (res.arrays.get("order"), res.reason) if res.ok else (None, res.reason)


def _jsonable(conns):
    """Coerce connection dicts to JSON-safe form (numpy arrays/scalars -> lists/floats).
    Only allowed covariates + the measurement half are present (the parent already stripped truth)."""
    out = []
    for c in conns:
        d = {}
        for k, v in c.items():
            if isinstance(v, np.ndarray):
                d[k] = [float(x) for x in v.tolist()]
            elif isinstance(v, (np.floating, np.integer)):
                d[k] = float(v)
            else:
                d[k] = v
        out.append(d)
    return out
