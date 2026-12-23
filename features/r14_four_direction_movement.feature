Feature: Four-direction movement
  The system shall allow Pac-Man to move in four directions using arrow keys or WASD.

  The game turns each arrow or WASD key into a direction number: 0 up,
  1 right, 2 down, 3 left, and -1 for stopped. These scenarios start from
  the direction, because the key mapping is in game.py, not in the rules.

  Scenario Outline: Pac-Man moves one cell in the chosen direction
    Given Pac-Man is at column 5, row 5
    When Pac-Man moves <direction>
    Then Pac-Man is at column <column>, row <row>

    Examples:
      | direction | column | row |
      | up        | 5      | 4   |
      | right     | 6      | 5   |
      | down      | 5      | 6   |
      | left      | 4      | 5   |

  Scenario: Pac-Man stands still when he is stopped
    Given Pac-Man is stopped at column 5, row 5
    When the next step is taken
    Then Pac-Man is at column 5, row 5

  Scenario: Pac-Man turns into an open corridor
    Given Pac-Man is moving right
    And the cell above him is open
    When the player asks to go up
    Then Pac-Man is moving up

  Scenario Outline: Pac-Man keeps his direction when a turn is not possible
    Given Pac-Man is moving right
    And the way up is blocked by <obstacle>
    When the player asks to go up
    Then Pac-Man is moving right

    Examples:
      | obstacle             |
      | a wall               |
      | the edge of the maze |

  Scenario Outline: Only the opposite direction counts as a reversal
    Given Pac-Man is moving <current>
    When the player asks to go <requested>
    Then the request is <result>

    Examples:
      | current | requested | result         |
      | up      | down      | a reversal     |
      | right   | left      | a reversal     |
      | right   | up        | not a reversal |
      | right   | right     | not a reversal |
