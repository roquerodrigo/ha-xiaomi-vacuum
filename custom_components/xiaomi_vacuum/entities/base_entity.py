"""Base entity for xiaomi_vacuum."""

from dataclasses import replace
from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ..const import CONF_NAME, DOMAIN
from ..coordinators import XiaomiVacuumStateCoordinator, async_run_command
from ..spec import DEFAULT_MODEL

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from ..api import XiaomiVacuumApiClient
    from ..models import VacuumState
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
    def available(self) -> bool:
        """Return whether the last poll worked; there may have been none yet."""
        state: VacuumState | None = self.coordinator.data
        return super().available and state is not None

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

    async def _async_command(
        self, command: Awaitable[None], **reported: int | None
    ) -> None:
        """
        Send a command and show at once the properties it changes.

        The read that follows every command tells whether the vacuum obeyed.
        """
        await async_run_command(self.coordinator, command)
        if reported:
            # Each field takes the type of its property, which mypy cannot tell here.
            state = replace(self.coordinator.data, **reported)  # type: ignore[arg-type]
            self.coordinator.async_set_updated_data(state)
