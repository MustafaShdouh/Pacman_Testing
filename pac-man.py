import pygame
import sys
import os
from configuration import Configuration
from menu import create_menu, pause_game
from game import (FIRST_MAZE_SEED, FPS, MAX_FRAME_TIME,
                  GameState, create_maze, generate_pacgums, pacman_spawn,
                  update_game)
from assets import GAME_IMAGES
from time import time
from ghost import Ghost, GhostType
from name_parser import input_name
from rules import (MAX_LEVEL, advance_level, get_config_path,
                   has_enough_levels, is_game_over, is_victory)


def hold_screen(clock: pygame.time.Clock, milliseconds: int) -> None:
    """Keep the current frame on screen for a while.

    Used for the short pauses after losing a life, finishing a level or
    ending the game. The window keeps handling system events while it
    waits, so it never shows as "not responding", and the key presses
    made during the pause are thrown away afterwards so they don't
    carry over into the game.

    Args:
        clock: The main loop's clock, ticked at `FPS` while waiting.
        milliseconds: How long to wait.
    """

    end = pygame.time.get_ticks() + milliseconds
    while pygame.time.get_ticks() < end:
        pygame.event.pump()
        clock.tick(FPS)
    pygame.event.clear((pygame.KEYDOWN, pygame.KEYUP))


def run_game(keys: dict[str, int], state: str, game: GameState) -> None:
    """Run the main game loop.

    Cycles through the states — main menu, game, pause, collision,
    next level, and name input — calling the matching function each
    frame and updating state, position and timers from what it
    returns. The loop is capped at `FPS` frames per second. Pac-Man
    moves by the time passed since the last frame and the ghosts by a
    fixed number of pixels per frame. When the run ends with a name to
    input, shows the name input screen and then goes back to the main
    menu in the same window. Returns once the player quits, from the
    main menu's Quit option or by closing the window at any point, and
    closes pygame on the way out.

    Args:
        keys: Game settings (lives, points, seed, level_max_time).
            `keys['lives']` is updated in place as lives are lost or
            reset.
        state: Initial state. Immediately overwritten with "main",
            so the value passed in has no effect.
        game: State kept across frames and levels (score, direction,
            timers, invincibility). Updated in place by `update_game`.
    """

    pygame.init()
    window = pygame.display.set_mode((1920, 1080), pygame.RESIZABLE)
    pygame.display.set_caption("Pacman")

    clock = pygame.time.Clock()
    points: dict[str, int] = dict()

    # One pass of this loop is one visit to the main menu and the game
    # started from it. Going back to the menu after the name screen
    # starts the next pass in the same window, so the window is only
    # created once and quitting anywhere ends the program for good.
    while True:
        running = True
        state = "main"
        idx = 0
        elapsed = 1 / FPS
        maze, _ = create_maze(FIRST_MAZE_SEED)
        start_time = 0.0
        total_paused_time = 0
        pause_start = 0.0
        converted = False
        lives = keys["lives"]
        game_end = False
        level = 1
        ghosts: list[Ghost] = []
        cheat = False
        win_loss = 'Lost'

        while running:
            if state == "pause":
                pause_ticks = pygame.time.get_ticks()
                state, running, idx, paused_time = pause_game(
                    window, running, idx, points, pause_start, game.score)
                total_paused_time += paused_time
                # Frightened and eaten ghost timers don't run while paused.
                paused_ms = pygame.time.get_ticks() - pause_ticks
                for ghost in ghosts:
                    ghost.shift_timers(paused_ms)
            elif state in ['collision', 'next level']:

                if state == 'collision':
                    # Losing a life restarts the level timer. The 2 s added
                    # cover the pause before play resumes.
                    start_time = time() + 2
                    total_paused_time = 0

                game.place_pacman(pacman_spawn(maze, points))

                if is_game_over(keys["lives"]):

                    state = "input"
                    keys["lives"] = lives
                    converted = False
                    game_end = True

                if converted:
                    hold_screen(clock, 2000)
                    if state == 'collision':
                        state = 'game'
                    else:
                        state == 'next level'
                    converted = False

            if state == "next level":

                if not is_victory(level, MAX_LEVEL):
                    maze, _ = create_maze(0)
                    level, game.score, keys["lives"] = advance_level(
                        level, game.score, keys["lives"])
                    state = "game"
                    game.place_pacman(pacman_spawn(maze, points))
                    pacgums = generate_pacgums(maze, points)
                    game.level_pacgums = pacgums['total_pacgums']
                    total_paused_time = 0
                    start_time = time()
                    converted = False
                else:
                    state = "input"
                    win_loss = "Won"
            if state == "input":

                hold_screen(clock, 2000)
                game_end = False

                running = False

            elif state != "game" and state != "pause":
                if game_end:
                    hold_screen(clock, 2000)
                    game_end = False

                running, state, idx, start_time, points, \
                    cheat = create_menu(window, state, idx, points)

                # Put them here so points is initialized
                Ghost.maze_points = points
                ghosts = [Ghost(GhostType.INKY), Ghost(GhostType.CLYDE),
                          Ghost(GhostType.BLINKY), Ghost(GhostType.PINKY)]

                game.place_pacman(pacman_spawn(maze, points))
                pacgums = generate_pacgums(maze, points)
                game.level_pacgums = pacgums['total_pacgums']
                total_paused_time = 0
                game.score = 0
                keys['lives'] = lives
                level = 1
                converted = False
            if state == "game":
                window.blit(GAME_IMAGES['bg'], (0, 0))
                running, state, pause_start, \
                    converted = update_game(window, maze, elapsed, pacgums,
                                            keys, start_time, points,
                                            total_paused_time, converted,
                                            game, level, ghosts, cheat)

            elapsed = min(clock.tick(FPS) / 1000, MAX_FRAME_TIME)

        if state != 'input':
            break

        # The run ended with a score: ask for a name, then go back to the
        # main menu in the same window. Closing the window here quits.
        keys["lives"] = lives
        if not input_name(window, points, win_loss, game.score):
            break

    pygame.quit()


def main() -> None:
    """Entry point: find the config file and start the game.

    When running as a frozen executable, looks for JSON files next to
    the executable: expects exactly one besides highscores.json and
    uses it as the config. highscores.json must also be present.
    Prints an error and returns if either check fails.

    When running as a script, expects the config file's path as the
    only command-line argument (usage:
    `python3 pac-man.py [config.json]`). Prints a usage message and
    returns if it's missing.
    """

    config_path = ''

    if getattr(sys, "frozen", False):

        import glob

        path = os.path.dirname(sys.executable)
        print(path)
        json_files = glob.glob(f'{path}/*.json')

        if f'{path}/highscores.json' in json_files:
            json_files.remove(f'{path}/highscores.json')

        else:
            print('highscores.json file doesn\'t exist.\n'
                  'Make sure to have one.')
            return

        if len(json_files) == 1:
            config_path = json_files[0]

        elif not len(json_files):
            print('Config file doesn\'t exist.\n'
                  'Make sure to have one.')
            return

        else:
            print('More than two json files detected.\nMake sure'
                  ' to only have \'highscores.json\' and your config file.')
            return

    else:

        arg_path = get_config_path(sys.argv[1:])
        if arg_path is None:
            print("Usage: $> python3 pac-man.py [config.json]")
            return
        config_path = arg_path

    if not has_enough_levels(MAX_LEVEL):
        print('The game needs at least 10 levels.')
        return

    Configuration.load_config(config_path)
    run_game(Configuration.specs, "main", GameState())


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nProgram terminated.')
