import pytest

from custom_components.xiaomi_vacuum.cloud.parsers import parse_fault_message


def _message(event="2.3", **body):
    return {"title": "Dock unavailable", "params": {"body": {"event": event, **body}}}


def test_a_fault_has_its_code_text_and_time_and_nothing_else():
    message = {**_message(value=[210009]), "ctime": 1794441000, "did": "private-did"}
    assert parse_fault_message(message, event_id="2.3") == {
        "code": 210009,
        "text": "Dock unavailable",
        "timestamp": 1794441000,
    }


def test_a_message_filed_under_another_event_is_not_a_fault_of_the_model():
    message = _message(event="2.2", value=[7])
    assert parse_fault_message(message, event_id="2.3") is None
    assert parse_fault_message(message, event_id=None)["code"] == 7


def test_older_messages_keep_the_code_and_the_time_elsewhere():
    message = {**_message(value=[], extra=["100025"]), "time": 123, "title": ""}
    assert parse_fault_message(message, event_id=None) == {
        "code": 100025,
        "timestamp": 123,
    }


@pytest.mark.parametrize(
    "code", [False, -1, 0, "invalid", float("inf"), 1.5, None, [1]]
)
def test_a_value_that_is_no_code_is_skipped(code):
    assert parse_fault_message(_message(value=[code]), event_id=None) is None


@pytest.mark.parametrize("message", [None, "text", {}, {"params": []}, _message()])
def test_a_message_of_another_shape_is_skipped(message):
    assert parse_fault_message(message, event_id=None) is None
