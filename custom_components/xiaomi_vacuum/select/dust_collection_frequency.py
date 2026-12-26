"""Dust collection frequency select entity."""

from ..spec import Property
from .base import _XiaomiVacuumSelect


class XiaomiVacuumDustCollectionFrequencySelect(_XiaomiVacuumSelect):
    """Select after how many jobs the dock empties the dust bin."""

    _attr_translation_key = "dust_collection_frequency"
    _attr_icon = "mdi:delete-clock"

    _property_name = Property.DUST_COLLECTION_FREQUENCY

    @property
    def _slug_to_value(self) -> dict[str, int]:
        return dict(self.spec.dust_collection_frequencies)
