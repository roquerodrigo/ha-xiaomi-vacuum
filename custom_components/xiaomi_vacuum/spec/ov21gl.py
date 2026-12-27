"""
Spec for the Xiaomi Robot Vacuum 5 Pro — ``xiaomi.vacuum.ov21gl``.

Source: ``urn:miot-spec-v2:device:vacuum:0000A006:xiaomi-ov21gl:2``.

Every property and action this integration uses on the X20 Max (``d109gl.py``)
is published at the same address, with the same format, access and values, and
the 5 Pro ships with an auto-wash dock too, so the spec is derived from it and
keeps the dock settings and actions. The differences:

- status publishes three extra codes, the same as the S40 Pro (22
  StationAssistingCleaning, 23 StationAssistingCleaned, 24
  GoChargeInStationAssistingCleaning), not yet observed on a 5 Pro
- leaving the dock for a clean raises 100028 for a few seconds, which
  ``_NOTICE_FAULTS`` keeps on the error sensors without forcing ERROR
- no custom cleanings: the action and its list are only verified on the X20 Max
- no fault history: the event that files the faults has not been observed
- zone cleaning, remote control and the dock actions are inherited: the spec
  publishes them at the X20 Max's addresses, not yet confirmed on a 5 Pro
"""

from dataclasses import replace

from .d109gl import D109GL
from .property import Property
from .status_slug import StatusSlug

# Observed on a physical unit, firmware 4.5.8_0183, on 23 December 2026:
# published with status 4 (sweeping) at two of three starts from the dock, once for 9 s
# and once for 29 s, while the robot cleaned normally. A start away from the
# dock did not raise it. The Xiaomi cloud has no text for it.
_NOTICE_FAULTS = frozenset({100028})

OV21GL = replace(
    D109GL,
    model="xiaomi.vacuum.ov21gl",
    name="Xiaomi Robot Vacuum 5 Pro",
    # The area is in hundredths of a square metre.
    cleaning_area_per_square_meter=100,
    actions=replace(D109GL.actions, start_user_define_sweep=None),
    status={
        **D109GL.status,
        22: StatusSlug.STATION_ASSISTING_CLEANING,
        23: StatusSlug.STATION_ASSISTING_CLEANED,
        24: StatusSlug.GO_CHARGE_IN_STATION_ASSISTING_CLEANING,
    },
    property_mapping={
        name: binding
        for name, binding in D109GL.property_mapping.items()
        if name is not Property.USER_DEFINE_SWEEP_CONFIG
    },
    fault_event=None,
    notice_fault_codes=_NOTICE_FAULTS,
)
