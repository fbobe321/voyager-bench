"""Voyager Bench reference baselines (two distinct architecture classes, one interface)."""
from .adex_model import AdExModel
from .glm_model import GLMModel

#: name -> factory, used by the CLI `--model <name>` shorthand and the registry.
REFERENCE_BASELINES = {
    "adex": ("benchmarks.toolkit.baselines.adex_model", "AdExModel", "biophysical-ode"),
    "glm": ("benchmarks.toolkit.baselines.glm_model", "GLMModel", "statistical-glm"),
}

__all__ = ["AdExModel", "GLMModel", "REFERENCE_BASELINES"]
