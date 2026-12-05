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


# Ghosts ------------------------------------------------------------------
#
# Ghosts move from cell to cell like Pac-Man, on a timer. Cells are
# (column, row) pairs and directions use the same numbers as Pac-Man's.
# A move is a (direction, cell) pair.

# Ghost speed as a share of Pac-Man's speed, by level: level 1, levels
# 2 to 4, and level 5 on.
GHOST_SPEED_RATIOS = (0.75, 0.85, 0.95)

# Frightened ghosts move at this share of their normal speed.
FRIGHTENED_SPEED_RATIO = 0.65

# Eaten ghosts go back home as eyes at twice their normal speed, wait
# there this long and come back to life. If the eyes take longer than
# EYES_TIMEOUT_MS to get home, they are put there directly.
EYES_SPEED_RATIO = 2.0
EATEN_HOME_WAIT_MS = 3000
EYES_TIMEOUT_MS = 25000

# Frightened mode lasts 6.5 s on level 1, 0.25 s less each level after,
# and never less than 4 s. Ghosts flash for the last 2 s.
FRIGHTENED_MS_LEVEL_1 = 6500
FRIGHTENED_MS_STEP = 250
FRIGHTENED_MS_MIN = 4000
FLASH_WARNING_MS = 2000


def ghost_base_speed(level: int, pacman_speed: float) -> float:
    """Return a ghost's normal speed on a level.

    Args:
        level: Current level, from 1.
        pacman_speed: Pac-Man's speed, in cells per second.

    Returns:
        The ghost speed, in cells per second: 75% of Pac-Man's on level
        1, 85% on levels 2 to 4, and 95% from level 5.
    """

    if level <= 1:
        return pacman_speed * GHOST_SPEED_RATIOS[0]
    if level <= 4:
        return pacman_speed * GHOST_SPEED_RATIOS[1]
    return pacman_speed * GHOST_SPEED_RATIOS[2]


def frightened_duration_ms(level: int) -> int:
    """Return how long ghosts stay frightened after a super pacgum.

    Args:
        level: Current level, from 1.

    Returns:
        The duration in milliseconds: 6500 on level 1, 250 less for each
        level after it, and never below 4000.
    """

    duration = FRIGHTENED_MS_LEVEL_1 - (level - 1) * FRIGHTENED_MS_STEP
    if duration < FRIGHTENED_MS_MIN:
        return FRIGHTENED_MS_MIN
    return duration


def is_flashing(now: int, since: float, duration: int,
                warning: int = FLASH_WARNING_MS) -> bool:
    """Check whether a frightened ghost is in its last warning seconds.

    Args:
        now: Current tick time, in milliseconds.
        since: Tick time the ghost became frightened, or 0 if it isn't.
        duration: How long frightened mode lasts, in milliseconds.
        warning: Length of the warning period, in milliseconds.

    Returns:
        True if the ghost is frightened and at most `warning`
        milliseconds of it are left.
    """

    if not since:
        return False
    left = duration - (now - since)
    if left < 0 or left > warning:
        return False
    return True


def rescale_timer(timer: float, old_speed: float,
                  new_speed: float) -> float:
    """Keep a step's progress when the speed changes.

    Without this, a ghost that slows down part way through a cell
    would jump backwards on screen.

    Args:
        timer: Seconds already spent on the step at the old speed.
        old_speed: Old speed, in cells per second.
        new_speed: New speed, in cells per second.

    Returns:
        The timer that gives the same progress at the new speed. It is
        unchanged if either speed is 0 or less.
    """

    if old_speed <= 0 or new_speed <= 0:
        return timer
    progress = timer * old_speed
    if progress < 0:
        progress = 0.0
    if progress > 1:
        progress = 1.0
    return progress / new_speed


def blinky_target(pacman: tuple[int, int]) -> tuple[int, int]:
    """Return Blinky's chase target: Pac-Man's own cell.

    Args:
        pacman: Pac-Man's cell.

    Returns:
        The target cell.
    """

    return pacman


