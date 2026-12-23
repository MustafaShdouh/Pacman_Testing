"""R14: Pac-Man moves in four directions.

The rules work with direction numbers. The mapping from arrow and WASD
keys to these numbers is in game.py, which is not imported in tests.
"""
import pytest

from rules import get_next_cell, is_reverse, move, turn

STOPPED, UP, RIGHT, DOWN, LEFT = -1, 0, 1, 2, 3
TOO_HIGH = 4
INVALID = 7

# Open sides of a cell, as [up, right, down, left].
ALL_OPEN = [1, 1, 1, 1]
ONLY_UP = [1, 0, 0, 0]
ONLY_RIGHT = [0, 1, 0, 0]
ONLY_DOWN = [0, 0, 1, 0]
ONLY_LEFT = [0, 0, 0, 1]
WALL_UP = [0, 1, 1, 1]

# get_next_cell: column, row, direction, expected cell ----------------------

NEXT_CELL_EP = [
    pytest.param(5, 5, UP, (5, 4), id="R14-EP-01"),
    pytest.param(5, 5, RIGHT, (6, 5), id="R14-EP-02"),
    pytest.param(5, 5, DOWN, (5, 6), id="R14-EP-03"),
    pytest.param(5, 5, LEFT, (4, 5), id="R14-EP-04"),
    pytest.param(5, 5, STOPPED, (5, 5), id="R14-EP-05"),
    pytest.param(5, 5, INVALID, (5, 5), id="R14-EP-06"),
]

NEXT_CELL_BVA = [
    pytest.param(10, 7, STOPPED, (10, 7), id="R14-BVA-01"),
    pytest.param(10, 7, UP, (10, 6), id="R14-BVA-02"),
    pytest.param(10, 7, LEFT, (9, 7), id="R14-BVA-03"),
    pytest.param(10, 7, TOO_HIGH, (10, 7), id="R14-BVA-04"),
    # Each edge of the 28 x 14 maze: from the edge cell, then one inside.
    pytest.param(5, 0, UP, (5, -1), id="R14-BVA-05"),
    pytest.param(5, 1, UP, (5, 0), id="R14-BVA-06"),
    pytest.param(27, 5, RIGHT, (28, 5), id="R14-BVA-07"),
    pytest.param(26, 5, RIGHT, (27, 5), id="R14-BVA-08"),
    pytest.param(5, 13, DOWN, (5, 14), id="R14-BVA-09"),
    pytest.param(5, 12, DOWN, (5, 13), id="R14-BVA-10"),
    pytest.param(0, 5, LEFT, (-1, 5), id="R14-BVA-11"),
    pytest.param(1, 5, LEFT, (0, 5), id="R14-BVA-12"),
]

NEXT_CELL_SC = [
    pytest.param(3, 8, UP, (3, 7), id="R14-SC-01"),
    pytest.param(3, 8, RIGHT, (4, 8), id="R14-SC-02"),
    pytest.param(3, 8, DOWN, (3, 9), id="R14-SC-03"),
    pytest.param(3, 8, LEFT, (2, 8), id="R14-SC-04"),
    pytest.param(3, 8, STOPPED, (3, 8), id="R14-SC-05"),
]

# turn: current, requested, open sides, target inside, expected direction ---

TURN_EP = [
    pytest.param(RIGHT, UP, ONLY_UP, True, UP, id="R14-EP-07"),
    pytest.param(UP, RIGHT, ONLY_RIGHT, True, RIGHT, id="R14-EP-08"),
    pytest.param(STOPPED, DOWN, ONLY_DOWN, True, DOWN, id="R14-EP-09"),
    pytest.param(DOWN, LEFT, ONLY_LEFT, True, LEFT, id="R14-EP-10"),
    pytest.param(RIGHT, UP, WALL_UP, True, RIGHT, id="R14-EP-11"),
    pytest.param(RIGHT, UP, ALL_OPEN, False, RIGHT, id="R14-EP-12"),
    pytest.param(RIGHT, STOPPED, ALL_OPEN, True, RIGHT, id="R14-EP-13"),
    pytest.param(RIGHT, INVALID, ALL_OPEN, True, RIGHT, id="R14-EP-14"),
]

TURN_BVA = [
    pytest.param(DOWN, STOPPED, ALL_OPEN, True, DOWN, id="R14-BVA-13"),
    pytest.param(DOWN, UP, ALL_OPEN, True, UP, id="R14-BVA-14"),
    pytest.param(DOWN, LEFT, ALL_OPEN, True, LEFT, id="R14-BVA-15"),
    pytest.param(DOWN, TOO_HIGH, ALL_OPEN, True, DOWN, id="R14-BVA-16"),
]

