"""Pure game rules, kept apart from pygame so they can be unit tested.

Every function here takes all of its inputs as parameters and returns
its result. None of them reads global state, touches pygame or the
file system, or calls another function in this module, so a test of one
function exercises only that function's statements and branches.

The rest of the game (game.py, ghost.py, name_parser.py, menu.py,
configuration.py and pac-man.py) calls these functions and does the
drawing, input and file handling around them.

Directions are numbered 0 (up), 1 (right), 2 (down), 3 (left), with -1
meaning stopped.
"""
from json import loads
from typing import Any


# Maze size, in cells, and the size of one cell, in pixels.
MAZE_COLUMNS = 28
MAZE_ROWS = 14
CELL_SIZE = 48

# Level rules (R03, R15, R16).
MAX_LEVEL = 10
MIN_LEVELS = 10

# Highscore rules (R02, R05).
MAX_NAME_LENGTH = 10
MAX_HIGHSCORES = 10

# Timers, in milliseconds (R17, R18).
SUPER_DURATION_MS = 7000
GHOST_RESPAWN_DELAY_MS = 5000

# Default game settings, used for any missing or invalid value (R19).
DEFAULT_CONFIG: dict[str, int] = {
    "lives": 3,
    "points_per_pacgum": 10,
    "points_per_super_pacgum": 50,
    "points_per_ghost": 200,
    "level_max_time": 150,
}

# Possible results of `consume_pacgum` and `ghost_collision_outcome`.
ATE_NOTHING = "none"
ATE_PACGUM = "pacgum"
ATE_SUPER = "super"
LOSE_LIFE = "lose life"
EAT_GHOST = "eat ghost"
NO_EFFECT = "none"


# R01 ---------------------------------------------------------------------

def get_config_path(args: list[str]) -> str | None:
    """Return the configuration file path from the command-line arguments.

    Args:
        args: The command-line arguments, without the program name
            (that is, `sys.argv[1:]`).

    Returns:
        The only argument if exactly one was given, otherwise None.
    """

    if len(args) == 1:
        return args[0]
    return None


# R02 ---------------------------------------------------------------------

def validate_player_name(name: str,
                         max_length: int = MAX_NAME_LENGTH) -> str | None:
    """Check a player's name for the highscore table.

    A valid name has 1 to `max_length` characters, and only letters,
    digits and spaces.

    Args:
        name: The name to check.
        max_length: The longest allowed name.

    Returns:
        None if the name is valid, otherwise the error message.
    """

    if len(name) > max_length:
        return f"String should have at most {max_length} characters"
    for char in name:
        if not char.isspace() and not char.isalnum():
            return f"String can't have '{char}' in it"
    if not name:
        return "String can't be empty"
    return None


# R03 ---------------------------------------------------------------------

def has_enough_levels(level_count: int, minimum: int = MIN_LEVELS) -> bool:
    """Check that the game has at least the minimum number of levels.

    Args:
        level_count: Number of playable levels.
        minimum: The smallest allowed number of levels.

    Returns:
        True if `level_count` is at least `minimum`.
    """

    if level_count >= minimum:
        return True
    return False


# R04 ---------------------------------------------------------------------

def is_valid_score(score: Any) -> bool:
    """Check that a highscore value is a non-negative integer.

    Booleans are rejected even though Python treats them as integers.

    Args:
        score: The value to check.

    Returns:
        True if `score` is an int (not a bool) and is 0 or more.
    """

    if type(score) is not int:
        return False
    if score < 0:
        return False
    return True


# R05 ---------------------------------------------------------------------

def top_scores(scores: dict[str, int],
               limit: int = MAX_HIGHSCORES) -> dict[str, int]:
    """Keep only the highest scores.

    Args:
        scores: Player names mapped to their scores.
        limit: How many scores to keep.

    Returns:
        A new dict with at most `limit` entries, from highest to lowest
        score. On a tie, the entry that came first in `scores` is kept.
    """

    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    if len(ranked) > limit:
        ranked = ranked[:limit]
    return dict(ranked)


# R06 ---------------------------------------------------------------------

def is_game_over(lives: int) -> bool:
    """Check whether the player has run out of lives.

    Args:
        lives: Lives left.

    Returns:
        True if `lives` is exactly 0. (The game never sets lives below
        0, and the original code checked `not lives`.)
    """

    if lives == 0:
        return True
    return False


# R07 ---------------------------------------------------------------------

def is_level_complete(remaining_pacgums: int) -> bool:
    """Check whether every pacgum of the level has been eaten.

    Args:
        remaining_pacgums: Pacgums left, super pacgums included.

    Returns:
        True if none are left.
    """

    if remaining_pacgums == 0:
        return True
    return False


