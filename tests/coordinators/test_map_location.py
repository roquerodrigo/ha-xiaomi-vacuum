import pytest
from xiaomi_vacuum_sdk import MapData, MapPoint

from custom_components.xiaomi_vacuum.coordinators.map_location import locate
from custom_components.xiaomi_vacuum.models import MapLocation
from custom_components.xiaomi_vacuum.spec import C102GL, D109GL

# Row 0 is the bottom one: outside, floor and a wall below rooms 3, 11 and 63.
PIXELS = bytes([0, 1, 255, 3, 11, 63])


def _map(vacuum=None, charger=None, path=()):
    return MapData(
        width=3,
        height=2,
        origin_x=-100.0,
        origin_y=-50.0,
        resolution=50.0,
        pixels=PIXELS,
        charger=charger,
        vacuum=vacuum,
        path=path,
        virtual_walls=(),
        no_go_zones=(),
        no_mop_zones=(),
        zones=(),
    )


@pytest.mark.parametrize(
    ("x", "y", "room"),
    [
        (-99, 1, "3"),
        (-26, 49, "11"),
        (49, 0, "63"),
        (-75, -25, None),  # outside the mapped area
        (-25, -25, None),  # floor that belongs to no room
        (25, -25, None),  # wall
        (-101, 1, None),  # off the grid
        (51, 1, None),
        (0, -51, None),
        (0, 51, None),
    ],
)
def test_room_is_the_grid_cell_under_the_vacuum(x, y, room):
    location = locate(_map(MapPoint(x, y)), 0)
    assert location.vacuum_room == room


def test_positions_are_rounded():
    location = locate(_map(MapPoint(1.6, 2.4, -89.7), MapPoint(3.2, 4.0)), 0)
    assert location.vacuum_position == {"x": 2, "y": 2}
    assert location.charger_position == {"x": 3, "y": 4}


def test_an_all_zero_position_is_no_position():
    """The room at the origin is not the room of a vacuum that is not located."""
    location = locate(_map(MapPoint(0, 0, 0.0), MapPoint(0, 0)), 0)
    assert (location.vacuum_position, location.vacuum_room) == (None, None)
    assert location.charger_position == {"x": 0, "y": 0}


@pytest.mark.parametrize(
    "vacuum", [MapPoint(0, 0, 90.0), MapPoint(1, 0, 0.0), MapPoint(0, 1, 0.0)]
)
def test_a_vacuum_near_the_origin_keeps_its_position(vacuum):
    location = locate(_map(vacuum), 0)
    assert location.vacuum_position == {"x": vacuum.x, "y": vacuum.y}
    assert location.vacuum_room == "63"


def test_map_without_positions():
    assert locate(_map(), 0) == MapLocation(
        vacuum_position=None,
        vacuum_room=None,
        charger_position=None,
        cleaned_path={},
        path=[],
    )


def test_room_ids_match_the_ones_room_cleaning_takes():
    """The SDK shifts Dreame segment ids by two; Xiaomi grids hold the id itself."""
    in_cell_11 = _map(MapPoint(-25, 25))
    xiaomi = locate(in_cell_11, D109GL.map_format.room_cell_offset)
    dreame = locate(in_cell_11, C102GL.map_format.room_cell_offset)
    assert (xiaomi.vacuum_room, dreame.vacuum_room) == ("11", "9")


def _wide_map(path):
    """Two 2 m wide rooms, 4 and 9, side by side."""
    return MapData(
        width=80,
        height=1,
        origin_x=0.0,
        origin_y=0.0,
        resolution=50.0,
        pixels=bytes([4] * 40 + [9] * 40),
        charger=None,
        vacuum=None,
        path=path,
        virtual_walls=(),
        no_go_zones=(),
        no_mop_zones=(),
        zones=(),
    )


def test_cleaned_path_splits_a_stroke_between_the_rooms_it_crosses():
    path = (MapPoint(500, 25), MapPoint(3000, 25), MapPoint(2500, 25))
    location = locate(_wide_map(path), 0)
    assert location.cleaned_path == {"4": 1.5, "9": 1.5}


def test_cleaned_path_leaves_out_legs_driven_without_cleaning():
    path = (
        MapPoint(3900, 25, travel=True),
        MapPoint(1000, 25, travel=True),
        MapPoint(900, 25),
        MapPoint(100, 25),
        MapPoint(3900, 25, travel=True),
    )
    assert locate(_wide_map(path), 0).cleaned_path == {"4": 0.8}


def test_cleaned_path_survives_repeated_points():
    path = (MapPoint(100, 25), MapPoint(100, 25), MapPoint(1100, 25))
    assert locate(_wide_map(path), 0).cleaned_path == {"4": 1.0}


def test_strokes_end_where_the_vacuum_only_drives():
    path = (
        MapPoint(0, 0),
        MapPoint(1000.4, 0),
        MapPoint(2000, 0, travel=True),
        MapPoint(3000, 0),
        MapPoint(3000, 500),
    )
    strokes = locate(_wide_map(path), 0).path
    assert strokes == [[0, 0, 1000, 0], [3000, 0, 3000, 500]]


def test_strokes_drop_points_a_straight_line_covers_but_keep_corners():
    path = (
        MapPoint(0, 0),
        MapPoint(500, 10),
        MapPoint(500, 10),
        MapPoint(1000, 0),
        MapPoint(1000, 300),
        MapPoint(0, 300),
    )
    strokes = locate(_wide_map(path), 0).path
    assert strokes == [[0, 0, 1000, 0, 1000, 300, 0, 300]]


def test_strokes_keep_a_leg_driven_there_and_back():
    path = (MapPoint(0, 0), MapPoint(1000, 0), MapPoint(0, 0))
    strokes = locate(_wide_map(path), 0).path
    assert strokes == [[0, 0, 1000, 0, 0, 0]]


def test_a_single_point_is_no_stroke():
    path = (MapPoint(0, 0), MapPoint(900, 0, travel=True), MapPoint(5, 5))
    assert locate(_wide_map(path), 0).path == []
