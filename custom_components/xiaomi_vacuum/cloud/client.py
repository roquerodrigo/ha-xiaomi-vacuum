"""Async-friendly Xiaomi cloud client (executor-backed)."""

from __future__ import annotations

import asyncio
import json
from functools import partial
from typing import TYPE_CHECKING

import aiohttp
import requests
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from ..const import LOGGER  # noqa: TID252
from .connector import _HTTP_OK, _XiaomiCloudConnector
from .errors import (
    XiaomiCloudAuthError,
    XiaomiCloudConnectionError,
    XiaomiCloudError,
)
from .redaction import response_key_names, sanitized_error_text

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

    from ..data import CloudSessionTokens, JsonValue  # noqa: TID252
    from ..spec.addresses import MiotEventAddress  # noqa: TID252
    from .device_info import XiaomiDeviceInfo


class XiaomiCloud:
    """Async-friendly wrapper around _XiaomiCloudConnector (executor-backed)."""

    def __init__(self, hass: HomeAssistant, country: str) -> None:
        """Initialize the cloud client (no network calls until login)."""
        self._hass = hass
        self._country = country
        self._connector = _XiaomiCloudConnector()
        self._device: XiaomiDeviceInfo | None = None
        self._logged_in = False
        self._fault_texts: dict[int, str] = {}
        self._fault_codes_seen: set[int] = set()
        self._refresh_lock = asyncio.Lock()
        self._refresh_rejected = False
        # Called with the new tokens after a silent session refresh so the
        # integration can persist them.
        self.on_session_refreshed: Callable[[CloudSessionTokens], None] | None = None

    @classmethod
    def from_session(  # noqa: PLR0913
        cls,
        hass: HomeAssistant,
        country: str,
        ssecurity: str,
        service_token: str,
        user_id: str,
        *,
        pass_token: str | None = None,
        device_id: str | None = None,
    ) -> XiaomiCloud:
        """Build a logged-in client from previously saved session tokens."""
        instance = cls(hass, country)
        instance._connector.restore_session(
            ssecurity=ssecurity,
            user_id=user_id,
            service_token=service_token,
            pass_token=pass_token,
            device_id=device_id,
        )
        instance._logged_in = True
        return instance

    @property
    def device(self) -> XiaomiDeviceInfo | None:
        """The cloud-resolved device, or None before async_resolve_device."""
        return self._device

    def session_tokens(self) -> CloudSessionTokens:
        """Expose the active session tokens for persistence in the config entry."""
        return {
            "ssecurity": self._connector.ssecurity,
            "service_token": self._connector.service_token,
            "user_id": self._connector.user_id,
            "pass_token": self._connector.pass_token,
            "device_id": self._connector.device_id,
        }

    async def async_qr_start(self) -> tuple[bytes, str, int]:
        """Start the QR login flow; returns (png_bytes, long_polling_url, timeout_s)."""
        return await self._run(self._connector.start_qr_login)

    async def async_qr_login(
        self, long_polling_url: str, wait_seconds: int = 300
    ) -> None:
        """
        Wait for the user to scan the QR; sets session tokens on success.

        Uses native aiohttp for the long-poll so the task can be cancelled
        cleanly on HA shutdown — a sync request in an executor thread blocks
        the interpreter's exit until the 5-minute timeout fires.
        """
        ok = await self._async_poll_qr_login(long_polling_url, wait_seconds)
        if not ok:
            msg = "QR code not scanned in time (or login failed)"
            raise XiaomiCloudAuthError(msg)
        self._logged_in = True

    async def _async_poll_qr_login(
        self,
        long_polling_url: str,
        timeout: int,  # noqa: ASYNC109
    ) -> bool:
        # A dedicated session (own cookie jar) keeps the Xiaomi account cookies
        # set during login out of Home Assistant's shared client session, where
        # any integration hitting a Xiaomi domain would silently replay them.
        # It shares Home Assistant's connector, so it is released with detach();
        # Home Assistant forbids close() on the sessions it creates.
        session = async_create_clientsession(self._hass, auto_cleanup=False)
        try:
            return await self._async_poll_qr_login_in_session(
                session, long_polling_url, timeout
            )
        finally:
            session.detach()

    async def _async_poll_qr_login_in_session(  # noqa: PLR0911
        self,
        session: aiohttp.ClientSession,
        long_polling_url: str,
        timeout: int,  # noqa: ASYNC109
    ) -> bool:
        read_timeout = aiohttp.ClientTimeout(total=max(timeout + 15, 30))
        try:
            async with session.get(
                long_polling_url, timeout=read_timeout, allow_redirects=False
            ) as resp:
                if resp.status != _HTTP_OK:
                    LOGGER.debug("QR long-poll status %s", resp.status)
                    return False
                text = await resp.text()
        except (TimeoutError, aiohttp.ClientError) as exc:
            LOGGER.debug("QR long-poll failed: %s", exc)
            return False

        try:
            body = json.loads(text.replace("&&&START&&&", ""))
        except ValueError:
            LOGGER.debug("QR long-poll returned a non-JSON body")
            return False
        if not isinstance(body, dict) or "ssecurity" not in body:
            LOGGER.debug(
                "QR long-poll returned without ssecurity; keys: %s",
                response_key_names(body),
            )
            return False
        user_id = body.get("userId")
        if user_id is None:
            LOGGER.debug(
                "QR long-poll returned without userId; keys: %s",
                response_key_names(body),
            )
            return False
        location = body.get("location")
        if not location:
            return False

        try:
            async with session.get(
                location, timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status != _HTTP_OK:
                    return False
                token_cookie = resp.cookies.get("serviceToken")
        except (TimeoutError, aiohttp.ClientError) as exc:
            LOGGER.debug("Service-token fetch failed: %s", exc)
            return False
        if not token_cookie:
            return False
        self._connector.restore_session(
            ssecurity=body["ssecurity"],
            user_id=str(user_id),
            service_token=token_cookie.value,
            pass_token=body.get("passToken"),
        )
        return True

    async def async_resolve_device(self, token: str) -> XiaomiDeviceInfo:
        """Find the vacuum in the cloud account and cache it on this client."""
        device = await self._run(self._connector.find_device, token, self._country)
        if device is None:
            msg = "No device matching the configured token found in the cloud account"
            raise XiaomiCloudError(msg)
        self._device = device
        LOGGER.debug(
            "Cloud-resolved device: model=%s did=%s",
            device.model,
            device.device_id,
        )
        return device

    def restore_device(self, device: XiaomiDeviceInfo) -> None:
        """Adopt a previously resolved device without querying the cloud."""
        self._device = device
        LOGGER.debug(
            "Restored cloud device: model=%s did=%s",
            device.model,
            device.device_id,
        )

    async def async_list_devices(
        self, model_prefix: str = ""
    ) -> list[XiaomiDeviceInfo]:
        """Enumerate every device in the account whose model starts with prefix."""
        devices = await self._run(
            lambda: list(self._connector.iter_devices(self._country))
        )
        if not model_prefix:
            return devices
        return [d for d in devices if d.model.startswith(model_prefix)]

    async def async_get_map_bytes(
        self, map_obj_name: str, endpoints: tuple[str, ...]
    ) -> bytes | None:
        """Resolve map_obj_name → URL → binary blob."""
        if not self._logged_in or not self._device:
            return None
        url = await self._run(
            self._connector.get_map_url,
            self._device.country,
            map_obj_name,
            endpoints,
        )
        if not url:
            return None
        return await self._run(self._connector.get_map_bytes, url)

    async def async_call_action(
        self, siid: int, aiid: int, params: list[str] | None = None
    ) -> dict[str, JsonValue] | None:
        """
        Invoke a MIoT action through the cloud (reliable TCP).

        Used as the transport for multi-step flows that local UDP mishandles
        (notably the S20+ room-clean, where ``set-room-clean-configs`` +
        ``start-custom-sweep`` routinely time out locally with ``-9999``). The
        Mi Home app uses this same cloud path.
        """
        if not self._logged_in or not self._device:
            return None
        return await self._run(
            self._connector.call_action,
            self._device.country,
            self._device.device_id,
            siid,
            aiid,
            params,
        )

    async def async_fault_history(
        self, fault_event: MiotEventAddress, limit: int = 50
    ) -> list[dict[str, str | int]]:
        """Return redacted historical fault events; read-only and on demand."""
        if not self._logged_in or self._device is None:
            msg = "No active device cloud connection"
            raise XiaomiCloudConnectionError(msg)
        return await self._run(
            self._connector.get_device_fault_messages,
            self._device.country,
            self._device.device_id,
            fault_event,
            limit,
        )

    async def async_fault_text(self, code: int) -> str | None:
        """
        Return the localized text for a fault `code`, or None if unknown.

        Results are cached per code; the cloud message feed is only queried
        when a code we have not seen before appears. A code with no matching
        message is not re-queried within the session. A rejected session
        (XiaomiCloudAuthError) propagates so the caller can prompt reauth.
        """
        if not self._logged_in or not self._device or not code:
            return None
        # Query the feed once per code so an unmatched fault doesn't re-hit
        # the cloud on every poll.
        if code not in self._fault_codes_seen:
            try:
                texts = await self._run(
                    self._connector.get_device_fault_texts,
                    self._device.country,
                    self._device.device_id,
                )
            except XiaomiCloudAuthError:
                raise
            except XiaomiCloudError as exc:
                LOGGER.debug("Failed to fetch fault texts: %s", exc)
                return None
            self._fault_texts.update(texts)
            self._fault_codes_seen.add(int(code))
        return self._fault_texts.get(int(code))

    async def _run[T, **P](
        self, func: Callable[P, T], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        """Run a connector call; on a rejected session, refresh it once and retry."""
        stale_token = self._connector.service_token
        try:
            return await self._run_once(func, *args, **kwargs)
        except XiaomiCloudAuthError:
            if not await self._async_refresh_session(stale_token):
                raise
        return await self._run_once(func, *args, **kwargs)

    async def _async_refresh_session(self, stale_token: str | None) -> bool:
        """Renew an expired session with the stored passToken; True when renewed."""
        async with self._refresh_lock:
            if self._connector.service_token != stale_token:
                return True  # a concurrent call already refreshed it
            if self._refresh_rejected or not self._connector.pass_token:
                return False
            if not await self._run_once(self._connector.refresh_session):
                # Do not ask the account server again on every poll.
                self._refresh_rejected = True
                LOGGER.warning(
                    "Xiaomi no longer accepts the stored login; a QR reauth is needed"
                )
                return False
        LOGGER.info("Xiaomi cloud session expired; refreshed it without reauth")
        if self.on_session_refreshed is not None:
            self.on_session_refreshed(self.session_tokens())
        return True

    async def _run_once[T, **P](
        self, func: Callable[P, T], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        try:
            return await self._hass.async_add_executor_job(
                partial(func, *args, **kwargs)
            )
        except requests.RequestException as exception:
            msg = f"Cannot reach the Xiaomi cloud: {sanitized_error_text(exception)}"
            raise XiaomiCloudConnectionError(msg) from exception
        except ValueError as exception:
            # A 200 response whose body is not decodable/parsable (proxy or
            # captive-portal page, truncated body, session desync) surfaces as
            # base64/JSON ValueErrors — infrastructure trouble, not a bug.
            msg = f"Malformed response from the Xiaomi cloud: {exception}"
            raise XiaomiCloudConnectionError(msg) from exception
