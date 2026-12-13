"""Action addresses for one vacuum model."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .addresses import ActionBinding, MiotActionInputAddress


@dataclass(frozen=True)
class ModelActions:
    """
    How each action reaches the device.

    A MIoT action is a ``{siid, aiid}`` address (plus ``in_piid`` for the ones
    taking an input); a model that predates MIoT gives a tuple of named miIO
    commands instead (see :class:`~.addresses.MiioCommand`).
    """

    start_sweep: ActionBinding
    stop_sweeping: ActionBinding
    return_home: ActionBinding
    pause_sweeping: ActionBinding
    continue_sweep: ActionBinding
    identify: ActionBinding
    # Mode-specific starts. The Xiaomi in-house models publish one action per
    # sweep/mop mode; Dreame-built models (X20+) have none and start in the mode
    # selected in the app instead.
    start_only_sweep: ActionBinding | None = None
    start_mop: ActionBinding | None = None
    start_sweep_mop: ActionBinding | None = None
    start_zone_sweep: MiotActionInputAddress | None = None
    start_user_define_sweep: MiotActionInputAddress | None = None
    # Driving the robot by hand: enter the mode, send button presses and
    # releases (the codes of ``ModelSpec.remote_buttons``), leave the mode.
    enter_remote: ActionBinding | None = None
    remote_control: MiotActionInputAddress | None = None
    exit_remote: ActionBinding | None = None
    # Dock-only actions; None when the model has no such hardware (S20+).
    start_dust_arrest: ActionBinding | None = None
    start_mop_wash: ActionBinding | None = None
    start_dry: ActionBinding | None = None
    stop_mop_wash: ActionBinding | None = None
    stop_dry: ActionBinding | None = None
    # Consumable life resets; None when the model publishes no reset action.
    reset_main_brush: ActionBinding | None = None
    reset_side_brush: ActionBinding | None = None
    reset_filter: ActionBinding | None = None
    reset_mop: ActionBinding | None = None
    reset_sensor_dirty: ActionBinding | None = None
