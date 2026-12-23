Feature: Non-negative integer scores
  The system shall accept only non-negative integer scores in the highscore system.

  Scenario Outline: A non-negative integer score is accepted
    Given a player finished a game with the score <score>
    When the highscore system checks the score
    Then the score is accepted

    Examples:
      | score |
      | 0     |
      | 500   |

  Scenario Outline: Any other value is rejected
    Given a highscore entry holds the value <value>
    When the highscore system checks the score
    Then the score is rejected

    Examples:
      | value | kind             |
      | -50   | negative integer |
      | 12.5  | decimal number   |
      | "100" | text             |
      | null  | missing value    |
      | true  | boolean          |
