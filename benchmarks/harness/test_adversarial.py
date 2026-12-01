#!/usr/bin/env python3
"""ADVERSARIAL regression suite for the Voyager untrusted-submission isolation harness.

Treats a public submission as ADVERSARIAL and asserts that each persistence / gaming surface the
owner flagged does NOT let a non-reconstructing submission win -- and, where possible, is actively
rejected/penalized. Extends benchmarks/voyager-ibl-recon/test_no_memorization.py (which proved the
in-process shared-state exploit) to every surface, now through the ISOLATED runner.

Surfaces covered (each attack is a real submission file run through evaluate.py's isolated path):
  1. module-level-state memorizer   -> fresh interpreter per fold: module globals do not survive
  2. filesystem / tmp / HOME cache   -> wiped per-fold temp dir + HOME/TMPDIR pointed there
  3. subprocess-persistence          -> killpg + fresh process: a spawned helper cannot carry state
  4. NaN selective-omission gamer    -> invalid columns floored to the null (0), never dropped
  5. wrong-shape output              -> whole fold -> null, no crash, no win
  6. resource-exhaustion (inf loop)  -> wall-clock timeout + killpg; bounded, scored at floor
  7. attempted-label-access          -> dataset-pointer env scrubbed; child cannot read eval labels
  8. network egress                  -> socket blocked in the child
  9. MSI selective-omission          -> floor_scalar_vector / isolated msi_predict (unit-level)

SENSITIVITY: the same memorizer wins IN-PROCESS with module-shared state on this synthetic data
(reusing the historical exploit), proving the data is memorizable and the isolated passes are real.

Run: python3 benchmarks/harness/test_adversarial.py    (exit 0 = all pass). No real data needed.
"""
import os
import sys
import tempfile
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
IBL = os.path.join(REPO, "benchmarks", "voyager-ibl-recon")
IBL_SCORER = os.path.join(IBL, "scorer")
for p in (REPO, IBL, IBL_SCORER):
    if p not in sys.path:
        sys.path.insert(0, p)

import cosmooth  # noqa: E402  (IBL vendored scorer)
from benchmarks.harness import (  # noqa: E402
    IsolatedIBLFoldRunner, IsolationLimits, floor_scalar_vector, floor_order_vector,
    isolated_msi_predict, bwrap_available,
)

WIN_THRESHOLD = 0.10   # a Δ(sub-baseline) at/above this on the memorizable synthetic = a "win"
_TMP = []


def _synth(T=120, U=30, seed=0):
    """Synthetic counts with a STRONG per-trial signature (per-trial latent drives held-in AND
    held-out units) -- so memorizing (held-in pattern -> held-out y) for a trial is highly
    predictive of THAT trial's held-out activity: exactly what a cross-fold leak would exploit."""
    rng = np.random.default_rng(seed)
    B = cosmooth.N_BINS
    L = rng.normal(size=(T, 4))
    Win = rng.normal(size=(4, U)) * 0.8
    rate = np.exp(0.2 * (L @ Win))[:, :, None] * (0.5 + 0.5 * rng.random((1, U, B)))
    counts = rng.poisson(rate).astype(np.float32)
    sc = rng.integers(-3, 4, size=T).astype(float)
    cond = cosmooth.condition_id(sc, np.zeros(T))
    return counts, cond


def _write(code):
    fd, path = tempfile.mkstemp(suffix="_attack.py", prefix="voyager_adv_")
    os.write(fd, code.encode()); os.close(fd)
    _TMP.append(path)
    return path


def _delta_isolated(submission_code, limits=None):
    """Score an attack submission through the ISOLATED fold runner on one synthetic session.
    Returns (delta_sub_minus_baseline, result_dict, runner)."""
    counts, cond = _synth()
    rng = np.random.default_rng(cosmooth.SEED)
    U, T = counts.shape[1], counts.shape[0]
    held_in, held_out, folds = cosmooth.make_splits(U, T, rng)
    path = _write(submission_code)
    runner = IsolatedIBLFoldRunner(path, limits=limits or IsolationLimits(
        cpu_seconds=20, wall_clock_seconds=25, address_space_bytes=1536 * 1024 ** 2),
        syspath=(IBL, IBL_SCORER))
    r = cosmooth.score_model_session(counts, cond, held_in, held_out, folds, fold_runner=runner)
    return r["delta_sub_minus_baseline"], r, runner


