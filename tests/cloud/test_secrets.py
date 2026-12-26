"""What the debug log of a failure holds, which people paste in public issues."""

import logging
import traceback

import aiohttp
import pytest
import requests

from custom_components.xiaomi_vacuum.cloud import XiaomiCloud, XiaomiCloudError
from custom_components.xiaomi_vacuum.models import CloudSessionTokens
from tests.conftest import b64_name, build_dreame_map
from tests.installation import installed_entry
from tests.vacuum_device import FakeVacuum, connected
from tests.xiaomi_cloud import (
    CLIENT_ID,
    MAP_URL,
    PASS_TOKEN,
    QR_START,
    SERVICE_TOKEN,
    SSECURITY,
    USER_ID,
    FakeXiaomiCloud,
    online,
)

SECRETS = (SSECURITY, SERVICE_TOKEN, PASS_TOKEN, "secret-nonce", "signed", USER_ID)


def _unreachable(url: str) -> requests.ConnectionError:
    """The error of requests, which quotes the whole address of the request."""
    return requests.ConnectionError(
        f"HTTPSConnectionPool(host='de.api.io.mi.com', port=443): Max retries "
        f"exceeded with url: {url} (Caused by NewConnectionError('no route'))"
    )


@pytest.fixture
def cloud() -> FakeXiaomiCloud:
    vacuum = FakeVacuum("xiaomi.vacuum.c102gl")
    cloud = FakeXiaomiCloud(vacuum)
    cloud.map_blob = build_dreame_map({"1": {"name": b64_name("Living room")}})
    with connected(vacuum), online(cloud):
        yield cloud


FAILURES = {
    "homes": _unreachable(f"/app/v2/homeroom/gethome?ssecurity={SSECURITY}&_nonce=x"),
    "messages": _unreachable(f"/app/v2/message/v2/list?ssecurity={SSECURITY}"),
    "map_url": _unreachable(f"/app/v2/home/x?data=x&ssecurity={SSECURITY}"),
    "map_download": _unreachable(f"/{USER_ID}/567/map.bin?signature=signed"),
    "map_url_pro": requests.exceptions.InvalidURL(f"Invalid URL '{MAP_URL}'"),
}


@pytest.mark.parametrize("purpose", FAILURES)
async def test_a_failure_does_not_write_a_secret_in_the_log(
    hass, cloud, caplog, purpose
):
    caplog.set_level(logging.DEBUG)
    cloud.failures[purpose] = FAILURES[purpose]
    entry = installed_entry(cloud.vacuums[0])
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await hass.config_entries.async_unload(entry.entry_id)
    assert cloud.requests[purpose]
    for secret in SECRETS:
        assert secret not in caplog.text


@pytest.mark.parametrize(
    "failure",
    [
        _unreachable("/sts?d=wb&nonce=secret-nonce"),
        _unreachable(f"/pass/serviceLogin?passToken={PASS_TOKEN}"),
    ],
    ids=["service_token", "sign_in"],
)
async def test_a_failed_renewal_is_told_without_its_secrets(
    hass, cloud, caplog, failure, request
):
    caplog.set_level(logging.DEBUG)
    cloud.expire_service_token()
    cloud.failures[request.node.callspec.id] = failure
    tokens = CloudSessionTokens(
        SSECURITY, SERVICE_TOKEN, USER_ID, PASS_TOKEN, CLIENT_ID
    )
    with pytest.raises(XiaomiCloudError) as raised:
        await XiaomiCloud(hass, "de", tokens).async_list_devices()
    told = "".join(traceback.format_exception(raised.value)) + caplog.text
    for secret in SECRETS:
        assert secret not in told
    assert "no route" in str(raised.value)


@pytest.mark.parametrize("purpose", ["scan", "service_token"])
async def test_a_failed_sign_in_is_told_without_its_secrets(
    hass, cloud, caplog, purpose
):
    caplog.set_level(logging.DEBUG)
    cloud.failures[purpose] = aiohttp.InvalidURL(
        "https://sts.api.io.mi.com/sts?d=wb&nonce=secret-nonce"
    )
    with pytest.raises(XiaomiCloudError) as raised:
        await XiaomiCloud(hass, "de").async_qr_login(QR_START["lp"], 1)
    told = "".join(traceback.format_exception(raised.value)) + caplog.text
    assert "secret-nonce" not in told
