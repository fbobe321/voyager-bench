"""Tests for EXP-REPRO-DEMO (the public reproducible demo).

Fast, data-free, deterministic. Verifies the demo's load-bearing claims hold:
  - the blind reconstruction reproduces the held-out OUTPUT and beats the null (E1),
  - it recovers the hidden MECHANISM markedly less well (E3) -> output != internal,
  - the leakage guard passes (candidate never reads hidden truth),
  - the three levels are reported separately with no collapsed global score.

Run: python -m pytest experiments/EXP-REPRO-DEMO/test_repro_demo.py -q
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from obri_rc.baselines import NullReconstructor, OBRIReconstructor
from obri_rc.leakage import check_no_param_leakage
from obri_rc.task import HiddenStateTask


def _t1_card():
    task = HiddenStateTask(seed=0)
    # tiny fit: fast but enough to expose the dissociation deterministically
    card = task.evaluate(OBRIReconstructor(restarts=1, maxiter=20))
    null = task.evaluate(NullReconstructor())
    ok, reason = check_no_param_leakage(task)
    return card, null, ok, reason


def test_output_high_and_beats_null():
    card, null, _, _ = _t1_card()
    assert card["E1_output"]["corr"] >= 0.90
    assert card["E1_output"]["corr"] - null["E1_output"]["corr"] >= 0.5


def test_output_exceeds_internal_recovery():
    # the headline: near-perfect output, much weaker internal (W) recovery
    card, _, _, _ = _t1_card()
    e1 = card["E1_output"]["corr"]
    w_corr = card["E3_mechanistic"]["W"]["corr"]
    assert e1 - w_corr >= 0.20


def test_leakage_guard_passes():
    _, _, ok, reason = _t1_card()
    assert ok, reason


def test_three_levels_no_global_score():
    card, _, _, _ = _t1_card()
    assert {"E1_output", "E2_functional", "E3_mechanistic"}.issubset(card)
    assert "composite" not in card and "global_score" not in card