# R08 ---------------------------------------------------------------------

def get_remaining_time(level_max_time: int, elapsed: int,
                       paused_time: int) -> int:
    """Return the seconds left in the level.

    Args:
        level_max_time: Time allowed for the level, in seconds.
        elapsed: Whole seconds since the level started.
        paused_time: Seconds spent paused, which don't count.

    Returns:
        The seconds left. It can be negative.
    """

    return level_max_time - elapsed + paused_time


def is_time_up(remaining: int) -> bool:
    """Check whether the level timer has run out.

    Args:
        remaining: Seconds left, from `get_remaining_time`.

    Returns:
        True only when exactly 0 seconds are left, as in the original
        code. See the pull request notes about this check.
    """

    if remaining == 0:
        return True
    return False


# R09, R10 ----------------------------------------------------------------

def consume_pacgum(pacgums: dict[Any, Any], position: tuple[int, int],
                   score: int, config: dict[str, int]) -> tuple[int, str]:
    """Eat the pacgum or super pacgum at a position, if there is one.

    `pacgums` is updated in place: the eaten pacgum is removed and
    `total_pacgums` goes down by one.

    Args:
        pacgums: Pacgum data, as returned by `game.generate_pacgums`.
            Each cell's pixel position maps to 1 (pacgum) or 0 (empty),
            `super` lists the super pacgum positions and
            `total_pacgums` counts what is left.
        position: Pac-Man's position in pixels, as (x, y).
        score: Score before eating.
        config: Game settings, with `points_per_pacgum` and
            `points_per_super_pacgum`.

    Returns:
        A tuple of (new score, what was eaten), where what was eaten is
        `ATE_PACGUM`, `ATE_SUPER` or `ATE_NOTHING`. The caller starts
        the super timer on `ATE_SUPER`.
    """

    if pacgums[position]:
        pacgums[position] = 0
        pacgums['total_pacgums'] -= 1
        return score + config['points_per_pacgum'], ATE_PACGUM

    if position in pacgums['super']:
        pacgums['super'].remove(position)
        pacgums['total_pacgums'] -= 1
        return score + config['points_per_super_pacgum'], ATE_SUPER

    return score, ATE_NOTHING


# R11 ---------------------------------------------------------------------

def is_inside_maze(column: int, row: int, columns: int = MAZE_COLUMNS,
                   rows: int = MAZE_ROWS) -> bool:
    """Check whether a cell is inside the maze.

    Args:
        column: The cell's column.
        row: The cell's row.
        columns: Maze width, in cells.
        rows: Maze height, in cells.

    Returns:
        True if 0 <= column < columns and 0 <= row < rows.
    """

    if column < 0 or column >= columns:
        return False
    if row < 0 or row >= rows:
        return False
    return True


# R12 ---------------------------------------------------------------------

def ghost_collision_outcome(collided: bool, is_super: bool,
                            ghost_dead: bool, invincible: bool) -> str:
    """Decide what happens when Pac-Man meets a ghost.

    Args:
        collided: Whether Pac-Man and the ghost share a cell. The game
            also passes True when the level timer runs out.
        is_super: Whether a super pacgum is active.
        ghost_dead: Whether the ghost is currently eaten.
        invincible: Whether cheat mode invincibility is on.

    Returns:
        `LOSE_LIFE` if a dangerous ghost hit Pac-Man, `EAT_GHOST` if
        Pac-Man ate a scared ghost, otherwise `NO_EFFECT`.
    """

    if not collided or ghost_dead:
        return NO_EFFECT
    if is_super:
        return EAT_GHOST
    if invincible:
        return NO_EFFECT
    return LOSE_LIFE


# R13 ---------------------------------------------------------------------

def get_open_sides(cell: int) -> list[int]:
    """Convert a cell's wall value into its open sides.

    The wall value is a 4-bit mask: 1 up, 2 right, 4 down, 8 left, where
    a set bit is a wall.

    Args:
        cell: Wall value, from 0 (no walls) to 15 (fully closed).

    Returns:
        [up, right, down, left], with 1 for an open side and 0 for a
        wall.
    """

    return [0 if cell & (1 << side) else 1 for side in range(4)]


def auto_move(direction: int, open_sides: list[int]) -> int:
    """Keep Pac-Man moving, or stop him at a wall.

    Args:
        direction: Current direction (0 to 3), or -1 if stopped.
        open_sides: Open sides of Pac-Man's cell, from `get_open_sides`.

    Returns:
        The same direction if that side is open, otherwise -1.
    """

    if direction != -1:
        if open_sides[direction]:
            return direction
    return -1


