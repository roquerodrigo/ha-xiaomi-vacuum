"""Config flow for xiaomi_vacuum: the vacuum is found in the Xiaomi account."""

import asyncio
import base64
from typing import TYPE_CHECKING, cast

import probatio
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.device_registry import format_mac

from .account import async_create_cloud, cloud_session_data
from .api import (
    XiaomiVacuumApiClient,
    XiaomiVacuumApiClientCommunicationError,
    XiaomiVacuumApiClientError,
)
from .cloud import XiaomiCloud, XiaomiCloudAuthError, XiaomiCloudError
from .const import (
    CONF_CLOUD_COUNTRY,
    CONF_HOST,
    CONF_NAME,
    CONF_TOKEN,
    DEFAULT_CLOUD_REGION,
    DOMAIN,
    LOGGER,
    VACUUM_MODEL_PREFIX,
)
from .flows import (
    CONF_DEVICE,
    CONF_SIGN_IN,
    build_device_schema,
    build_reconfigure_schema,
    build_region_schema,
)
from .identity import stored_device_info
from .spec import DEFAULT_MODEL, SUPPORTED_MODELS, get_spec

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
    from homeassistant.helpers.typing import ConfigType

    from .models import (
        XiaomiCloudDevice,
        XiaomiVacuumConfigData,
        XiaomiVacuumConfigEntry,
    )


# The vacuum gets its address a moment after it is announced, and the library greets it
# again after ten seconds.
_NEW_ADDRESS_PATIENCE_SECONDS = 15


