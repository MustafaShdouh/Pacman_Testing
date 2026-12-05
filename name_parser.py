from pydantic import (BaseModel, Field,  model_validator,
                      ValidationError, ConfigDict)
import pygame
from assets import MENU_IMAGES, GAME_IMAGES, FONT
from game import get_score
from json import load, dump, JSONDecodeError


class Name(BaseModel):
    """Pydantic model that validates a player's name for the highscores.

    Validation runs on every assignment, so the name is re-checked each
    time it is modified.

    Attributes:
        player_name: The player's name, at most 10 characters. Only
            letters, digits and spaces are allowed, and it can't be empty.
    """

    model_config = ConfigDict(validate_assignment=True)
    player_name: str = Field(max_length=10)

    @model_validator(mode='after')
    def validate_name(self) -> 'Name':
        """Check that the name has only allowed characters and isn't empty.

        Returns:
            The validated model instance.

        Raises:
            ValueError: If the name contains a character that is not
                alphanumeric or a space, or if the name is empty.
        """

        for char in self.player_name:
            if not char.isspace() and not char.isalnum():
                raise ValueError(f"String can't have '{char}' in it")
        if not self.player_name:
            raise ValueError("String can't be empty")
        return self


def save_score(player: Name) -> None:
    """Save the player's score to highscores.json.

    Loads the existing scores, sets the entry for the player's name
    (stripped of surrounding spaces) to the current score from
    `get_score`, and writes the file back. An existing entry with the
    same name is overwritten. If the file is missing or contains
    invalid JSON, a message is printed and nothing is saved.

    Args:
        player: The validated player whose name is used as the key.
    """

    try:

        with open('highscores.json', 'r') as file:
            data = load(file)

        data[player.player_name.strip()] = get_score()
        with open('highscores.json', 'w') as file:
            dump(data, file, indent=4)

    except FileNotFoundError:
        print('highscores.json file doesn\'t exist. Make sure to have one.')
    except JSONDecodeError:
        print('Wrong JSON format in highscores.json. Make sure to fix it.')


def input_name(window: pygame.Surface, points: dict[str, int],
               win_loss: str) -> bool:
    """Show the name entry screen and save the score once a name is confirmed.

    Runs a loop that reads typed text and backspace, validates the name
    live, and shows the error message under the input box if it is
    invalid. Pressing Enter saves the score, but only if the current
    name is valid.

    Args:
        window: The pygame surface to draw on.
        points: Window dimensions, with "width" and "height" keys, used
            to position the input box.
        win_loss: Text shown in the prompt after "You", e.g. "won" or
            "lost".

    Returns:
        True when the screen is closed, whether by saving the score or
        by closing the window.
    """

    valid = False
    clock = pygame.time.Clock()
    player = Name(player_name=' ')

    try:
        player.player_name = player.player_name[:-1]
    except Exception:
        error_msg = "String can't be empty"

    point = (points['width'] // 2 - 550, points['height'] // 2 - 200)
    font = pygame.font.Font(FONT, 80)
    text_font = pygame.font.Font(FONT, 42)
    error_font = pygame.font.Font(FONT, 15)
    name_input = text_font.render(f"   You {win_loss}\nEnter Your Name",
                                  True, (183, 215, 194))
    score_txt = text_font.render(f"Score: {get_score()}", True,
                                 (183, 215, 194))
    skip_input = text_font.render('Press ESC to skip', True, (95, 215, 215))

    pygame.key.start_text_input()
    running = True
    while running:

        window.blit(GAME_IMAGES["blur"])
        window.blit(MENU_IMAGES["input_img"], point)
        window.blit(name_input, (point[0] + 250, point[1] - 100))
        window.blit(score_txt, (point[0] + 350, point[1] - 150))
        window.blit(skip_input, (point[0] + 700, point[1] + 650))

        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.TEXTINPUT:

                try:
                    player.player_name = player.player_name + event.text
                    error_msg = ''
                except ValidationError as error:
                    error_msg = (error.errors()[0]["msg"]
                                 .replace("Value error, ", ""))
                    valid = False
                else:
                    valid = True

            if event.type == pygame.KEYDOWN:

                if event.key == pygame.K_BACKSPACE:
                    try:
                        player.player_name = player.player_name[:-1]
                        error_msg = ''

                    except ValidationError as error:
                        error_msg = (error.errors()[0]["msg"]
                                     .replace("Value error, ", ""))
                        valid = False
                    else:
                        error_msg = ''
                        valid = True

                elif event.key == pygame.K_RETURN:
                    if valid:
                        save_score(player)
                        return True
                elif event.key == pygame.K_ESCAPE:
                    return True

        if error_msg:
            error_text = error_font.render(error_msg, True, (255, 14, 14))

        name_text = font.render(player.player_name, True, (242, 221, 176))
        window.blit(name_text, (point[0] + 350 - len(player.player_name * 20),
                                point[1] + 120))
        if error_msg:
            window.blit(error_text, (point[0] + 250, point[1] + 220))
        pygame.display.update()

        clock.tick(60)

    return True