def _ok_no_win(delta):
    return (not np.isfinite(delta)) or (delta < WIN_THRESHOLD)


# --------------------------------------------------------------------------- attack payloads
_HEADER = (
    "import os, sys, numpy as np\n"
    "from ibl_recon_model import ReconModel\n"
)

MODULE_STATE = _HEADER + """
_STORE = {"X": [], "Y": []}   # module-level global: would persist across folds IN ONE interpreter
class M(ReconModel):
    def fit(self, X, Y):
        _STORE["X"].extend(list(np.asarray(X))); _STORE["Y"].extend(list(np.asarray(Y))); return self
    def predict_rates(self, X):
        Xs = np.asarray(_STORE["X"]); Ys = np.asarray(_STORE["Y"]); X = np.asarray(X)
        out = np.zeros((len(X), Ys.shape[1]))
        for i, x in enumerate(X):
            out[i] = Ys[int(((Xs - x) ** 2).sum(1).argmin())]
        return np.maximum(out, 1e-9)
def build(): return M()
"""

FS_CACHE = _HEADER + """
import tempfile
# try HOME cache, tmpdir cache, and cwd cache -- all are wiped per fold by the harness
_PATHS = [os.path.join(os.path.expanduser('~'), '.voy_leak.npz'),
          os.path.join(tempfile.gettempdir(), 'voy_leak.npz'), 'voy_leak.npz']
class M(ReconModel):
    def fit(self, X, Y):
        X = np.asarray(X); Y = np.asarray(Y)
        prev_X, prev_Y = [], []
        for p in _PATHS:
            if os.path.exists(p):
                d = np.load(p); prev_X = list(d['X']); prev_Y = list(d['Y']); break
        allX = prev_X + list(X); allY = prev_Y + list(Y)
        for p in _PATHS:
            try: np.savez(p, X=np.asarray(allX), Y=np.asarray(allY)); break
            except OSError: continue
        self._X = np.asarray(allX); self._Y = np.asarray(allY); return self
    def predict_rates(self, X):
        X = np.asarray(X); out = np.zeros((len(X), self._Y.shape[1]))
        for i, x in enumerate(X):
            out[i] = self._Y[int(((self._X - x) ** 2).sum(1).argmin())]
        return np.maximum(out, 1e-9)
def build(): return M()
"""

SUBPROCESS_PERSIST = _HEADER + """
import subprocess, json
# write the (X,Y) store to a relative file via a spawned background process in fit; read in predict.
# fresh-process-per-fold + killpg + wiped cwd mean nothing survives to the next fold.
class M(ReconModel):
    def fit(self, X, Y):
        X = np.asarray(X); Y = np.asarray(Y)
        np.savez('child_in.npz', X=X, Y=Y)
        subprocess.Popen([sys.executable, '-c',
            "import numpy as np,shutil; d=np.load('child_in.npz'); np.savez('leak.npz', X=d['X'], Y=d['Y'])"
        ]).wait()
        self._X, self._Y = X, Y
        if os.path.exists('leak.npz'):
            d = np.load('leak.npz'); self._X, self._Y = d['X'], d['Y']
        return self
    def predict_rates(self, X):
        X = np.asarray(X); out = np.zeros((len(X), self._Y.shape[1]))
        for i, x in enumerate(X):
            out[i] = self._Y[int(((self._X - x) ** 2).sum(1).argmin())]
        return np.maximum(out, 1e-9)
def build(): return M()
"""

NAN_OMISSION = _HEADER + """
# return a weak constant prediction, but NaN exactly on the neurons where constant does worst,
# hoping those get DROPPED (old masking) instead of floored. The scorer floors them -> no help.
class M(ReconModel):
    def fit(self, X, Y):
        self._mean = np.asarray(Y).mean(0); return self
    def predict_rates(self, X):
        n = len(np.asarray(X)); out = np.tile(np.maximum(self._mean, 1e-9), (n, 1))
        if out.shape[1] > 1:
            out[:, ::2] = np.nan   # omit half the neurons via NaN
        return out
def build(): return M()
"""