TURN_SC = [
    pytest.param(LEFT, INVALID, ALL_OPEN, True, LEFT, id="R14-SC-06"),
    pytest.param(LEFT, UP, ALL_OPEN, False, LEFT, id="R14-SC-07"),
    pytest.param(LEFT, UP, WALL_UP, True, LEFT, id="R14-SC-08"),
    pytest.param(LEFT, UP, ALL_OPEN, True, UP, id="R14-SC-09"),
]

# is_reverse: current, requested, expected ----------------------------------

REVERSE_EP = [
    pytest.param(UP, DOWN, True, id="R14-EP-15"),
    pytest.param(RIGHT, LEFT, True, id="R14-EP-16"),
    pytest.param(DOWN, UP, True, id="R14-EP-17"),
    pytest.param(LEFT, RIGHT, True, id="R14-EP-18"),
    pytest.param(RIGHT, UP, False, id="R14-EP-19"),
    pytest.param(RIGHT, RIGHT, False, id="R14-EP-20"),
    pytest.param(INVALID, RIGHT, False, id="R14-EP-21"),
    pytest.param(RIGHT, INVALID, False, id="R14-EP-22"),
]

# R14-EP-15 to R14-EP-18 are the cases on the edges of 0..3. These are the
# ones just outside, for each argument in turn.
REVERSE_BVA = [
    pytest.param(STOPPED, RIGHT, False, id="R14-BVA-17"),
    pytest.param(TOO_HIGH, DOWN, False, id="R14-BVA-18"),
    pytest.param(RIGHT, STOPPED, False, id="R14-BVA-19"),
    pytest.param(DOWN, TOO_HIGH, False, id="R14-BVA-20"),
]

REVERSE_SC = [
    pytest.param(STOPPED, UP, False, id="R14-SC-10"),
    pytest.param(UP, LEFT, False, id="R14-SC-11"),
]

# The second half of the `or`, which one False result alone doesn't show.
REVERSE_BC = [
    pytest.param(UP, STOPPED, False, id="R14-BC-01"),
]

# move: x, y, direction, speed, expected position ---------------------------

MOVE_EP = [
    pytest.param(480, 240, UP, 48, (480, 192), id="R14-EP-23"),
    pytest.param(480, 240, RIGHT, 48, (528, 240), id="R14-EP-24"),
    pytest.param(480, 240, DOWN, 48, (480, 288), id="R14-EP-25"),
    pytest.param(480, 240, LEFT, 48, (432, 240), id="R14-EP-26"),
    pytest.param(480, 240, STOPPED, 48, (480, 240), id="R14-EP-27"),
    pytest.param(480, 240, INVALID, 48, (480, 240), id="R14-EP-28"),
]

MOVE_BVA = [
    pytest.param(96, 144, STOPPED, 48, (96, 144), id="R14-BVA-21"),
    pytest.param(96, 144, UP, 48, (96, 96), id="R14-BVA-22"),
    pytest.param(96, 144, LEFT, 48, (48, 144), id="R14-BVA-23"),
    pytest.param(96, 144, TOO_HIGH, 48, (96, 144), id="R14-BVA-24"),
    pytest.param(96, 144, RIGHT, 0, (96, 144), id="R14-BVA-25"),
    pytest.param(96, 144, RIGHT, 1, (97, 144), id="R14-BVA-26"),
]

MOVE_SC = [
    pytest.param(100, 200, UP, 5, (100, 195), id="R14-SC-12"),
    pytest.param(100, 200, RIGHT, 5, (105, 200), id="R14-SC-13"),
    pytest.param(100, 200, DOWN, 5, (100, 205), id="R14-SC-14"),
    pytest.param(100, 200, LEFT, 5, (95, 200), id="R14-SC-15"),
    pytest.param(100, 200, STOPPED, 5, (100, 200), id="R14-SC-16"),
]


@pytest.mark.parametrize("column, row, direction, expected",
                         NEXT_CELL_EP + NEXT_CELL_BVA + NEXT_CELL_SC)
def test_get_next_cell(column: int, row: int, direction: int,
                       expected: tuple[int, int]) -> None:
    assert get_next_cell(column, row, direction) == expected


@pytest.mark.parametrize(
    "current, requested, open_sides, target_inside, expected",
    TURN_EP + TURN_BVA + TURN_SC)
def test_turn(current: int, requested: int, open_sides: list[int],
              target_inside: bool, expected: int) -> None:
    assert turn(current, requested, open_sides, target_inside) == expected


@pytest.mark.parametrize("current, requested, expected",
                         REVERSE_EP + REVERSE_BVA + REVERSE_SC + REVERSE_BC)
def test_is_reverse(current: int, requested: int, expected: bool) -> None:
    assert is_reverse(current, requested) is expected


@pytest.mark.parametrize("x, y, direction, speed, expected",
                         MOVE_EP + MOVE_BVA + MOVE_SC)
def test_move(x: int, y: int, direction: int, speed: int,
              expected: tuple[int, int]) -> None:
    assert move(x, y, direction, speed) == expected
