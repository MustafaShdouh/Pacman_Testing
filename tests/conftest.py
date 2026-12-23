"""Fixtures shared by the test files of all requirements."""
from typing import Any

import pytest


@pytest.fixture
def pacgums() -> dict[Any, Any]:
    """Pacgum data for a small level, shared by R09 and R10.

    It has the same layout as `game.generate_pacgums`: three regular
    pacgums, one empty cell, and two super pacgums, whose cells hold 0.
    """

    return {
        (0, 0): 1,
        (48, 0): 1,
        (96, 0): 1,
        (144, 0): 0,
        (0, 48): 0,
        (48, 48): 0,
        'super': [(0, 48), (48, 48)],
        'ghosts': [],
        'total_pacgums': 5,
    }
