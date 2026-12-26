"""Shared base for MIoT-backed on/off switches."""

from typing import TYPE_CHECKING, ClassVar

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory

from ..entities import XiaomiVacuumEntity

if TYPE_CHECKING:
    from ..spec import Property


class _XiaomiVacuumSwitch(XiaomiVacuumEntity, SwitchEntity):
    """A MIoT on/off setting, published as a bool or a ``0``/``1`` integer."""

    _attr_entity_category = EntityCategory.CONFIG

    _property_name: ClassVar[Property]

    @property
    def unique_id(self) -> str:
        """Return a stable unique id derived from the translation key."""
        return f"{self.coordinator.config_entry.entry_id}_{self._attr_translation_key}"

    @property
    def is_on(self) -> bool | None:
        """Return whether the setting is on, or None when unknown."""
        value = self._read(self._property_name)
        return bool(value) if value is not None else None

    async def async_turn_on(self, **kwargs: object) -> None:  # noqa: ARG002
        """Turn the setting on."""
        await self._async_write(on=True)

    async def async_turn_off(self, **kwargs: object) -> None:  # noqa: ARG002
        """Turn the setting off."""
        await self._async_write(on=False)

    async def _async_write(self, *, on: bool) -> None:
        await self._api.async_set_property(self._property_name, value=on)
        self._patch_state(**{self._property_name: on})
        self._schedule_refresh()