class XiaomiVacuumFlowHandler(ConfigFlow, domain=DOMAIN):
    """
    Pick the region, scan the QR code and pick the vacuum.

    Reauth signs in again for an entry whose session was lost. Reconfigure looks
    for the vacuum of an entry again, in another region, account or address.
    """

    VERSION = 1

    def __init__(self) -> None:
        """Initialize what the steps hand over to each other."""
        super().__init__()
        self._region = DEFAULT_CLOUD_REGION
        self._cloud: XiaomiCloud | None = None
        self._is_cloud_shared = False
        self._qr_image = ""
        self._sign_in: asyncio.Task[None] | None = None
        self._devices: list[XiaomiCloudDevice] = []

    @callback
    def async_remove(self) -> None:
        """Close the connections to the cloud when the flow ends, however it does."""
        self._use_cloud(None)

    async def async_step_user(
        self, user_input: ConfigType | None = None
    ) -> ConfigFlowResult:
        """Pick the region of the account, then sign in."""
        if user_input is None:
            return self.async_show_form(
                step_id="user", data_schema=build_region_schema(DEFAULT_CLOUD_REGION)
            )
        self._region = user_input[CONF_CLOUD_COUNTRY]
        return await self.async_step_qr()

    async def async_step_dhcp(
        self, discovery_info: DhcpServiceInfo
    ) -> ConfigFlowResult:
        """
        Follow a vacuum that is already set up to the address it has now.

        Home Assistant only tells about the vacuums of its device registry, so there
        is none to add. The MAC address tells whose entry it is, and the vacuum has to
        answer at the new address before the entry leaves the one it has.
        """
        mac = format_mac(discovery_info.macaddress)
        address = discovery_info.ip
        for entry in self._async_current_entries():
            info = stored_device_info(cast("XiaomiVacuumConfigData", entry.data))
            if mac == format_mac((info and info.mac_address) or entry.unique_id or ""):
                await self.async_set_unique_id(entry.unique_id)
                if address != entry.data[CONF_HOST] and not await _async_answers(
                    entry, address
                ):
                    return self.async_abort(reason="local_unreachable")
                self._abort_if_unique_id_configured({CONF_HOST: address})
        return self.async_abort(reason="already_configured")

    async def async_step_reconfigure(
        self, user_input: ConfigType | None = None
    ) -> ConfigFlowResult:
        """
        Find the vacuum of the entry again.

        The stored session is used, unless there is none or somebody wants to
        sign in with another account.
        """
        entry = self._get_reconfigure_entry()
        if user_input is None:
            region = entry.data.get(CONF_CLOUD_COUNTRY, DEFAULT_CLOUD_REGION)
            return self.async_show_form(
                step_id="reconfigure", data_schema=build_reconfigure_schema(region)
            )
        self._region = user_input[CONF_CLOUD_COUNTRY]
        if user_input[CONF_SIGN_IN]:
            return await self.async_step_qr()
        # Two clients of a session would spend its login twice, so the one of the
        # entry is used, if there is one.
        is_running = entry.state is ConfigEntryState.LOADED
        cloud = entry.runtime_data.coordinator.cloud if is_running else None
        self._use_cloud(
            cloud or async_create_cloud(self.hass, entry), is_shared=cloud is not None
        )
        if self._cloud is None:
            return await self.async_step_qr()
        return await self.async_step_discover()

    async def async_step_reauth(
        self,
        entry_data: Mapping[str, str],  # noqa: ARG002 -- part of the signature Home Assistant calls
    ) -> ConfigFlowResult:
        """Start a new sign-in after Xiaomi refused the stored one."""
        self._region = self._get_reauth_entry().data[CONF_CLOUD_COUNTRY]
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: ConfigType | None = None
    ) -> ConfigFlowResult:
        """Wait for somebody to be there before a QR code starts to expire."""
        if user_input is None:
            return self._show_reauth_confirm()
        return await self.async_step_qr()

    async def async_step_reauth_finish(
        self,
        user_input: ConfigType | None = None,  # noqa: ARG002 -- part of the signature Home Assistant calls
    ) -> ConfigFlowResult:
        """Store the new session, if its account has the vacuum of the entry."""
        entry = self._get_reauth_entry()
        if self._cloud is None or (tokens := self._cloud.tokens) is None:
            return self.async_abort(reason="reauth_failed")
        if tokens.user_id != cast("XiaomiVacuumConfigData", entry.data).get(
            "cloud_user_id"
        ):
            try:
                self._devices = await self._cloud.async_list_devices(self._region)
            except XiaomiCloudError as exception:
                LOGGER.warning("Failed to list devices: %s", exception)
                return self.async_abort(reason="cloud_list_failed")
            if self._find_vacuum_of(entry) is None:
                self._use_cloud(None)
                return self._show_reauth_confirm("wrong_account")
        return self.async_update_reload_and_abort(
            entry, data_updates=cloud_session_data(tokens)
        )

    async def async_step_qr(
        self,
        user_input: ConfigType | None = None,  # noqa: ARG002 -- part of the signature Home Assistant calls
    ) -> ConfigFlowResult:
        """Show a QR code and wait in the background until somebody scans it."""
        if self._sign_in is None and not await self._async_start_sign_in():
            # A form, and not the end of a progress that never began: Home
            # Assistant would call the next step with the input of this one,
            # which would ask for another code at once, and so on.
            return self._show_qr_failed("qr_not_started")
        sign_in = cast("asyncio.Task[None]", self._sign_in)
        if not sign_in.done():
            return self.async_show_progress(
                step_id="qr",
                progress_action="waiting_for_scan",
                description_placeholders={"qr_image": self._qr_image},
                progress_task=sign_in,
            )
        self._sign_in = None
        try:
            sign_in.result()
        except XiaomiCloudError as exception:
            LOGGER.debug("Nobody signed in: %s", exception)
            return self.async_show_progress_done(next_step_id="qr_failed")
        return self.async_show_progress_done(
            next_step_id=(
                "reauth_finish" if self.source == SOURCE_REAUTH else "discover"
            )
        )

    async def async_step_qr_failed(
        self, user_input: ConfigType | None = None
    ) -> ConfigFlowResult:
        """Offer another QR code."""
        if user_input is not None:
            return await self.async_step_qr()
        return self._show_qr_failed("qr_not_scanned")

    async def async_step_discover(
        self, user_input: ConfigType | None = None
    ) -> ConfigFlowResult:
        """Look for the vacuums of the account, asking when there are several."""
        if not self._devices:
            failure = await self._async_load_devices()
            if failure is not None:
                return failure
        chosen = self._devices[0] if len(self._devices) == 1 else None
        if self.source == SOURCE_RECONFIGURE:
            # Any other vacuum is refused, since the entry is of this one.
            vacuum = self._find_vacuum_of(self._get_reconfigure_entry())
            chosen = vacuum or self._devices[0]
        if chosen is None and user_input is not None:
            chosen = next(
                device
                for device in self._devices
                if device.device_id == user_input[CONF_DEVICE]
            )
        if chosen is not None:
            return await self._async_finish(chosen)
        return self.async_show_form(
            step_id="discover", data_schema=build_device_schema(self._devices)
        )

    async def _async_load_devices(self) -> ConfigFlowResult | None:
        """Read the vacuums of the account; a result means that there are none."""
        if self._cloud is None:
            return self.async_abort(reason="cloud_list_failed")
        try:
            devices = await self._cloud.async_list_devices(self._region)
        except XiaomiCloudAuthError:
            LOGGER.debug("Xiaomi refused the session; asking for a new sign-in")
            self._use_cloud(None)
            return await self.async_step_qr()
        except XiaomiCloudError as exception:
            LOGGER.warning("Failed to list devices: %s", exception)
            return self.async_abort(reason="cloud_list_failed")
        self._devices = [
            device
            for device in devices
            if device.model.startswith(VACUUM_MODEL_PREFIX)
            or device.model in SUPPORTED_MODELS
        ]
        if self._devices:
            return None
        if not devices:
            return self.async_abort(reason="no_vacuum_found")
        # The models tell a wrong region from a vacuum of an unknown family.
        LOGGER.warning(
            "None of the %d devices of the account in the region %s is a vacuum: %s",
            len(devices),
            self._region,
            sorted({device.model for device in devices}),
        )
        return self.async_abort(reason="no_vacuum_in_account")

    def _find_vacuum_of(
        self, entry: XiaomiVacuumConfigEntry
    ) -> XiaomiCloudDevice | None:
        """Return the vacuum of an entry among the devices of the account."""
        token = entry.data[CONF_TOKEN].casefold()
        return next(
            (
                device
                for device in self._devices
                if device.mac == entry.unique_id or device.token.casefold() == token
            ),
            None,
        )

    async def _async_finish(self, device: XiaomiCloudDevice) -> ConfigFlowResult:
        """Check that the vacuum answers at its address and store it."""
        await self.async_set_unique_id(device.mac or device.device_id)
        if self.source != SOURCE_RECONFIGURE:
            self._abort_if_unique_id_configured()
        elif device.mac:
            self._abort_if_unique_id_mismatch()
        if not device.local_ip:
            return self.async_abort(reason="no_local_ip")

        client = XiaomiVacuumApiClient(
            device.local_ip, device.token, get_spec(device.model)
        )
        try:
            info = await client.async_get_info()
        except XiaomiVacuumApiClientCommunicationError as exception:
            LOGGER.warning("Failed to reach the vacuum: %s", exception)
            return self.async_abort(reason="local_unreachable")
        except XiaomiVacuumApiClientError as exception:
            LOGGER.warning("Local probe failed: %s", exception)
            return self.async_abort(reason="local_probe_failed")
        finally:
            await client.async_close()

        if info.mac_address and info.mac_address != self.unique_id:
            await self.async_set_unique_id(info.mac_address, raise_on_progress=False)
        data: dict[str, str | None] = {
            CONF_HOST: device.local_ip,
            CONF_TOKEN: device.token,
            CONF_NAME: device.name,
            CONF_CLOUD_COUNTRY: device.country,
        }
        if self._cloud is not None and (tokens := self._cloud.tokens) is not None:
            data |= cloud_session_data(tokens)
        if self.source == SOURCE_RECONFIGURE:
            self._abort_if_unique_id_mismatch()
            return self.async_update_reload_and_abort(
                self._get_reconfigure_entry(), data_updates=data
            )
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=device.name, data=data)

    async def _async_start_sign_in(self) -> bool:
        """Get a QR code and start to wait for its scan; False without a code."""
        self._use_cloud(cloud := XiaomiCloud(self.hass, self._region))
        self._devices = []
        try:
            image, url, wait_seconds = await cloud.async_qr_start()
        except XiaomiCloudError as exception:
            LOGGER.warning("Failed to start the QR login: %s", exception)
            return False
        self._qr_image = f"data:image/png;base64,{base64.b64encode(image).decode()}"
        self._sign_in = self.hass.async_create_task(
            cloud.async_qr_login(url, wait_seconds)
        )
        return True

    def _use_cloud(self, cloud: XiaomiCloud | None, *, is_shared: bool = False) -> None:
        """Take a client of the cloud and close the one it replaces, if it is ours."""
        if self._cloud is not None and not self._is_cloud_shared:
            self.hass.async_create_background_task(
                self._cloud.async_close(), f"{DOMAIN}_close_flow_cloud"
            )
        self._cloud = cloud
        self._is_cloud_shared = is_shared

    def _show_reauth_confirm(self, error: str | None = None) -> ConfigFlowResult:
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=probatio.Schema({}),
            errors={"base": error} if error else None,
        )

    def _show_qr_failed(self, error: str) -> ConfigFlowResult:
        return self.async_show_form(
            step_id="qr_failed",
            data_schema=probatio.Schema({}),
            errors={"base": error},
        )


async def _async_answers(entry: XiaomiVacuumConfigEntry, address: str) -> bool:
    """Return whether the vacuum of an entry is at an address: only it has its token."""
    client = XiaomiVacuumApiClient(
        address, entry.data[CONF_TOKEN], get_spec(DEFAULT_MODEL)
    )
    try:
        async with asyncio.timeout(_NEW_ADDRESS_PATIENCE_SECONDS):
            await client.async_get_info()
    except (TimeoutError, XiaomiVacuumApiClientError) as exception:
        LOGGER.warning(
            "The vacuum does not answer at its new address; keeping the old one: %s",
            exception or "timeout",
        )
        return False
    finally:
        await client.async_close()
    return True
