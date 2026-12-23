Feature: Top 10 highscores
  The system shall maintain only the top 10 highest scores.

  Scenario Outline: The highscore table never holds more than 10 scores
    Given <stored> players have different scores
    When the highscore table is updated
    Then the table holds the <kept> highest scores
    And the scores are listed from highest to lowest

    Examples:
      | stored | kept |
      | 0      | 0    |
      | 3      | 3    |
      | 10     | 10   |
      | 15     | 10   |

  Scenario: Two players tie for the last place
    Given 9 players have more than 50 points
    And "Early" is stored with 50 points
    And "Late" is stored after "Early" with 50 points
    When the highscore table is updated
    Then "Early" is in 10th place
    And "Late" is not in the table
