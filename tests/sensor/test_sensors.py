from dataclasses import replace
from unittest.mock import MagicMock

import pytest
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import State
from homeassistant.helpers import translation
from homeassistant.helpers.entity_registry import async_get
from pytest_homeassistant.common import (
    async_mock_restore_state_shutdown_restart,
    mock_restore_cache_with_extra_data,
)

from custom_components.xiaomi_vacuum.models import StationStatus


async def test_battery_sensor_state(hass, setup_integration):
    state = hass.states.get("sensor.vacuum_battery")
    assert state is not None
    assert state.state == "99"


async def test_battery_sensor_attributes(hass, setup_integration):
    state = hass.states.get("sensor.vacuum_battery")
    assert state.attributes["unit_of_measurement"] == PERCENTAGE
    assert state.attributes["device_class"] == SensorDeviceClass.BATTERY
    # Without it there are no long-term statistics.
    assert state.attributes["state_class"] == "measurement"


async def test_battery_sensor_charging_attribute(hass, setup_integration):
    state = hass.states.get("sensor.vacuum_battery")
    # SAMPLE_STATE has charging_state:1 -> charging
    assert state.attributes["charging"] is True
    assert state.attributes["charging_state"] == "charging"


async def test_battery_sensor_not_charging(hass, setup_integration):
    coordinator = setup_integration.runtime_data.coordinator
    coordinator.async_set_updated_data(replace(coordinator.data, charging_state=2))
    await hass.async_block_till_done()
    state = hass.states.get("sensor.vacuum_battery")
    assert state.attributes["charging"] is False
    assert state.attributes["charging_state"] == "not_charging"


async def test_battery_sensor_charging_unknown(hass, setup_integration):
    coordinator = setup_integration.runtime_data.coordinator
    data = coordinator.data
    data = replace(data, charging_state=None)
    coordinator.async_set_updated_data(data)
    await hass.async_block_till_done()
    state = hass.states.get("sensor.vacuum_battery")
    # no charging_state -> attributes omitted
    assert "charging" not in state.attributes


async def test_error_sensor_ok_when_no_fault(hass, setup_integration):
    state = hass.states.get("sensor.vacuum_error")
    assert state is not None
    # sample_state has fault == 0 -> healthy
    assert state.state == "OK"
    assert state.attributes["fault_code"] == 0


async def test_error_sensor_shows_localized_cloud_text(hass, setup_integration):
    coordinator = setup_integration.runtime_data.coordinator
    data = coordinator.data
    data = replace(data, fault=210009)
    data = replace(data, fault_text="Não foi possível voltar à base para carregar.")
    coordinator.async_set_updated_data(data)
    await hass.async_block_till_done()

    state = hass.states.get("sensor.vacuum_error")
    assert state.state == "Não foi possível voltar à base para carregar."
    assert state.attributes["fault_code"] == 210009


async def test_error_sensor_falls_back_to_code(hass, setup_integration):
    coordinator = setup_integration.runtime_data.coordinator
    data = coordinator.data
    data = replace(data, fault=210009)
    data = replace(data, fault_text=None)
    coordinator.async_set_updated_data(data)
    await hass.async_block_till_done()

    state = hass.states.get("sensor.vacuum_error")
    assert state.state == "Error 210009"


async def test_error_sensor_unknown_when_fault_missing(hass, setup_integration):
    coordinator = setup_integration.runtime_data.coordinator
    data = coordinator.data
    data = replace(data, fault=None)
    coordinator.async_set_updated_data(data)
    await hass.async_block_till_done()

    state = hass.states.get("sensor.vacuum_error")
    # native_value is None -> HA reports "unknown"
    assert state.state == "unknown"
    assert state.attributes["fault_code"] is None


