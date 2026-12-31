"""Keep one button for each custom cleaning saved in the Mi Home app."""

from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from .custom_cleaning import (
    XiaomiVacuumCustomCleaningButton,
    custom_cleaning_unique_id_prefix,
)

if TYPE_CHECKING:
    from collections.abc import Collection

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import XiaomiVacuumConfigEntry


@callback
def async_follow_custom_cleanings(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add and remove buttons as cleanings are saved and deleted in the app."""
    custom_cleanings = entry.runtime_data.custom_cleaning_coordinator
    if custom_cleanings is None:
        return

    known: set[int] = set()

    @callback
    def update_buttons() -> None:
        if custom_cleanings.data is None:
            return

        saved = {cleaning.identifier: cleaning for cleaning in custom_cleanings.data}
        # Before the new ones are added, so a cleaning saved again under the same
        # name gets the entity id of the one it replaces.
        _async_remove_deleted(hass, entry, saved.keys())
        known.intersection_update(saved)

        added = [saved[identifier] for identifier in saved if identifier not in known]
        known.update(saved)
        async_add_entities(
            XiaomiVacuumCustomCleaningButton(
                entry.runtime_data.coordinator, custom_cleanings, cleaning
            )
            for cleaning in added
        )

    entry.async_on_unload(custom_cleanings.async_add_listener(update_buttons))
    update_buttons()


@callback
def _async_remove_deleted(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry, saved: Collection[int]
) -> None:
    """Remove the buttons without a cleaning, those of a previous run included."""
    registry = er.async_get(hass)
    prefix = custom_cleaning_unique_id_prefix(entry.entry_id)
    kept = {f"{prefix}{identifier}" for identifier in saved}
    for button in er.async_entries_for_config_entry(registry, entry.entry_id):
        if button.unique_id.startswith(prefix) and button.unique_id not in kept:
            registry.async_remove(button.entity_id)
