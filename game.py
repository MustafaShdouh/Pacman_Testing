"""Game logic and rendering for a level of Pac-Man.

Module-level variables (`score`, `direction`, `pacman_idx`, ...) hold
the state shared by the functions below. Directions are numbered
0 (up), 1 (right), 2 (down), 3 (left), with -1 meaning stopped.
"""
import pygame
from mazegenerator import MazeGenerator
from assets import GAME_IMAGES, FONT
from typing import Any
from time import time
from ghost import Ghost, MOVE_GHOST
from random import randint


pacman_idx = 3
score = 0
idx = 0
direction = -1
super_start_time = 0.0
invincible = False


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

    available = []
    open_walls = {
        0: [1, 1, 1, 1], 1: [0, 1, 1, 1], 2: [1, 0, 1, 1], 3: [0, 0, 1, 1],
        4: [1, 1, 0, 1], 5: [0, 1, 0, 1], 6: [1, 0, 0, 1], 7: [0, 0, 0, 1],
        8: [1, 1, 1, 0], 9: [0, 1, 1, 0], 10: [1, 0, 1, 0], 11: [0, 0, 1, 0],
        12: [1, 1, 0, 0], 13: [0, 1, 0, 0], 14: [1, 0, 0, 0], 15: [0, 0, 0, 0]
    }

    for row in cells:
        for cell in row:
            available.append(open_walls[cell])

    return available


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
        ghosts: Unused.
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
    cells (the "42"), the super pacgum cells and the ghost spawn cells.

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


def consume_pacgum(keys: dict[str, int], pacgums: dict[Any, Any],
                   x: int, y: int) -> dict[Any, Any]:
    """Eat the pacgum or super pacgum at a position, if there is one.

    Adds the points to `score` and decreases the pacgum count. Eating a
    super pacgum also starts the super timer (`super_start_time`).

    Args:
        keys: Game settings, with the points per pacgum and per super
            pacgum.
        pacgums: Pacgum data, as returned by `generate_pacgums`.
        x: Pac-Man's x position in pixels.
        y: Pac-Man's y position in pixels.

    Returns:
        The same `pacgums` dict, updated in place.
    """

    global score, super_start_time

    if pacgums[(x, y)]:
        score += keys['points_per_pacgum']
        pacgums[(x, y)] = 0
        pacgums['total_pacgums'] -= 1

    elif (x, y) in pacgums['super']:
        score += keys['points_per_super_pacgum']
        pacgums['super'].remove((x, y))
        super_start_time = pygame.time.get_ticks()
        pacgums['total_pacgums'] -= 1

    return pacgums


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


def move(x: int, y: int, speed: int) -> tuple[int, int]:
    """Move a position one step in the current `direction`.

    Args:
        x: Current x position in pixels.
        y: Current y position in pixels.
        speed: Pixels to move.

    Returns:
        The new (x, y) position. It is unchanged if Pac-Man is stopped.
    """

    if direction == 0:
        y -= speed
    elif direction == 1:
        x += speed
    elif direction == 2:
        y += speed
    elif direction == 3:
        x -= speed
    return x, y


def auto_move(position: int, idx: int,
              available: list[list[int]]) -> int:
    """Keep Pac-Man moving, or stop him at a wall.

    Args:
        position: Current direction (0 to 3), or -1 if stopped.
        idx: Index of Pac-Man's cell in `available`.
        available: Open sides of every cell, as returned by
            `get_available_cells`.

    Returns:
        The same direction if that side is open, otherwise -1.
    """

    if position != -1:
        if available[idx][position]:

            return position
    return -1


def get_score() -> int:
    """Return the current score.

    Returns:
        The current score.
    """

    return score


