import json

import pytest
from homeassistant.components.diagnostics import REDACTED

from custom_components.xiaomi_vacuum.rooms import redact_room_names


@pytest.mark.parametrize(
    ("document", "expected"),
    [
        (
            {"rooms": [{"id": 1, "name": "Kitchen"}, {"id": 2, "name": ""}], "map": 3},
            {"rooms": [{"id": 1, "name": REDACTED}, {"id": 2, "name": ""}], "map": 3},
        ),
        (
            {"room_attrs": [["id", "room_name", "on"], [3, "Kitchen", False]]},
            {"room_attrs": [["id", "room_name", "on"], [3, REDACTED, False]]},
        ),
        ({"room_attrs": []}, {"room_attrs": []}),
        ([{"id": "4", "name": "Hall"}], [{"id": REDACTED, "name": REDACTED}]),
    ],
)
def test_the_shape_stays_and_the_names_go(document, expected):
    assert json.loads(redact_room_names(json.dumps(document))) == expected


def test_what_is_no_json_is_not_shown():
    assert redact_room_names("Kitchen, Hall") == REDACTED
    assert redact_room_names(None) is None
