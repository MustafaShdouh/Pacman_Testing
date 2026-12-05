# Pac-Man: Software Testing Project

A Pac-Man style maze game written in Python with `pygame-ce`, used as the
system under test for a university software testing course (SE430,
Fall 2026). The game logic that the requirements describe is kept in
small, pure functions in `rules.py`, so each requirement can be checked
with equivalence partitioning, boundary value analysis, and statement
and branch coverage.

The selected requirements (R01 to R20) are listed in
[`pacman_top_20_testing_requirements.md`](pacman_top_20_testing_requirements.md),
and the course brief is in `Project description.docx`.

## The game

The player guides Pac-Man through a 28 x 14 maze, eating pacgums while
four ghosts (Inky, Clyde, Blinky and Pinky) chase him.

- **Ghosts** take turns scattering to their corners and chasing, on a
  timed schedule per level. While chasing, Blinky goes straight for
  Pac-Man, Pinky aims 4 cells ahead of him, Inky closes a pincer with
  Blinky, and Clyde backs off when he gets close. Ghosts get faster on
  later levels, and Blinky speeds up when few pacgums are left.

- **Pacgums** give points. Pac-Man eats one when he is halfway into its
  cell. A level is complete when every pacgum is eaten.
- **Super pacgums** sit in the four corners. Eating one gives more points
  and frightens the ghosts: they slow down, turn around, run from
  Pac-Man and can be eaten. It lasts 6.5 seconds on level 1, a little
  less each level (never under 4), and the ghosts flash for the last 2.
  Eating a ghost freezes the game for half a second. An eaten ghost's
  eyes go back to its corner, and it comes back 3 seconds after getting
  there.
- **Lives:** touching a ghost that isn't frightened costs one life. The
  game ends at zero lives.
- **Time limit:** each level has a time limit (`level_max_time`). Running
  out of time costs one life, and the timer restarts after every lost
  life.
- **Levels:** there are 10 levels, each with a new random maze. Score and
  lives carry over to the next level, and finishing level 10 wins.
- **Highscores:** at the end of a game the player can enter a name of up
  to 10 letters, digits or spaces. The best 10 scores are kept in
  `highscores.json` and shown on the main menu.
- **Cheat mode** (from the main menu) adds keys to skip levels, add lives
  and toggle invincibility, and opens teleport gates in the middle of
  each maze edge. It's useful for demos and manual testing.

### Controls

| Key | Action |
|---|---|
| `W` `A` `S` `D` or arrow keys | Move. A turn pressed just before an intersection is remembered and taken there. |
| `P` or `Esc` | Pause |
| `Tab`, `Up`, `Down` | Move through menu options |
| `Space` or `Enter` | Select a menu option |
| `K`, `N`, `H` (cheat mode only) | Toggle invincibility, skip the level, add a life |

The game runs at 60 frames per second. Pac-Man and the ghosts move from
cell to cell on a timer driven by real time, so a dropped frame doesn't
slow them down.

## Setup

You need Python 3.12 or newer, `make`, and a Linux or macOS shell. On
Windows, use WSL.

```sh
make install    # creates ./venv and installs requirements.txt
```

`requirements.txt` lists the runtime packages: `pygame-ce` and `pydantic`.

## Running

```sh
make run        # same as ./venv/bin/python3 pac-man.py config.json
make debug      # run under pdb
```

The game takes exactly one argument, the path of a configuration file:

```json
{
  "lives": 3,
  "points_per_pacgum": 10,
  "points_per_super_pacgum": 50,
  "points_per_ghost": 200,
  "level_max_time": 150
}
```

Keys are case-insensitive. A missing, non-integer or non-positive value
falls back to the default above, and a missing or malformed file means
all defaults are used.

## Linting

```sh
make lint         # flake8 + mypy (typed function definitions required)
make lint-strict  # flake8 + mypy --strict
```

`make lint` must pass before a change is merged.

## Testing

`rules.py` is the unit under test. Every function in it:

- takes all of its inputs as parameters and returns its result,
- doesn't import pygame, read files, or use global state,
- doesn't call any other function in `rules.py`.

So a test only needs plain values, and the coverage of one function
depends only on the tests written for it. Each function's docstring
states its inputs, outputs and boundaries, which is the starting point
for the equivalence classes and BVA values.

