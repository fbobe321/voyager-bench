#!/usr/bin/env python3
"""benchmarks.harness -- shared UNTRUSTED-submission execution harness for Voyager Bench.

Public submissions are ADVERSARIAL. This package runs each isolation unit (one IBL CV fold, one
MSI track) in a fresh hardened subprocess (rlimit + wall-clock timeout + killpg + network block +
wiped per-unit temp dir + scrubbed dataset env; optional bubblewrap net/fs/pid namespaces where
the host allows unprivileged user namespaces), and coerces invalid predictions to the scorer floor
so selective omission cannot help. The scorer holds the eval labels and runs in the TRUSTED parent;
the submission never receives the held-out test targets. See SECURITY.md.

Nothing here auto-executes external code -- the benchmarks gate it behind an explicit env opt-in
and independent security review.
"""
from .isolation import (  # noqa: F401
    IsolationLimits,
    IsolationResult,
    IsolatedIBLFoldRunner,
    bwrap_available,
    isolated_msi_predict,
    isolated_msi_select,
    run_isolated,
)
from .sanitize import coerce_matrix, floor_order_vector, floor_scalar_vector  # noqa: F401

TRUSTED = "trusted"      # reference/baseline path: in-process, fast, byte-identical
UNTRUSTED = "untrusted"  # external submissions: through the isolated harness, gated on review
