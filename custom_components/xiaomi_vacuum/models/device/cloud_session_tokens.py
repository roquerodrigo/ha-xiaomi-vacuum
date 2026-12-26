"""The session of a Xiaomi account."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class CloudSessionTokens:
    """
    What a sign-in issues, all of it secret.

    ``service_token`` lasts for weeks. ``pass_token`` outlives it and renews the
    session without a new QR code; it is ``None`` on a session older than the
    release that started to keep it. ``device_id`` is the client the login was
    issued to.
    """

    ssecurity: str = field(repr=False)
    service_token: str = field(repr=False)
    user_id: str = field(repr=False)
    pass_token: str | None = field(default=None, repr=False)
    device_id: str | None = field(default=None, repr=False)