def pinky_target(pacman: tuple[int, int],
                 direction: int) -> tuple[int, int]:
    """Return Pinky's chase target: 4 cells ahead of Pac-Man.

    When Pac-Man faces up, the target is also 4 cells to the left, like
    the overflow bug of the arcade original.

    Args:
        pacman: Pac-Man's cell.
        direction: Pac-Man's direction (0 to 3), or -1 if stopped.

    Returns:
        The target cell. It can be outside the maze.
    """

    column, row = pacman
    if direction == 0:
        return column - 4, row - 4
    if direction == 1:
        return column + 4, row
    if direction == 2:
        return column, row + 4
    if direction == 3:
        return column - 4, row
    return column, row


def inky_target(pacman: tuple[int, int], direction: int, moving: bool,
                inky: tuple[int, int], blinky: tuple[int, int],
                columns: int = MAZE_COLUMNS,
                rows: int = MAZE_ROWS) -> tuple[int, int]:
    """Return Inky's chase target, which closes a pincer with Blinky.

    Within 4 cells (counted along rows and columns) of Pac-Man, Inky goes
    straight for him. Otherwise he takes a pivot 2 cells ahead of
    Pac-Man (also 2 to the left when facing up), adds the vector from
    Blinky to that pivot, limited to 3 cells on each axis, and keeps the
    result inside the maze.

    Args:
        pacman: Pac-Man's cell.
        direction: Pac-Man's direction (0 to 3), or -1 if stopped.
        moving: Whether Pac-Man is moving.
        inky: Inky's cell.
        blinky: Blinky's cell.
        columns: Maze width, in cells.
        rows: Maze height, in cells.

    Returns:
        The target cell, inside the maze.
    """

    column, row = pacman
    if abs(inky[0] - column) + abs(inky[1] - row) <= 4:
        return pacman

    if moving:
        if direction == 0:
            column, row = column - 2, row - 2
        elif direction == 1:
            column += 2
        elif direction == 2:
            row += 2
        elif direction == 3:
            column -= 2

    shift_x = max(-3, min(3, column - blinky[0]))
    shift_y = max(-3, min(3, row - blinky[1]))
    target_x = max(0, min(columns - 1, column + shift_x))
    target_y = max(0, min(rows - 1, row + shift_y))
    return target_x, target_y


def clyde_target(pacman: tuple[int, int], clyde: tuple[int, int],
                 rows: int = MAZE_ROWS) -> tuple[int, int]:
    """Return Clyde's chase target.

    Far from Pac-Man (8 cells or more in a straight line), Clyde chases
    him like Blinky. Closer than that, he loses his nerve and heads for
    the bottom-left corner.

    Args:
        pacman: Pac-Man's cell.
        clyde: Clyde's cell.
        rows: Maze height, in cells.

    Returns:
        The target cell.
    """

    dx = pacman[0] - clyde[0]
    dy = pacman[1] - clyde[1]
    if dx * dx + dy * dy < 64:
        return 0, rows - 1
    return pacman


def ghost_moves(cell: tuple[int, int], direction: int,
                walls: list[list[int]], allow_reverse: bool,
                columns: int = MAZE_COLUMNS,
                rows: int = MAZE_ROWS) -> list[tuple[int, tuple[int, int]]]:
    """List the moves a ghost can make from a cell.

    Args:
        cell: The ghost's cell.
        direction: The ghost's current direction (0 to 3), or -1.
        walls: Maze cells, one list of wall masks per row (1 up, 2
            right, 4 down, 8 left).
        allow_reverse: Whether turning back is allowed. Ghosts only turn
            back when frightened.
        columns: Maze width, in cells.
        rows: Maze height, in cells.

    Returns:
        The open moves inside the maze, in the order up, left, down,
        right.
    """

    column, row = cell
    reverse = (direction + 2) % 4 if direction in (0, 1, 2, 3) else -1
    steps = ((0, 0, -1), (3, -1, 0), (2, 0, 1), (1, 1, 0))
    moves = []
    for side, dx, dy in steps:
        if side == reverse and not allow_reverse:
            continue
        if walls[row][column] & (1 << side):
            continue
        nx, ny = column + dx, row + dy
        if 0 <= nx < columns and 0 <= ny < rows:
            moves.append((side, (nx, ny)))
    return moves


