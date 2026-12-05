import pygame
from mazegenerator import MazeGenerator
from assets import GAME_IMAGES
from enum import Enum
from random import randint

MOVE_GHOST = pygame.USEREVENT + 1


class GhostType(Enum):
    """Ghost names and their spawn cells.

    Each value is the (column, row) grid cell where the ghost starts.
    """

    INKY = (1, 0)
    CLYDE = (26, 0)
    BLINKY = (1, 13)
    PINKY = (26, 13)


class Ghost:
    """A ghost that chases Pac-Man through the maze.

    When Pac-Man eats a super pacgum, the ghost turns scared and runs to
    a random far away cell instead. The class attributes are shared by
    all ghosts and must be set before creating one.

    Attributes:
        maze_points: Window dimensions, with "width" and "height" keys,
            used to center the maze.
        maze_object: Maze generator used to compute shortest paths.
        ghost_speed: Pixels moved per step.
        type: Which ghost this is.
        name: Lowercase ghost name, used to pick its sprites.
        position: Current position in pixels, as (x, y).
        path: Steps to follow, as a string of 'N', 'E', 'S' and 'W'.
        path_index: Index of the next step to take in `path`.
        path_time: Tick time when `path` was last computed.
        step_count: Number of steps taken inside the current cell. It
            is 0 when the ghost is exactly on a cell.
        death_time: Tick time when the ghost was eaten, 0.0 if alive.
        is_dead: Whether the ghost is currently eaten.
        direction: Facing direction ("up", "down", "left" or "right"),
            used to pick the sprite.
    """

    maze_points: dict[str, int] = dict()
    maze_object: MazeGenerator
    ghost_speed: int = 8

    def __init__(self, type: GhostType, dead: bool) -> None:
        """Create a ghost on its spawn cell.

        Args:
            type: Which ghost to create. Decides its name and spawn cell.
            dead: If False, `death_time` starts at 0.0. If True, it is
                left unset until `eat_ghost` is called.
        """

        self.type: GhostType = type
        self.name: str = self.type.name.lower()
        self.position: tuple[int, int] = self.type.value
        self.path: str = ''
        self.path_index: int = 0
        self.path_time: float = 0.0
        self.step_count: int = 0
        self.death_time: float
        self.is_dead: bool = False
        self.direction: str = "down"
        self.convert_position()
        if not dead:
            self.death_time = 0.0

    def reset(self, dead: bool) -> None:
        """Send the ghost back to its spawn cell and clear its path.

        Args:
            dead: If False, `death_time` is also cleared. If True, the
                current `death_time` is kept.
        """

        self.position = self.type.value
        self.path = ''
        self.path_index = 0
        self.path_time = 0.0
        self.step_count = 0
        self.is_dead = False
        self.direction = "down"
        self.convert_position()
        if not dead:
            self.death_time = 0.0

    def convert_position(self) -> None:
        """Convert `position` from a (column, row) cell to (x, y) pixels.

        The maze is centered in the window using `maze_points`.
        """

        column, row = self.position[0], self.position[1]

        x = ((Ghost.maze_points['width'] - (28 * 48)) // 2) + column * 48
        y = ((Ghost.maze_points['height'] - (14 * 48)) // 2) + row * 48

        y -= y % 48  # So y becomes divisble by 48.

        self.position = (x, y)

    def walk_a_step(self, window: pygame.Surface,
                    step: str, is_super: bool) -> tuple[int, int]:
        """Move one step in a direction and draw the ghost there.

        Updates `direction` and draws the matching sprite, or the scared
        sprite if a super pacgum is active. `position` is not changed,
        so the caller has to store the returned value.

        Args:
            window: The pygame surface to draw on.
            step: Direction to move: 'N', 'E', 'S' or 'W'.
            is_super: Whether a super pacgum is active.

        Returns:
            The new (x, y) position in pixels.
        """

        speed = type(self).ghost_speed
        directions = {
            'N': 'up', 'E': 'right', 'S': 'down', 'W': 'left'
        }
        x, y = self.position

        if step == 'N':
            y -= speed
        elif step == 'E':
            x += speed
        elif step == 'S':
            y += speed
        elif step == 'W':
            x -= speed

        self.direction = directions[step]
        ghost_img = f"{self.name}_{self.direction}"

        if is_super:
            ghost_img = "scared"

        window.blit(GAME_IMAGES[f'{ghost_img}'], (x, y))
        return (x, y)

    def set_path(self, point: tuple[int, int],
                 is_super: bool, width: int, height: int) -> None:
        """Compute a new shortest path and store it in `path`.

        The target is Pac-Man's cell, or a random far away cell if a
        super pacgum is active. `path_index` is reset to 0.

        Args:
            point: Pac-Man's position in pixels, as (x, y).
            is_super: Whether a super pacgum is active.
            width: Horizontal pixel offset of the maze's top-left corner.
            height: Vertical pixel offset of the maze's top-left corner.
        """

        # Convert points from (x, y) in pixels to maze indices(column, row)
        entry = self.get_indices(self.position, width, height)
        exit = self.get_indices(point, width, height)
        maze_obj = self.__class__.maze_object

        maze_obj._entryx, maze_obj._entryy = entry[0], entry[1]

        # If super is activated, get a random point far away from pacman
        # otherwise just follow him
        if is_super:
            maze_obj._exitx, maze_obj._exity = self.get_scared_point(exit)
        else:
            maze_obj._exitx, maze_obj._exity = exit[0], exit[1]

        maze_obj._find_short_path()
        self.path = maze_obj.shortest_path
        self.path_index = 0  # Reset next path iteration

    def get_scared_point(self,
                         pacman_point: tuple[int, int]) -> tuple[int, int]:
        """Pick a random cell for the ghost to run to.

        The cell is at least 5 columns and 5 rows away from Pac-Man, is
        not part of the "42" pattern, and is not the ghost's own cell.

        Args:
            pacman_point: Pac-Man's cell, as (column, row).

        Returns:
            The chosen cell, as (column, row).
        """

        # Had to hardcode this :3
        is_42 = [(10, 4), (10, 5), (10, 6), (11, 6), (12, 6), (12, 7),
                 (12, 8), (15, 8), (16, 8), (14, 6), (15, 6), (16, 6),
                 (14, 7), (14, 8), (16, 4), (16, 5), (14, 4), (15, 4)]

        x = randint(0, 27)
        y = randint(0, 13)

        # Gets a point thats at least 5 rows/columns far from pacman
        # can't be a 42 cell and can't be the same ghost point
        while (x in range(pacman_point[0] - 5, pacman_point[0] + 5) or
               y in range(pacman_point[1] - 5, pacman_point[1] + 5) or
               (x, y) in is_42 or (x, y) == self.position):

            x = randint(0, 27)
            y = randint(0, 13)

        return x, y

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

        row = (point[1] - height) // 48
        column = (point[0] - width) // 48

        return (column, row)

    def can_respawn(self, milliseconds: int) -> bool:
        """Revive the ghost if it has been dead long enough.

        Args:
            milliseconds: Time the ghost has to stay dead.

        Returns:
            True if the ghost was revived by this call, False otherwise.
        """

        if self.death_time:
            if pygame.time.get_ticks() - self.death_time > milliseconds:

                self.death_time = 0.0
                self.is_dead = False
                return True

        return False

    def update_path(self, point: tuple[int, int], milliseconds: int,
                    is_super: bool, width: int, height: int) -> None:
        """Recompute the path when needed.

        Only runs while the ghost is exactly on a cell. A new path is
        computed if enough time passed since the last one, it is the
        first path, a super pacgum is active, or the current path ended.

        Args:
            point: Pac-Man's position in pixels, as (x, y).
            milliseconds: Time between path updates.
            is_super: Whether a super pacgum is active.
            width: Horizontal pixel offset of the maze's top-left corner.
            height: Vertical pixel offset of the maze's top-left corner.
        """

        if not self.step_count:  # Has to be in the middle of the cell
            # A ghost gets a new path if:
            # -enough time passed
            # -game just started
            # -pacman ate a super -> needs to run away
            # -it reached its destination
            if (pygame.time.get_ticks() - self.path_time > milliseconds
               or not self.path_time or is_super
               or len(self.path) == self.path_index):

                self.set_path(point, is_super, width, height)
                self.path_time = pygame.time.get_ticks()

    def follow_path(self, window: pygame.Surface, is_super: bool) -> None:
        """Move the ghost one step along its path and draw it.

        Does nothing if the ghost is dead or the path is finished. After
        enough steps to cover one full cell (48 // `ghost_speed`), it moves
        on to the next step in `path`.

        Args:
            window: The pygame surface to draw on.
            is_super: Whether a super pacgum is active.
        """

        max_count = 48 // Ghost.ghost_speed

        if not self.death_time:
            if self.path_index < len(self.path):

                step = self.path[self.path_index]
                self.position = self.walk_a_step(window, step, is_super)
                self.step_count += 1

                if self.step_count == max_count:
                    self.path_index += 1
                    self.step_count = 0

    def eat_ghost(self) -> None:
        """Mark the ghost as eaten and send it back to its spawn cell.

        Records the time of death, which `can_respawn` uses later.
        """

        self.death_time = pygame.time.get_ticks()
        self.reset(True)
        self.is_dead = True
