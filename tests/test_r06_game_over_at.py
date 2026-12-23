"""R06: the game ends when the player's lives reach zero."""
import pytest

from rules import is_game_over

# "No lives left" holds only the value 0, so its case is R06-BVA-02.
EP_CASES = [
    pytest.param(3, False, id="R06-EP-01"),
    pytest.param(-5, False, id="R06-EP-02"),
]

BVA_CASES = [
    pytest.param(-1, False, id="R06-BVA-01"),
    pytest.param(0, True, id="R06-BVA-02"),
    pytest.param(1, False, id="R06-BVA-03"),
    pytest.param(2, False, id="R06-BVA-04"),
]

# The other statement is covered by R06-BVA-02.
SC_CASES = [
    pytest.param(5, False, id="R06-SC-01"),
]


@pytest.mark.parametrize("lives, expected", EP_CASES + BVA_CASES + SC_CASES)
def test_is_game_over(lives: int, expected: bool) -> None:
    assert is_game_over(lives) is expected