# R14 ---------------------------------------------------------------------

def get_next_cell(column: int, row: int,
                  direction: int) -> tuple[int, int]:
    """Return the neighbouring cell in a direction.

    Args:
        column: Current column.
        row: Current row.
        direction: 0 up, 1 right, 2 down, 3 left. Any other value
            returns the same cell.

    Returns:
        The neighbouring cell, as (column, row).
    """

    if direction == 0:
        return column, row - 1
    if direction == 1:
        return column + 1, row
    if direction == 2:
        return column, row + 1
    if direction == 3:
        return column - 1, row
    return column, row


def turn(current: int, requested: int, open_sides: list[int],
         target_inside: bool) -> int:
    """Decide whether Pac-Man can turn to a requested direction.

    Args:
        current: Current direction (0 to 3), or -1 if stopped.
        requested: Direction from the keyboard (0 to 3).
        open_sides: Open sides of Pac-Man's cell, from `get_open_sides`.
        target_inside: Whether the cell in the requested direction is
            inside the maze, from `is_inside_maze`.

    Returns:
        `requested` if the move is allowed, otherwise `current`.
    """

    if requested not in (0, 1, 2, 3):
        return current
    if not target_inside:
        return current
    if not open_sides[requested]:
        return current
    return requested


def is_reverse(current: int, requested: int) -> bool:
    """Check whether a requested direction is the opposite of the current one.

    Pac-Man may reverse at any time, even between two cells, because the
    corridor he just came through is always open.

    Args:
        current: Current direction (0 to 3), or -1 if stopped.
        requested: Requested direction (0 to 3), or -1 for none.

    Returns:
        True if both are real directions and point opposite ways,
        otherwise False.
    """

    if current not in (0, 1, 2, 3) or requested not in (0, 1, 2, 3):
        return False
    return requested == (current + 2) % 4


def move(x: int, y: int, direction: int, speed: int) -> tuple[int, int]:
    """Move a position one step in a direction.

    Args:
        x: Current x position in pixels.
        y: Current y position in pixels.
        direction: 0 up, 1 right, 2 down, 3 left, or -1 if stopped.
        speed: Pixels to move.

    Returns:
        The new (x, y) position. It is unchanged if stopped.
    """

    if direction == 0:
        return x, y - speed
    if direction == 1:
        return x + speed, y
    if direction == 2:
        return x, y + speed
    if direction == 3:
        return x - speed, y
    return x, y


# Cell-to-cell movement ---------------------------------------------------
#
# Pac-Man moves from the centre of one cell (the origin) to the centre of
# the next (the target), taking `step_time` seconds per cell. The time
# spent on the current step is kept in a timer, so his speed depends only
# on time passed, not on how many frames were drawn. When the timer
# reaches `step_time` he has arrived: the next direction is chosen right
# away and the leftover time carries into the next step, so he never
# pauses on a corner. A direction key is remembered until it can be used,
# and pressing the opposite direction turns him around on the spot.

def advance_step(timer: float, elapsed: float,
                 step_time: float) -> tuple[float, bool]:
    """Advance the timer of the current cell-to-cell step.

    Args:
        timer: Seconds already spent on the current step.
        elapsed: Seconds since the last frame.
        step_time: Seconds it takes to cross one cell.

    Returns:
        A tuple of (new timer, arrived). When the step is finished,
        `arrived` is True and the timer holds the time left over for
        the next step.
    """

    timer += elapsed
    if timer >= step_time:
        return timer - step_time, True
    return timer, False


def reverse_step(origin: tuple[int, int], target: tuple[int, int],
                 timer: float,
                 step_time: float) -> tuple[tuple[int, int],
                                            tuple[int, int], float]:
    """Turn Pac-Man around in the middle of a step.

    He heads back to the cell he came from, starting from where he is
    now: the part of the step already done becomes the part still to go.

    Args:
        origin: Pixel position of the cell he is leaving.
        target: Pixel position of the cell he is heading to.
        timer: Seconds already spent on the step.
        step_time: Seconds it takes to cross one cell.

    Returns:
        A tuple of (new origin, new target, new timer).
    """

    remaining = step_time - timer
    if remaining < 0:
        remaining = 0.0
    return target, origin, remaining


