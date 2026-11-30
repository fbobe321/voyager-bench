"""Shared bootstrap for OBRI skills — makes the in-repo CLI backend importable.

Every skill's ``run.py`` reuses the single source of truth in
``scripts/obri_cli.py`` (which itself wraps the portable ORKB snapshot, the
manifest-schema adapter, and EXP-REPRO-DEMO). No skill re-implements tool logic.
Offline, stdlib + existing project deps only.
"""
from __future__ import annotations

import os
import sys

# skills/_common.py -> repo root is one level up.
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


def obri_cli():
    from scripts import obri_cli as _cli  # noqa: E402
    return _cli
