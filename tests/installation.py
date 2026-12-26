"""An entry as a finished setup of the previous releases left it."""

from typing import TYPE_CHECKING, Any

from pytest_homeassistant.common import MockConfigEntry

from custom_components.xiaomi_vacuum.const import DOMAIN

from .xiaomi_cloud import CLIENT_ID, PASS_TOKEN, SERVICE_TOKEN, SSECURITY, USER_ID

if TYPE_CHECKING:
    from .vacuum_device import FakeVacuum

ENTRY_ID = "01JXIAOMIVACUUMENTRY000001"
MAP_KEY = f"xiaomi_vacuum.map_{ENTRY_ID}"


def installed_entry(
    vacuum: FakeVacuum, *, without: tuple[str, ...] = (), **data: Any
) -> MockConfigEntry:
    """Return the entry of a vacuum, without the keys an older release lacked."""
    stored = {
        "host": vacuum.host,
        "token": "0" * 32,
        "name": vacuum.name,
        "cloud_country": "de",
        "cloud_ssecurity": SSECURITY,
        "cloud_service_token": SERVICE_TOKEN,
        "cloud_user_id": USER_ID,
        "cloud_pass_token": PASS_TOKEN,
        "cloud_device_id": CLIENT_ID,
        "device_info": {
            "model": vacuum.model,
            "mac_address": vacuum.mac,
            "firmware_version": vacuum.firmware,
            "hardware_version": "rev1",
        },
        "cloud_device": {
            "device_id": vacuum.device_id,
            "name": vacuum.name,
            "model": vacuum.model,
            "country": "de",
            "local_ip": vacuum.host,
            "mac": vacuum.mac,
        },
        **data,
    }
    return MockConfigEntry(
        domain=DOMAIN,
        entry_id=ENTRY_ID,
        version=1,
        title=vacuum.name,
        unique_id=vacuum.mac,
        data={key: value for key, value in stored.items() if key not in without},
    )
