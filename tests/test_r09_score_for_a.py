"""R09: collecting a regular pacgum increases the score.

`consume_pacgum` is shared with R10, which owns the super pacgum branch.
A super pacgum is used here only as the negative case.
"""
from typing import Any

import pytest

from rules import ATE_NOTHING, ATE_PACGUM, ATE_SUPER, consume_pacgum

Cell = tuple[int, int]

# Cells of the shared `pacgums` fixture, which starts with 5 pacgums.
PACGUM: Cell = (0, 0)
OTHER_PACGUM: Cell = (48, 0)
EMPTY: Cell = (144, 0)
SUPER: Cell = (0, 48)

# One bite: cell, points per pacgum, score before,
# then the expected result and pacgums left.
BITE_EP_CASES = [
    pytest.param(PACGUM, 10, 120, (130, ATE_PACGUM), 4, id="R09-EP-01"),
    pytest.param(EMPTY, 10, 120, (120, ATE_NOTHING), 5, id="R09-EP-02"),
    pytest.param(SUPER, 10, 120, (170, ATE_SUPER), 4, id="R09-EP-03"),
    pytest.param(PACGUM, 25, 120, (145, ATE_PACGUM), 4, id="R09-EP-04"),
]

BITE_BVA_CASES = [
    pytest.param(PACGUM, 10, 0, (10, ATE_PACGUM), 4, id="R09-BVA-01"),
    pytest.param(PACGUM, 10, 1, (11, ATE_PACGUM), 4, id="R09-BVA-02"),
]

SC_CASES = [
    pytest.param(OTHER_PACGUM, 10, 40, (50, ATE_PACGUM), 4, id="R09-SC-01"),
    pytest.param(EMPTY, 10, 75, (75, ATE_NOTHING), 5, id="R09-SC-02"),
]

# A walk over several cells, starting from 0 points: cells visited,
# then the expected final score and pacgums left.
WALK_EP_CASES = [
    pytest.param([PACGUM, PACGUM], 10, 4, id="R09-EP-05"),
]

WALK_BVA_CASES = [
    pytest.param([EMPTY], 0, 5, id="R09-BVA-03"),
    pytest.param([EMPTY, PACGUM], 10, 4, id="R09-BVA-04"),
    pytest.param([PACGUM, OTHER_PACGUM], 20, 3, id="R09-BVA-05"),
]


def make_config(points_per_pacgum: int = 10) -> dict[str, int]:
    """The settings that `consume_pacgum` reads."""

    return {"points_per_pacgum": points_per_pacgum,
            "points_per_super_pacgum": 50}


@pytest.mark.parametrize("cell, points, score, expected, left",
                         BITE_EP_CASES + BITE_BVA_CASES + SC_CASES)
def test_consume_pacgum(pacgums: dict[Any, Any], cell: Cell, points: int,
                        score: int, expected: tuple[int, str],
                        left: int) -> None:
    result = consume_pacgum(pacgums, cell, score, make_config(points))

    assert result == expected
    assert pacgums[cell] == 0
    assert pacgums['total_pacgums'] == left


@pytest.mark.parametrize("cells, expected_score, left",
                         WALK_EP_CASES + WALK_BVA_CASES)
def test_score_adds_up_over_a_walk(pacgums: dict[Any, Any],
                                   cells: list[Cell], expected_score: int,
                                   left: int) -> None:
    score = 0
    for cell in cells:
        score, _ = consume_pacgum(pacgums, cell, score, make_config())

    assert score == expected_score
    assert pacgums['total_pacgums'] == left
