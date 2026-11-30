"""
Voyager Bench toolkit -- the architecture-NEUTRAL model adapter API.

`NeuralModel` is the single interface every submission implements, regardless of
architecture (biophysical ODE, GLM, RNN, transformer, lookup table...). The Voyager
Bench evaluator fits it, runs it on held-out inputs, and scores it with the FROZEN
bench-001 metric (held-out spike-timing Gamma vs the within-type template, gated on the
per-cell reliability ceiling). The scoring rule is NOT reimplemented here -- the adapter
feeds a NeuralModel through `benchmarks/obri-bench-001/evaluate.py` verbatim.

======================================================================================
SINGLE-NEURON EPHYS I/O CONTRACT  (Voyager Bench 001 -- Biological Neural Response Prediction)
======================================================================================

A model is given a current-clamp recording of ONE real neuron (the "fit epoch") and must
predict how that SAME neuron responds to a *different*, held-out injected-current waveform
it never saw during fitting. All models receive the SAME input information (PRD 6.4 -- no
unequal-information comparisons): the fit epoch's stimulus + recorded response, and, at
prediction time, the held-out stimulus ONLY (never the held-out response).

------------------------------------------------------------------ fit(training_data)
`training_data` is a dict describing the cell's fit recording (bench-001 "Noise-1" epoch):

    {
      "cell_id": str,                 # Allen specimen id
      "cre":     str,                 # cre-line / cell-type label
      "layer":   str,                 # cortical layer label
      "epoch_s": [t0, t1],            # scored window, seconds (e.g. [10.0, 21.0])
      "noise1_sweeps": [              # one or more repeats of the fit stimulus
         {
           "sweep":      int,         # Allen sweep number
           "i_pA":       float[n],    # INJECTED CURRENT waveform, picoamperes (pA)
           "v_mV":       float[n],    # recorded membrane voltage, millivolts (mV)
           "t_s":        float[n],    # timestamps, seconds, epoch-relative (start 0)
           "dt_s":       float,       # sampling interval, seconds
           "dt_ms":      float,       # sampling interval, milliseconds (dt_s * 1e3)
           "spk_t_s":    float[k],    # detected spike times, seconds (epoch-relative)
           "spk_t_ms":   float[k],    # detected spike times, milliseconds
           "t_total_s":  float,       # epoch duration, seconds (t1 - t0)
         }, ...
      ]
    }

    Sampling rate = 1 / dt_s  (Hz). bench-001 fit dt ~ 0.2 ms; i.e. ~5 kHz after frozen
    decimation. Current is in pA, voltage in mV, time in s. Return nothing; store state
    on the model instance (or return a handle -- the adapter keeps the instance either way).

------------------------------------------------------------------ predict(inputs, metadata)
Called once per held-out sweep.

    inputs   = float[n]  INJECTED CURRENT waveform for the held-out sweep, picoamperes (pA).
    metadata = {
        "sweep":      int,
        "dt_s":       float,          # sampling interval, seconds
        "dt_ms":      float,          # sampling interval, milliseconds
        "t_s":        float[n],       # timestamps, seconds, epoch-relative
        "t_total_s":  float,          # epoch duration, seconds
        "units": {"current": "pA", "voltage": "mV", "time": "s"},
    }

    The model NEVER receives the held-out response. It must return its PREDICTED response
    as ONE of (all accepted by the frozen scorer's normalizer):

        * {"spike_times_s":  float[k]}          predicted spike times, seconds   (preferred)
        * {"spike_times_ms": float[k]}          predicted spike times, milliseconds
        * {"voltage_mV": float[n], "dt_ms": dt} predicted voltage trajectory (mV); the frozen
                                                scorer detects spikes at the frozen threshold
                                                (-20 mV, 2 ms refractory)
        * float[k]                              bare array == spike times in milliseconds

    "voltage trajectory (mV) and/or spike times (s)" -- a model may return either channel;
    the frozen metric scores spike TIMING (Gamma, Delta=3 ms). Returning voltage lets the
    frozen detector derive the spikes with the exact bench thresholds.

------------------------------------------------------------------ save(path) / load(path)
`save(path)` persists fitted state so an evaluation is reproducible without refitting;
`load(path)` (classmethod) restores it. Format is the model's choice (json/npz/pickle) --
the toolkit only requires round-trip fidelity, which `selftest` checks.

FIDELITY != MECHANISM (VB-13): a Gamma score measures held-out input->output timing
agreement. It is NOT a claim of biological reconstruction, emulation, identity, or
mechanism. See README.md.
"""
from __future__ import annotations

import abc
from typing import Any, Mapping, Sequence, Union

# A prediction is any form the frozen scorer's normalizer accepts.
Prediction = Union[Mapping[str, Any], Sequence[float]]


class NeuralModel(abc.ABC):
    """Architecture-neutral single-neuron response-prediction model.

    Subclasses declare their architecture CLASS (biophysical / statistical / ...) and
    training method for the result record; the four methods below are the whole contract.
    """

    #: Human-readable architecture family, e.g. "biophysical-ode", "statistical-glm",
    #: "recurrent-nn". Surfaced in the standard result record (fidelity vs efficiency).
    architecture: str = "unspecified"

    #: Short description of how the model is fit, e.g. "differential-evolution Gamma fit",
    #: "ridge-regression linear-nonlinear". Surfaced in the result record.
    training_method: str = "unspecified"

    @abc.abstractmethod
    def fit(self, training_data: Mapping[str, Any]) -> "NeuralModel":
        """Fit on the cell's fit epoch (see module docstring for the exact schema).
        Return self (or a handle); the adapter retains the instance."""

    @abc.abstractmethod
    def predict(self, inputs: Sequence[float], metadata: Mapping[str, Any]) -> Prediction:
        """Predict the held-out response to `inputs` (injected current, pA). Return spike
        times and/or a voltage trajectory in one of the accepted forms."""

    @abc.abstractmethod
    def save(self, path: str) -> None:
        """Persist fitted state to `path` so it can be restored without refitting."""

    @classmethod
    @abc.abstractmethod
    def load(cls, path: str) -> "NeuralModel":
        """Restore a model previously written by `save`."""

    # -- optional, for the efficiency half of the result record ---------------------
    def n_params(self) -> int:
        """Number of fitted parameters (for the efficiency record). Override if countable;
        default 0 means 'not reported'."""
        return 0


def normalize_metadata(stimulus: Mapping[str, Any]) -> dict:
    """Build the `metadata` dict passed to NeuralModel.predict from a bench stimulus dict.
    Kept here so the adapter and the synthetic smoke build it identically."""
    return {
        "sweep": stimulus.get("sweep"),
        "dt_s": stimulus["dt_s"],
        "dt_ms": stimulus.get("dt_ms", stimulus["dt_s"] * 1e3),
        "t_s": stimulus.get("t_s"),
        "t_total_s": stimulus["t_total_s"],
        "units": {"current": "pA", "voltage": "mV", "time": "s"},
    }
