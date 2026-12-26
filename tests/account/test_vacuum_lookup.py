"""The lookup of the vacuum in the account, and the issues that come from it."""

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import async_capture_events, async_fire_time_changed

from custom_components.xiaomi_vacuum.const import DOMAIN
from tests.conftest import b64_name, build_dreame_map
from tests.installation import ENTRY_ID, installed_entry
from tests.vacuum_device import FakeVacuum, connected
from tests.xiaomi_cloud import FakeXiaomiCloud, online

NEVER_FOUND = ("cloud_device",)
MAP = build_dreame_map({"1": {"name": b64_name("Living room")}})


@pytest.fixture
def vacuum() -> FakeVacuum:
    return FakeVacuum("xiaomi.vacuum.c102gl")


@pytest.fixture
def cloud(vacuum) -> FakeXiaomiCloud:
    return FakeXiaomiCloud(vacuum)


@pytest.fixture
async def start(hass, vacuum, cloud):
    """Set up an entry and wait for everything it does."""

    async def set_up(entry):
        entry.add_to_hass(hass)
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert entry.state is ConfigEntryState.LOADED
        return entry

    with connected(vacuum), online(cloud):
        yield set_up
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            await hass.config_entries.async_unload(entry.entry_id)


@pytest.fixture
def after(hass, freezer):
    async def wait(seconds: int) -> None:
        freezer.tick(seconds)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    return wait


@pytest.fixture
def issues(hass):
    """The names of the issues of the entry."""

    def names():
        return {
            issue_id.removesuffix(f"_{ENTRY_ID}")
            for domain, issue_id in ir.async_get(hass).issues
            if domain == DOMAIN
        }

    return names


@pytest.mark.parametrize("without", [(), NEVER_FOUND], ids=["known", "never found"])
async def test_an_account_without_the_vacuum_is_an_issue_when_it_says_so_twice(
    hass, start, vacuum, cloud, after, issues, without
):
    cloud.vacuums = []
    await start(installed_entry(vacuum, without=without))
    assert not issues()
    await after(61)
    assert issues() == {"vacuum_not_in_account"}
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"vacuum_not_in_account_{ENTRY_ID}"
    )
    assert issue.translation_placeholders == {"name": "X20 Plus"}

    # It is found without loading the entry again.
    cloud.vacuums = [vacuum]
    await after(121)
    assert not issues()
    assert cloud.requests["homes"] == 3
    # Another sign-in would not have changed that.
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert not cloud.sign_ins


async def test_one_answer_without_the_vacuum_proves_nothing(
    start, vacuum, cloud, after, issues
):
    cloud.vacuums = []
    await start(installed_entry(vacuum))
    cloud.vacuums = [vacuum]
    await after(61)
    assert not issues()
    assert cloud.requests["homes"] == 2
    await after(3600)
    assert cloud.requests["homes"] == 2


async def test_a_map_that_arrives_says_that_the_account_has_the_vacuum(
    hass, start, vacuum, cloud, after, issues
):
    cloud.vacuums = []
    cloud.map_blob = MAP
    changes = async_capture_events(hass, ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED)
    entry = await start(installed_entry(vacuum))
    await after(61)
    await after(121)
    assert cloud.requests["homes"] == 3
    assert not changes

    cloud.map_blob = None
    await entry.runtime_data.map_coordinator.async_refresh()
    await after(241)
    assert issues() == {"vacuum_not_in_account"}

    cloud.map_blob = MAP
    lookups = cloud.requests["homes"]
    await entry.runtime_data.map_coordinator.async_refresh()
    assert not issues()
    assert cloud.requests["homes"] == lookups


async def test_a_cloud_in_trouble_does_not_settle_who_has_the_vacuum(
    start, vacuum, cloud, after, issues
):
    cloud.vacuums = []
    await start(installed_entry(vacuum))
    cloud.failures["homes"] = 500
    await after(61)
    assert not issues()
    cloud.failures.clear()
    await after(121)
    assert issues() == {"vacuum_not_in_account"}


@pytest.mark.parametrize("without", [(), NEVER_FOUND], ids=["known", "never found"])
async def test_a_vacuum_that_was_paired_again_has_to_be_reconfigured(
    hass, start, vacuum, cloud, after, issues, without
):
    cloud.tokens[vacuum.device_id] = "ab" * 16
    entry = await start(installed_entry(vacuum, without=without))
    assert issues() == {"vacuum_paired_again"}
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    await after(3601)
    assert cloud.requests["homes"] == 1

    flow = await entry.start_reconfigure_flow(hass)
    await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"cloud_country": "de"}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data["token"] == "ab" * 16
    assert not issues()


async def test_an_account_that_lists_the_vacuum_again_with_another_token(
    start, vacuum, cloud, after, issues
):
    cloud.vacuums = []
    await start(installed_entry(vacuum))
    await after(61)
    cloud.vacuums = [vacuum]
    cloud.tokens[vacuum.device_id] = "ab" * 16
    await after(121)
    assert issues() == {"vacuum_paired_again"}


async def test_removing_an_entry_withdraws_its_issues(
    hass, start, vacuum, cloud, issues
):
    cloud.tokens[vacuum.device_id] = "ab" * 16
    entry = await start(installed_entry(vacuum))
    assert issues()
    await hass.config_entries.async_remove(entry.entry_id)
    assert not issues()


async def test_a_known_vacuum_is_checked_once(start, vacuum, cloud, after):
    """Nothing waits for the answer of a cloud that is down."""
    cloud.failures["homes"] = 500
    await start(installed_entry(vacuum))
    for _ in range(4):
        await after(3601)
    assert cloud.requests["homes"] == 1


@pytest.mark.parametrize("failure", [None, 500], ids=["not listed", "cloud down"])
async def test_a_vacuum_never_found_is_looked_up_every_hour_in_the_end(
    start, vacuum, cloud, after, failure
):
    cloud.vacuums = []
    cloud.failures["homes"] = failure
    await start(installed_entry(vacuum, without=NEVER_FOUND))
    for pause in (60, 120, 240, 480, 960, 1920, 3600, 3600, 3600):
        lookups = cloud.requests["homes"]
        await after(pause - 1)
        assert cloud.requests["homes"] == lookups, pause
        await after(2)
        assert cloud.requests["homes"] == lookups + 1, pause


async def test_nothing_is_looked_up_after_the_unload(hass, start, vacuum, cloud, after):
    cloud.vacuums = []
    entry = await start(installed_entry(vacuum))
    await hass.config_entries.async_unload(entry.entry_id)
    cloud.requests.clear()
    await after(61)
    assert not cloud.requests
