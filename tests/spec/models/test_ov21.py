"""End-to-end behaviour for the Xiaomi Robot Vacuum 5 Pro (xiaomi.vacuum.ov21gl).

The 5 Pro shares the X20 Max's layout and has an auto-wash dock, so it keeps
the dock buttons and settings. Its status table adds the three station-assisted
washing codes (22-24), it gets no custom cleanings, and the fault it raises
when it leaves the dock (100028) must not put the vacuum in ERROR.
"""

from dataclasses import replace

import pytest
from homeassistant.components.vacuum import Segment
from homeassistant.config_entries import ConfigEntryState
from xiaomi_vacuum_sdk import ActionAddress

from custom_components.xiaomi_vacuum.const import DOMAIN
from custom_components.xiaomi_vacuum.spec import (
    D109GL,
    OV21GL,
    DirectRoomSweep,
    EntityKey,
    FaultIdsReading,
    Property,
)
from tests.conftest import with_fault

_MODEL = "xiaomi.vacuum.ov21gl"


async def test_ov21_picks_the_right_spec(hass, setup_model):
    entry, _device = await setup_model(_MODEL)
    assert entry.state == ConfigEntryState.LOADED
    spec = entry.runtime_data.coordinator.spec
    assert spec is OV21GL
    assert spec.name == "Xiaomi Robot Vacuum 5 Pro"
    assert isinstance(spec.fault_reading, FaultIdsReading)
    assert isinstance(spec.room_cleaning, DirectRoomSweep)
    assert EntityKey.DUST_ARREST_BUTTON in spec.entities
    assert EntityKey.START_MOP_WASH_BUTTON in spec.entities


async def test_ov21_raises_no_unsupported_model_repair(hass, setup_model):
    from homeassistant.helpers import issue_registry as ir

    entry, _device = await setup_model(_MODEL)
    issue_id = f"unsupported_model_{entry.entry_id}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


def test_ov21_only_drops_the_custom_cleanings():
    assert set(D109GL.property_mapping) - set(OV21GL.property_mapping) == {
        Property.USER_DEFINE_SWEEP_CONFIG
    }
    assert OV21GL.actions.start_user_define_sweep is None


@pytest.mark.parametrize(
    ("status", "slug"),
    [
        (22, "station_assisting_cleaning"),
        (23, "station_assisting_cleaned"),
        (24, "go_charge_in_station_assisting_cleaning"),
    ],
)
async def test_ov21_maps_the_station_assisted_washing_codes(
    hass, setup_model, status, slug
):
    entry, _device = await setup_model(_MODEL)
    coord = entry.runtime_data.coordinator
    coord.async_set_updated_data(replace(coord.data, status=status))
    await hass.async_block_till_done()
    assert hass.states.get("sensor.5_pro_status").state == slug


async def test_ov21_departure_notice_keeps_cleaning(hass, setup_model):
    """100028 with status 4: the robot leaves the dock for a clean, no ERROR."""
    entry, _device = await setup_model(_MODEL)
    coord = entry.runtime_data.coordinator
    coord.async_set_updated_data(with_fault(replace(coord.data, status=4), 100028))
    await hass.async_block_till_done()
    assert hass.states.get("vacuum.5_pro").state == "cleaning"
    assert hass.states.get("sensor.5_pro_error_code").state == "100028"


async def test_ov21_real_fault_still_forces_error(hass, setup_model):
    entry, _device = await setup_model(_MODEL)
    coord = entry.runtime_data.coordinator
    coord.async_set_updated_data(with_fault(replace(coord.data, status=4), 210009))
    await hass.async_block_till_done()
    assert hass.states.get("vacuum.5_pro").state == "error"


async def test_ov21_cleans_rooms_with_the_direct_room_sweep(hass, setup_model):
    entry, device = await setup_model(_MODEL)
    client = entry.runtime_data.client
    device.call_action.reset_mock()
    await client.async_clean_segments(["5"])
    device.call_action.assert_any_call(
        ActionAddress(siid=2, aiid=16), [{"piid": 15, "value": "5"}]
    )


async def test_ov21_lists_its_named_rooms(hass, setup_model):
    await setup_model(_MODEL)
    vacuum = hass.data["entity_components"]["vacuum"].get_entity("vacuum.5_pro")
    segments = await vacuum.async_get_segments()
    assert Segment(id="5", name="Hallway") in segments
    assert len(segments) == 7
