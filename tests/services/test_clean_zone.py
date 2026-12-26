import pytest

from custom_components.xiaomi_vacuum.models import CleaningZone
from custom_components.xiaomi_vacuum.services import parse_cleaning_zone


def test_opposite_corners_come_in_any_order():
    zone = parse_cleaning_zone([890, 750, 260, 250])
    assert zone == CleaningZone(left=260, bottom=250, right=890, top=750)


@pytest.mark.parametrize(
    ("corners", "expected"),
    [([0, 0, 0, 10], True), ([0, 0, 10, 0], True), ([0, 0, 10, 10], False)],
)
def test_a_line_is_empty(corners, expected):
    assert parse_cleaning_zone(corners).is_empty is expected
