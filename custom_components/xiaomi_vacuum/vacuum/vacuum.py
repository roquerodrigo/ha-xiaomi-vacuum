"""Xiaomi vacuum entity for xiaomi_vacuum."""

from typing import TYPE_CHECKING

from homeassistant.components.vacuum import (
    Segment,
    StateVacuumEntity,
)
from homeassistant.components.vacuum.const import (
    VacuumActivity,
    VacuumEntityFeature,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.translation import async_get_translations

from ..cloud import XiaomiCloudAuthError, XiaomiCloudError
from ..const import DOMAIN
from ..entities import XiaomiVacuumEntity
from ..rooms import parse_room_segments
from ..services import async_offer_custom_cleanings, parse_cleaning_zone

if TYPE_CHECKING:
    from ..models import FaultEvent, JsonValue, VacuumState
    from .vacuum_attributes import VacuumAttributes

REMOTE_COMMAND_ENTER = "enter"
REMOTE_COMMAND_EXIT = "exit"

SUPPORTED_FEATURES = (
    VacuumEntityFeature.START
    | VacuumEntityFeature.PAUSE
    | VacuumEntityFeature.STOP
    | VacuumEntityFeature.RETURN_HOME
    | VacuumEntityFeature.LOCATE
    | VacuumEntityFeature.FAN_SPEED
    | VacuumEntityFeature.STATE
    | VacuumEntityFeature.CLEAN_AREA
    | VacuumEntityFeature.SEND_COMMAND
)


class XiaomiVacuum(XiaomiVacuumEntity, StateVacuumEntity):
    """Xiaomi Vacuum entity."""

    _attr_name = None
    _attr_translation_key = "xiaomi_vacuum"

    @property
    def supported_features(self) -> VacuumEntityFeature:
        """Advertise area cleaning and fan speeds only when the model has them."""
        features = SUPPORTED_FEATURES
        if not self.spec.supports_room_clean:
            features &= ~VacuumEntityFeature.CLEAN_AREA
        if not self.spec.fan_speeds:
            features &= ~VacuumEntityFeature.FAN_SPEED
        return features

    @property
    def fan_speed_list(self) -> list[str]:
        """Return the fan speed labels supported by the active model."""
        return list(self.spec.fan_speeds)

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return self.coordinator.config_entry.entry_id

    @property
    def activity(self) -> VacuumActivity | None:
        """Return current activity; an active fault forces the ERROR state."""
        state = self.coordinator.data
        if state.fault and state.fault not in self.spec.notice_fault_codes:
            return VacuumActivity.ERROR
        if state.status is None:
            return None
        return self.spec.status_to_activity.get(state.status)

    @property
    def fan_speed(self) -> str | None:
        """Return current fan speed label."""
        speed = self.coordinator.data.fan_speed
        return self.spec.fan_speed_names.get(speed) if speed is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, VacuumAttributes]:
        """Expose raw MIoT properties as diagnostic attributes."""
        state = self.coordinator.data
        return {
            DOMAIN: {
                "status_code": state.status,
                "status": (
                    self.spec.status_slugs.get(state.status)
                    if state.status is not None
                    else None
                ),
                "fault_code": state.fault,
                "cleaning_area": state.cleaning_area,
                "cleaning_time": state.cleaning_time,
                "last_clean_time": state.last_clean_time,
                "mop_water_level": state.mop_water_level,
                "charging_state": (
                    self.spec.charging_state_slugs.get(state.charging_state)
                    if state.charging_state is not None
                    else None
                ),
                "room_information_raw": state.room_information,
            }
        }

    async def async_refresh_fault_history(
        self,
    ) -> dict[str, list[FaultEvent]]:
        """Read Xiaomi's recent fault events without modifying cloud messages."""
        fault_event = self.spec.fault_event
        if fault_event is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="fault_history_unsupported",
                translation_placeholders={"model": self.spec.name},
            )
        cloud = self.coordinator.cloud
        if cloud is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="fault_history_cloud_unavailable",
            )
        try:
            events = await cloud.async_fault_history(fault_event)
        except XiaomiCloudAuthError as exc:
            self.coordinator.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="fault_history_session_expired",
            ) from exc
        except XiaomiCloudError as exc:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="fault_history_read_failed",
            ) from exc
        return {"fault_history": events}

    async def async_start(self) -> None:
        """
        Begin a fresh clean when parked/idle; otherwise resume the current job.

        Resuming everywhere else (Continue Sweep) is a no-op when there is nothing
        to resume, so a robot that finished but failed to dock is never restarted
        from scratch. Automations that should only ever resume can call the
        ``continue_sweep`` send_command directly.
        """
        command = (
            self._api.async_start()
            if self._idle_at_dock()
            else self._api.async_continue()
        )
        await self._async_command(command, status=self._code(VacuumActivity.CLEANING))

    def _idle_at_dock(self) -> bool:
        """Whether the robot is parked/idle, so start begins a fresh clean."""
        state = self.coordinator.data
        return self.spec.is_idle(state.status, state.task_status)

    async def async_pause(self) -> None:
        """Pause cleaning."""
        await self._async_command(
            self._api.async_pause(), status=self._code(VacuumActivity.PAUSED)
        )

    async def async_stop(self, **kwargs: object) -> None:  # noqa: ARG002
        """Stop cleaning."""
        await self._async_command(
            self._api.async_stop(), status=self._code(VacuumActivity.IDLE)
        )

    async def async_return_to_base(self, **kwargs: object) -> None:  # noqa: ARG002
        """Return to dock."""
        await self._async_command(
            self._api.async_return_home(), status=self._code(VacuumActivity.RETURNING)
        )

    async def async_locate(self, **kwargs: object) -> None:  # noqa: ARG002
        """Beep + light on the device."""
        await self._async_command(self._api.async_locate())

    async def async_send_command(
        self,
        command: str,
        params: dict[str, JsonValue] | list[JsonValue] | None = None,
        **kwargs: object,  # noqa: ARG002
    ) -> None:
        """Invoke a whitelisted MIoT action by name (see spec.send_commands)."""
        send_commands = self.spec.send_commands
        action = send_commands.get(command)
        if action is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_send_command",
                translation_placeholders={
                    "command": command,
                    "valid_commands": ", ".join(send_commands),
                },
            )
        if params:
            # Every whitelisted action is parameterless; silently dropping user
            # input would let a mistyped call look like it worked.
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="send_command_params_unsupported",
                translation_placeholders={"command": command},
            )
        await self._async_command(self._api.async_run_action(action))

    async def async_set_fan_speed(self, fan_speed: str, **kwargs: object) -> None:  # noqa: ARG002
        """Set fan speed by label."""
        await self._async_command(
            self._api.async_set_fan_speed(fan_speed),
            fan_speed=self.spec.fan_speeds.get(fan_speed),
        )

    async def async_get_segments(self) -> list[Segment]:
        """Return the rooms reported by the vacuum (for HA's area mapping UI)."""
        # Reached through the vacuum/get_segments websocket command, which does
        # not check availability — data is None while the robot has been
        # offline since startup (offline-tolerant setup).
        state: VacuumState | None = self.coordinator.data
        if self.spec.map_format.carries_rooms:
            return await self._async_map_segments()
        return parse_room_segments(state.room_information if state else None)

    async def _async_map_segments(self) -> list[Segment]:
        """
        Rooms the map coordinator decoded from the latest Dreame map.

        A segment the user never named is still a room in the app, which calls
        it "Room <id>"; it gets the same label, translated.
        """
        map_coordinator = self.coordinator.config_entry.runtime_data.map_coordinator
        vacuum_map = map_coordinator.data if map_coordinator is not None else None
        translations = await async_get_translations(
            self.hass, self.hass.config.language, "common", {DOMAIN}
        )
        label = translations.get(f"component.{DOMAIN}.common.unnamed_room", "{id}")
        return [
            Segment(id=room["id"], name=room["name"] or label.format(id=room["id"]))
            for room in (vacuum_map.rooms if vacuum_map is not None else ())
        ]

    async def async_clean_segments(
        self,
        segment_ids: list[str],
        **kwargs: object,  # noqa: ARG002
    ) -> None:
        """Clean specific segments by ID."""
        await self._async_command(
            self._api.async_clean_segments(
                segment_ids, room_information=self.coordinator.data.room_information
            ),
            status=self._code(VacuumActivity.CLEANING),
        )

    async def async_clean_zone(
        self, zones: list[list[int]], repeats: int | None = None
    ) -> None:
        """Clean rectangles given as ``[x1, y1, x2, y2]`` in map millimetres."""
        if self.spec.actions.start_zone_sweep is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="zone_cleaning_unsupported",
                translation_placeholders={"model": self.spec.name},
            )
        valid_repeats = sorted(self.spec.clean_times.values())
        if repeats is not None and repeats not in valid_repeats:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="zone_repeats_unsupported",
                translation_placeholders={
                    "repeats": str(repeats),
                    "valid_repeats": ", ".join(str(r) for r in valid_repeats),
                },
            )
        cleaning_zones = [parse_cleaning_zone(corners) for corners in zones]
        if any(zone.is_empty for zone in cleaning_zones):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="zone_empty",
            )
        await self._async_command(
            self._api.async_clean_zones(cleaning_zones, repeats),
            status=self._code(VacuumActivity.CLEANING),
        )

    async def async_remote_control(self, command: str) -> None:
        """Enter or exit remote-control mode, or press or release a button."""
        actions = self.spec.actions
        if (
            actions.remote_control is None
            or actions.enter_remote is None
            or actions.exit_remote is None
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="remote_control_unsupported",
                translation_placeholders={"model": self.spec.name},
            )
        buttons = self.spec.remote_buttons
        if command in buttons:
            await self._async_command(
                self._api.async_send_remote_button(buttons[command])
            )
            return
        mode_actions = {
            REMOTE_COMMAND_ENTER: actions.enter_remote,
            REMOTE_COMMAND_EXIT: actions.exit_remote,
        }
        if command not in mode_actions:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_remote_command",
                translation_placeholders={
                    "command": command,
                    "valid_commands": ", ".join([*mode_actions, *buttons]),
                },
            )
        await self._async_command(self._api.async_run_action(mode_actions[command]))

    async def async_start_custom_cleaning(self, name: str) -> None:
        """Start the custom cleaning saved in the Mi Home app under ``name``."""
        if self.spec.actions.start_user_define_sweep is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="custom_cleaning_unsupported",
                translation_placeholders={"model": self.spec.name},
            )
        await self._async_command(
            self._async_start_saved_cleaning(name),
            status=self._code(VacuumActivity.CLEANING),
        )

    async def _async_start_saved_cleaning(self, name: str) -> None:
        """Read what is saved now and start the cleaning of that name."""
        cleanings = await self._api.async_get_custom_cleanings()
        async_offer_custom_cleanings(
            self.hass, self.coordinator.config_entry, cleanings
        )
        cleaning = next(
            (item for item in cleanings if _fold(item.name) == _fold(name)), None
        )
        if cleaning is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="custom_cleaning_not_found",
                translation_placeholders={
                    "name": name,
                    "available": ", ".join(c.name for c in cleanings) or "-",
                },
            )
        await self._api.async_start_custom_cleaning(cleaning)

    def _code(self, activity: VacuumActivity) -> int:
        """Return the status that the model reports for an activity."""
        return self.spec.status_code_for(activity)


def _fold(name: str) -> str:
    """Return the name as people compare it, without case and padding."""
    return name.strip().casefold()
