"""Random maze generation and shortest path search for the game.

Adapted from the MIT-licensed `mazegenerator` 2.1.0 package that the
game used before. The algorithm is the same (depth-first carving, then
an optional braiding pass that removes dead ends, then a breadth-first
shortest path search), but no logo or pattern is stamped into the middle
of the maze: every cell is a normal, reachable corridor cell.

Each cell is a 4-bit wall mask: 1 north, 2 east, 4 south, 8 west, where
a set bit is a wall. 15 means a fully closed cell.
"""
import random
from collections import deque
from typing import Iterator

# (dx, dy, wall bit on this cell, wall bit on the neighbour)
Neighbor = tuple[int, int, int, int]


class MazeGenerator:
    """Generate a maze and find the shortest path between two cells.

    Ghosts reuse one instance for pathfinding: they set `_entryx`,
    `_entryy`, `_exitx` and `_exity`, call `_find_short_path()`, then
    read `shortest_path`.
    """

    def __init__(self, size: tuple[int, int] = (15, 15),
                 perfect: bool = False,
                 entry_cell: tuple[int, int] = (0, 0),
                 exit_cell: tuple[int, int] = (-1, -1),
                 seed: int = 0) -> None:
        """Create and generate a maze.

        Args:
            size: Maze size, as (columns, rows).
            perfect: If True, keep the maze a perfect maze (a single path
                between any two cells). If False, add loops and remove
                dead ends, which suits Pac-Man.
            entry_cell: Start cell for `shortest_path`, as (column, row).
                Out of range values fall back to (0, 0).
            exit_cell: End cell for `shortest_path`, as (column, row).
                Out of range values fall back to the bottom-right cell.
            seed: Random seed. 0 or less means a different maze each time.
        """

        self._width = size[0]
        self._height = size[1]
        self._perfect = perfect
        self._seed = seed
        self._entryx = (entry_cell[0]
                        if 0 <= entry_cell[0] < self._width else 0)
        self._entryy = (entry_cell[1]
                        if 0 <= entry_cell[1] < self._height else 0)
        self._exitx = (exit_cell[0] if 0 <= exit_cell[0] < self._width
                       else self._width - 1)
        self._exity = (exit_cell[1] if 0 <= exit_cell[1] < self._height
                       else self._height - 1)
        self._maze: list[list[int]] = []
        self._path: list[list[int]] = []
        self._shortest_path = ''
        self.generate(self._seed)

    @property
    def maze(self) -> list[list[int]]:
        """The maze cells: one list of wall masks per row."""

        return self._maze

    @property
    def shortest_path(self) -> str:
        """The last path found, as a string of 'N', 'E', 'S' and 'W'.

        Empty if the entry is the exit or no path was found.
        """

        return self._shortest_path

    def generate(self, seed: int = 0) -> None:
        """Generate a new maze into `maze`.

        Args:
            seed: Random seed. 0 or less means a different maze each time.
        """

        if seed > 0:
            random.seed(seed)
        else:
            random.seed()
        self._seed = seed
        self._create_empty_maze()
        self._generate_maze(self._entryx, self._entryy, 0)
        if self._perfect is False:
            self._braid()
        self._find_short_path()

    def _braid(self) -> None:
        """Remove every dead end by opening one extra wall in it.

        A chased player is then never trapped. The outer border is kept.
        Opening a wall only adds openings to both cells, so a single pass
        cannot create a new dead end.
        """

        directions = [(0, -1, 1, 4), (1, 0, 2, 8),
                      (0, 1, 4, 1), (-1, 0, 8, 2)]
        for y in range(self._height):
            for x in range(self._width):
                if self._maze[y][x] == 15:
                    continue
                while bin(self._maze[y][x] & 0xF).count('1') >= 3:
                    options = []
                    for dx, dy, code, opp in directions:
                        nx, ny = x + dx, y + dy
                        if (0 <= nx < self._width and 0 <= ny < self._height
                                and (self._maze[y][x] & code)
                                and self._maze[ny][nx] != 15):
                            options.append((nx, ny, code, opp))
                    if not options:
                        break
                    nx, ny, code, opp = random.choice(options)
                    self._maze[y][x] &= ~code
                    self._maze[ny][nx] &= ~opp

    def _create_empty_maze(self) -> None:
        """Fill the grid with open cells surrounded by the outer wall."""

        self._maze = [[8] + [0] * (self._width - 2) + [2]
                      for _ in range(self._height - 2)]
        self._maze.insert(0, [9] + [1] * (self._width - 2) + [3])
        self._maze.append([12] + [4] * (self._width - 2) + [6])
        self._path = [[0] * self._width for _ in range(self._height)]

    def _is_available(self, x: int, y: int) -> bool:
        """Return whether a cell is inside the grid and not carved yet."""

        return (0 <= y < self._height and 0 <= x < self._width
                and self._path[y][x] == 0)

    def _get_neighbors(self, x: int, y: int) -> Iterator[Neighbor]:
        """Yield the uncarved neighbours of a cell, in random order.

        For a non-perfect maze, an already carved neighbour sometimes
        gets the wall between them removed, which adds loops.
        """

        directions = [(1, 0, 2, 8), (-1, 0, 8, 2), (0, 1, 4, 1), (0, -1, 1, 4)]
        random.shuffle(directions)
        for dw, dh, code, opp_code in directions:
            nx, ny = x + dw, y + dh
            if self._is_available(nx, ny):
                yield nx, ny, code, opp_code
            elif (self._perfect is False and random.randint(0, 5) == 0
                  and 0 <= ny < self._height and 0 <= nx < self._width
                  and self._maze[ny][nx] != 15
                  and (self._maze[y][x] & (~code)) != 0
                  and (self._maze[ny][nx] & (~opp_code)) != 0):
                self._maze[y][x] = self._maze[y][x] & (~code)
                self._maze[ny][nx] = self._maze[ny][nx] & (~opp_code)

    def _enter(self, x: int, y: int,
               from_code: int) -> tuple[int, int, int, Iterator[Neighbor]]:
        """Mark a cell as carved and return its stack frame."""

        self._path[y][x] = 1
        non_mutable = self._maze[y][x]
        self._maze[y][x] = 15 & ~from_code
        return x, y, non_mutable, self._get_neighbors(x, y)

    def _generate_maze(self, x: int, y: int, from_code: int) -> None:
        """Carve the maze with an iterative depth-first search."""

        stack = [self._enter(x, y, from_code)]
        while stack:
            cx, cy, non_mutable, neighbors = stack[-1]
            advanced = False
            for nx, ny, code, opp_code in neighbors:
                if code & non_mutable:
                    continue
                self._maze[cy][cx] = self._maze[cy][cx] & (~code)
                stack.append(self._enter(nx, ny, opp_code))
                advanced = True
                break
            if not advanced:
                stack.pop()

    def _find_short_path(self) -> None:
        """Store the shortest entry to exit path in `shortest_path`."""

        moves = [(0, -1, 1, 'N'), (1, 0, 2, 'E'),
                 (0, 1, 4, 'S'), (-1, 0, 8, 'W')]
        start = (self._entryx, self._entryy)
        goal = (self._exitx, self._exity)
        prev: dict[tuple[int, int], tuple[tuple[int, int], str] | None] = {
            start: None}
        queue = deque([start])
        while queue:
            x, y = queue.popleft()
            if (x, y) == goal:
                break
            for dx, dy, code, letter in moves:
                nx, ny = x + dx, y + dy
                if (0 <= nx < self._width and 0 <= ny < self._height
                        and (self._maze[y][x] & code) == 0
                        and (nx, ny) not in prev):
                    prev[(nx, ny)] = ((x, y), letter)
                    queue.append((nx, ny))
        if goal not in prev:
            self._shortest_path = ''
            print("MazeGenerator error: no path found.")
            return
        letters = []
        cur = goal
        step = prev[cur]
        while step is not None:
            cur, letter = step
            letters.append(letter)
            step = prev[cur]
        self._shortest_path = ''.join(reversed(letters))