def corridor_distances(walls: list[list[int]], target: tuple[int, int],
                       columns: int = MAZE_COLUMNS,
                       rows: int = MAZE_ROWS) -> dict[tuple[int, int], int]:
    """Count the steps from every cell to a target, along the corridors.

    Walking distance avoids the dead ends that straight-line distance
    leads ghosts into. A target outside the maze is moved to the
    nearest cell inside it.

    Args:
        walls: Maze cells, one list of wall masks per row.
        target: The target cell.
        columns: Maze width, in cells.
        rows: Maze height, in cells.

    Returns:
        A dict from each reachable cell to its number of steps from the
        target. The target itself is 0.
    """

    start = (max(0, min(columns - 1, target[0])),
             max(0, min(rows - 1, target[1])))
    distances = {start: 0}
    queue = [start]
    steps = ((0, 0, -1), (1, 1, 0), (2, 0, 1), (3, -1, 0))
    index = 0
    while index < len(queue):
        column, row = queue[index]
        index += 1
        for side, dx, dy in steps:
            if walls[row][column] & (1 << side):
                continue
            nxt = (column + dx, row + dy)
            if (0 <= nxt[0] < columns and 0 <= nxt[1] < rows
                    and nxt not in distances):
                distances[nxt] = distances[(column, row)] + 1
                queue.append(nxt)
    return distances


def cheapest_move(moves: list[tuple[int, tuple[int, int]]],
                  distances: dict[tuple[int, int], int]) -> (
        tuple[int, tuple[int, int]] | None):
    """Pick the move that gets closest to the target along the corridors.

    Args:
        moves: Possible moves, from `ghost_moves`.
        distances: Steps to the target, from `corridor_distances`.

    Returns:
        The move with the fewest steps left (the first one on a tie, and
        cells the target can't be reached from count as farthest), or
        None if there are no moves.
    """

    best = None
    best_cost = -1
    for move in moves:
        cost = distances.get(move[1], -1)
        if cost == -1:
            cost = len(distances) + 1
        if best is None or cost < best_cost:
            best = move
            best_cost = cost
    return best


def safest_moves(moves: list[tuple[int, tuple[int, int]]],
                 distances: dict[tuple[int, int], int]) -> (
        list[tuple[int, tuple[int, int]]]):
    """Pick the moves that get farthest from Pac-Man along the corridors.

    Frightened ghosts pick one of these at random.

    Args:
        moves: Possible moves, from `ghost_moves`.
        distances: Steps to Pac-Man, from `corridor_distances`.

    Returns:
        Every move tied for the most steps from Pac-Man, in their
        original order.
    """

    farthest = -1
    for move in moves:
        farthest = max(farthest, distances.get(move[1], -1))
    return [move for move in moves if distances.get(move[1], -1) == farthest]


def free_moves(moves: list[tuple[int, tuple[int, int]]],
               occupied: list[tuple[int, int]]) -> (
        list[tuple[int, tuple[int, int]]]):
    """Drop the moves into cells another ghost is about to enter.

    Two ghosts on the same cell pick a random free way out, so they
    don't stay stacked on top of each other.

    Args:
        moves: Possible moves, from `ghost_moves`.
        occupied: Cells other ghosts are heading to.

    Returns:
        The moves into free cells, or all the moves if none is free.
    """

    free = [move for move in moves if move[1] not in occupied]
    if free:
        return free
    return moves


# Scatter and chase waves (ghosts) -----------------------------------------

SCATTER = "scatter"
CHASE = "chase"


