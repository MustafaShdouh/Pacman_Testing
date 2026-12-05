"""The ghosts: their modes, movement and drawing.

Ghosts move from cell to cell on a timer, like Pac-Man, and are drawn
part way between two cells. Each decision (where to aim, which way to
turn, how fast to go) is a pure function in rules.py; this module keeps
each ghost's state and applies those decisions.
"""
import pygame
from enum import Enum
from random import choice
from assets import GAME_IMAGES
from rules import (CELL_SIZE, CHASE, EYES_SPEED_RATIO, EYES_TIMEOUT_MS,
                   FRIGHTENED_SPEED_RATIO, SCATTER, advance_step,
                   blinky_target, cheapest_move, closest_move, clyde_target,
                   corridor_distances, free_moves, ghost_moves, inky_target,
                   is_flashing, is_respawn_due, is_super_active, pinky_target,
                   rescale_timer, safest_moves, scatter_target, step_position)


# Ghost modes, besides `SCATTER` and `CHASE` from rules.py.
FRIGHTENED = "frightened"
DEAD = "dead"

# Sprite name for each direction.
DIRECTION_NAMES = ("up", "right", "down", "left")

# Milliseconds each flash lasts while frightened mode is running out.
FLASH_MS = 200

# Opacity (0 to 255) of an eaten ghost on its way home. There is no eyes
# sprite, so a faded ghost stands in for one.
EYES_ALPHA = 90

# Faded copies of the ghost sprites, made the first time they are needed.
_faded_images: dict[str, pygame.Surface] = dict()


class GhostType(Enum):
    """Ghost names and their home cells.

    Each value is the (column, row) cell where the ghost starts, and
    where it goes back to after being eaten.
    """

    INKY = (1, 0)
    CLYDE = (26, 0)
    BLINKY = (1, 13)
    PINKY = (26, 13)


