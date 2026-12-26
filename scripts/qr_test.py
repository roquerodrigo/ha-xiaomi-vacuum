#!/usr/bin/env python3
# ruff: noqa: T201
"""
Standalone tester of the QR sign-in of the Xiaomi cloud client.

Run: uv run scripts/qr_test.py [region]
  region: cn de i2 ru sg us tw  (default: us)

Saves the QR code to a temporary file, opens it (macOS) and waits for you to
scan it with the regular camera of your phone, or any QR scanner app. The Mi
Home app does not recognize this code. Then lists the devices of the region, to
tell that the session works. The tokens are secrets and are never printed.
"""

import asyncio
import logging
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from homeassistant.core import HomeAssistant  # noqa: E402

from custom_components.xiaomi_vacuum.cloud import (  # noqa: E402
    XiaomiCloud,
    XiaomiCloudError,
)


async def sign_in(country: str) -> int:
    """Run the sign-in and return the exit code of the script."""
    print(f"== Xiaomi QR login test (region={country}) ==")
    # Only for the HTTP client and the executor: nothing is set up in it.
    hass = HomeAssistant(tempfile.gettempdir())
    cloud = XiaomiCloud(hass, country)
    try:
        print("[1/3] Requesting a QR code…")
        image, url, wait_seconds = await cloud.async_qr_start()
        await hass.async_add_executor_job(_show, image)

        print(f"[2/3] Scan it with the camera of your phone (up to {wait_seconds} s)…")
        await cloud.async_qr_login(url, wait_seconds)

        print("[3/3] Signed in. Listing the devices…")
        devices = await cloud.async_list_devices()
    except XiaomiCloudError as exception:
        print(f"[FAIL] {exception}")
        return 1
    finally:
        await hass.async_stop(force=True)
    print(f"  {len(devices)} device(s) in {country}:")
    for device in devices:
        print(f"   - {device.name!r} model={device.model}")
    return 0


def configure_log() -> None:
    """
    Show the debug log of the integration, and only of it.

    The HTTP library logs every address, and the ones of Xiaomi are signed.
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logging.getLogger("custom_components.xiaomi_vacuum").setLevel(logging.DEBUG)


def _show(image: bytes) -> None:
    path = Path(tempfile.gettempdir()) / "xiaomi_qr.png"
    path.write_bytes(image)
    print(f"      QR code saved to {path}")
    if sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)  # noqa: S603, S607


if __name__ == "__main__":
    configure_log()
    raise SystemExit(asyncio.run(sign_in(sys.argv[1] if len(sys.argv) > 1 else "us")))