def update_game(window: pygame.Surface, maze: list[list[int]],
                x: int, y: int, pacgums: dict[Any, Any],
                config: dict[str, int], start_time: float,
                points: dict[str, int], paused_time: int,
                converted: bool, game_score: int,
                level: int, ghosts: list[Ghost], cheat: bool) -> (
        tuple[int, int, bool, str, float, int | None, bool]):
    """Run and draw one frame of a level.

    Handles pacgum eating, the super pacgum timer, the HUD (score,
    level, time, lives, cheat help), Pac-Man and ghost movement,
    keyboard input, cheat keys, ghost collisions, and the level end
    checks. Meant to be called once per frame.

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
        game_score: Score carried over from the previous frame.
        level: Current level number.
        ghosts: The four ghosts.
        cheat: Whether cheat mode is on.

    Returns:
        A tuple of (x, y, running, state, pause_start_time, direction,
        converted). `running` is False when the time runs out. `state`
        is "game", "pause", "next level", "game over" or "collision".
        `pause_start_time` is when the pause began, or 0.0 if not
        paused.
    """

    global idx, direction, pacman_idx, score, invincible

    score = game_score
    running = True
    state = "game"
    is_super = False

    height = ((points["height"] - (14 * 48)) // 2)
    width = ((points["width"] - (28 * 48)) // 2)

    if state == "game":
        if x % 48 == 0 and y % 48 == 0:
            pacgums = consume_pacgum(config, pacgums, x, y)

        if (pygame.time.get_ticks() - super_start_time > 7000
                or not super_start_time):
            is_super = False
        else:
            is_super = True

        for ghost in ghosts:

            if ghost.can_respawn(5000):
                ghost_img = ghost.name
                if is_super:
                    ghost_img = "scared"
                    window.blit(GAME_IMAGES[f'{ghost_img}'], ghost.position)
                else:
                    window.blit(GAME_IMAGES[f'{ghost_img}_down'],
                                ghost.position)

        font = pygame.font.Font(FONT, 28)
        score_text = font.render(f'Score:{score}', True, (242, 221, 176))
        window.blit(score_text, (width, height - 52))

        level_text = font.render(f'Level:{level}', True, (255, 140, 66))
        window.blit(level_text, (width + 900, height - 52))

        pause_start_time = 0.0

        current_time = count_time(start_time, time())
        remaining = config['level_max_time'] - current_time + paused_time
        if remaining == 0:
            state = 'time out'
            config['lives'] = 1

        time_text = font.render(f'Time\n {remaining}', True,
                                (38, 26, 18))
        window.blit(time_text, (905, 32))

        font = pygame.font.Font(FONT, 20)
        lives_left = font.render(f'x{config['lives']}', True, (242, 221, 176))
        window.blit(GAME_IMAGES['heart'], (width + 1240, height - 70))
        window.blit(lives_left, (width + 1290, height - 52))

        if cheat:
            text = 'ON' if invincible else 'OFF'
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
        draw_pacman(window, pacman_idx, x, y)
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

        if x % 48 == 0 and y % 48 == 0:
            row = (y - height + 48) // 48
            column = (x - width) // 48
            idx = row * 28 + column
            direction = auto_move(direction, idx, available)

        if (x / 2) % 24 == 0 and (y / 2) % 24 == 0:

            height -= height % 48

            if cheat:
                gate = Ghost.get_indices((x, y), width, height)
                if gate in gate_points.keys():
                    x, y = gate_points[gate]

            chase_times = {
                'inky': 5000, 'clyde': 4000, 'blinky': 6000, 'pinky': 3000
            }
            for ghost in ghosts:
                ghost.update_path((x, y), chase_times[ghost.name],
                                  is_super, width, height)

            for event in pygame.event.get():

                if event.type == pygame.KEYDOWN:

                    if event.key in (pygame.K_p, pygame.K_ESCAPE):
                        state = "pause"
                        pause_start_time = time()

                    if cheat:

                        if event.key == pygame.K_k:
                            invincible = not invincible
                        elif event.key == pygame.K_n:
                            state = "next level"
                        elif event.key == pygame.K_h:
                            config['lives'] += 1

                if event.type == pygame.QUIT:
                    state = "pause"
                    pause_start_time = time()

                pygame.time.set_timer(MOVE_GHOST, 160, 6)
                if event.type == MOVE_GHOST:

                    for ghost in ghosts:
                        ghost.follow_path(window, is_super)

            if not pacgums['total_pacgums']:
                state = "next level"

            keys = pygame.key.get_pressed()

            if keys[pygame.K_w] or keys[pygame.K_UP]:
                if y > height:
                    if y % 48 == 0:
                        if available[idx][0]:
                            direction = 0
                            pacman_idx = 0

            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                if x > width:
                    if x % 48 == 0:
                        if available[idx][3]:
                            direction = 3
                            pacman_idx = 2

            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                if y < points["height"] - height - 48:
                    if y % 48 == 0:
                        if available[idx][2]:
                            direction = 2
                            pacman_idx = 1

            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                if x < points["width"] - width - 48:
                    if x % 48 == 0:
                        if available[idx][1]:
                            direction = 1
                            pacman_idx = 3

        font = pygame.font.Font(FONT, 50)
        ready_text = font.render(f"   {config["lives"] - 1} lives\
                                 \n\n Be careful !", True, (242, 221, 176))

        for ghost in ghosts:

            collided = ghost.check_collision((x, y), width, height)

            if collided or state == "time out":

                if invincible and cheat and not is_super:
                    continue
                if not is_super and not ghost.is_dead:

                    config['lives'] -= 1
                    state = "collision"
                    window.blit(GAME_IMAGES["blur"], (0, 0))

                    if config['lives']:
                        window.blit(ready_text, (points['width'] // 2 - 300,
                                                 points['height'] // 2 - 100))
                    else:
                        over_text = font.render("Game Over :( ",
                                                True, (255, 0, 0))
                        window.blit(over_text, (points['width'] // 2 - 300,
                                                points['height'] // 2 - 100))
                elif is_super and not ghost.is_dead:
                    score += config['points_per_ghost']
                    ghost.eat_ghost()

    if state == 'next level' and level < 10:

        level_text = font.render(f"Level {level + 1}", True, (242, 221, 176))
        window.blit(GAME_IMAGES["blur"], (0, 0))
        window.blit(level_text, (points['width'] // 2 - 120,
                                 points['height'] // 2 - 100))

    pygame.display.update()
    return x, y, running, state, pause_start_time, direction, converted
