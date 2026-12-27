"""Every model reports the current job in square metres and seconds."""

from __future__ import annotations

from dataclasses import replace

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.xiaomi_vacuum.const import DOMAIN
from custom_components.xiaomi_vacuum.spec import MODELS, EntityKey


@pytest.mark.parametrize(
    ("model", "area_per_square_meter", "seconds_per_unit"),
    [
        ("rockrobo.vacuum.v1", 1, 1),
        ("xiaomi.vacuum.b108gl", None, 1),
        ("xiaomi.vacuum.c102gl", 1, 60),
        ("xiaomi.vacuum.d109gl", 1, 1),
        ("xiaomi.vacuum.e101gb", 100, 1),
        ("xiaomi.vacuum.ov21gl", 100, 1),
        ("xiaomi.vacuum.ov71gl", 100, 1),
    ],
)
def test_cleaning_units_per_model(model, area_per_square_meter, seconds_per_unit):
    spec = MODELS[model]
    assert spec.cleaning_area_per_square_meter == area_per_square_meter
    assert spec.cleaning_time_unit_seconds == seconds_per_unit
    assert EntityKey.CLEANING_TIME_SENSOR in spec.entities
    assert (EntityKey.CLEANING_AREA_SENSOR in spec.entities) is (
        area_per_square_meter is not None
    )


@pytest.mark.parametrize(
    ("model", "area", "minutes"),
    [
        ("xiaomi.vacuum.ov71gl", 41.88, 63),
        ("xiaomi.vacuum.c102gl", 41, 63),
    ],
)
async def test_cleaning_sensors_convert_the_model_units(
    hass, setup_model, model, area, minutes
):
    entry, _device = await setup_model(model)
    coordinator = entry.runtime_data.coordinator
    raw = (4188, 3780) if model.endswith("ov71gl") else (41, 63)
    coordinator.async_set_updated_data(
        replace(coordinator.data, cleaning_area=raw[0], cleaning_time=raw[1])
    )
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    for key, expected in (("cleaning_area", area), ("cleaning_time", minutes)):
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_{key}"
        )
        assert float(hass.states.get(entity_id).state) == expected
