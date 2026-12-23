"""R05: only the top 10 highest scores are kept."""
import pytest

from rules import MAX_HIGHSCORES, top_scores


def player(number: int) -> tuple[str, int]:
    """One highscore entry: player 7 is ("P7", 700)."""

    return f"P{number}", number * 100


def lowest_first(count: int) -> dict[str, int]:
    """Scores of players 1 to `count`, in the opposite of ranked order."""

    return dict(player(number) for number in range(1, count + 1))


def ranked(first: int, last: int) -> list[tuple[str, int]]:
    """Expected entries from player `first` down to player `last`."""

    return [player(number) for number in range(first, last - 1, -1)]


NINE_HIGHER = lowest_first(9)

EP_CASES = [
    pytest.param(lowest_first(3), MAX_HIGHSCORES, ranked(3, 1),
                 id="R05-EP-01"),
    pytest.param(lowest_first(15), MAX_HIGHSCORES, ranked(15, 6),
                 id="R05-EP-02"),
    pytest.param({}, MAX_HIGHSCORES, [], id="R05-EP-03"),
    pytest.param({"Early": 50, "Late": 50, **NINE_HIGHER}, MAX_HIGHSCORES,
                 ranked(9, 1) + [("Early", 50)], id="R05-EP-04"),
    pytest.param({"Low": 10, "Early": 50, "Late": 50}, MAX_HIGHSCORES,
                 [("Early", 50), ("Late", 50), ("Low", 10)],
                 id="R05-EP-05"),
    pytest.param(lowest_first(5), 3, ranked(5, 3), id="R05-EP-06"),
]

BVA_CASES = [
    pytest.param(lowest_first(9), MAX_HIGHSCORES, ranked(9, 1),
                 id="R05-BVA-01"),
    pytest.param(lowest_first(10), MAX_HIGHSCORES, ranked(10, 1),
                 id="R05-BVA-02"),
    pytest.param(lowest_first(11), MAX_HIGHSCORES, ranked(11, 2),
                 id="R05-BVA-03"),
]

SC_CASES = [
    pytest.param(lowest_first(12), MAX_HIGHSCORES, ranked(12, 3),
                 id="R05-SC-01"),
]

BC_CASES = [
    pytest.param(lowest_first(4), MAX_HIGHSCORES, ranked(4, 1),
                 id="R05-BC-01"),
]


@pytest.mark.parametrize("scores, limit, expected",
                         EP_CASES + BVA_CASES + SC_CASES + BC_CASES)
def test_top_scores(scores: dict[str, int], limit: int,
                    expected: list[tuple[str, int]]) -> None:
    # Compared as lists, because comparing dicts would ignore the order.
    assert list(top_scores(scores, limit).items()) == expected
