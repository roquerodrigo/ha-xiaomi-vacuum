"""
How much of the Xiaomi cloud an installation uses, counted request by request.

A session lost for good costs a QR code scanned by hand, and the account is
throttled when it is asked too much. ``LIMITS`` is what release 2.20.0 used in
each situation: the integration may use less, never more. Requests of one kind may
replace those of another, but the total and the sign-ins may not grow.
"""

from collections import Counter

import pytest
import requests
from homeassistant.config_entries import ConfigEntryState
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.xiaomi_vacuum.const import DOMAIN
from tests.conftest import b64_name, build_dreame_map

from .installation import installed_entry
from .vacuum_device import FakeVacuum, connected
from .xiaomi_cloud import FakeXiaomiCloud, fault_message, online

MODEL = "xiaomi.vacuum.c102gl"
STEP_SECONDS = 10

_START = {
    "homes": 1,
    "devices": 1,
    "messages": 1,
    "map_url": 1,
    "map_url_pro": 1,
    "map_download": 1,
}
_START_AND_TEN_MINUTES = {
    **_START,
    "map_url": 11,
    "map_url_pro": 11,
    "map_download": 11,
}

#: The most requests of each kind, in the ten minutes after a start.
LIMITS = {
    "a stored session": _START_AND_TEN_MINUTES,
    "a device never looked up": _START_AND_TEN_MINUTES,
    "a fault without a text": _START_AND_TEN_MINUTES,
    "an expired session": {
        **_START_AND_TEN_MINUTES,
        "homes": 2,
        "sign_in": 1,
        "service_token": 1,
    },
    "a refused login": {"homes": 1, "sign_in": 1, "messages": 21, "map_url": 11},
    "a refused login, device never looked up": {"homes": 1, "sign_in": 1},
    "an old entry that expired": {"homes": 1, "messages": 21, "map_url": 11},
    "an old entry that expired, device never looked up": {"homes": 1},
    "a vacuum out of the account": _START_AND_TEN_MINUTES,
    # Release 2.20.0 asked once and called it a lost session, for good. One list
    # without the vacuum proves nothing, so it is asked again after 1, 3 and 7
    # minutes, and every hour in the end.
    "a vacuum out of the account, never looked up": {"homes": 4, "devices": 4},
    "a cloud that is down": {"homes": 1, "messages": 21, "map_url": 11},
    "a cloud that is down, device never looked up": {"homes": 11},
    "an account server that is down": {
        "homes": 1,
        "sign_in": 33,
        "messages": 21,
        "map_url": 11,
    },
    # Release 2.20.0 gave the session up after the first attempt, for good. What is
    # left is one more sign-in after five minutes, and then less and less often.
    "a renewal that fails halfway": {
        "homes": 1,
        "sign_in": 2,
        "service_token": 2,
        "messages": 21,
        "map_url": 11,
    },
    "a renewal with a strange answer": {
        "homes": 1,
        "sign_in": 2,
        "messages": 21,
        "map_url": 11,
    },
}

#: The situations in which somebody has to sign in again.
REAUTH = {
    situation for situation in LIMITS if "refused" in situation or "old" in situation
}


@pytest.fixture
def vacuum() -> FakeVacuum:
    return FakeVacuum(MODEL)


@pytest.fixture
def cloud(vacuum) -> FakeXiaomiCloud:
    cloud = FakeXiaomiCloud(vacuum)
    cloud.map_blob = build_dreame_map({"1": {"name": b64_name("Living room")}})
    cloud.messages = [fault_message(68, "Mop pads need to be rinsed")]
    return cloud


@pytest.fixture
def usage(hass, vacuum, cloud, freezer):
    """Start an entry, let some minutes pass and return what it asked the cloud."""

    async def use(entry, minutes: int = 10) -> Counter[str]:
        entry.add_to_hass(hass)
        with connected(vacuum), online(cloud):
            await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done(wait_background_tasks=True)
            for _ in range(minutes * 60 // STEP_SECONDS):
                freezer.tick(STEP_SECONDS)
                async_fire_time_changed(hass)
                await hass.async_block_till_done(wait_background_tasks=True)
            used = Counter(cloud.requests)
            if entry.state is ConfigEntryState.LOADED:
                await hass.config_entries.async_unload(entry.entry_id)
        return used

    return use


def _arrange(situation: str, vacuum: FakeVacuum, cloud: FakeXiaomiCloud):
    """Return the entry of a situation, with the cloud as it is then."""
    without: list[str] = []
    if "never looked up" in situation:
        without += ["cloud_device"]
    if "old entry" in situation:
        without += ["cloud_pass_token", "cloud_device_id"]
    if (
        "expired" in situation
        or "refused" in situation
        or "account server" in situation
        or "renewal" in situation
    ):
        cloud.expire_service_token()
    if "refused" in situation:
        cloud.pass_token = "replaced-by-a-password-change"
    if "out of the account" in situation:
        cloud.vacuums = []
    if "without a text" in situation:
        cloud.messages = []
    if "cloud that is down" in situation:
        cloud.failures["*"] = requests.ConnectionError("no route to host")
    if "account server" in situation:
        cloud.failures["sign_in"] = 503
    if "halfway" in situation:
        cloud.failures["service_token"] = 502
    if "strange answer" in situation:
        cloud.failures["sign_in"] = "{}"
    return installed_entry(vacuum, without=tuple(without))


@pytest.mark.parametrize("situation", LIMITS)
async def test_the_cloud_is_asked_no_more_than_before(
    hass, usage, vacuum, cloud, situation
):
    used = await usage(_arrange(situation, vacuum, cloud))
    limit = Counter(LIMITS[situation])
    assert used["sign_in"] <= limit["sign_in"]
    assert used.total() <= limit.total(), f"{situation}: {dict(used)}"


@pytest.mark.parametrize("situation", sorted(REAUTH))
async def test_a_lost_session_asks_for_a_sign_in(hass, usage, vacuum, cloud, situation):
    entry = _arrange(situation, vacuum, cloud)
    await usage(entry)
    (flow,) = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert flow["context"]["source"] == "reauth"
    assert flow["context"]["entry_id"] == entry.entry_id


async def test_a_renewed_session_is_stored(hass, usage, vacuum, cloud):
    """The tokens rotate, so the next start needs the ones of the last renewal."""
    entry = _arrange("an expired session", vacuum, cloud)
    await usage(entry)
    assert cloud.sign_ins == 1
    assert entry.data["cloud_ssecurity"] == cloud.ssecurity
    assert entry.data["cloud_service_token"] == cloud.service_token
    assert entry.data["cloud_pass_token"] == cloud.pass_token
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)


@pytest.mark.parametrize("situation", [name for name in LIMITS if "renewal" in name])
async def test_a_renewal_that_failed_is_tried_again_and_works(
    hass, usage, vacuum, cloud, situation
):
    """Without anybody signing in, however long the trouble lasted."""
    entry = _arrange(situation, vacuum, cloud)
    await usage(entry, minutes=30)
    # At 0, 5 and 15 minutes: the pause doubles.
    assert cloud.sign_ins == 3
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)

    cloud.failures.clear()
    before = cloud.requests["map_download"]
    await usage(entry, minutes=1)
    assert cloud.requests["map_download"] > before
    assert entry.data["cloud_service_token"] == cloud.service_token
