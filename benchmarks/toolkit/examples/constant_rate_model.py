"""
A TRIVIAL external NeuralModel — the "hello world" an unfamiliar agent writes first.

It implements the architecture-neutral `NeuralModel` interface (fit / predict / save /
load) with the simplest possible strategy: measure the cell's mean firing *rate* on the
fit epoch, then on any held-out stimulus emit a regular spike train at that same rate
(ignoring the stimulus waveform entirely). It is a deliberately weak, rate-only predictor
— it captures nothing about the input->output transformation, so it is expected to score
AT OR BELOW the within-type template (a NEGATIVE control, by design).

Its only job is to prove that a model written from OUTSIDE the toolkit — knowing only the
`NeuralModel` contract documented in `neural_model.py` / `README.md` — flows through the
exact same adapter + frozen scorer as the bundled reference baselines.

Run it through the one interface:
    <venv>/bin/python benchmarks/toolkit/cli.py evaluate OBRI-BENCH-001 \
        --model benchmarks/toolkit/examples/constant_rate_model.py --max-cells 1

The CLI resolves this file via its module-level `build()` factory (below).
"""
from __future__ import annotations

import json
from typing import Any, Mapping, Sequence

# Import the interface the same way any external user would: from the installed toolkit.
try:
    from benchmarks.toolkit.neural_model import NeuralModel
except ImportError:  # running the file directly from inside the toolkit tree
    import os
    import sys
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
    from benchmarks.toolkit.neural_model import NeuralModel


class ConstantRateModel(NeuralModel):
    """Emit a regular spike train at the fit epoch's mean rate; ignore the stimulus."""

    architecture = "rate-only-null"
    training_method = "mean-rate estimate from fit-epoch spike counts"

    def __init__(self) -> None:
        self.rate_hz: float = 0.0

    def fit(self, training_data: Mapping[str, Any]) -> "ConstantRateModel":
        sweeps = training_data.get("noise1_sweeps", [])
        n_spikes = 0
        total_s = 0.0
        for sw in sweeps:
            spk = sw.get("spk_t_s")
            if spk is None:
                spk_ms = sw.get("spk_t_ms", [])
                n_spikes += len(spk_ms)
            else:
                n_spikes += len(spk)
            total_s += float(sw.get("t_total_s", 0.0))
        self.rate_hz = (n_spikes / total_s) if total_s > 0 else 0.0
        return self

    def predict(self, inputs: Sequence[float], metadata: Mapping[str, Any]) -> dict:
        """Regular train at the fitted mean rate over the held-out epoch (stimulus ignored)."""
        total_s = float(metadata.get("t_total_s", 0.0))
        if self.rate_hz <= 0 or total_s <= 0:
            return {"spike_times_s": []}
        isi = 1.0 / self.rate_hz
        times, t = [], isi
        while t < total_s:
            times.append(round(t, 6))
            t += isi
        return {"spike_times_s": times}

    def save(self, path: str) -> None:
        with open(path, "w") as fh:
            json.dump({"rate_hz": self.rate_hz}, fh)

    @classmethod
    def load(cls, path: str) -> "ConstantRateModel":
        obj = cls()
        with open(path) as fh:
            obj.rate_hz = float(json.load(fh)["rate_hz"])
        return obj

    def n_params(self) -> int:
        return 1  # the single fitted rate


def build() -> ConstantRateModel:
    """Factory the voyager-bench CLI calls for a `--model path/to/this_file.py` spec."""
    return ConstantRateModel()
