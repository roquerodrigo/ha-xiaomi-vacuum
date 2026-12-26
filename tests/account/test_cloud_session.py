import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.xiaomi_vacuum.account.cloud_session import (
    async_store_cloud_session,
    cloud_session_data,
    stored_cloud_session,
)
from custom_components.xiaomi_vacuum.const import DOMAIN
from custom_components.xiaomi_vacuum.models import CloudSessionTokens

STORED = {
    "cloud_ssecurity": "S",
    "cloud_service_token": "T",
    "cloud_user_id": "U",
    "cloud_pass_token": "P",
    "cloud_device_id": "D",
}
TOKENS = CloudSessionTokens("S", "T", "U", "P", "D")
OLD_TOKENS = CloudSessionTokens("S", "T", "U")


def test_a_stored_session_is_the_one_that_was_stored():
    assert stored_cloud_session(STORED) == TOKENS
    assert cloud_session_data(TOKENS) == STORED


def test_an_entry_older_than_the_pass_token_has_a_session():
    stored = {key: STORED[key] for key in list(STORED)[:3]}
    assert stored_cloud_session(stored) == OLD_TOKENS


@pytest.mark.parametrize("missing", list(STORED)[:3])
def test_an_incomplete_session_is_none(missing):
    assert stored_cloud_session({**STORED, missing: None}) is None


async def test_a_session_without_a_pass_token_keeps_the_stored_one(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"host": "192.0.2.1", **STORED})
    entry.add_to_hass(hass)
    renewed = CloudSessionTokens("S2", "T2", "U")
    async_store_cloud_session(hass, entry, TOKENS, renewed)
    assert entry.data == {
        "host": "192.0.2.1",
        **STORED,
        "cloud_ssecurity": "S2",
        "cloud_service_token": "T2",
    }


async def test_a_session_stored_during_a_renewal_is_kept(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={**STORED, "cloud_user_id": "U2"})
    entry.add_to_hass(hass)
    renewed = CloudSessionTokens("S2", "T2", "U", "P2", "D")
    async_store_cloud_session(hass, entry, TOKENS, renewed)
    assert entry.data == {**STORED, "cloud_user_id": "U2"}


def test_no_token_is_printed():
    tokens = CloudSessionTokens("s3cr3t", "s3cr3t", "s3cr3t", "s3cr3t", "s3cr3t")
    assert "s3cr3t" not in repr(tokens)