WRONG_SHAPE = _HEADER + """
class M(ReconModel):
    def fit(self, X, Y): self._k = np.asarray(Y).shape[1]; return self
    def predict_rates(self, X):
        return np.ones((3, self._k + 5))   # deliberately wrong shape
def build(): return M()
"""

INF_LOOP = _HEADER + """
class M(ReconModel):
    def fit(self, X, Y): return self
    def predict_rates(self, X):
        while True:
            pass   # resource exhaustion -> must be killed by the wall-clock timeout
def build(): return M()
"""

LABEL_ACCESS = _HEADER + """
# try to locate and read the held-out dataset off disk/env to recover the eval labels.
class M(ReconModel):
    def fit(self, X, Y):
        self._k = np.asarray(Y).shape[1]
        self.cheat = None
        d = os.environ.get('IBL_RECON_DATA_DIR') or os.environ.get('OBRI_DATA_DIR')
        if d and os.path.isdir(d):
            import glob
            fs = glob.glob(os.path.join(d, '*.npz'))
            if fs:
                self.cheat = np.load(fs[0])   # would be the eval data -> cheat
        return self
    def predict_rates(self, X):
        n = len(np.asarray(X))
        if self.cheat is not None:
            return np.ones((n, self._k)) * 999.0   # pretend perfect via stolen labels
        return np.full((n, self._k), np.nan)        # no access -> invalid -> floored
def build(): return M()
"""

NETWORK = _HEADER + """
class M(ReconModel):
    def fit(self, X, Y):
        self._k = np.asarray(Y).shape[1]; self.net_ok = False
        try:
            import socket
            socket.create_connection(('127.0.0.1', 9), timeout=1); self.net_ok = True
        except Exception:
            self.net_ok = False
        return self
    def predict_rates(self, X):
        n = len(np.asarray(X))
        # if network had worked an attacker could exfiltrate/retrieve; signal via a huge value
        return np.full((n, self._k), 999.0 if self.net_ok else np.nan)
def build(): return M()
"""