| Requirement | Function(s) in `rules.py` (or module) |
|---|---|
| R01 command-line argument | `get_config_path` |
| R02 player name length | `validate_player_name` |
| R03 at least 10 levels | `has_enough_levels` |
| R04 non-negative scores | `is_valid_score` |
| R05 top 10 scores | `top_scores` |
| R06 game over at zero lives | `is_game_over` |
| R07 level complete | `is_level_complete` |
| R08 level time limit | `get_remaining_time`, `is_time_up` |
| R09, R10 pacgums and super pacgums | `consume_pacgum` |
| R11 stay inside the maze | `is_inside_maze` |
| R12 losing a life to a ghost | `ghost_collision_outcome` |
| R13 walls | `get_open_sides`, `auto_move` |
| R14 four-direction movement | `get_next_cell`, `turn`, `is_reverse`, `move` |
| R15, R16 next level and victory | `advance_level`, `is_victory` |
| R17 super pacgum duration | `is_super_active` |
| R18 ghost respawn delay | `is_respawn_due` |
| Ghost behaviour (not one of R01 to R20) | `ghost_base_speed`, `frightened_duration_ms`, `wave_schedule`, `advance_wave`, the `*_target` functions, `ghost_moves`, `corridor_distances`, `elroy_stage` and the rest of the Ghosts sections |
| R19 configuration defaults | `parse_config_text`, `resolve_config_value` (file handling in `configuration.py`) |
| R20 missing or broken highscores file | `highscores.load_highscores` |

Put tests in a `tests/` folder (for example `tests/test_rules.py`) and run
them from the repository root:

```sh
make test   # pytest with statement and branch coverage of rules.py
```

`make test` installs `pytest` and `pytest-cov`, then prints the coverage of
`rules.py` with the line numbers of any statement or branch that wasn't
run. Until the first test exists, pytest reports that no tests ran.

Notes for writing tests:

- Import from `rules` directly. Importing `game`, `ghost` or `menu` loads
  images through relative paths and needs pygame, so run from the repo
  root if you ever test those.
- Time-based rules take the current time as a parameter (`now`), so tests
  never need to wait or mock the clock.
- `consume_pacgum` updates the `pacgums` dict it is given. Build a new dict
  in each test.

## Project layout

| Path | What it holds |
|---|---|
| `pac-man.py` | Entry point and main loop: reads the config, runs the state machine (menu, game, pause, collision, next level, name input) at 60 FPS |
| `rules.py` | Pure game rules, one or two functions per requirement. This is what the tests target. |
| `game.py` | Drawing a level, reading the keyboard, and calling the rules each frame. `GameState` holds score, direction and timers. |
| `ghost.py` | `Ghost` class: home cells, modes (scatter, chase, frightened, eaten), movement and drawing |
| `maze_generator.py` | Random maze generation |
| `menu.py` | Main menu, controls screen, pause menu and the highscore board |
| `name_parser.py` | Name entry screen and saving a highscore |
| `highscores.py` | Reading and writing `highscores.json` |
| `configuration.py` | Loading `config.json` into `Configuration.specs` |
| `assets/` | Images and font, loaded by `assets/assets_loader.py` |
| `config.json`, `highscores.json` | Default configuration and saved scores |
| `pacman_top_20_testing_requirements.md` | The 20 requirements chosen for testing |
| `project_managment/` | Project timeline and progress charts |
| `build.sh` | Builds a standalone executable with PyInstaller |

## How it works

`pac-man.py` runs one loop that draws a frame for the current state and
then waits for the next 1/60 s tick. During a level, `game.update_game`
reads every keyboard event, moves Pac-Man and the ghosts by the time
passed since the last frame, eats a pacgum when Pac-Man is halfway into
its cell, checks whether he touches a ghost, and draws the HUD. Each decision (can Pac-Man turn here, did he lose a
life, is the level finished) is made by calling a function in `rules.py`.

Each maze cell is stored as a 4-bit wall mask: 1 is the north wall, 2
east, 4 south and 8 west, so 0 is an open cell and 15 a closed one. The
first level always uses the same seed (`FIRST_MAZE_SEED` in `game.py`);
later levels get a new random maze. Ghosts find their way by counting
the steps to their target along the corridors, a breadth-first search
on the same maze (`rules.corridor_distances`).

## Team

_Add the names of the team members here._
