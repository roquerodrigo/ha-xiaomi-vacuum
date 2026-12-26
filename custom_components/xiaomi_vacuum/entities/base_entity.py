"""Base entity for xiaomi_vacuum."""

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ..const import CONF_NAME, DOMAIN
from ..coordinators import XiaomiVacuumStateCoordinator
from ..spec import DEFAULT_MODEL

if TYPE_CHECKING:
    from ..api import XiaomiVacuumApiClient
    from ..spec import ModelSpec, Property


class XiaomiVacuumEntity(CoordinatorEntity[XiaomiVacuumStateCoordinator]):
    """An entity of the vacuum."""

    _attr_has_entity_name = True

    @property
    def device_info(self) -> DeviceInfo:
        """Describe the vacuum device this entity belongs to."""
        entry = self.coordinator.config_entry
        info = self.coordinator.device_info
        model = info.model or DEFAULT_MODEL
        mac = info.mac_address
        return DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            connections={(CONNECTION_NETWORK_MAC, mac)} if mac else set(),
            name=entry.data.get(CONF_NAME) or model,
            manufacturer="Xiaomi",
            model=model,
            sw_version=info.firmware_version,
            hw_version=info.hardware_version,
        )

    @property
    def spec(self) -> ModelSpec:
        """The spec of the model."""
        return self.coordinator.spec

    @property
    def _api(self) -> XiaomiVacuumApiClient:
        """The client that takes the commands of this entity."""
        return self.coordinator.config_entry.runtime_data.client

    def _read(self, name: Property) -> int | None:
        """Return the polled value of a property, ``None`` when it is unknown."""
        value: int | None = getattr(self.coordinator.data, name)
        return value

    def _patch_state(self, **patch: int | None) -> None:
        """Optimistic state patch so the UI reflects a command instantly."""
        # Each field takes the type of its property, which mypy cannot tell here.
        state = replace(self.coordinator.data, **patch)  # type: ignore[arg-type]
        self.coordinator.async_set_updated_data(state)

    def _schedule_refresh(self, delay: float = 5.0) -> None:
        """Background refresh after delay; device takes ~1-2s to reflect commands."""

        async def _later() -> None:
            await asyncio.sleep(delay)
            await self.coordinator.async_refresh()

        # Tied to the config entry so an unload/reload inside the delay window
        # cancels the task instead of refreshing a torn-down coordinator.
        self.coordinator.config_entry.async_create_background_task(
            self.hass, _later(), f"{DOMAIN}_post_command_refresh"
        )