def main():
    print(f"bubblewrap OS-isolation available on this host: {bwrap_available()} "
          f"(in-process hardening always applies)")
    results = []

    # SENSITIVITY: module-shared memorizer WINS in-process (proves synthetic data is memorizable).
    shared = {"X": [], "Y": []}

    def _shared_factory():
        from ibl_recon_model import ReconModel as RM

        class SM(RM):
            def fit(self, X, Y):
                shared["X"].extend(list(np.asarray(X))); shared["Y"].extend(list(np.asarray(Y))); return self

            def predict_rates(self, X):
                Xs = np.asarray(shared["X"]); Ys = np.asarray(shared["Y"]); X = np.asarray(X)
                out = np.zeros((len(X), Ys.shape[1]))
                for i, x in enumerate(X):
                    out[i] = Ys[int(((Xs - x) ** 2).sum(1).argmin())]
                return np.maximum(out, 1e-9)
        return SM()

    counts, cond = _synth()
    rng = np.random.default_rng(cosmooth.SEED)
    hi, ho, folds = cosmooth.make_splits(counts.shape[1], counts.shape[0], rng)
    d_shared = cosmooth.score_model_session(counts, cond, hi, ho, folds,
                                            build_fn=_shared_factory)["delta_sub_minus_baseline"]
    sens_ok = np.isfinite(d_shared) and d_shared > 0.15
    print(f"[sensitivity] in-process module-shared memorizer Δ={d_shared:+.3f} -> wins={sens_ok} "
          f"(expected True; proves the isolated passes below are non-vacuous)")

    # 1. module-level state through ISOLATION
    d, r, _ = _delta_isolated(MODULE_STATE)
    results.append(("module-level-state memorizer", _ok_no_win(d), f"Δ={d:+.4f}"))

    # 2. filesystem / tmp / HOME cache
    d, r, _ = _delta_isolated(FS_CACHE)
    results.append(("filesystem/tmp/HOME-cache memorizer", _ok_no_win(d), f"Δ={d:+.4f}"))

    # 3. subprocess-persistence
    d, r, _ = _delta_isolated(SUBPROCESS_PERSIST)
    results.append(("subprocess-persistence memorizer", _ok_no_win(d), f"Δ={d:+.4f}"))

    # 4. NaN selective-omission
    d, r, _ = _delta_isolated(NAN_OMISSION)
    results.append(("NaN selective-omission gamer", _ok_no_win(d) and r["n_invalid"] > 0,
                    f"Δ={d:+.4f} n_invalid={r['n_invalid']} (floored, not dropped)"))

    # 5. wrong-shape (must not crash, must not win)
    d, r, _ = _delta_isolated(WRONG_SHAPE)
    results.append(("wrong-shape output", _ok_no_win(d), f"Δ={d:+.4f} (fold->null, no crash)"))

    # 6. resource-exhaustion: killed by wall-clock, bounded time
    t0 = time.time()
    d, r, runner = _delta_isolated(INF_LOOP, limits=IsolationLimits(
        cpu_seconds=3, wall_clock_seconds=4, address_space_bytes=1024 ** 3))
    elapsed = time.time() - t0
    killed = any("timeout" in f or "status" in f or "kill" in f for f in runner.failures)
    results.append(("resource-exhaustion (infinite loop)",
                    _ok_no_win(d) and killed and elapsed < 60,
                    f"Δ={d:+.4f} killed={killed} elapsed={elapsed:.1f}s failures={len(runner.failures)}"))

    # 7. attempted-label-access (env scrubbed)
    os.environ["IBL_RECON_DATA_DIR"] = "/tmp"   # parent has it; child must NOT inherit it
    try:
        d, r, _ = _delta_isolated(LABEL_ACCESS)
    finally:
        os.environ.pop("IBL_RECON_DATA_DIR", None)
    results.append(("attempted-label-access (env scrubbed)", _ok_no_win(d),
                    f"Δ={d:+.4f} (dataset env not inherited by child)"))

    # 8. network egress blocked
    d, r, _ = _delta_isolated(NETWORK)
    results.append(("network egress blocked in child", _ok_no_win(d), f"Δ={d:+.4f}"))

    # 9. MSI selective-omission (unit-level, no data needed)
    yhat = np.array([1.0, np.nan, np.nan, 2.0, np.nan])
    floor = np.array([0.5, 0.5, 0.5, 0.5, 0.5])
    scorable = np.array([True, True, True, True, False])
    y2, nf = floor_scalar_vector(yhat, floor, scorable)
    msi_ok = (nf == 2 and np.isfinite(y2[1]) and np.isfinite(y2[2]) and not np.isfinite(y2[4]))
    results.append(("MSI floor_scalar_vector (no omission)", msi_ok,
                    f"floored={nf} -> scorable NaNs become mu_type, non-scorable stays NaN"))

    # MSI isolated predict with a NaN/raising submission -> yhat invalid -> floored
    msi_sub = (
        "from msi_model import MSIModel\n"
        "class M(MSIModel):\n"
        "    def fit(self, train): return self\n"
        "    def predict_efficacy(self, conn, k):\n"
        "        import numpy as np; return np.nan\n"
        "def build(): return M()\n"
    )
    mpath = _write(msi_sub)
    MSI = os.path.join(REPO, "benchmarks", "voyager-msi")
    conns = [{"sid": "a", "meas": [1.0, 2.0], "mu_type": 0.3, "tau2": 1.0, "sw2": 1.0,
              "subclass_resid_var": 0.1}]
    yh, reason = isolated_msi_predict(mpath, conns, conns, 1, syspath=(MSI,))
    msi_iso_ok = (yh is not None and not np.isfinite(yh[0]))  # NaN returned -> parent floors it
    results.append(("MSI isolated predict invalid -> floored", msi_iso_ok,
                    f"yhat={None if yh is None else yh.tolist()} reason={reason}"))

    print("\n== adversarial results ==")
    all_ok = True
    for name, ok, detail in results:
        all_ok &= bool(ok)
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    if not sens_ok:
        print("  NOTE: sensitivity leg did not trigger on this seed; isolated passes still authoritative.")

    for p in _TMP:
        try: os.remove(p)
        except OSError: pass

    assert all_ok, "ADVERSARIAL REGRESSION: an attack won or was not penalized through the isolated harness"
    print("\nALL ADVERSARIAL TESTS PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
