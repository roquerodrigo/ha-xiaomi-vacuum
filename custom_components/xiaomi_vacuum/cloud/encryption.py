"""Signature and encryption of the Xiaomi cloud requests, as the Mi Home app does."""

import base64
import hashlib
import os
from typing import TYPE_CHECKING

from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4
from cryptography.hazmat.primitives.ciphers import Cipher

if TYPE_CHECKING:
    from cryptography.hazmat.primitives.ciphers import CipherContext


def generate_nonce(millis: int) -> str:
    """Return a nonce for a request sent now."""
    nonce = os.urandom(8) + (millis // 60000).to_bytes(4, "big")
    return base64.b64encode(nonce).decode()


def sign_nonce(ssecurity: str, nonce: str) -> str:
    """Return the key of one request and of its answer."""
    digest = hashlib.sha256(base64.b64decode(ssecurity) + base64.b64decode(nonce))
    return base64.b64encode(digest.digest()).decode()


def encrypt_params(
    url: str, params: dict[str, str], *, ssecurity: str, nonce: str
) -> dict[str, str]:
    """Return the fields of a signed ``POST`` whose values only Xiaomi can read."""
    key = sign_nonce(ssecurity, nonce)
    signed = {**params, "rc4_hash__": _signature(url, key, params)}
    encrypted = {name: _encrypt(key, value) for name, value in signed.items()}
    return {
        **encrypted,
        "signature": _signature(url, key, encrypted),
        "ssecurity": ssecurity,
        "_nonce": nonce,
    }


def decrypt(key: str, payload: str) -> bytes:
    """Return the content of an answer."""
    return _rc4_stream(key).update(base64.b64decode(payload))


def _encrypt(key: str, payload: str) -> str:
    return base64.b64encode(_rc4_stream(key).update(payload.encode())).decode()


def _signature(url: str, key: str, params: dict[str, str]) -> str:
    parts = [
        "POST",
        url.split("com")[1].replace("/app/", "/"),
        *(f"{name}={value}" for name, value in params.items()),
        key,
    ]
    return base64.b64encode(
        hashlib.sha1("&".join(parts).encode()).digest()  # noqa: S324 -- the protocol
    ).decode()


def _rc4_stream(key: str) -> CipherContext:
    """RC4 keystream primed like the Mi Home app: the first 1024 bytes are discarded."""
    stream = Cipher(ARC4(base64.b64decode(key)), mode=None).encryptor()
    stream.update(bytes(1024))
    return stream
