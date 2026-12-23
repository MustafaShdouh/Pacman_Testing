"""R04: only non-negative integer scores are accepted."""
from typing import Any

import pytest

from rules import is_valid_score

EP_CASES = [
    pytest.param(500, True, id="R04-EP-01"),
    pytest.param(-50, False, id="R04-EP-02"),
    pytest.param(12.5, False, id="R04-EP-03"),
    pytest.param("100", False, id="R04-EP-04"),
    pytest.param(None, False, id="R04-EP-05"),
    pytest.param(True, False, id="R04-EP-06"),
    pytest.param(False, False, id="R04-EP-07"),
    pytest.param(1.0, False, id="R04-EP-08"),
]

BVA_CASES = [
    pytest.param(-1, False, id="R04-BVA-01"),
    pytest.param(0, True, id="R04-BVA-02"),
    pytest.param(1, True, id="R04-BVA-03"),
]

# Every branch ends in its own return, so these also cover all branches.
SC_CASES = [
    pytest.param([10], False, id="R04-SC-01"),
    pytest.param(-7, False, id="R04-SC-02"),
    pytest.param(42, True, id="R04-SC-03"),
]


@pytest.mark.parametrize("score, expected", EP_CASES + BVA_CASES + SC_CASES)
def test_is_valid_score(score: Any, expected: bool) -> None:
    assert is_valid_score(score) is expected
