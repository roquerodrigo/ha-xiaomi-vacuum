"""Local device client for xiaomi_vacuum."""

import json
from typing import TYPE_CHECKING, cast

from xiaomi_vacuum_sdk import (
    ActionAddress,
    MiotAckTimeoutError,
    MiotClient,
    MiotDeviceError,
    MiotError,
    PropertyAddress,
    PropertyValue,
)

from ..cloud import XiaomiCloudError
from ..const import LOGGER
from ..spec import DeviceProtocolError, Property, RoomCleaningError, is_miio_field
from .exceptions import (
    XiaomiVacuumApiClientCommunicationError,
    XiaomiVacuumApiClientError,
)
from .parsers import parse_custom_cleanings, parse_device_info, parse_state

if TYPE_CHECKING:
    from collections.abc import Awaitable, Sequence

    from ..cloud import XiaomiCloud
    from ..models import (
        CleaningZone,
        CustomCleaning,
        JsonObject,
        JsonValue,
        VacuumState,
        XiaomiVacuumDeviceInfo,
    )
    from ..spec import ActionBinding, MiotActionAddress, ModelSpec

# Xiaomi vacuums routinely take >5 s to ack action commands (start / pause /
# room-sweep) — the device is busy spinning up and misses the default read
# window, surfacing as `-9999 user ack timeout`. 10 s is a forgiving middle
# ground that avoids most spurious failures without making a genuinely-offline
# device feel unresponsive.
_DEVICE_TIMEOUT_SECONDS = 10.0

# They name the rooms of a house or the account, and logs end in public issues.
_PRIVATE_PROPERTIES = frozenset(
    {
        Property.MAP_OBJ_NAME,
        Property.ROOM_INFORMATION,
        Property.USER_DEFINE_SWEEP_CONFIG,
    }
)


