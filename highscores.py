"""Reading and writing highscores.json.

These functions only do the file handling. The rules for valid names,
valid scores and the top 10 live in rules.py, so they can be tested
without touching any file.
"""
from json import load, dump, JSONDecodeError
from typing import Any

HIGHSCORES_FILE = 'highscores.json'


def load_highscores(path: str = HIGHSCORES_FILE) -> Any:
    """Read the highscores file (R20).

    Args:
        path: Path of the highscores file.

    Returns:
        The parsed JSON content, normally a dict of names to scores, or
        None if the file is missing or is not valid JSON. A message is
        printed in both of those cases.
    """

    try:
        with open(path, 'r') as file:
            return load(file)
    except FileNotFoundError:
        print("highscores.json file doesn't exist. Make sure to have one.")
    except JSONDecodeError:
        print("Wrong JSON format in highscores.json. Make sure to fix it.")
    return None


def write_highscores(scores: dict[str, int],
                     path: str = HIGHSCORES_FILE) -> None:
    """Write the highscores file.

    Args:
        scores: Player names mapped to their scores.
        path: Path of the highscores file.
    """

    with open(path, 'w') as file:
        dump(scores, file, indent=4)
