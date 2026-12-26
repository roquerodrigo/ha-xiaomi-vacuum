"""Helpers that keep cloud session material out of Home Assistant's log."""

import re

# The addresses carry secrets in the query string (the signing secret, the nonces,
# the signature of a map) and the account in the path.
_ADDRESS = re.compile(r"(?<=url: )\S+|https?://\S+|/\S*\?\S*")


def sanitized_error_text(exception: Exception) -> str:
    """
    Return the text of a network error without the address of its request.

    requests and aiohttp quote it in the text of their errors. The error itself
    prints it as well in a traceback, so what is raised for it goes ``from None``.
    """
    return _ADDRESS.sub("<redacted>", str(exception)) or type(exception).__name__


def response_key_names(body: object) -> str:
    """
    Describe a cloud response by its key names only, never by its values.

    Login responses carry the session secret, the service token and signed
    redirect URLs, so the body itself can never be logged — the key names are
    enough to tell which stage of the QR flow returned an unexpected shape.
    """
    if not isinstance(body, dict):
        return f"<{type(body).__name__}>"
    return ", ".join(sorted(str(key) for key in body)) or "<empty>"
