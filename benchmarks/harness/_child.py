#!/usr/bin/env python3
"""Isolated CHILD entrypoint for the Voyager untrusted-submission harness.

Spawned by isolation.run_isolated() as a FRESH interpreter per isolation unit (per CV fold for
IBL, per track for MSI). Everything in this process is UNTRUSTED once the submission module is
imported. Before that happens we harden the process in-place:

  1. resource.setrlimit  -- CPU seconds (SIGXCPU), address space, max file size, open fds.
  2. network block       -- socket.socket / create_connection / create_server raise OSError, so
                            urllib/requests/http cannot open a connection from pure-Python.
  3. working dir          -- chdir to the per-unit temp dir (parent sets cwd + HOME/TMPDIR here and
                            SCRUBS the dataset-pointer env vars), so a naive relative-path or
                            tempfile cache lives only in the wiped-per-unit dir, and the child
                            cannot find the dataset cache to read held-out targets off disk.

The child reads request.json + arrays.npz, runs the named driver over the submission, and writes
response.npz (allow_pickle=False) + status.json. It NEVER receives the held-out test targets.

Residual gaps that need OS-level isolation (a container / user namespace; see SECURITY.md): an
absolute-path write (e.g. /tmp, /dev/shm) by a determined attacker, a double-forked daemon that
escapes the process group, or a network call via a raw syscall (ctypes). run_isolated prepends a
bubblewrap profile (net+fs+pid namespaces) when the host allows unprivileged user namespaces; this
in-process hardening is the floor that always applies.
"""
import importlib.util
import json
import os
import resource
import sys


def _harden(limits, work):
    # 3. working dir (parent already set cwd+env; re-assert chdir defensively)
    try:
        os.chdir(work)
    except OSError:
        pass
    # 1. resource limits
    cpu = int(limits.get("cpu_seconds", 120))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 2))
    mem = int(limits.get("address_space_bytes", 2 * 1024 ** 3))
    for r in ("RLIMIT_AS",):
        try:
            resource.setrlimit(getattr(resource, r), (mem, mem))
        except (ValueError, OSError):
            pass
    try:
        fsz = int(limits.get("fsize_bytes", 256 * 1024 ** 2))
        resource.setrlimit(resource.RLIMIT_FSIZE, (fsz, fsz))
    except (ValueError, OSError):
        pass
    try:
        nof = int(limits.get("nofile", 256))
        resource.setrlimit(resource.RLIMIT_NOFILE, (nof, nof))
    except (ValueError, OSError):
        pass
    # 2. network block (pure-Python layer)
    import socket as _s

    class _BlockedSocket(_s.socket):
        def __init__(self, *a, **k):
            raise OSError("network is disabled inside the Voyager isolation harness")

    def _blocked(*a, **k):
        raise OSError("network is disabled inside the Voyager isolation harness")

    _s.socket = _BlockedSocket
    _s.create_connection = _blocked
    _s.create_server = _blocked
    try:
        _s.socketpair = _blocked
    except Exception:
        pass


def _write_status(work, payload):
    with open(os.path.join(work, "status.json"), "w") as fh:
        json.dump(payload, fh)


def main():
    work = sys.argv[1]
    with open(os.path.join(work, "request.json")) as fh:
        req = json.load(fh)
    _harden(req.get("limits", {}), work)

    # harness dir (for drivers) + the bench dirs the submission imports from
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    for p in req.get("syspath", []):
        if p and p not in sys.path:
            sys.path.insert(0, p)

    import numpy as np  # after rlimits so an allocation blow-up is capped
    import drivers      # trusted, shipped next to this file

    try:
        arrays = {}
        ap = os.path.join(work, "arrays.npz")
        if os.path.exists(ap):
            with np.load(ap, allow_pickle=False) as z:
                arrays = {k: z[k] for k in z.files}

        spec = importlib.util.spec_from_file_location("voyager_untrusted_submission", req["submission_path"])
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        build = getattr(mod, req.get("build_name", "build"))
        if not callable(build):
            raise AttributeError(f"submission must expose a callable {req.get('build_name', 'build')}()")

        driver = getattr(drivers, req["driver"])
        out = driver(build, arrays, req.get("meta", {}))
        if not isinstance(out, dict):
            raise TypeError("driver must return a dict[str, ndarray]")
        np.savez(os.path.join(work, "response.npz"), **{k: np.asarray(v) for k, v in out.items()})
        _write_status(work, {"ok": True})
    except MemoryError:
        _write_status(work, {"ok": False, "error": "MemoryError (address-space limit)"})
    except Exception as e:  # noqa: BLE001  -- any submission failure is a clean, penalized invalid
        import traceback
        _write_status(work, {"ok": False, "error": f"{type(e).__name__}: {e}",
                             "trace": traceback.format_exc()[-2000:]})


if __name__ == "__main__":
    main()
