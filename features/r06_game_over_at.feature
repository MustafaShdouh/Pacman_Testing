Feature: Game over at zero lives
  The system shall end the game when the player's remaining lives reach zero.

  Scenario: The player loses the last life
    Given the player has 1 life left
    When the player loses a life
    Then the game is over

  Scenario Outline: The player still has lives left
    Given the player has <lives> lives left
    When the player loses a life
    Then the game continues with <remaining> lives

    Examples:
      | lives | remaining |
      | 2     | 1         |
      | 4     | 3         |