def wave_schedule(level: int) -> list[tuple[str, float]]:
    """Return the scatter and chase waves of a level.

    Ghosts take turns scattering to their corners and chasing Pac-Man.
    The last chase wave never ends.

    Args:
        level: Current level, from 1.

    Returns:
        A list of (mode, seconds) pairs, in order.
    """

    if level <= 1:
        return [(SCATTER, 7.0), (CHASE, 20.0), (SCATTER, 7.0),
                (CHASE, 20.0), (SCATTER, 5.0), (CHASE, 20.0),
                (SCATTER, 5.0), (CHASE, float('inf'))]
    if level <= 4:
        return [(SCATTER, 7.0), (CHASE, 20.0), (SCATTER, 7.0),
                (CHASE, 20.0), (SCATTER, 5.0), (CHASE, 1033.0),
                (SCATTER, 1.0 / 60.0), (CHASE, float('inf'))]
    return [(SCATTER, 5.0), (CHASE, 20.0), (SCATTER, 5.0),
            (CHASE, 20.0), (SCATTER, 5.0), (CHASE, 1037.0),
            (SCATTER, 1.0 / 60.0), (CHASE, float('inf'))]


def advance_wave(index: int, timer: float, elapsed: float,
                 schedule: list[tuple[str, float]]) -> tuple[int, float,
                                                             bool]:
    """Advance the scatter and chase wave timer.

    Args:
        index: Index of the current wave in `schedule`.
        timer: Seconds spent in the current wave.
        elapsed: Seconds since the last frame.
        schedule: The level's waves, from `wave_schedule`.

    Returns:
        A tuple of (index, timer, switched). `switched` is True when a
        new wave started this frame. Past the last wave nothing changes.
    """

    if index >= len(schedule):
        return index, timer, False
    timer += elapsed
    if timer >= schedule[index][1]:
        return index + 1, timer - schedule[index][1], True
    return index, timer, False


def scatter_target(home: tuple[int, int], columns: int = MAZE_COLUMNS,
                   rows: int = MAZE_ROWS) -> tuple[int, int]:
    """Return a ghost's scatter target, just outside its own corner.

    Aiming past the corner makes the ghost circle the walls around it.

    Args:
        home: The ghost's home cell.
        columns: Maze width, in cells.
        rows: Maze height, in cells.

    Returns:
        A cell 3 cells outside the maze, beyond the corner nearest home.
    """

    column = -3 if home[0] <= (columns - 1) // 2 else columns + 2
    row = -3 if home[1] <= (rows - 1) // 2 else rows + 2
    return column, row


def closest_move(moves: list[tuple[int, tuple[int, int]]],
                 target: tuple[int, int]) -> (
        tuple[int, tuple[int, int]] | None):
    """Pick the move that ends closest to a target in a straight line.

    Used while scattering, where the target is outside the maze.

    Args:
        moves: Possible moves, from `ghost_moves`.
        target: The target cell.

    Returns:
        The move with the smallest squared distance to the target (the
        first one on a tie), or None if there are no moves.
    """

    best = None
    best_distance = -1
    for move in moves:
        dx = target[0] - move[1][0]
        dy = target[1] - move[1][1]
        distance = dx * dx + dy * dy
        if best is None or distance < best_distance:
            best = move
            best_distance = distance
    return best


# Cruise Elroy (Blinky) ----------------------------------------------------

# Blinky's speed in each Cruise Elroy stage, as a share of Pac-Man's.
ELROY_SPEED_RATIOS = (0.875, 1.025)


