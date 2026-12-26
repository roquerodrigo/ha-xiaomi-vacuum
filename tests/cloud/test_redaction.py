import pytest

from custom_components.xiaomi_vacuum.cloud.redaction import (
    response_key_names,
    sanitized_error_text,
)


@pytest.mark.parametrize(
    ("exception", "text"),
    [
        (
            OSError("Max retries exceeded with url: /1/2/a.bin?s=x (Caused by reset)"),
            "Max retries exceeded with url: <redacted> (Caused by reset)",
        ),
        (OSError("bad https://a.example.com/x?s=1 here"), "bad <redacted> here"),
        (OSError("GET /app/x?ssecurity=1 failed"), "GET <redacted> failed"),
        (OSError("Connection reset by peer"), "Connection reset by peer"),
        # asyncio raises it without a text, which would end in a bare colon.
        (TimeoutError(), "TimeoutError"),
    ],
)
def test_an_error_keeps_its_reason_and_loses_its_address(exception, text):
    assert sanitized_error_text(exception) == text


def test_an_answer_is_described_by_its_keys_only():
    assert response_key_names({"passToken": "secret", "code": 1}) == "code, passToken"


def test_an_answer_that_is_not_an_object_is_described_by_its_type():
    assert response_key_names({}) == "<empty>"
    assert response_key_names(["secret"]) == "<list>"
