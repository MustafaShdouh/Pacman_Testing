*This activity has been created as part of the 42 curriculum by naldibis, labdalla.*

# 42-Pacman

## Description

42-Pacman is a full recreation of the classic Pac-Man arcade game, built from
scratch in Python with `pygame-ce`. The player moves Pac-Man through a maze,
eating pac-gums and super pac-gums while avoiding four ghosts (Inky, Clyde,
Blinky, Pinky), each with its own chase behavior. Eating a super pac-gum
temporarily lets Pac-Man eat the ghosts instead. The game features 10
increasingly difficult levels, a lives/score system, a persistent highscore
table, a main menu with a controls screen, a pause menu, and an optional
cheat mode for debugging and demoing gameplay mechanics.

## Instructions

### Requirements
- Python 3
- `make`
- A Unix-like environment (Linux / macOS)

### Compilation & Installation
The project ships with a `Makefile` that creates a virtual environment and
installs every dependency, including a locally vendored `mazegenerator`
wheel:

```sh
make install
```

This installs `pygame-ce`, `commentjson`, `flake8`, `mypy`, `pydantic`, and
`mazegenerator` into `./venv`.

### Running the game

```sh
make run
```

(equivalent to `./venv/bin/python3 pac-man.py config.json`)

Other useful targets:

```sh
make debug   # run under pdb
make lint    # flake8 + mypy checks
make clean   # remove venv, caches and __pycache__
```

### Controls
- `W` / `A` / `S` / `D` or Arrow Keys — move Pac-Man
- `P` / `Esc` — pause the game
- `Tab` / `Up` / `Down`, `Space` / `Enter` — navigate and select menu items
- In cheat mode: `K` toggle invincibility, `N` skip level, `H` add a life

## Resources
- [pygame tutorial](https://www.youtube.com/playlist?list=PLzMcBGfZo4-lp3jAExUCewBfMx3UZFkh5)
- [Pac-Man arcade game — original rules and ghost behavior](https://en.wikipedia.org/wiki/Pac-Man)
- [Pydantic documentation](https://docs.pydantic.dev/) — used for validating player name input
- [commentjson](https://pypi.org/project/commentjson/) — used for the JSON-with-comments config loader

**AI usage:** AI was used to generate maze images, ghosts,
menu and pause images, help with docstrings and to draft/structure this
README's sections from the project's existing source code.

## Configuration

Gameplay is tuned through `config.json`, parsed with `commentjson` so
comments can be added if needed. Any key omitted or invalid falls back to a
safe hardcoded default in `Configuration.specs`:

| Key                       | Default | Meaning                                   |
|---------------------------|---------|--------------------------------------------|
| `lives`                   | 3       | Number of lives Pac-Man starts a run with  |
| `points_per_pacgum`       | 10      | Score gained per regular pac-gum           |
| `points_per_super_pacgum` | 50      | Score gained per super pac-gum             |
| `points_per_ghost`        | 200     | Score gained for eating a scared ghost     |
| `level_max_time`          | 90      | Seconds allowed to clear a level           |

If `config.json` is missing or malformed, the game prints a warning and
silently continues with the defaults above instead of crashing.

## Highscore

Scores are stored in `highscores.json` as a simple `{"name": score}` map.
When a run ends (win or loss) with a score greater than 0, the player is
prompted to enter a name (validated with a `pydantic` model — alphanumeric
characters and spaces only, max 10 characters) and the score is written to
the file. On the main menu, `display_highscores` re-reads the file, filters
out any invalid/oversized names, sorts entries by score descending, and
renders the top 10 on the scoreboard. We chose a flat JSON file (rather than
a database) because scores only need to persist locally between runs and a
human-readable file makes it trivial to inspect or reset.

## Maze Generation

Each level's maze is produced by the assigned `mazegenerator` package:

```python
maze = MazeGenerator((28, 14), False, (0, 0), (-1, -1), seed)
cells = maze.maze
```

- A `28x14` grid is requested, matching the classic Pac-Man playfield size.
- The first maze uses the `seed` from the configuration (`42` by default) so
  the initial layout is reproducible; every subsequent level is generated
  with seed `0` so the maze changes as the player progresses.
- Each cell returned by the generator is an integer bitmask (0–15) whose
  bits encode which of the 4 walls (N/E/S/W) are open; `get_available_cells`
  decodes this into a per-cell list of `[N, E, S, W]` booleans used for both
  player movement and ghost pathfinding.
- Ghosts reuse the same `MazeGenerator` instance: they set an entry/exit
  cell on it and call `_find_short_path()` to get a shortest path to chase
  (or, when Pac-Man is powered up, to flee from) the player.

## Implementation

The game runs as a single state machine driven from `pac-man.py::run_game`,
looping over states: `main` → `controls`/`cheat` → `game` → `pause` →
`collision` → `next level` → `input` (name entry) → back to `main`. Each
frame, the current state decides whether to render the menu, advance
gameplay, or handle scoring/pausing, and `pygame.display.update()` is called
once per iteration.

During `game` state, `game.py::movement()` is the core loop: it reads
keyboard input, moves Pac-Man on a 48px grid, consumes pac-gums/super
pac-gums, checks ghost collisions, updates the HUD (score, level, timer,
lives), and progresses the level once all pac-gums are eaten or ends the run
once lives reach 0. Ghosts move on a fixed timer (`MOVE_GHOST` custom pygame
event, fired every 160ms) and independently recompute their path with
`update_path()` based on per-ghost chase intervals, so each ghost feels like
it reacts at a different pace.

## General Software Architecture

| Module              | Responsibility                                                        |
|----------------------|------------------------------------------------------------------------|
| `pac-man.py`         | Entry point; owns the main game-state loop and top-level state machine |
| `configuration.py`   | Loads/validates `config.json` into a `Configuration` class             |
| `game.py`            | Maze rendering, pac-gum logic, scoring, Pac-Man movement, HUD, cheat mode |
| `ghost.py`           | `Ghost` class and `GhostType` enum: positioning, pathfinding, collision, respawn |
| `menu.py`            | Main menu, controls screen, pause menu, highscore display              |
| `name_parser.py`     | `Name` pydantic model for validated player-name input and highscore saving |
| `assets/assets_loader.py` | Loads and exposes all sprite/menu/background images as `MENU_IMAGES`/`GAME_IMAGES` dicts |
| `config.json` / `highscores.json` | Runtime configuration and persisted scores |

Modules communicate mainly through plain function calls and shared
dictionaries (`points`, `pacgums`, `keys`) rather than a shared game-object
model, keeping `pac-man.py` as the single orchestrator while `game.py` and
`ghost.py` each own one clear concern (player-side logic vs. ghost-side
logic).

## Project Management

This project was built by a two-person team (naldibis, labdalla) using Git
for version control, with iterative commits addressing one feature or fix
at a time (menu, cheat mode, ghost pathing, input validation, scoring, then
linting/type-checking passes with `flake8` and `mypy` at the end).

To check project progression timeline [Click Here](project_managment/)