def elroy_stage(remaining: int, total: int, level: int) -> int:
    """Return Blinky's Cruise Elroy stage.

    Blinky speeds up when few pacgums are left: stage 1 below the first
    threshold, and stage 2, where he also stops scattering, below the
    second. The thresholds are 20 and 10 on level 1, 30 and 15 on level
    2, 40 and 20 on levels 3 and 4, and 50 and 25 after that. A level
    with fewer than 100 pacgums uses a fifth and a tenth of its total
    instead (at least 4 and 2).

    Args:
        remaining: Pacgums left, super pacgums included.
        total: Pacgums the level started with.
        level: Current level, from 1.

    Returns:
        0, 1 or 2.
    """

    if level <= 1:
        first, second = 20, 10
    elif level == 2:
        first, second = 30, 15
    elif level <= 4:
        first, second = 40, 20
    else:
        first, second = 50, 25
    if 0 < total < 100:
        first = max(4, total // 5)
        second = max(2, total // 10)
    if remaining <= second:
        return 2
    if remaining <= first:
        return 1
    return 0


def elroy_speed(stage: int, base_speed: float,
                pacman_speed: float) -> float:
    """Return Blinky's speed in a Cruise Elroy stage.

    Args:
        stage: Cruise Elroy stage, from `elroy_stage`.
        base_speed: Blinky's normal speed on this level.
        pacman_speed: Pac-Man's speed, in cells per second.

    Returns:
        87.5% of Pac-Man's speed in stage 1 and 102.5% in stage 2, but
        never less than `base_speed`. In stage 0, `base_speed`.
    """

    if stage == 1:
        return max(base_speed, pacman_speed * ELROY_SPEED_RATIOS[0])
    if stage == 2:
        return max(base_speed, pacman_speed * ELROY_SPEED_RATIOS[1])
    return base_speed


# Touching ghosts ----------------------------------------------------------

# Pac-Man and a ghost touch when their positions are closer than this
# share of a cell on both axes.
TOUCH_REACH = 0.45


def is_touching(first: tuple[int, int], second: tuple[int, int],
                reach: float = TOUCH_REACH * CELL_SIZE) -> bool:
    """Check whether two sprites overlap enough to count as touching.

    Args:
        first: The first sprite's pixel position.
        second: The second sprite's pixel position.
        reach: Largest gap on each axis, in pixels, that still counts.

    Returns:
        True if both the x and y gaps are smaller than `reach`.
    """

    if abs(first[0] - second[0]) >= reach:
        return False
    if abs(first[1] - second[1]) >= reach:
        return False
    return True


def crossed_paths(pacman_from: tuple[int, int], pacman_to: tuple[int, int],
                  pacman_at: tuple[int, int], ghost_from: tuple[int, int],
                  ghost_to: tuple[int, int],
                  ghost_at: tuple[int, int]) -> bool:
    """Check whether Pac-Man and a ghost passed through each other.

    When they swap cells head-on in one frame, they may never be close
    enough to touch. They count as touching once they have crossed.

    Args:
        pacman_from: Pixel position of the cell Pac-Man is leaving.
        pacman_to: Pixel position of the cell he is heading to.
        pacman_at: His pixel position now.
        ghost_from: Pixel position of the cell the ghost is leaving.
        ghost_to: Pixel position of the cell it is heading to.
        ghost_at: Its pixel position now.

    Returns:
        True if they are swapping cells and have met or passed each
        other.
    """

    if pacman_from == pacman_to:
        return False
    if ghost_to != pacman_from or ghost_from != pacman_to:
        return False
    axis = 0 if pacman_from[0] != pacman_to[0] else 1
    before = pacman_from[axis] - ghost_from[axis]
    now = pacman_at[axis] - ghost_at[axis]
    return before * now <= 0


# Starting cell ------------------------------------------------------------

def spawn_cell(walls: list[list[int]], columns: int = MAZE_COLUMNS,
               rows: int = MAZE_ROWS) -> tuple[int, int]:
    """Return the cell where Pac-Man starts each life.

    It is the cell nearest the middle of the maze (column 13, row 6 on
    the usual 28 by 14 maze) that isn't fully walled in. On a tie, the
    first one found row by row wins.

    Args:
        walls: Maze cells, one list of wall masks per row (15 is a fully
            closed cell).
        columns: Maze width, in cells.
        rows: Maze height, in cells.

    Returns:
        The cell, as (column, row). If every cell is closed, the middle
        cell itself.
    """

    middle = (columns // 2 - 1, rows // 2 - 1)
    best = middle
    best_distance = -1
    for row in range(rows):
        for column in range(columns):
            if walls[row][column] == 15:
                continue
            dx = column - middle[0]
            dy = row - middle[1]
            distance = dx * dx + dy * dy
            if best_distance == -1 or distance < best_distance:
                best = (column, row)
                best_distance = distance
    return best