async def test_consumable_life_sensors(hass, setup_integration):
    for eid, expected in (
        ("sensor.vacuum_mop_pad_life", "85"),
        ("sensor.vacuum_main_brush_life", "71"),
        ("sensor.vacuum_side_brush_life", "90"),
        ("sensor.vacuum_filter_life", "70"),
    ):
        state = hass.states.get(eid)
        assert state is not None, eid
        assert state.state == expected
        assert state.attributes["unit_of_measurement"] == PERCENTAGE


async def test_status_sensor(hass, setup_integration):
    state = hass.states.get("sensor.vacuum_status")
    assert state is not None
    # SAMPLE_STATE has status:2 -> "charging"
    assert state.state == "charging"
    assert state.attributes["device_class"] == SensorDeviceClass.ENUM
    assert "sweeping" in state.attributes["options"]

    coordinator = setup_integration.runtime_data.coordinator
    coordinator.async_set_updated_data(replace(coordinator.data, status=5))
    await hass.async_block_till_done()
    assert hass.states.get("sensor.vacuum_status").state == "paused"


async def test_status_sensor_unknown_code(hass, setup_integration):
    coordinator = setup_integration.runtime_data.coordinator
    # an unmapped status code -> None (HA reports "unknown")
    coordinator.async_set_updated_data(replace(coordinator.data, status=999))
    await hass.async_block_till_done()
    assert hass.states.get("sensor.vacuum_status").state in (
        "unknown",
        "unavailable",
    )


async def test_error_code_sensor(hass, setup_integration):
    # healthy -> 0
    state = hass.states.get("sensor.vacuum_error_code")
    assert state is not None
    assert state.state == "0"

    coordinator = setup_integration.runtime_data.coordinator
    coordinator.async_set_updated_data(replace(coordinator.data, fault=210009))
    await hass.async_block_till_done()
    assert hass.states.get("sensor.vacuum_error_code").state == "210009"


@pytest.mark.parametrize(
    ("entity_id", "expected_category"),
    [
        ("sensor.vacuum_status", None),
        ("sensor.vacuum_battery", None),
        ("sensor.vacuum_error", None),
        ("sensor.vacuum_main_brush_life", None),
        ("sensor.vacuum_side_brush_life", None),
        ("sensor.vacuum_filter_life", None),
        ("sensor.vacuum_mop_pad_life", None),
        ("sensor.vacuum_error_code", EntityCategory.DIAGNOSTIC),
        ("sensor.vacuum_main_brush_time_left", EntityCategory.DIAGNOSTIC),
        ("sensor.vacuum_last_fault", EntityCategory.DIAGNOSTIC),
        ("sensor.vacuum_station_status", EntityCategory.DIAGNOSTIC),
    ],
)
async def test_sensor_entity_category(
    hass, setup_integration, entity_id, expected_category
):
    entry = async_get(hass).async_get(entity_id)
    assert entry is not None
    assert entry.entity_category == expected_category


async def test_last_fault_sensor_keeps_a_cleared_fault(hass, setup_integration):
    state = hass.states.get("sensor.vacuum_last_fault")
    assert state.state == "0"
    assert state.attributes["fault_text"] is None

    coordinator = setup_integration.runtime_data.coordinator
    healthy = coordinator.data
    coordinator.async_set_updated_data(
        replace(healthy, fault=210030, fault_text="Clean water tank low")
    )
    coordinator.async_set_updated_data(healthy)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.vacuum_error_code").state == "0"
    state = hass.states.get("sensor.vacuum_last_fault")
    assert state.state == "210030"
    assert state.attributes["fault_text"] == "Clean water tank low"

    coordinator.async_set_updated_data(replace(healthy, fault=210017))
    await hass.async_block_till_done()
    state = hass.states.get("sensor.vacuum_last_fault")
    assert state.state == "210017"
    assert state.attributes["fault_text"] is None