def is_past_halfway(timer: float, step_time: float) -> bool:
    """Check whether a cell-to-cell step is at least half done.

    Pac-Man eats the pacgum of the cell he is heading to at this point,
    when his mouth reaches it.

    Args:
        timer: Seconds already spent on the step.
        step_time: Seconds it takes to cross one cell.

    Returns:
        True if `timer` is at least half of `step_time`.
    """

    if timer * 2 >= step_time:
        return True
    return False


def step_position(origin: tuple[int, int], target: tuple[int, int],
                  timer: float, step_time: float,
                  cell_size: int = CELL_SIZE) -> tuple[int, int]:
    """Return where to draw Pac-Man part way through a step.

    Args:
        origin: Pixel position of the cell he is leaving.
        target: Pixel position of the cell he is heading to.
        timer: Seconds already spent on the step.
        step_time: Seconds it takes to cross one cell.
        cell_size: Size of one cell, in pixels. If the two cells are
            further apart than this (a teleport), he is drawn on the
            target.

    Returns:
        The pixel position, as (x, y), rounded to whole pixels.
    """

    dx = target[0] - origin[0]
    dy = target[1] - origin[1]
    if step_time <= 0 or abs(dx) > cell_size or abs(dy) > cell_size:
        return target
    progress = timer / step_time
    if progress < 0:
        progress = 0.0
    if progress > 1:
        progress = 1.0
    return (round(origin[0] + dx * progress),
            round(origin[1] + dy * progress))


# R15, R16 ----------------------------------------------------------------

def advance_level(level: int, score: int,
                  lives: int) -> tuple[int, int, int]:
    """Move on to the next level, keeping the score and lives.

    Args:
        level: The level just completed.
        score: Score at the end of that level.
        lives: Lives left at the end of that level.

    Returns:
        A tuple of (next level, score, lives).
    """

    return level + 1, score, lives


def is_victory(level: int, max_level: int = MAX_LEVEL) -> bool:
    """Check whether the completed level was the final one.

    Args:
        level: The level just completed.
        max_level: The final level.

    Returns:
        True if `level` is the final level or beyond.
    """

    if level >= max_level:
        return True
    return False


# R17 ---------------------------------------------------------------------

def is_super_active(now: int, super_start: float,
                    duration: int = SUPER_DURATION_MS) -> bool:
    """Check whether the super pacgum effect is still on.

    Args:
        now: Current tick time, in milliseconds.
        super_start: Tick time the last super pacgum was eaten, or 0 if
            none was eaten yet.
        duration: How long the effect lasts, in milliseconds.

    Returns:
        True if a super pacgum was eaten and at most `duration`
        milliseconds have passed since.
    """

    if not super_start:
        return False
    if now - super_start > duration:
        return False
    return True


# R18 ---------------------------------------------------------------------

def is_respawn_due(death_time: float, now: int,
                   delay: int = GHOST_RESPAWN_DELAY_MS) -> bool:
    """Check whether an eaten ghost has waited long enough to come back.

    Args:
        death_time: Tick time the ghost was eaten, or 0 if it is alive.
        now: Current tick time, in milliseconds.
        delay: How long the ghost stays eaten, in milliseconds.

    Returns:
        True if the ghost is eaten and more than `delay` milliseconds
        have passed.
    """

    if not death_time:
        return False
    if now - death_time > delay:
        return True
    return False


# R19 ---------------------------------------------------------------------

def parse_config_text(lines: list[str]) -> dict[str, Any]:
    """Parse the lines of a configuration file.

    Lines starting with '#' are skipped and anything after a '#' is
    dropped. The text is lowercased before being parsed as JSON.

    Args:
        lines: The file's lines.

    Returns:
        The parsed JSON object.

    Raises:
        json.JSONDecodeError: If the text is not valid JSON.
    """

    data = ''
    for raw_line in lines:
        line = raw_line.strip(' \n')
        if '#' in line:
            if line[0] == '#':
                continue
            line = raw_line.split('#')[0]
        data += line.lower()
    result: dict[str, Any] = loads(data)
    return result


def resolve_config_value(key: str, config: dict[str, Any],
                         default: int) -> tuple[int, str | None]:
    """Pick the value to use for one setting.

    Args:
        key: The setting's name.
        config: The settings read from the file.
        default: The value to use if the file's value is missing or
            invalid.

    Returns:
        A tuple of (value, message). `message` is None when the file's
        value is used, otherwise it says why the default was used.
    """

    if key not in config:
        return default, f'Missing {key} pair in config file, using default.'
    value = config[key]
    if type(value) is not int:
        return default, f'Invalid type for {key} value. Should be int'
    if value <= 0:
        return default, f'{key} value is too low, using default'
    return value, None
