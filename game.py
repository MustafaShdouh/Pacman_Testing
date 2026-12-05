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
from rules import (ATE_SUPER, EAT_GHOST, GHOST_RESPAWN_DELAY_MS, LOSE_LIFE,
                   auto_move, consume_pacgum, get_next_cell, get_open_sides,
                   get_remaining_time, ghost_collision_outcome,
                   is_game_over, is_inside_maze, is_level_complete,
                   is_reverse, is_super_active, is_time_up, is_victory,
                   turn)


# Frame rate of the main loop. Every movement below is in pixels per
# frame, so the game runs at the same speed on every machine that can
# keep up with this frame rate.
FPS = 60

# Pixels Pac-Man and the ghosts move per frame. Both must divide the cell
# size (48) so that they land exactly on each cell. At 60 FPS, Pac-Man
# crosses a cell in 16 frames (about 0.27 s) and a ghost in 48 frames
# (0.8 s), which is close to the ghost speed of the old timer based loop.
PACMAN_SPEED = 3
GHOST_SPEED = 1

# Milliseconds between path updates for each ghost while it chases.
CHASE_TIMES_MS = {'inky': 5000, 'clyde': 4000, 'blinky': 6000, 'pinky': 3000}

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
        queued_direction: The last direction key pressed that hasn't
            been used yet (0 to 3), or -1 if none. It is applied at the
            first cell where that turn is allowed, so a key pressed a
            little before an intersection still turns there.
    """

    score: int = 0
    direction: int = -1
    pacman_idx: int = 3
    idx: int = 0
    super_start_time: float = 0.0
    invincible: bool = False
    queued_direction: int = -1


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


def draw_cheat_gates(window: pygame.Surface,
                     points: dict[str, int]) -> dict[tuple[int, int],
                                                     tuple[int, int]]:
    """Draw the teleport gates used in cheat mode.

    Gates are placed in the middle of each edge of the maze. Entering
    one takes Pac-Man to the opposite gate.

    Args:
        window: The pygame surface to draw on.
        points: Window dimensions, with "width" and "height" keys.

    Returns:
        A mapping from each gate cell, as (column, row), to the pixel
        position of the gate on the opposite side.
    """

    gate_points = {(0, 6): get_coordinates((27, 6), points),
                   (27, 6): get_coordinates((0, 6), points),
                   (13, 0): get_coordinates((13, 13), points),
                   (13, 13): get_coordinates((13, 0), points)
                   }
    window.blit(GAME_IMAGES["gate"], (get_coordinates((0, 6), points)))
    window.blit(GAME_IMAGES["gate"], (get_coordinates((27, 6), points)))
    window.blit(GAME_IMAGES["gate"], (get_coordinates((13, 13), points)))
    window.blit(GAME_IMAGES["gate"], (get_coordinates((13, 0), points)))

    return gate_points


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


def update_game(window: pygame.Surface, maze: list[list[int]],
                x: int, y: int, pacgums: dict[Any, Any],
                config: dict[str, int], start_time: float,
                points: dict[str, int], paused_time: int,
                converted: bool, game: GameState,
                level: int, ghosts: list[Ghost], cheat: bool) -> (
        tuple[int, int, bool, str, float, bool]):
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
        x: Pac-Man's x position in pixels.
        y: Pac-Man's y position in pixels.
        pacgums: Pacgum data, as returned by `generate_pacgums`.
        config: Game settings. `lives` is updated in place.
        start_time: Time the level started, in seconds.
        points: Window dimensions, with "width" and "height" keys.
        paused_time: Seconds spent paused, added to the time left.
        converted: Whether the ghosts were already reset for this level.
        game: State kept across frames. Its score, direction, sprite,
            cell index, super timer and invincibility are updated in
            place.
        level: Current level number.
        ghosts: The four ghosts.
        cheat: Whether cheat mode is on.

    Returns:
        A tuple of (x, y, running, state, pause_start_time, converted).
        `running` is always True. `state` is "game", "pause",
        "next level", "time out" or "collision". `pause_start_time` is
        when the pause began, or 0.0 if not paused.
    """

    running = True
    state = "game"

    height = ((points["height"] - (14 * 48)) // 2)
    width = ((points["width"] - (28 * 48)) // 2)

    if x % 48 == 0 and y % 48 == 0:
        game.score, eaten = consume_pacgum(pacgums, (x, y), game.score,
                                           config)
        if eaten == ATE_SUPER:
            game.super_start_time = pygame.time.get_ticks()

    is_super = is_super_active(pygame.time.get_ticks(),
                               game.super_start_time)

    for ghost in ghosts:

        if ghost.can_respawn(pygame.time.get_ticks(),
                             GHOST_RESPAWN_DELAY_MS):
            ghost_img = ghost.name
            if is_super:
                ghost_img = "scared"
                window.blit(GAME_IMAGES[f'{ghost_img}'], ghost.position)
            else:
                window.blit(GAME_IMAGES[f'{ghost_img}_down'],
                            ghost.position)

    font = get_font(28)
    score_text = font.render(f'Score:{game.score}', True, (242, 221, 176))
    window.blit(score_text, (width, height - 52))

    level_text = font.render(f'Level:{level}', True, (255, 140, 66))
    window.blit(level_text, (width + 900, height - 52))

    pause_start_time = 0.0

    remaining = get_remaining_time(config['level_max_time'],
                                   count_time(start_time, time()),
                                   paused_time)
    if is_time_up(remaining):
        state = 'time out'
        config['lives'] = 1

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

    if not converted:

        for index in range(4):
            ghosts[index].reset(False)  # Reset attributes

        converted = True

    display_maze(window, maze, pacgums, pacgums['super'], points)
    draw_pacman(window, game.pacman_idx, x, y)
    if cheat:
        gate_points = draw_cheat_gates(window, points)

    for i in range(len(ghosts)):

        if not ghosts[i].death_time:
            if is_super:
                ghost_img = "scared"
            else:
                ghost_img = f"{ghosts[i].name}_{ghosts[i].direction}"
            window.blit(GAME_IMAGES[f'{ghost_img}'],
                        ghosts[i].position)

    available = get_available_cells(maze)
    maze_top = height - height % 48

    # Read the events every frame, so no key press is ever missed.
    for event in pygame.event.get():

        if event.type == pygame.KEYDOWN:

            if event.key in DIRECTION_KEYS:
                game.queued_direction = DIRECTION_KEYS[event.key]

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

    if x % 48 == 0 and y % 48 == 0:

        column, row = Ghost.get_indices((x, y), width, maze_top)
        game.idx = row * 28 + column
        game.direction = auto_move(game.direction, available[game.idx])

        if cheat:
            gate = Ghost.get_indices((x, y), width, maze_top)
            if gate in gate_points.keys():
                x, y = gate_points[gate]

        if is_level_complete(pacgums['total_pacgums']):
            state = "next level"

        # A queued key press wins. Without one, the keys held down are
        # tried in this order, so the last allowed one wins.
        if game.queued_direction != -1:
            requests = [game.queued_direction]
        else:
            keys = pygame.key.get_pressed()
            requests = [direction for direction in (0, 3, 2, 1)
                        if any(keys[key] for key, wanted
                               in DIRECTION_KEYS.items()
                               if wanted == direction)]

        column, row = Ghost.get_indices((x, y), width, maze_top)
        for requested in requests:
            target = get_next_cell(column, row, requested)
            game.direction = turn(game.direction, requested,
                                  available[game.idx],
                                  is_inside_maze(*target))

        if game.direction == game.queued_direction:
            game.queued_direction = -1

    elif is_reverse(game.direction, game.queued_direction):
        # Turning back is allowed between cells too.
        game.direction = game.queued_direction
        game.queued_direction = -1

    if game.direction != -1:
        game.pacman_idx = PACMAN_SPRITES[game.direction]

    # Ghosts move a fixed number of pixels every frame, so their speed
    # depends only on the frame rate, not on how fast the machine is.
    for ghost in ghosts:
        ghost.update_path((x, y), CHASE_TIMES_MS[ghost.name], is_super,
                          width, maze_top, pygame.time.get_ticks())
        ghost.follow_path(window, is_super)

    font = get_font(50)
    ready_text = font.render(f"   {config["lives"] - 1} lives\
                             \n\n Be careful !", True, (242, 221, 176))

    for ghost in ghosts:

        collided = ghost.check_collision((x, y), width, maze_top)
        outcome = ghost_collision_outcome(collided or state == "time out",
                                          is_super, ghost.is_dead,
                                          game.invincible and cheat)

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
        elif outcome == EAT_GHOST:
            game.score += config['points_per_ghost']
            ghost.eat_ghost(pygame.time.get_ticks())

    if state == 'next level' and not is_victory(level):

        level_text = font.render(f"Level {level + 1}", True, (242, 221, 176))
        blur_screen(window)
        window.blit(level_text, (points['width'] // 2 - 120,
                                 points['height'] // 2 - 100))

    pygame.display.update()
    return x, y, running, state, pause_start_time, converted
