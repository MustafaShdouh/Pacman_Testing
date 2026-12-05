import pygame
from assets import MENU_IMAGES
from json import load, JSONDecodeError
from time import time
from typing import Any
from game import count_time, get_score


def create_menu(window: pygame.Surface, state: str,
                selected_idx: int, points: dict[str, int]) -> (
                    tuple[bool, str, int, float, Any, bool]):
    """Handle input and draw one frame of the main menu.

    Processes window events (quit, resize, key presses), moves the
    selection with Tab/Up/Down/W/S, and activates it with Space/Enter.
    The options are Start, Controls, Cheat (starts the game in cheat
    mode) and Quit. Draws the menu, the highscores and, when in the
    controls state, the controls window. Meant to be called once per frame.

    Args:
        window: The pygame surface to draw on.
        state: Current screen state, e.g. "main", "controls" or "game".
        selected_idx: Index of the highlighted option (0 to 3).
        points: Window dimensions, with "width" and "height" keys.

    Returns:
        A tuple of (running, state, selected_idx, start_time, points,
        cheat). `running` is False when the player quits. `start_time`
        is the time the game was started, or 0.0 if it wasn't. `points`
        holds the new dimensions if the window was resized, rounded down
        to multiples of 48. `cheat` is True if cheat mode was chosen.
    """

    start_time = 0.0
    running = True
    cheat = False

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.VIDEORESIZE:
            points = {"width": event.w - event.w % 48,
                      "height": event.h - event.h % 48}
            window = pygame.display.set_mode((points["width"],
                                              points['height']))

        if event.type == pygame.KEYDOWN:

            if state == "main":

                if event.key in (pygame.K_TAB, pygame.K_DOWN, pygame.K_s):
                    selected_idx = (selected_idx + 1) % 4
                elif event.key in (pygame.K_UP, pygame.K_w):
                    selected_idx = (selected_idx - 1) % 4

                if event.key in (pygame.K_SPACE, pygame.K_RETURN):

                    if selected_idx == 0:
                        state = "game"
                        start_time = time()
                    elif selected_idx == 1:
                        state = "controls"
                    elif selected_idx == 2:
                        state = "game"
                        start_time = time()
                        cheat = True
                    elif selected_idx == 3:
                        running = False

            elif state == "controls":
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    state = "main"

    if state != "game":
        window.blit(MENU_IMAGES['background'], (0, 0))

        if selected_idx == 0:
            window.blit(MENU_IMAGES['selected_start_img'], (50, 300))
        else:
            window.blit(MENU_IMAGES['start_img'], (50, 300))

        if selected_idx == 1:
            window.blit(MENU_IMAGES['selected_controls_img'], (50, 420))
        else:
            window.blit(MENU_IMAGES['controls_img'], (50, 420))

        if selected_idx == 2:
            window.blit(MENU_IMAGES['selected_cheat_img'], (50, 540))
        else:
            window.blit(MENU_IMAGES['cheat_img'], (50, 540))

        if selected_idx == 3:
            window.blit(MENU_IMAGES['selected_quit_img'], (50, 660))
        else:
            window.blit(MENU_IMAGES['quit_img'], (50, 660))

        window.blit(MENU_IMAGES['scoreboard_img'], (1500, 225))
        window.blit(MENU_IMAGES['border_img'], (1500, 310))

        display_highscores(window)

    if state == "controls":
        window.blit(MENU_IMAGES['controls_window'], (481, 340))
    pygame.display.update()

    return running, state, selected_idx, start_time, points, cheat


def display_highscores(window: pygame.Surface) -> None:
    """Draw the top 10 highscores on the scoreboard.

    Reads highscores.json and skips any entry whose name is longer than
    10 characters or contains anything other than letters, digits and
    spaces. The remaining entries are sorted from highest to lowest
    score. If the file is missing or contains invalid JSON, a message is
    printed and no scores are shown.

    Args:
        window: The pygame surface to draw on.
    """

    highscores = dict()
    data = dict()

    try:
        with open('highscores.json', 'r') as file:
            data = load(file)
    except FileNotFoundError:
        print("highscores.json file doesn't exist. Make sure to have one.")
    except JSONDecodeError:
        print("Wrong JSON format in highscores.json. Make sure to fix it.")

    for key, value in data.items():

        if len(key) <= 10:

            valid = True
            for char in key:

                if not char.isspace() and not char.isalnum():
                    valid = False

            if valid:
                highscores[key] = value

    highscores = dict(sorted(highscores.items(),
                             key=lambda item: item[1], reverse=True))

    font = pygame.font.Font(None, 42)
    order = 1
    x, y = (1525, 300)

    for key, value in highscores.items():

        if order < 11:

            text = font.render(f"{order}. {key}:    {value}",
                               True, (128, 128, 128))
            y += 40
            order += 1
            window.blit(text, (x, y))


def pause_game(window: pygame.Surface, running: bool, idx: int,
               points: dict[str, int], start_time: float) -> \
        (tuple[str, bool, int, int]):
    """Handle input and draw one frame of the pause menu.

    Shows a Resume and a Menu option, selected with Tab/Up/Down/W/S and
    confirmed with Space/Enter. Choosing Resume goes back to the game.
    Choosing Menu goes to the name input screen if the player has a
    score, otherwise to the main menu. Meant to be called once per frame.

    Args:
        window: The pygame surface to draw on.
        running: Whether the game loop is running.
        idx: Index of the highlighted option (0 for Resume, 1 for Menu).
        points: Window dimensions, with "width" and "height" keys, used
            to center the pause window.
        start_time: Time used together with the current time to
            calculate how long the game was paused.

    Returns:
        A tuple of (state, running, idx, paused_time). `state` is
        "pause" while paused, "game" on resume, "input" or "main" when
        leaving to the menu. `running` is False if the window was
        closed. `paused_time` is the time spent paused when resuming,
        and 0 otherwise.
    """

    state = 'pause'
    center = (points['width'] // 2 - 400, points['height'] // 2 - 250)
    window.blit(MENU_IMAGES['pause_img'], center)
    paused_time = 0

    for event in pygame.event.get():

        if event.type == pygame.KEYDOWN:

            if event.key in (pygame.K_TAB, pygame.K_DOWN, pygame.K_s):
                idx = (idx + 1) % 2
            elif event.key in (pygame.K_UP, pygame.K_w):
                idx = (idx - 1) % 2

            if event.key in (pygame.K_SPACE, pygame.K_RETURN):

                if idx == 0:
                    state = 'game'
                    paused_time = count_time(start_time, time())
                elif idx == 1:
                    if get_score():
                        state = 'input'
                    else:
                        state = "main"

        elif event.type == pygame.QUIT:
            running = False

    if state == 'pause':

        if idx == 0:
            window.blit(MENU_IMAGES["selected_resume_img"],
                        (center[0] + 100, center[1] + 200))
        else:
            window.blit(MENU_IMAGES["resume_img"],
                        (center[0] + 100, center[1] + 200))

        if idx == 1:
            window.blit(MENU_IMAGES["selected_menu_img"],
                        (center[0] + 100, center[1] + 325))
        else:
            window.blit(MENU_IMAGES["menu_img"],
                        (center[0] + 100, center[1] + 325))

    pygame.display.update()

    return state, running, idx, paused_time