async def test_last_fault_sensor_keeps_the_text_when_the_cloud_drops_it(
    hass, setup_integration
):
    coordinator = setup_integration.runtime_data.coordinator
    raised = replace(coordinator.data, fault=210030)
    coordinator.async_set_updated_data(
        replace(raised, fault_text="Clean water tank low")
    )
    coordinator.async_set_updated_data(raised)
    await hass.async_block_till_done()
    state = hass.states.get("sensor.vacuum_last_fault")
    assert state.attributes["fault_text"] == "Clean water tank low"


async def test_last_fault_sensor_survives_a_restart(hass, setup_model):
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State("sensor.vacuum_last_fault", "unavailable"),
                {"code": 210030, "text": "Clean water tank low"},
            )
        ],
    )
    await setup_model("xiaomi.vacuum.d109gl")
    state = hass.states.get("sensor.vacuum_last_fault")
    assert state.state == "210030"
    assert state.attributes["fault_text"] == "Clean water tank low"


async def test_last_fault_sensor_stores_the_kept_fault(hass, setup_integration):
    coordinator = setup_integration.runtime_data.coordinator
    healthy = coordinator.data
    coordinator.async_set_updated_data(replace(healthy, fault=210017))
    coordinator.async_set_updated_data(healthy)
    await hass.async_block_till_done()
    restored = await async_mock_restore_state_shutdown_restart(hass)
    stored = restored.async_get_stored_state("sensor.vacuum_last_fault")
    assert stored.extra_data.as_dict() == {"code": 210017, "text": None}


async def test_station_status_sensor_shows_the_mode(hass, setup_integration):
    state = hass.states.get("sensor.vacuum_station_status")
    assert state is not None
    assert state.state == "0"

    coordinator = setup_integration.runtime_data.coordinator
    coordinator.async_set_updated_data(
        replace(
            coordinator.data,
            station_status=StationStatus(mode=3, runtime=42, total_time=120),
        )
    )
    await hass.async_block_till_done()
    state = hass.states.get("sensor.vacuum_station_status")
    assert state.state == "3"
    assert state.attributes["runtime"] == 42
    assert state.attributes["total_time"] == 120


async def test_station_status_sensor_is_unknown_without_a_dock(hass, setup_integration):
    coordinator = setup_integration.runtime_data.coordinator
    coordinator.async_set_updated_data(replace(coordinator.data, station_status=None))
    await hass.async_block_till_done()
    state = hass.states.get("sensor.vacuum_station_status")
    assert state.state == "unknown"
    assert state.attributes["runtime"] is None
    assert state.attributes["total_time"] is None


@pytest.mark.parametrize(
    ("language", "label"),
    [("en", "Error 210009"), ("pt-BR", "Erro 210009"), ("ru", "Ошибка 210009")],
)
async def test_a_fault_without_a_text_is_named_in_the_language_of_the_user(
    hass, setup_integration, language, label
):
    # As the start of Home Assistant does, to follow the language it is set to.
    translation.async_setup(hass)
    await hass.config.async_update(language=language)
    await hass.async_block_till_done()
    coordinator = setup_integration.runtime_data.coordinator
    # What automations compare the state with is the same in every language.
    assert hass.states.get("sensor.vacuum_error").state == "OK"
    coordinator.async_set_updated_data(replace(coordinator.data, fault=210009))
    assert hass.states.get("sensor.vacuum_error").state == label


async def test_last_fault_sensor_takes_a_text_that_comes_after_the_recovery(
    hass, setup_integration
):
    """A fault may last less than what its message takes to arrive."""
    coordinator = setup_integration.runtime_data.coordinator
    healthy = coordinator.data
    coordinator.async_set_updated_data(replace(healthy, fault=210030))
    coordinator.async_set_updated_data(healthy)
    coordinator.cloud = MagicMock(known_fault_text={210030: "Water low"}.get)
    coordinator.async_update_listeners()
    state = hass.states.get("sensor.vacuum_last_fault")
    assert state.state == "210030"
    assert state.attributes["fault_text"] == "Water low"
    assert hass.states.get("sensor.vacuum_error").state == "OK"
