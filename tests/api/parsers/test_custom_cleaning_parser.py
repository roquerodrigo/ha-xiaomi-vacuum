import json

import pytest

from custom_components.xiaomi_vacuum.api.parsers import parse_custom_cleanings
from custom_components.xiaomi_vacuum.models import CustomCleaning

SAMPLE_CONFIG = json.dumps(
    {
        "user_labels": [
            {"id": 836314484, "name": "Afternoon", "room_ids": [5, 8]},
            {"id": 131206493, "name": "Litter box", "room_ids": []},
        ]
    }
)


def test_it_returns_the_saved_cleanings():
    assert parse_custom_cleanings(SAMPLE_CONFIG) == (
        CustomCleaning(identifier=836314484, name="Afternoon"),
        CustomCleaning(identifier=131206493, name="Litter box"),
    )


def test_an_empty_list_is_an_answer():
    assert parse_custom_cleanings('{"user_labels": []}') == ()


@pytest.mark.parametrize(
    "raw",
    [None, "", 0, "not json", "[]", '{"user_labels": {}}', '{"other": []}'],
)
def test_an_unusable_payload_tells_nothing(raw):
    assert parse_custom_cleanings(raw) is None


def test_malformed_labels_are_skipped():
    raw = json.dumps(
        {
            "user_labels": [
                "label",
                {"id": "1", "name": "String id"},
                {"id": 2},
                {"id": 3, "name": "Valid"},
            ]
        }
    )

    assert parse_custom_cleanings(raw) == (CustomCleaning(identifier=3, name="Valid"),)
