"""Game rendering and the per-frame update of a level of Pac-Man.

The game rules themselves (scoring, movement, timers, collisions, level
end) are pure functions in rules.py. This module draws the game, reads
the keyboard and calls those rules. The state that lives across frames
is kept in a `GameState` object that the caller passes in, instead of
module-level globals. Directions are numbered 0 (up), 1 (right),
2 (down), 3 (left), with -1 meaning stopped.
"""
import pygame
from dataclasses import dataclass
from functools import lru_cache
from maze_generator import MazeGenerator
from assets import GAME_IMAGES, FONT
from typing import Any
from time import time
from ghost import Ghost
from random import randint
from rules import (ATE_SUPER, CELL_SIZE, EATEN_HOME_WAIT_MS, EAT_GHOST,
                   LOSE_LIFE, NO_EFFECT, SCATTER, advance_step, advance_wave,
                   auto_move, consume_pacgum, crossed_paths, elroy_speed,
                   elroy_stage, frightened_duration_ms, get_next_cell,
                   get_open_sides, get_remaining_time, ghost_base_speed,
                   ghost_collision_outcome, is_game_over, is_inside_maze,
                   is_level_complete, is_past_halfway, is_reverse, is_time_up,
                   is_touching, is_victory, move, reverse_step, spawn_cell,
                   step_position, turn, wave_schedule)


# Seconds everything holds still after Pac-Man eats a ghost.
EAT_FREEZE_TIME = 0.5

# Frame rate of the main loop.
FPS = 60

# Pac-Man's speed, in cells per second. His movement is driven by the
# time passed since the last frame, so a dropped frame doesn't slow him
# down. 3.75 cells per second is the same speed as before (3 pixels per
# frame at 60 FPS): he crosses a cell in about 0.27 s.
PACMAN_CELLS_PER_SECOND = 3.75
PACMAN_STEP_TIME = 1 / PACMAN_CELLS_PER_SECOND

# The longest frame time used for movement, in seconds. After a pause or
# a hold screen the first frame can be very long, and this keeps
# Pac-Man from jumping ahead.
MAX_FRAME_TIME = 0.05


# Seed of the first level's maze, so the first layout is always the same.
# Later levels use seed 0, which means a new random maze each time.
FIRST_MAZE_SEED = 2026

# Pac-Man sprite index for each direction (see `draw_pacman`).
PACMAN_SPRITES = {0: 0, 1: 3, 2: 1, 3: 2}

# Direction asked for by each movement key (WASD and arrow keys).
DIRECTION_KEYS = {
    pygame.K_w: 0, pygame.K_UP: 0,
    pygame.K_d: 1, pygame.K_RIGHT: 1,
    pygame.K_s: 2, pygame.K_DOWN: 2,
    pygame.K_a: 3, pygame.K_LEFT: 3,
}


@dataclass
class GameState:
    """State that lives across frames and levels of one game session.

    Attributes:
        score: Current score.
        direction: Pac-Man's direction (0 to 3), or -1 if stopped.
        pacman_idx: Sprite index used by `draw_pacman`.
        idx: Index of Pac-Man's cell in the list from
            `get_available_cells`, updated when he is exactly on a cell.
        super_start_time: Tick time the last super pacgum was eaten, or
            0.0 if none was eaten yet.
        invincible: Whether cheat mode invincibility is on.
        queued_direction: The last direction key pressed (0 to 3), or -1
            if none yet. It is kept until it can be used: at every cell
            Pac-Man tries it first, so a key pressed before an
            intersection turns there, however early it was pressed.
        origin: Pixel position of the cell Pac-Man is leaving.
        target: Pixel position of the cell he is heading to. It equals
            `origin` when he is standing still on a cell.
        move_timer: Seconds spent so far on the step from `origin` to
            `target`.
        ate_this_step: Whether the pacgum of `target` was already
            handled during the current step.
        wave_index: Index of the current scatter or chase wave, from
            `rules.wave_schedule`.
        wave_timer: Seconds spent in the current wave.
        wave_mode: The current wave, `SCATTER` or `CHASE`.
        level_pacgums: Pacgums the current level started with, super
            pacgums included.
        freeze_timer: Seconds left of the short freeze after a ghost is
            eaten.
    """

    score: int = 0
    direction: int = -1
    pacman_idx: int = 3
    idx: int = 0
    super_start_time: float = 0.0
    invincible: bool = False
    queued_direction: int = -1
    origin: tuple[int, int] = (0, 0)
    target: tuple[int, int] = (0, 0)
    move_timer: float = 0.0
    ate_this_step: bool = False
    wave_index: int = 0
    wave_timer: float = 0.0
    wave_mode: str = SCATTER
    level_pacgums: int = 0
    freeze_timer: float = 0.0

    def place_pacman(self, position: tuple[int, int]) -> None:
        """Put Pac-Man on a cell, facing left, at the start of a life.

        Left is both his direction and his queued direction, so he sets
        off that way on the next frame if he can.

        Args:
            position: Pixel position of the cell.
        """

        self.direction = 3
        self.queued_direction = 3
        self.pacman_idx = PACMAN_SPRITES[3]
        self.origin = position
        self.target = position
        self.move_timer = 0.0
        self.ate_this_step = False

    @property
    def position(self) -> tuple[int, int]:
        """Pac-Man's pixel position this frame, part way along his step."""

        return step_position(self.origin, self.target, self.move_timer,
                             PACMAN_STEP_TIME)


