"""
Voyager Bench toolkit -- architecture-neutral evaluation kit for the flagship
(Voyager Bench 001 -- Biological Neural Response Prediction, single-neuron Allen ephys).

Public surface:
    NeuralModel            -- the architecture-neutral adapter API (fit/predict/save/load)
    as_submission          -- wrap a NeuralModel for the FROZEN bench-001 scorer
    AdExModel, GLMModel    -- two reference baselines of different architecture classes
    build_record / validate / emit  -- standard result record

The frozen scoring rule (held-out spike-timing Gamma vs the within-type template, reliability
gating, baseline ladder) lives in benchmarks/obri-bench-001/ and is REUSED, not reimplemented.
"""
from .neural_model import NeuralModel, normalize_metadata
from .scorer_adapter import as_submission, load_frozen_evaluator
from .result_record import build_record, validate, emit

__all__ = [
    "NeuralModel", "normalize_metadata", "as_submission", "load_frozen_evaluator",
    "build_record", "validate", "emit",
]
