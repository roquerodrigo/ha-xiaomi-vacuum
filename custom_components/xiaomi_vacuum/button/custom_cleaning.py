"""Button that starts a custom cleaning saved in the Mi Home app."""

from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity
from homeassistant.components.vacuum.const import VacuumActivity

from ..entities import XiaomiVacuumEntity

if TYPE_CHECKING:
    from ..coordinators import (
        XiaomiVacuumCustomCleaningCoordinator,
        XiaomiVacuumStateCoordinator,
    )
    from ..models import CustomCleaning


class XiaomiVacuumCustomCleaningButton(XiaomiVacuumEntity, ButtonEntity):
    """
    Starts one custom cleaning, known by its identifier.

    Its name is the one typed in the app, so it has no translation and follows a
    rename.
    """

    _attr_icon = "mdi:playlist-play"

    def __init__(
        self,
        coordinator: XiaomiVacuumStateCoordinator,
        custom_cleanings: XiaomiVacuumCustomCleaningCoordinator,
        cleaning: CustomCleaning,
    ) -> None:
        """Initialize the button of a cleaning of the list."""
        super().__init__(coordinator)

        self._custom_cleanings = custom_cleanings
        self._cleaning = cleaning

    @property
    def unique_id(self) -> str:
        """Return a unique id that a rename of the cleaning does not change."""
        entry_id = self.coordinator.config_entry.entry_id

        return f"{custom_cleaning_unique_id_prefix(entry_id)}{self._identifier}"

    @property
    def name(self) -> str:
        """Return the name the cleaning has in the app now."""
        return next(
            (
                cleaning.name
                for cleaning in self._custom_cleanings.data or ()
                if cleaning.identifier == self._identifier
            ),
            self._cleaning.name,
        )

    async def async_added_to_hass(self) -> None:
        """Follow the list as well, for the name."""
        await super().async_added_to_hass()

        self.async_on_remove(
            self._custom_cleanings.async_add_listener(self.async_write_ha_state)
        )

    async def async_press(self) -> None:
        """Start the cleaning."""
        await self._async_command(
            self._custom_cleanings.async_start_cleaning(
                self.name, lambda cleaning: cleaning.identifier == self._identifier
            ),
            status=self.spec.status_code_for(VacuumActivity.CLEANING),
        )

    @property
    def _identifier(self) -> int:
        return self._cleaning.identifier


def custom_cleaning_unique_id_prefix(entry_id: str) -> str:
    """Return what the unique ids of the custom cleaning buttons begin with."""
    return f"{entry_id}_custom_cleaning_"
