"""Asynchronous client of the Xiaomi cloud."""

import asyncio
import json
from functools import partial
from typing import TYPE_CHECKING

import aiohttp
import requests
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from ..const import DOMAIN, LOGGER
from .connector import XiaomiCloudConnector
from .exceptions import (
    XiaomiCloudAuthError,
    XiaomiCloudConnectionError,
    XiaomiCloudDeviceNotFoundError,
    XiaomiCloudDeviceTokenError,
    XiaomiCloudError,
)
from .fault_texts import FaultTexts
from .redaction import response_key_names, sanitized_error_text

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

    from ..models import CloudSessionTokens, FaultEvent, JsonObject, XiaomiCloudDevice
    from ..spec import MiotEventAddress

_HTTP_OK = 200
# Seconds between two attempts to renew a session that did not work.
_SHORTEST_RENEWAL_PAUSE = 300
_LONGEST_RENEWAL_PAUSE = 6 * 3600


class XiaomiCloud:
    """
    The Xiaomi account of a vacuum, whose requests run in the executor.

    ``on_session_refreshed`` receives the tokens of a session that was renewed without
    anybody signing in, after the ones it replaces, for the caller to store them.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        country: str,
        tokens: CloudSessionTokens | None = None,
        on_session_refreshed: (
            Callable[[CloudSessionTokens, CloudSessionTokens], None] | None
        ) = None,
    ) -> None:
        """Start with a stored session, or with none; nothing is requested yet."""
        self._hass = hass
        self._country = country
        self._connector = XiaomiCloudConnector(tokens)
        self._on_session_refreshed = on_session_refreshed
        self._device: XiaomiCloudDevice | None = None
        self._fault_texts = FaultTexts()
        self._renewal: asyncio.Task[None] | None = None
        self._is_closed = False
        self._is_login_refused = False
        self._failed_renewals = 0
        self._next_renewal_at = 0.0

    @property
    def device(self) -> XiaomiCloudDevice | None:
        """The vacuum in the account, or ``None`` until it is known."""
        return self._device

    @property
    def tokens(self) -> CloudSessionTokens | None:
        """The session in use, or ``None`` before a sign-in."""
        return self._connector.tokens

    async def async_close(self) -> None:
        """
        Close the connections to the cloud, once no renewal is in flight.

        A client built before that would start with a login that is already spent.
        """
        self._is_closed = True
        if self._renewal is not None and not self._renewal.done():
            await asyncio.wait({self._renewal})
        await self._hass.async_add_executor_job(self._connector.close)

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
        # A dedicated session (own cookie jar) keeps the Xiaomi account cookies
        # set during login out of Home Assistant's shared client session, where
        # any integration hitting a Xiaomi domain would silently replay them.
        # It shares Home Assistant's connector, so it is released with detach();
        # Home Assistant forbids close() on the sessions it creates.
        session = async_create_clientsession(self._hass, auto_cleanup=False)
        try:
            is_signed_in = await self._async_wait_for_scan(
                session, long_polling_url, wait_seconds
            )
        finally:
            session.detach()
        if not is_signed_in:
            msg = "QR code not scanned in time (or login failed)"
            raise XiaomiCloudAuthError(msg)

    async def _async_wait_for_scan(
        self, session: aiohttp.ClientSession, long_polling_url: str, wait_seconds: int
    ) -> bool:
        """Make the single long-poll of a sign-in and adopt the session it brings."""
        text = await _async_get_text(session, long_polling_url, max(wait_seconds, 15))
        if text is None:
            return False
        try:
            body = json.loads(text.replace("&&&START&&&", ""))
        except ValueError:
            LOGGER.debug("QR long-poll returned a non-JSON body")
            return False
        if not isinstance(body, dict) or not all(
            body.get(key) for key in ("ssecurity", "userId", "location")
        ):
            LOGGER.debug(
                "QR long-poll returned without a session; keys: %s",
                response_key_names(body),
            )
            return False
        service_token = await _async_get_service_token(session, body["location"])
        if service_token is None:
            return False
        self._connector.adopt_login(
            ssecurity=body["ssecurity"],
            service_token=service_token,
            user_id=str(body["userId"]),
            pass_token=body.get("passToken"),
        )
        return True

    async def async_resolve_device(
        self, token: str, unique_id: str | None = None
    ) -> XiaomiCloudDevice:
        """Find the vacuum in the cloud account and keep it on this client."""
        ids = (unique_id, self._device.device_id if self._device else None)
        known_as = frozenset(known for known in ids if known)
        device = await self._run(
            self._connector.find_device, token, self._country, known_as
        )
        if device is None:
            msg = "The Xiaomi account does not list the vacuum"
            raise XiaomiCloudDeviceNotFoundError(msg)
        if device.token.casefold() != token.casefold():
            msg = "The Xiaomi account lists the vacuum with another local token"
            raise XiaomiCloudDeviceTokenError(msg)
        self.adopt_device(device)
        return device

    def adopt_device(self, device: XiaomiCloudDevice) -> None:
        """Use a vacuum found on an earlier setup, without querying the cloud."""
        self._device = device
        LOGGER.debug("Vacuum of the Xiaomi account: model=%s", device.model)

    async def async_list_devices(
        self, country: str | None = None
    ) -> list[XiaomiCloudDevice]:
        """Enumerate every device in the account, in its region or in another."""
        return await self._run(
            lambda: list(self._connector.iter_devices(country or self._country))
        )

    async def async_get_map_bytes(
        self, map_obj_name: str, endpoints: tuple[str, ...]
    ) -> bytes | None:
        """Resolve map_obj_name → URL → binary blob."""
        if self._device is None:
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
    ) -> JsonObject | None:
        """
        Invoke a MIoT action through the cloud (reliable TCP).

        Used as the transport for multi-step flows that local UDP mishandles
        (notably the S20+ room-clean, where ``set-room-clean-configs`` +
        ``start-custom-sweep`` routinely time out locally with ``-9999``). The
        Mi Home app uses this same cloud path.
        """
        if self._device is None:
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
    ) -> list[FaultEvent]:
        """Return the latest faults of the account, without marking them as read."""
        if self._device is None:
            msg = "No active device cloud connection"
            raise XiaomiCloudConnectionError(msg)
        return await self._run(
            self._connector.get_fault_events,
            self._device.country,
            self._device.device_id,
            fault_event,
            limit,
        )

    def known_fault_text(self, code: int) -> str | None:
        """Return the text of a fault without asking for it."""
        return self._fault_texts.get(code)

    async def async_fault_text(self, code: int) -> str | None:
        """
        Return the localized text of a fault, or ``None`` when there is none yet.

        It can be called at every poll: ``FaultTexts`` tells when the message feed is
        worth reading. A refused session raises ``XiaomiCloudAuthError``.
        """
        now = self._hass.loop.time()
        if self._device is None or not self._fault_texts.is_due(code, now):
            return self._fault_texts.get(code)
        try:
            texts = await self._run(
                self._connector.get_fault_texts,
                self._device.country,
                self._device.device_id,
            )
        except XiaomiCloudError as exception:
            self._fault_texts.fail(code, now)
            if isinstance(exception, XiaomiCloudAuthError):
                raise
            LOGGER.debug("Failed to fetch fault texts: %s", exception)
            return None
        self._fault_texts.add(code, texts, now)
        return self._fault_texts.get(code)

    async def _run[T, **P](
        self, func: Callable[P, T], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        """Run a connector call; on a rejected session, renew it once and retry."""
        try:
            return await self._run_renewing(func, *args, **kwargs)
        except XiaomiCloudAuthError as exception:
            if not self._is_closed:
                raise
            # Whoever comes next may have another session, and finds out by itself.
            msg = f"The connection to the Xiaomi cloud was closed: {exception}"
            raise XiaomiCloudConnectionError(msg) from exception

    async def _run_renewing[T, **P](
        self, func: Callable[P, T], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        stale_tokens = self._connector.tokens
        try:
            return await self._run_once(func, *args, **kwargs)
        except XiaomiCloudAuthError:
            if stale_tokens is None or not stale_tokens.pass_token:
                raise
        await self._async_renew_session(stale_tokens)
        try:
            result = await self._run_once(func, *args, **kwargs)
        except XiaomiCloudAuthError as exception:
            # The login has just been accepted, so another one would not help.
            self._pause_renewals()
            msg = f"The Xiaomi cloud refused a new session: {exception}"
            raise XiaomiCloudConnectionError(msg) from exception
        self._failed_renewals = 0
        return result

    async def _async_renew_session(self, stale_tokens: CloudSessionTokens) -> None:
        """
        Renew an expired session with the stored ``passToken``, once for everybody.

        A refusal is final until somebody signs in. After any other failure the
        next attempt waits, longer each time, since each one is a sign-in.

        A caller that is cancelled leaves the renewal running: it spends the login,
        and the one that replaces it has to be stored.
        """
        if self._renewal is None or self._renewal.done():
            tokens = self._connector.tokens
            if tokens is None or tokens.service_token != stale_tokens.service_token:
                return  # Another call has already renewed it.
            if self._is_login_refused:
                msg = "Xiaomi no longer accepts the stored login"
                raise XiaomiCloudAuthError(msg)
            if self._is_closed or self._hass.loop.time() < self._next_renewal_at:
                msg = "The Xiaomi session expired and is not renewed now"
                raise XiaomiCloudConnectionError(msg)
            self._renewal = self._hass.async_create_task(
                self._async_trade_login(tokens), f"{DOMAIN}_renew_session"
            )
            self._renewal.add_done_callback(_retrieve_error)
        await asyncio.shield(self._renewal)

    async def _async_trade_login(self, tokens: CloudSessionTokens) -> None:
        """Get a new session and hand over what it brought, even if it failed."""
        try:
            await self._run_once(self._connector.refresh_session)
        except XiaomiCloudAuthError as exception:
            self._is_login_refused = True
            LOGGER.warning("%s; a new sign-in is needed", exception)
            raise
        except XiaomiCloudConnectionError as exception:
            self._pause_renewals()
            LOGGER.warning("Failed to renew the Xiaomi session: %s", exception)
            raise
        finally:
            # A renewal that failed halfway may have spent the pass token.
            renewed = self._connector.tokens
            if self._on_session_refreshed and renewed and renewed != tokens:
                self._on_session_refreshed(tokens, renewed)
        LOGGER.info("Xiaomi cloud session expired; renewed it without a sign-in")

    def _pause_renewals(self) -> None:
        pause = min(
            _SHORTEST_RENEWAL_PAUSE * 2**self._failed_renewals, _LONGEST_RENEWAL_PAUSE
        )
        self._failed_renewals += 1
        self._next_renewal_at = self._hass.loop.time() + pause

    async def _run_once[T, **P](
        self, func: Callable[P, T], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        try:
            return await self._hass.async_add_executor_job(
                partial(func, *args, **kwargs)
            )
        except requests.RequestException as exception:
            msg = f"Cannot reach the Xiaomi cloud: {sanitized_error_text(exception)}"
            raise XiaomiCloudConnectionError(msg) from None
        except (AttributeError, LookupError, TypeError, ValueError) as exception:
            # A body that cannot be decoded or has another shape: the page of a
            # proxy, a truncated answer. Its text may quote what was received.
            msg = f"Malformed answer of the Xiaomi cloud: {type(exception).__name__}"
            raise XiaomiCloudConnectionError(msg) from None


def _retrieve_error(renewal: asyncio.Task[None]) -> None:
    """Read the error of a renewal, which nobody does when its callers left."""
    if not renewal.cancelled():
        renewal.exception()


async def _async_get_text(
    session: aiohttp.ClientSession, url: str, wait_seconds: int
) -> str | None:
    """Hold the long-poll until the code is scanned; ``None`` when it was not."""
    try:
        async with session.get(
            url,
            timeout=aiohttp.ClientTimeout(total=wait_seconds + 15),
            allow_redirects=False,
        ) as response:
            if response.status != _HTTP_OK:
                LOGGER.debug("QR long-poll status %s", response.status)
                return None
            return await response.text()
    except (TimeoutError, aiohttp.ClientError) as exception:
        LOGGER.debug("QR long-poll failed: %s", sanitized_error_text(exception))
        return None


async def _async_get_service_token(
    session: aiohttp.ClientSession, location: str
) -> str | None:
    """Trade the redirect of a sign-in for the token of the service."""
    try:
        async with session.get(
            location, timeout=aiohttp.ClientTimeout(total=10)
        ) as response:
            if response.status != _HTTP_OK:
                return None
            cookie = response.cookies.get("serviceToken")
    except (TimeoutError, aiohttp.ClientError) as exception:
        LOGGER.debug("Service-token fetch failed: %s", sanitized_error_text(exception))
        return None
    return cookie.value if cookie else None
