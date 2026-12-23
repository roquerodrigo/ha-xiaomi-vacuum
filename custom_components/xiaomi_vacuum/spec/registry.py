"""Lookup from a device's model string to its :class:`ModelSpec`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..const import LOGGER  # noqa: TID252
from .b108gl import B108GL
from .c102gl import C102GL
from .d109gl import D109GL
from .e101gb import E101GB
from .ov21gl import OV21GL
from .ov71gl import OV71GL
from .rockrobo_v1 import ROCKROBO_V1

if TYPE_CHECKING:
    from .model_spec import ModelSpec

MODELS: dict[str, ModelSpec] = {
    D109GL.model: D109GL,
    B108GL.model: B108GL,
    OV21GL.model: OV21GL,
    OV71GL.model: OV71GL,
    E101GB.model: E101GB,
    C102GL.model: C102GL,
    ROCKROBO_V1.model: ROCKROBO_V1,
}

#: Tuple form for documentation / discovery-side checks.
SUPPORTED_MODELS: tuple[str, ...] = tuple(MODELS)

#: Fallback when neither the live handshake nor the cached snapshot supplies a
#: model (kept as the historical primary model).
DEFAULT_MODEL: str = D109GL.model


def get_spec(model: str | None) -> ModelSpec:
    """
    Resolve the spec for a model string, falling back to the default.

    An unknown model logs a warning and falls back to the X20 Max spec so that
    setup never hard-fails on a model we simply have not added yet; the
    behaviour may be partially wrong but local control stays usable.
    """
    if model and model in MODELS:
        return MODELS[model]
    LOGGER.warning(
        "Unknown vacuum model %r; falling back to %s. Open an issue if a new "
        "model needs to be added.",
        model,
        DEFAULT_MODEL,
    )
    return MODELS[DEFAULT_MODEL]