class XiaomiVacuumApiClient:
    """
    Local device client backed by ``xiaomi-vacuum-sdk`` for one model.

    Reading, writing and invoking the spec's properties and actions go through
    the model's device protocol (``spec.protocol``); the client keeps the error
    policy around them.
    """

    def __init__(
        self, host: str, token: str, spec: ModelSpec, cloud: XiaomiCloud | None = None
    ) -> None:
        """
        Initialize the client of a vacuum, without connecting.

        With a Xiaomi account, the flows that local UDP mishandles (the room
        cleaning of the S20+) go through it, as in the Mi Home app.
        """
        self._spec = spec
        self._protocol = spec.protocol
        self._client = MiotClient(host, token, timeout=_DEVICE_TIMEOUT_SECONDS)
        self._cloud = cloud
        self._is_closed = False

    async def async_close(self) -> None:
        """Release the socket, at once or when the operation in flight ends."""
        self._is_closed = True
        await self._client.close()

    async def _run[T](self, operation: Awaitable[T]) -> T:
        """Await one SDK call, normalizing errors to the integration types."""
        try:
            return await operation
        except DeviceProtocolError as exception:
            raise XiaomiVacuumApiClientError(str(exception)) from exception
        except MiotDeviceError as exception:
            # It answered, so it is neither offline nor out of the network.
            msg = f"The vacuum refused: {exception}"
            raise XiaomiVacuumApiClientError(msg) from exception
        except MiotError as exception:
            raise XiaomiVacuumApiClientCommunicationError(str(exception)) from exception
        except OSError as exception:
            # The library lets the errors of the socket through, such as the one
            # of a network that is not up yet while Home Assistant starts.
            msg = f"Failed to reach the vacuum: {exception.strerror or exception}"
            raise XiaomiVacuumApiClientCommunicationError(msg) from exception
        except Exception as exception:  # pylint: disable=broad-except
            msg = f"Unexpected error: {exception}"
            raise XiaomiVacuumApiClientError(msg) from exception
        finally:
            if self._is_closed:
                # The library opens another socket to retry what was in flight.
                await self._client.close()

    async def _run_action(self, operation: Awaitable[JsonValue]) -> None:
        """Run an action, normalizing its errors and tolerating a late ack."""
        await self._run(_ignore_late_ack(operation))

    async def async_get_info(self) -> XiaomiVacuumDeviceInfo:
        """Read the identity of the vacuum: model, MAC address and firmware."""
        return await self._run(self._read_info())

    async def async_get_state(self) -> VacuumState:
        """Read every property of the model that is polled."""
        return await self._run(self._read_state())

    async def _read_info(self) -> XiaomiVacuumDeviceInfo:
        return parse_device_info(await self._client.info())

    async def _read_state(self) -> VacuumState:
        values = await self._protocol.async_read_state(self._client, self._spec)
        LOGGER.debug(
            "Polled values: %s",
            {
                name: value
                for name, value in values.items()
                if name not in _PRIVATE_PROPERTIES
            },
        )

        return parse_state(values, self._spec)

    async def _run_spec_action(self, action: ActionBinding) -> None:
        """Run each device call of a spec action, tolerating late acks."""
        try:
            steps = self._protocol.action_steps(self._client, action)
        except DeviceProtocolError as exception:
            raise XiaomiVacuumApiClientError(str(exception)) from exception

        for step in steps:
            await self._run_action(step())

    async def async_start(self) -> None:
        """Start sweeping."""
        await self._run_spec_action(self._spec.actions.start_sweep)

    async def async_continue(self) -> None:
        """Resume a paused job (keeps the current task instead of restarting)."""
        await self._run_spec_action(self._spec.actions.continue_sweep)

    async def async_pause(self) -> None:
        """Pause current job."""
        await self._run_spec_action(self._spec.actions.pause_sweeping)

    async def async_stop(self) -> None:
        """Stop current job."""
        await self._run_spec_action(self._spec.actions.stop_sweeping)

    async def async_return_home(self) -> None:
        """Stop and return to dock."""
        await self._run_spec_action(self._spec.actions.return_home)

    async def async_locate(self) -> None:
        """Identify (beep + light)."""
        await self._run_spec_action(self._spec.actions.identify)

    async def async_run_action(self, action: ActionBinding) -> None:
        """Invoke a parameterless spec action (buttons and send_command)."""
        await self._run_spec_action(action)

    async def async_set_fan_speed(self, fan_speed: str) -> None:
        """Set fan speed by label (Silent/Basic/Strong/Full Speed)."""
        speeds = self._spec.fan_speeds
        if fan_speed not in speeds:
            msg = f"Unknown fan speed: {fan_speed}"
            raise XiaomiVacuumApiClientError(msg)

        await self.async_set_property(Property.FAN_SPEED, value=speeds[fan_speed])

    async def async_set_property(self, name: Property, *, value: bool | int) -> None:
        """Set a property by mapping name, encoded as its binding says."""
        await self._run(
            self._protocol.async_write_property(
                self._client, self._spec, name, value=value
            )
        )

    async def async_clean_segments(
        self, segment_ids: list[str], room_information: str | None = None
    ) -> None:
        """Start cleaning specific rooms with the model's room-cleaning flow."""
        room_cleaning = self._spec.room_cleaning
        if room_cleaning is None:
            msg = "Failed to clean rooms: this model has no room cleaning"
            raise XiaomiVacuumApiClientError(msg)

        try:
            await room_cleaning.async_start(self, segment_ids, room_information)
        except RoomCleaningError as exception:
            raise XiaomiVacuumApiClientError(str(exception)) from exception

    async def async_call_action_with_params(
        self, action: MiotActionAddress, params: list[JsonValue]
    ) -> None:
        """Invoke an action with input params, tolerating the device's late acks."""
        await self._run_action(self._client.call_action(_address(action), params))

    async def async_read_properties(
        self, names: Sequence[Property]
    ) -> dict[str, PropertyValue]:
        """Read the current value of the mapped properties among ``names``."""
        return await self._run(
            self._protocol.async_read_properties(self._client, self._spec, names)
        )

    async def async_clean_zones(
        self, zones: Sequence[CleaningZone], repeats: int | None = None
    ) -> None:
        """
        Start cleaning rectangular zones, optionally setting the repeat count.

        The device acknowledges any ``start-zone-sweep`` payload with ``code: 0``
        but only moves for the block list the Mi Home plugin sends; repeats are
        not part of that payload, so they go to the clean-times property first.
        A model with a flow of its own (``zone_cleaning``) uses that instead.
        """
        if (zone_cleaning := self._spec.zone_cleaning) is not None:
            try:
                await zone_cleaning.async_start(self, zones, repeats)
            except RoomCleaningError as exception:
                raise XiaomiVacuumApiClientError(str(exception)) from exception
            return

        action = self._spec.actions.start_zone_sweep
        if action is None:
            msg = "Failed to clean zones: this model has no zone-sweep action"
            raise XiaomiVacuumApiClientError(msg)

        if repeats is not None:
            await self.async_set_property(Property.CLEAN_TIMES, value=repeats)

        blocks = json.dumps(
            [_zone_block(zone) for zone in zones], separators=(",", ":")
        )
        payload: list[JsonValue] = [{"piid": action["in_piid"], "value": blocks}]
        LOGGER.debug("Calling start-zone-sweep with %s zone(s)", len(zones))
        await self._run_action(self._client.call_action(_address(action), payload))

    async def async_send_remote_button(self, button: int) -> None:
        """Send one button press or release to a robot in remote-control mode."""
        action = self._spec.actions.remote_control
        if action is None:
            msg = "Failed to send remote button: this model has no remote control"
            raise XiaomiVacuumApiClientError(msg)

        payload: list[JsonValue] = [{"piid": action["in_piid"], "value": button}]
        await self._run_action(self._client.call_action(_address(action), payload))

    async def async_get_custom_cleanings(self) -> tuple[CustomCleaning, ...] | None:
        """Read the cleanings saved in the app, ``None`` for an unreadable reply."""
        binding = self._spec.property_mapping.get(Property.USER_DEFINE_SWEEP_CONFIG)
        if binding is None or is_miio_field(binding):
            msg = "Failed to read custom cleanings: this model has no custom cleanings"
            raise XiaomiVacuumApiClientError(msg)

        address = PropertyAddress(siid=binding["siid"], piid=binding["piid"])
        values = await self._run(self._client.get_properties({"config": address}))

        return parse_custom_cleanings(values.get("config"))

    async def async_start_custom_cleaning(self, cleaning: CustomCleaning) -> None:
        """Start a custom cleaning saved in the Mi Home app."""
        action = self._spec.actions.start_user_define_sweep
        if action is None:
            msg = "Failed to start custom cleaning: this model has no custom cleanings"
            raise XiaomiVacuumApiClientError(msg)

        payload: list[JsonValue] = [
            {"piid": action["in_piid"], "value": cleaning.identifier}
        ]
        LOGGER.debug("Calling start-user-define-sweep")
        await self._run_action(self._client.call_action(_address(action), payload))

    async def async_call_action_reliably(
        self, action: MiotActionAddress, params: list[str]
    ) -> None:
        """
        Invoke a MIoT action, preferring the cloud when a session is available.

        The cloud path (reliable TCP) is used for actions that local UDP
        mishandles on flaky Wi-Fi — multi-step flows like the S20+ room-clean,
        where a single ``-9999`` on the first step would otherwise leave the
        second step running uselessly. When no cloud session is configured we
        fall back to the local path (with its ack-timeout tolerance).
        """
        if not await self._call_through_cloud(action, params):
            await self._run_action(
                self._client.call_action(
                    _address(action), cast("list[JsonValue]", params)
                )
            )

    async def _call_through_cloud(
        self, action: MiotActionAddress, params: list[str]
    ) -> bool:
        """
        Invoke an action through the Xiaomi account; False when it cannot be used.

        Neither an unreachable cloud nor a rejected session fails the command,
        because the vacuum may still answer over the LAN. An action the vacuum
        refused does.
        """
        if self._cloud is None:
            return False

        siid, aiid = action["siid"], action["aiid"]
        try:
            result = await self._cloud.async_call_action(siid, aiid, params)
        except XiaomiCloudError as exception:
            LOGGER.warning(
                "Cloud transport failed for action %s/%s; using local: %s",
                siid,
                aiid,
                exception,
            )

            return False

        if result is None:
            # Not a success: there is no session, or the account has not told yet
            # which device this is.
            LOGGER.debug("No cloud transport for action %s/%s; using local", siid, aiid)

            return False

        code = result.get("code")
        LOGGER.debug("Cloud action %s/%s answered with code %s", siid, aiid, code)
        if isinstance(code, int) and code != 0:
            msg = (
                f"Cloud action {siid}/{aiid} rejected by device: "
                f"code={code} message={result.get('message')!r}"
            )
            raise XiaomiVacuumApiClientError(msg)

        return True


async def _ignore_late_ack(operation: Awaitable[JsonValue]) -> None:
    """
    Await an action, taking the flaky ``-9999 user ack timeout`` for a success.

    Xiaomi vacuums often accept a command (start / pause / room-sweep) and then
    never send the ack because the robot is already busy moving. The command
    usually did reach the device, and the read that follows every command tells
    the real state.
    """
    try:
        await operation
    except MiotAckTimeoutError:
        LOGGER.warning(
            "The vacuum did not confirm the action in time (-9999); assuming it "
            "was accepted"
        )


def _address(action: MiotActionAddress) -> ActionAddress:
    """Convert a spec action mapping entry to the SDK's address type."""
    return ActionAddress(siid=action["siid"], aiid=action["aiid"])


def _zone_block(zone: CleaningZone) -> JsonObject:
    """Return the ``start-zone-sweep`` block the Mi Home plugin sends."""
    return {
        "blocks_region": [
            *(zone.left, zone.top),
            *(zone.left, zone.bottom),
            *(zone.right, zone.bottom),
            *(zone.right, zone.top),
        ],
        "blocks_attr": 0,
    }