class Ghost:
    """A ghost that chases Pac-Man through the maze.

    Attributes:
        maze_points: Window dimensions, with "width" and "height" keys,
            used to center the maze. Shared by all ghosts, and must be
            set before a ghost is drawn.
        type: Which ghost this is.
        name: Lowercase ghost name, used to pick its sprites and its
            chase target.
        home: The ghost's home cell, as (column, row).
        origin: Cell the ghost is leaving.
        cell: Cell the ghost is heading to (or standing on).
        move_timer: Seconds spent so far on the step from `origin` to
            `cell`.
        base_speed: Normal speed on this level, in cells per second.
        speed: Current speed, in cells per second.
        direction: Direction of travel (0 up, 1 right, 2 down, 3 left).
        mode: `SCATTER`, `CHASE`, `FRIGHTENED` or `DEAD`.
        frightened_since: Tick time the ghost became frightened, or 0.0.
        death_time: Tick time the ghost was eaten, or 0.0 if alive.
        home_time: Tick time an eaten ghost got back home, or 0.0.
    """

    maze_points: dict[str, int] = dict()

    def __init__(self, type: GhostType) -> None:
        """Create a ghost on its home cell.

        Args:
            type: Which ghost to create. Decides its name and home cell.
        """

        self.type: GhostType = type
        self.name: str = type.name.lower()
        self.home: tuple[int, int] = type.value
        self.base_speed: float = 0.0
        self.reset(0.0)

    def reset(self, base_speed: float) -> None:
        """Put the ghost back on its home cell, alive and scattering.

        Args:
            base_speed: Normal speed on this level, in cells per second.
        """

        self.origin: tuple[int, int] = self.home
        self.cell: tuple[int, int] = self.home
        self.move_timer: float = 0.0
        self.base_speed = base_speed
        self.speed: float = base_speed
        self.direction: int = 3
        self.mode: str = SCATTER
        self.frightened_since: float = 0.0
        self.death_time: float = 0.0
        self.home_time: float = 0.0

    @staticmethod
    def cell_to_pixels(cell: tuple[int, int]) -> tuple[int, int]:
        """Convert a (column, row) cell to its top-left pixel position.

        Args:
            cell: The cell.

        Returns:
            The (x, y) pixel position, with the maze centered in the
            window as in `game.get_coordinates`.
        """

        x = ((Ghost.maze_points['width'] - (28 * 48)) // 2) + cell[0] * 48
        y = ((Ghost.maze_points['height'] - (14 * 48)) // 2) + cell[1] * 48
        y -= y % 48
        return (x, y)

    @property
    def position(self) -> tuple[int, int]:
        """The ghost's pixel position this frame, part way along its step."""

        step_time = 1 / self.speed if self.speed > 0 else 0.0
        return step_position(Ghost.cell_to_pixels(self.origin),
                             Ghost.cell_to_pixels(self.cell),
                             self.move_timer, step_time)

    @property
    def is_dead(self) -> bool:
        """Whether the ghost is currently eaten."""

        return self.mode == DEAD

    @property
    def is_frightened(self) -> bool:
        """Whether the ghost is frightened and can be eaten."""

        return self.mode == FRIGHTENED

    def set_speed(self, speed: float) -> None:
        """Change speed without jumping on screen.

        Args:
            speed: The new speed, in cells per second.
        """

        self.move_timer = rescale_timer(self.move_timer, self.speed, speed)
        self.speed = speed

    def reverse(self) -> None:
        """Turn the ghost's direction around.

        It finishes the step it is on, and from the next cell it can't
        carry on the way it was going, so it turns back or aside.
        """

        self.direction = (self.direction + 2) % 4

    def frighten(self, now: int) -> None:
        """Make the ghost frightened after Pac-Man eats a super pacgum.

        A frightened ghost slows down, turns around and runs from
        Pac-Man. An eaten ghost is not affected.

        Args:
            now: Current tick time, in milliseconds.
        """

        if self.mode == DEAD:
            return
        self.mode = FRIGHTENED
        self.frightened_since = now
        self.set_speed(self.base_speed * FRIGHTENED_SPEED_RATIO)
        self.reverse()

    def eat(self, now: int) -> None:
        """Mark the ghost as eaten by Pac-Man.

        Its eyes then head back home along the shortest corridor, at
        twice its normal speed.

        Args:
            now: Current tick time, in milliseconds.
        """

        self.mode = DEAD
        self.death_time = now
        self.home_time = 0.0
        self.frightened_since = 0.0
        self.set_speed(self.base_speed * EYES_SPEED_RATIO)

    def send_home(self, now: int) -> None:
        """Put an eaten ghost straight on its home cell.

        Args:
            now: Current tick time, in milliseconds.
        """

        self.origin = self.home
        self.cell = self.home
        self.move_timer = 0.0
        self.home_time = now

    def revive(self, wave_mode: str) -> None:
        """Bring an eaten ghost back to life on its home cell.

        Args:
            wave_mode: The current wave, `SCATTER` or `CHASE`.
        """

        self.mode = wave_mode
        self.death_time = 0.0
        self.home_time = 0.0
        self.frightened_since = 0.0
        self.speed = self.base_speed
        self.origin = self.cell
        self.move_timer = 0.0

    def update_mode(self, now: int, frightened_ms: int, respawn_ms: int,
                    wave_mode: str) -> None:
        """End frightened mode or revive the ghost when their time is up.

        An eaten ghost comes back once it has been home for
        `respawn_ms`. Either way the ghost rejoins the current wave.

        Args:
            now: Current tick time, in milliseconds.
            frightened_ms: How long frightened mode lasts.
            respawn_ms: How long an eaten ghost waits at home (R18).
            wave_mode: The current wave, `SCATTER` or `CHASE`.
        """

        if self.mode == FRIGHTENED and not is_super_active(
                now, self.frightened_since, frightened_ms):
            self.mode = wave_mode
            self.frightened_since = 0.0
            self.set_speed(self.base_speed)
        elif self.mode == DEAD:
            if not self.home_time:
                if self.cell == self.home and self.origin == self.home:
                    self.home_time = now
                elif is_respawn_due(self.death_time, now, EYES_TIMEOUT_MS):
                    self.send_home(now)
            elif is_respawn_due(self.home_time, now, respawn_ms):
                self.revive(wave_mode)

    def switch_wave(self, wave_mode: str) -> None:
        """Join a new scatter or chase wave, turning around.

        Frightened and eaten ghosts are not affected.

        Args:
            wave_mode: The new wave, `SCATTER` or `CHASE`.
        """

        if self.mode in (SCATTER, CHASE):
            self.mode = wave_mode
            self.reverse()

    def cruise_elroy(self, stage: int, speed: float) -> None:
        """Apply Blinky's Cruise Elroy stage.

        Only a scattering or chasing ghost is affected. In stage 2 he
        also stops scattering and chases.

        Args:
            stage: Cruise Elroy stage, from `rules.elroy_stage`.
            speed: His speed for that stage, from `rules.elroy_speed`.
        """

        if self.mode not in (SCATTER, CHASE):
            return
        if speed != self.speed:
            self.set_speed(speed)
        if stage == 2 and self.mode == SCATTER:
            self.mode = CHASE

    def target(self, pacman: tuple[int, int], pacman_direction: int,
               pacman_moving: bool,
               blinky: tuple[int, int]) -> tuple[int, int]:
        """Return the cell this ghost aims for.

        While scattering it aims past its own corner, and while chasing
        each ghost has its own target.

        Args:
            pacman: Pac-Man's cell.
            pacman_direction: Pac-Man's direction, or -1 if stopped.
            pacman_moving: Whether Pac-Man is moving.
            blinky: Blinky's cell, used by Inky.

        Returns:
            The target cell.
        """

        if self.mode == SCATTER:
            return scatter_target(self.home)
        if self.name == "pinky":
            return pinky_target(pacman, pacman_direction)
        if self.name == "inky":
            return inky_target(pacman, pacman_direction, pacman_moving,
                               self.cell, blinky)
        if self.name == "clyde":
            return clyde_target(pacman, self.cell)
        return blinky_target(pacman)

    def step(self, elapsed: float, target: tuple[int, int],
             pacman: tuple[int, int], walls: list[list[int]],
             others: list['Ghost']) -> None:
        """Move the ghost for one frame.

        When it reaches a cell it picks the next one right away: eaten
        eyes take the shortest corridor home, a
        frightened ghost runs as far from Pac-Man as it can, two ghosts
        on the same cell split up, a scattering ghost heads straight for
        its target, and a chasing one takes the shortest corridor to it.
        Ghosts don't turn back unless frightened or stuck in a dead end.

        Args:
            elapsed: Seconds since the last frame.
            target: The cell to aim for.
            pacman: Pac-Man's cell.
            walls: Maze cells, one list of wall masks per row.
            others: All the ghosts. The ghost itself is skipped.
        """

        if self.speed <= 0 or (self.mode == DEAD and self.home_time):
            return
        self.move_timer, arrived = advance_step(self.move_timer, elapsed,
                                                1 / self.speed)
        if not arrived:
            return

        self.origin = self.cell
        if self.mode == DEAD:
            if self.cell == self.home:
                self.move_timer = 0.0
                return
            moves = ghost_moves(self.cell, self.direction, walls, True)
            best = cheapest_move(moves, corridor_distances(walls, self.home))
            if best is None:
                self.move_timer = 0.0
                return
            self.direction, self.cell = best
            return
        moves = ghost_moves(self.cell, self.direction, walls,
                            self.mode == FRIGHTENED)
        if not moves:
            moves = ghost_moves(self.cell, self.direction, walls, True)
        if not moves:
            self.move_timer = 0.0
            return

        overlapping = False
        occupied = []
        for other in others:
            if other is self or other.mode == DEAD:
                continue
            if other.cell == self.cell:
                overlapping = True
            if other.origin == self.cell and other.cell != self.cell:
                overlapping = True
                occupied.append(other.cell)

        if self.mode == FRIGHTENED:
            move = choice(safest_moves(
                moves, corridor_distances(walls, pacman)))
        elif overlapping and len(moves) > 1:
            move = choice(free_moves(moves, occupied))
        elif self.mode == SCATTER:
            best = closest_move(moves, target)
            move = best if best is not None else moves[0]
        else:
            best = cheapest_move(moves, corridor_distances(walls, target))
            move = best if best is not None else moves[0]

        self.direction, self.cell = move

    def draw(self, window: pygame.Surface, now: int,
             frightened_ms: int) -> None:
        """Draw the ghost. An eaten ghost is drawn faded.

        Args:
            window: The pygame surface to draw on.
            now: Current tick time, in milliseconds.
            frightened_ms: How long frightened mode lasts, used to flash
                the ghost when it is about to end.
        """

        image = f"{self.name}_{DIRECTION_NAMES[self.direction]}"
        if self.mode == DEAD:
            if image not in _faded_images:
                faded = GAME_IMAGES[image].copy()
                faded.set_alpha(EYES_ALPHA)
                _faded_images[image] = faded
            window.blit(_faded_images[image], self.position)
            return
        if self.mode == FRIGHTENED:
            flashing = is_flashing(now, self.frightened_since, frightened_ms)
            if not flashing or (now // FLASH_MS) % 2 == 0:
                image = "scared"
        window.blit(GAME_IMAGES[image], self.position)

    def check_collision(self, pacman_point: tuple[int, int], width: int,
                        height: int) -> bool:
        """Check whether the ghost and Pac-Man are in the same cell.

        Args:
            pacman_point: Pac-Man's position in pixels, as (x, y).
            width: Horizontal pixel offset of the maze's top-left corner.
            height: Vertical pixel offset of the maze's top-left corner.

        Returns:
            True if they share a cell, False otherwise.
        """

        point_1 = Ghost.get_indices(self.position, width, height)
        point_2 = Ghost.get_indices(pacman_point, width, height)

        return point_1 == point_2

    @staticmethod
    def get_indices(point: tuple[int, int], width: int,
                    height: int) -> tuple[int, int]:
        """Convert a pixel position to a maze cell.

        Args:
            point: Position in pixels, as (x, y).
            width: Horizontal pixel offset of the maze's top-left corner.
            height: Vertical pixel offset of the maze's top-left corner.

        Returns:
            The cell containing the point, as (column, row).
        """

        row = (point[1] - height) // CELL_SIZE
        column = (point[0] - width) // CELL_SIZE

        return (column, row)