@lru_cache(maxsize=None)
def get_font(size: int) -> pygame.font.Font:
    """Return the game font at a size, loading it only once.

    Loading a font from disk every frame is slow enough to drop frames,
    so each size is loaded the first time it is asked for and reused.

    Args:
        size: Font size in points.

    Returns:
        The loaded font.
    """

    return pygame.font.Font(FONT, size)


def get_coordinates(idx: tuple[int, int],
                    points: dict[str, int]) -> tuple[int, int]:
    """Convert a maze cell to its pixel position.

    Args:
        idx: Cell as (column, row).
        points: Window dimensions, with "width" and "height" keys.

    Returns:
        The (x, y) pixel position of the cell's top-left corner, with
        the 28x14 maze centered in the window.
    """

    column, row = idx

    x = ((points['width'] - (28 * 48)) // 2) + column * 48
    y = ((points['height'] - (14 * 48)) // 2) + row * 48

    y -= y % 48  # So y becomes divisble by 48.

    return (x, y)


def get_cheat_gates(
        points: dict[str, int]) -> dict[tuple[int, int], tuple[int, int]]:
    """Return where each teleport gate used in cheat mode leads.

    Gates are placed in the middle of each edge of the maze. Entering
    one takes Pac-Man to the opposite gate.

    Args:
        points: Window dimensions, with "width" and "height" keys.

    Returns:
        A mapping from each gate cell, as (column, row), to the pixel
        position of the gate on the opposite side.
    """

    return {(0, 6): get_coordinates((27, 6), points),
            (27, 6): get_coordinates((0, 6), points),
            (13, 0): get_coordinates((13, 13), points),
            (13, 13): get_coordinates((13, 0), points)
            }


def pacman_spawn(maze: list[list[int]],
                 points: dict[str, int]) -> tuple[int, int]:
    """Return the pixel position where Pac-Man starts a life.

    Args:
        maze: Maze cells, as returned by `create_maze`.
        points: Window dimensions, with "width" and "height" keys.

    Returns:
        The pixel position of the open cell nearest the middle of the
        maze, from `rules.spawn_cell`.
    """

    return get_coordinates(spawn_cell(maze), points)


def draw_cheat_gates(window: pygame.Surface, points: dict[str, int]) -> None:
    """Draw the teleport gates used in cheat mode.

    Args:
        window: The pygame surface to draw on.
        points: Window dimensions, with "width" and "height" keys.
    """

    window.blit(GAME_IMAGES["gate"], (get_coordinates((0, 6), points)))
    window.blit(GAME_IMAGES["gate"], (get_coordinates((27, 6), points)))
    window.blit(GAME_IMAGES["gate"], (get_coordinates((13, 13), points)))
    window.blit(GAME_IMAGES["gate"], (get_coordinates((13, 0), points)))


def count_time(first_time: float, second_time: float) -> int:
    """Return the whole seconds between two timestamps.

    Args:
        first_time: The earlier time, in seconds.
        second_time: The later time, in seconds.

    Returns:
        The difference, truncated to an integer.
    """

    return int(second_time - first_time)


def create_maze(seed: int) -> tuple[list[list[int]], MazeGenerator]:
    """Generate a 28x14 maze.

    Args:
        seed: Seed for the maze generator.

    Returns:
        A tuple of (cells, maze). `cells` holds 14 rows of 28 values,
        each a wall value from 0 (no walls) to 15 (fully closed).
        `maze` is the generator object, later used for ghost pathfinding.
    """

    maze = MazeGenerator((28, 14), False, (0, 0), (-1, -1), seed)
    cells = maze.maze

    return cells, maze


def get_available_cells(cells: list[list[int]]) -> list[list[int]]:
    """Convert wall values into open sides for every cell.

    Args:
        cells: Maze cells, as returned by `create_maze`.

    Returns:
        A flat list with one entry per cell, row by row (index is
        row * 28 + column). Each entry is [up, right, down, left],
        with 1 for an open side and 0 for a wall.
    """

    return [get_open_sides(cell) for row in cells for cell in row]


def display_maze(window: pygame.Surface, maze: list[list[int]],
                 coins: dict[tuple[int, int], int],
                 super_pacgums: list[tuple[int, int]],
                 points: dict[str, int]) -> None:
    """Draw the maze tiles, pacgums and super pacgums.

    Args:
        window: The pygame surface to draw on.
        maze: Maze cells, as returned by `create_maze`.
        coins: Pacgum mapping, where a cell's pixel position maps to 1
            if it still has a pacgum.
        super_pacgums: Pixel positions of the remaining super pacgums.
        points: Window dimensions, with "width" and "height" keys.
    """

    y = ((points["height"] - (14 * 48)) // 2)
    y -= y % 48
    y -= 48
    for row in maze:
        y += 48
        x = ((points["width"] - (28 * 48)) // 2)
        for cell in row:
            window.blit(GAME_IMAGES[f'{cell}'], (x, y))
            if coins[(x, y)]:
                window.blit(GAME_IMAGES['coin'], (x, y))
            elif (x, y) in super_pacgums:
                window.blit(GAME_IMAGES['super'], (x, y))
            x += 48


def generate_pacgums(maze: list[list[int]],
                     points: dict[str, int]) -> dict[Any, Any]:
    """Randomly place pacgums on the maze.

    Each cell has a 50% chance of getting a pacgum, except fully closed
    cells, the super pacgum cells and the ghost spawn cells.

    Args:
        maze: Maze cells, as returned by `create_maze`.
        points: Window dimensions, with "width" and "height" keys.

    Returns:
        A dict mapping each cell's pixel position to 1 (pacgum) or 0
        (empty), plus these extra keys:
            'total_pacgums': Pacgums left to eat, super ones included.
            'super': Pixel positions of the super pacgums.
            'ghosts': Pixel positions of the ghost spawn cells.
    """

    pacgums: dict[Any, Any] = dict()
    super_pacgums, ghosts = get_special_cells(maze, points)

    total_pacgums = 0
    y = ((points["height"] - (14 * 48)) // 2) - 48
    y -= y % 48

    for row in maze:

        y += 48
        x = ((points["width"] - (28 * 48)) // 2)
        for cell in row:

            if (cell != 15 and (x, y) not in super_pacgums and
                    (x, y) not in ghosts) and randint(0, 1):

                pacgums[(x, y)] = 1
                total_pacgums += 1

            else:
                pacgums[(x, y)] = 0
            x += 48

    pacgums['total_pacgums'] = total_pacgums + 4
    pacgums['super'] = super_pacgums
    pacgums['ghosts'] = ghosts
    return pacgums


def get_special_cells(maze: list[list[int]], points: dict[str, int]) -> (
        tuple[list[tuple[int, int]], list[tuple[int, int]]]):
    """Find the cells holding super pacgums and the ghost spawns.

    Super pacgums are in the four corners, and the ghosts start in the
    four cells next to them.

    Args:
        maze: Maze cells, as returned by `create_maze`.
        points: Window dimensions, with "width" and "height" keys.

    Returns:
        A tuple of (super_pacgums, ghosts), both lists of pixel positions.
    """

    super_pacgums = []
    ghosts = []
    y = ((points["height"] - (14 * 48)) // 2) - 48
    y -= y % 48

    for row in range(len(maze)):

        y += 48
        x = ((points["width"] - (28 * 48)) // 2)
        for cell in range(len(maze[row])):

            if (row, cell) in [(0, 0), (0, 27), (13, 0), (13, 27)]:
                super_pacgums.append((x, y))
            elif (row, cell) in [(0, 1), (0, 26), (13, 1), (13, 26)]:
                ghosts.append((x, y))
            x += 48

    return super_pacgums, ghosts


def blur_screen(window: pygame.Surface) -> None:
    """Blur and darken what is currently drawn on the window.

    Used behind the "lives left", "Game Over" and "Level N" messages.
    The blur is made from the current frame, so it always matches the
    maze on screen.

    Args:
        window: The pygame surface to blur in place.
    """

    width, height = window.get_size()
    small = pygame.transform.smoothscale(window, (max(1, width // 12),
                                                  max(1, height // 12)))
    window.blit(pygame.transform.smoothscale(small, (width, height)), (0, 0))
    shade = pygame.Surface((width, height), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 110))
    window.blit(shade, (0, 0))


def draw_pacman(window: pygame.Surface, idx: int, x: int, y: int) -> None:
    """Draw Pac-Man facing a direction.

    Args:
        window: The pygame surface to draw on.
        idx: Sprite index: 0 up, 1 down, 2 left, 3 right.
        x: Pac-Man's x position in pixels.
        y: Pac-Man's y position in pixels.
    """

    pacman = ["pacman_up", "pacman_down", "pacman_left", "pacman_right"]
    window.blit(GAME_IMAGES[pacman[idx]], (x, y))


def press_direction(game: GameState, requested: int) -> None:
    """Handle a direction key press.

    The direction is remembered until Pac-Man reaches a cell where he
    can take it. If it is the opposite of where he is going and he is
    between two cells, he turns around at once instead.

    Args:
        game: State kept across frames. Its direction, queued direction
            and current step are updated in place.
        requested: The direction of the key (0 to 3).
    """

    game.queued_direction = requested
    if game.origin != game.target and is_reverse(game.direction, requested):
        game.origin, game.target, game.move_timer = reverse_step(
            game.origin, game.target, game.move_timer, PACMAN_STEP_TIME)
        game.direction = requested
        game.ate_this_step = True


def leave_cell(game: GameState, available: list[list[int]], width: int,
               maze_top: int) -> None:
    """Pick Pac-Man's next step from the cell he is standing on.

    The queued direction is tried first, then the direction he was
    already going. If neither is open, he stops on the cell.

    Args:
        game: State kept across frames. Its direction, cell index and
            current step are updated in place. `game.target` must be
            the cell he is on.
        available: Open sides of every cell, from `get_available_cells`.
        width: Horizontal pixel offset of the maze's top-left corner.
        maze_top: Vertical pixel offset of the maze's top-left corner.
    """

    column, row = Ghost.get_indices(game.target, width, maze_top)
    game.idx = row * 28 + column
    open_sides = available[game.idx]
    target_cell = get_next_cell(column, row, game.queued_direction)
    game.direction = turn(auto_move(game.direction, open_sides),
                          game.queued_direction, open_sides,
                          is_inside_maze(*target_cell))

    game.origin = game.target
    if game.direction == -1:
        game.move_timer = 0.0
        return
    game.target = move(*game.target, game.direction, CELL_SIZE)


def move_pacman(game: GameState, available: list[list[int]], width: int,
                maze_top: int, elapsed: float,
                gates: dict[tuple[int, int], tuple[int, int]]) -> (
        tuple[int, int] | None):
    """Move Pac-Man for one frame.

    Args:
        game: State kept across frames. Its direction, cell index and
            current step are updated in place.
        available: Open sides of every cell, from `get_available_cells`.
        width: Horizontal pixel offset of the maze's top-left corner.
        maze_top: Vertical pixel offset of the maze's top-left corner.
        elapsed: Seconds since the last frame.
        gates: Teleport gates, from `get_cheat_gates`, or an empty dict
            when cheat mode is off.

    Returns:
        The pixel position of the cell whose pacgum Pac-Man reaches this
        frame, or None. He eats a cell's pacgum once he is halfway into
        it, when his mouth touches it, and also eats the cell he is
        standing still on.
    """

    eat_at = None
    if game.origin == game.target:
        eat_at = game.target
        leave_cell(game, available, width, maze_top)
        if game.origin == game.target:
            return eat_at
        game.ate_this_step = False

    game.move_timer, arrived = advance_step(game.move_timer, elapsed,
                                            PACMAN_STEP_TIME)
    if arrived:
        if not game.ate_this_step:
            eat_at = game.target
        gate = Ghost.get_indices(game.target, width, maze_top)
        if gate in gates:
            game.target = gates[gate]
        leave_cell(game, available, width, maze_top)
        game.ate_this_step = game.origin == game.target

    if (not game.ate_this_step
            and is_past_halfway(game.move_timer, PACMAN_STEP_TIME)):
        eat_at = game.target
        game.ate_this_step = True
    return eat_at


def collide(game: GameState, ghost: Ghost, invincible: bool) -> str:
    """Decide what happens between Pac-Man and one ghost this frame.

    They meet when their sprites touch, or when they swap cells head-on
    and pass through each other.

    Args:
        game: State kept across frames, read for Pac-Man's position.
        ghost: The ghost.
        invincible: Whether cheat mode invincibility is on.

    Returns:
        `LOSE_LIFE`, `EAT_GHOST` or `NO_EFFECT`, from
        `rules.ghost_collision_outcome` (R12).
    """

    pacman = game.position
    ghost_at = ghost.position
    met = is_touching(pacman, ghost_at) or crossed_paths(
        game.origin, game.target, pacman,
        Ghost.cell_to_pixels(ghost.origin), Ghost.cell_to_pixels(ghost.cell),
        ghost_at)
    return ghost_collision_outcome(met, ghost.is_frightened, ghost.is_dead,
                                   invincible)


def find_collision(game: GameState, ghosts: list[Ghost],
                   invincible: bool) -> tuple[str, Ghost] | None:
    """Find the first ghost meeting Pac-Man with an effect.

    Args:
        game: State kept across frames, read for Pac-Man's position.
        ghosts: The four ghosts.
        invincible: Whether cheat mode invincibility is on.

    Returns:
        A tuple of (outcome, ghost), or None if nothing happens.
    """

    for ghost in ghosts:
        outcome = collide(game, ghost, invincible)
        if outcome != NO_EFFECT:
            return outcome, ghost
    return None


def move_ghosts(game: GameState, ghosts: list[Ghost], maze: list[list[int]],
                width: int, maze_top: int, elapsed: float, now: int,
                level: int, remaining: int,
                invincible: bool) -> tuple[str, Ghost] | None:
    """Run the scatter and chase waves, and move every ghost one frame.

    Each ghost is checked against Pac-Man right after it moves, and
    the frame stops at the first one that meets him with an effect.

    Args:
        game: State kept across frames. Read for Pac-Man's position, and
            its wave index, timer and mode are updated in place.
        ghosts: The four ghosts, updated in place.
        maze: Maze cells, as returned by `create_maze`.
        width: Horizontal pixel offset of the maze's top-left corner.
        maze_top: Vertical pixel offset of the maze's top-left corner.
        elapsed: Seconds since the last frame.
        now: Current tick time, in milliseconds.
        level: Current level number.
        remaining: Pacgums left, used for Blinky's Cruise Elroy stage.
        invincible: Whether cheat mode invincibility is on.

    Returns:
        A tuple of (outcome, ghost) for the ghost that met Pac-Man, or
        None.
    """

    pacman = Ghost.get_indices(game.target, width, maze_top)
    moving = game.origin != game.target
    blinky = next((ghost.cell for ghost in ghosts if ghost.name == "blinky"),
                  pacman)
    frightened_ms = frightened_duration_ms(level)
    stage = elroy_stage(remaining, game.level_pacgums, level)

    # The waves are on hold while any ghost is frightened.
    if not any(ghost.is_frightened for ghost in ghosts):
        schedule = wave_schedule(level)
        game.wave_index, game.wave_timer, switched = advance_wave(
            game.wave_index, game.wave_timer, elapsed, schedule)
        if switched and game.wave_index < len(schedule):
            game.wave_mode = schedule[game.wave_index][0]
            for ghost in ghosts:
                # In Cruise Elroy stage 2, Blinky doesn't scatter.
                if (ghost.name == "blinky" and stage == 2
                        and game.wave_mode == SCATTER):
                    continue
                ghost.switch_wave(game.wave_mode)

    for ghost in ghosts:
        ghost.update_mode(now, frightened_ms, EATEN_HOME_WAIT_MS,
                          game.wave_mode)
        if ghost.name == "blinky":
            ghost.cruise_elroy(stage, elroy_speed(
                stage, ghost.base_speed, PACMAN_CELLS_PER_SECOND))
        target = ghost.target(pacman, game.direction, moving, blinky)
        ghost.step(elapsed, target, pacman, maze, ghosts)
        outcome = collide(game, ghost, invincible)
        if outcome != NO_EFFECT:
            return outcome, ghost
    return None


def update_game(window: pygame.Surface, maze: list[list[int]],
                elapsed: float, pacgums: dict[Any, Any],
                config: dict[str, int], start_time: float,
                points: dict[str, int], paused_time: int,
                converted: bool, game: GameState,
                level: int, ghosts: list[Ghost], cheat: bool) -> (
        tuple[bool, str, float, bool]):
    """Run and draw one frame of a level.

    Handles pacgum eating, the super pacgum timer, the HUD (score,
    level, time, lives, cheat help), Pac-Man and ghost movement,
    keyboard input, cheat keys, ghost collisions, and the level end
    checks. Each decision is made by a function from rules.py; this
    function only gathers the inputs, draws and applies the results.
    Meant to be called once per frame.

    Args:
        window: The pygame surface to draw on.
        maze: Maze cells, as returned by `create_maze`.
        elapsed: Seconds since the last frame, used to move Pac-Man.
        pacgums: Pacgum data, as returned by `generate_pacgums`.
        config: Game settings. `lives` is updated in place.
        start_time: Time the level started, in seconds.
        points: Window dimensions, with "width" and "height" keys.
        paused_time: Seconds spent paused, added to the time left.
        converted: Whether the ghosts were already reset for this level.
        game: State kept across frames. Its score, direction, sprite,
            cell index, position, super timer and invincibility are
            updated in place.
        level: Current level number.
        ghosts: The four ghosts.
        cheat: Whether cheat mode is on.

    Returns:
        A tuple of (running, state, pause_start_time, converted).
        `running` is always True. `state` is "game", "pause",
        "next level", "time out" or "collision". `pause_start_time` is
        when the pause began, or 0.0 if not paused.
    """

    running = True
    state = "game"
    now = pygame.time.get_ticks()
    frightened_ms = frightened_duration_ms(level)

    if not converted:
        base_speed = ghost_base_speed(level, PACMAN_CELLS_PER_SECOND)
        for ghost in ghosts:
            ghost.reset(base_speed)
        game.wave_index, game.wave_timer, game.wave_mode = 0, 0.0, SCATTER
        game.freeze_timer = 0.0
        converted = True

    height = ((points["height"] - (14 * 48)) // 2)
    width = ((points["width"] - (28 * 48)) // 2)
    available = get_available_cells(maze)
    maze_top = height - height % 48
    pause_start_time = 0.0

    # Read the events every frame, before moving, so a key press is
    # never missed and takes effect on this very frame.
    for event in pygame.event.get():

        if event.type == pygame.KEYDOWN:

            if event.key in DIRECTION_KEYS:
                press_direction(game, DIRECTION_KEYS[event.key])

            if event.key in (pygame.K_p, pygame.K_ESCAPE):
                state = "pause"
                pause_start_time = time()

            if cheat:

                if event.key == pygame.K_k:
                    game.invincible = not game.invincible
                elif event.key == pygame.K_n:
                    state = "next level"
                elif event.key == pygame.K_h:
                    config['lives'] += 1

        if event.type == pygame.QUIT:
            state = "pause"
            pause_start_time = time()

    remaining = get_remaining_time(config['level_max_time'],
                                   count_time(start_time, time()),
                                   paused_time)
    invincible = game.invincible and cheat
    hit = None

    if is_time_up(remaining):
        # Running out of time costs one life, like being caught.
        state = 'time out'
    elif game.freeze_timer > 0:
        # Everything holds still for a moment after a ghost is eaten.
        game.freeze_timer -= elapsed
    else:
        gates = get_cheat_gates(points) if cheat else {}
        eat_at = move_pacman(game, available, width, maze_top, elapsed,
                             gates)

        if eat_at is not None:
            game.score, eaten = consume_pacgum(pacgums, eat_at, game.score,
                                               config)
            if eaten == ATE_SUPER:
                game.super_start_time = now
                for ghost in ghosts:
                    ghost.frighten(now)
            if is_level_complete(pacgums['total_pacgums']):
                state = "next level"

        hit = find_collision(game, ghosts, invincible)
        if hit is None:
            hit = move_ghosts(game, ghosts, maze, width, maze_top, elapsed,
                              now, level, pacgums['total_pacgums'],
                              invincible)

    if game.direction != -1:
        game.pacman_idx = PACMAN_SPRITES[game.direction]
    x, y = game.position

    font = get_font(28)
    score_text = font.render(f'Score:{game.score}', True, (242, 221, 176))
    window.blit(score_text, (width, height - 52))

    level_text = font.render(f'Level:{level}', True, (255, 140, 66))
    window.blit(level_text, (width + 900, height - 52))

    time_text = font.render(f'Time\n {remaining}', True,
                            (38, 26, 18))
    window.blit(time_text, (905, 32))

    font = get_font(20)
    lives_left = font.render(f'x{config['lives']}', True, (242, 221, 176))
    window.blit(GAME_IMAGES['heart'], (width + 1240, height - 70))
    window.blit(lives_left, (width + 1290, height - 52))

    if cheat:
        text = 'ON' if game.invincible else 'OFF'
        invincibility_text = (
            font.render(f'-K to toggle invincibility invincibility:{text}',
                        True, (135, 165, 185)))
        skip_level_text = font.render('-N to skip level',
                                      True, (135, 165, 185))
        add_heart_text = font.render('-H to add a heart',
                                     True, (135, 165, 185))

        window.blit(invincibility_text, (288, 880))
        window.blit(skip_level_text, (288, 920))
        window.blit(add_heart_text, (700, 920))

    display_maze(window, maze, pacgums, pacgums['super'], points)
    draw_pacman(window, game.pacman_idx, x, y)
    if cheat:
        draw_cheat_gates(window, points)
    for ghost in ghosts:
        ghost.draw(window, now, frightened_ms)

    font = get_font(50)
    ready_text = font.render(f"   {config["lives"] - 1} lives\
                             \n\n Be careful !", True, (242, 221, 176))

    outcome = hit[0] if hit is not None else NO_EFFECT
    if state == 'time out':
        outcome = LOSE_LIFE

    if outcome == LOSE_LIFE:

        config['lives'] -= 1
        state = "collision"
        blur_screen(window)

        if not is_game_over(config['lives']):
            window.blit(ready_text, (points['width'] // 2 - 300,
                                     points['height'] // 2 - 100))
        else:
            over_text = font.render("Game Over :( ",
                                    True, (255, 0, 0))
            window.blit(over_text, (points['width'] // 2 - 300,
                                    points['height'] // 2 - 100))
    elif outcome == EAT_GHOST and hit is not None:
        game.score += config['points_per_ghost']
        hit[1].eat(now)
        game.freeze_timer = EAT_FREEZE_TIME

    if state == 'next level' and not is_victory(level):

        level_text = font.render(f"Level {level + 1}", True, (242, 221, 176))
        blur_screen(window)
        window.blit(level_text, (points['width'] // 2 - 120,
                                 points['height'] // 2 - 100))

    pygame.display.update()
    return running, state, pause_start_time, converted
