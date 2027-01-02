"""
Per-model MIoT spec for the supported Xiaomi vacuums.

Each :class:`ModelSpec` bundles everything that differs between the supported
models (currently the X20 Max ``d109gl``, the 5 Pro ``ov21gl``, the S20+
``b108gl``, the S40 Pro ``ov71gl``, the S40C ``e101gb``, the Dreame-built X20+
``c102gl`` and the Roborock-built Mi Robot Vacuum ``rockrobo.vacuum.v1``): the
property mapping (SIID/PIID, or a miIO getter and field for a model that
predates MIoT), the action mapping, the status-code table, the enumerations
exposed as selects, the device protocol and the room-cleaning, fault and map
formats. Which entities and ``send_command`` names a model gets is derived
from the properties it maps and the actions it defines.

The models are siblings but their published miot-spec instances diverge
enough that a single shared mapping is wrong. Adding a model means adding one
module here and registering it in :mod:`.registry` — see ``ADDING_A_MODEL.md``.
"""

from .addresses import (
    ActionBinding,
    MiioCommand,
    MiioCommands,
    MiioFieldBinding,
    MiotActionAddress,
    MiotActionInputAddress,
    MiotEventAddress,
    MiotPropertyAddress,
    MiotPropertyBinding,
    MiotSegmentCleanAddress,
    PropertyBinding,
    is_miio_action,
    is_miio_field,
)
from .b108gl import B108GL
from .c102gl import C102GL
from .cleaning_job_signal import CleaningJobSignal
from .d109gl import D109GL
from .device_protocol import (
    DeviceProtocol,
    DeviceProtocolError,
    MiioProtocol,
    MiotProtocol,
)
from .e101gb import E101GB
from .entity_key import EntityKey
from .fault_reading import FaultIdsReading, FaultReading, PlainFaultReading
from .map_format import DreameMapFormat, MapFormat, XiaomiMapFormat
from .model_actions import ModelActions
from .model_spec import (
    MAPPING_FIELDS,
    ModelSpec,
)
from .ov21gl import OV21GL
from .ov71gl import OV71GL
from .property import Property
from .registry import DEFAULT_MODEL, MODELS, SUPPORTED_MODELS, get_spec
from .rockrobo_v1 import ROCKROBO_V1
from .room_cleaning import (
    ConfigThenCustomSweep,
    DirectRoomSweep,
    DreameSegmentClean,
    RoomCleaning,
    RoomCleaningError,
)
from .status_catalog import CANONICAL_STATUSES, STATUS_MEANINGS
from .status_meaning import StatusMeaning
from .status_slug import StatusSlug
from .zone_cleaning import DreameZoneClean, ZoneCleaning

__all__ = [
    "B108GL",
    "C102GL",
    "CANONICAL_STATUSES",
    "D109GL",
    "DEFAULT_MODEL",
    "E101GB",
    "MAPPING_FIELDS",
    "MODELS",
    "OV21GL",
    "OV71GL",
    "ROCKROBO_V1",
    "STATUS_MEANINGS",
    "SUPPORTED_MODELS",
    "ActionBinding",
    "CleaningJobSignal",
    "ConfigThenCustomSweep",
    "DeviceProtocol",
    "DeviceProtocolError",
    "DirectRoomSweep",
    "DreameMapFormat",
    "DreameSegmentClean",
    "DreameZoneClean",
    "EntityKey",
    "FaultIdsReading",
    "FaultReading",
    "MapFormat",
    "MiioCommand",
    "MiioCommands",
    "MiioFieldBinding",
    "MiioProtocol",
    "MiotActionAddress",
    "MiotActionInputAddress",
    "MiotEventAddress",
    "MiotPropertyAddress",
    "MiotPropertyBinding",
    "MiotProtocol",
    "MiotSegmentCleanAddress",
    "ModelActions",
    "ModelSpec",
    "PlainFaultReading",
    "Property",
    "PropertyBinding",
    "RoomCleaning",
    "RoomCleaningError",
    "StatusMeaning",
    "StatusSlug",
    "XiaomiMapFormat",
    "ZoneCleaning",
    "get_spec",
    "is_miio_action",
    "is_miio_field",
]
