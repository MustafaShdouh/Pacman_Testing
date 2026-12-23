Feature: Score for a regular pacgum
  The system shall increase the player's score when a regular pacgum is collected.

  Background:
    Given a regular pacgum is worth 10 points
    And the player has 120 points

  Scenario: Pac-Man collects a regular pacgum
    Given Pac-Man is on a cell with a regular pacgum
    When Pac-Man eats what is on the cell
    Then the player has 130 points
    And the cell is empty
    And the level has one pacgum fewer

  Scenario: Pac-Man enters an empty cell
    Given Pac-Man is on an empty cell
    When Pac-Man eats what is on the cell
    Then the player has 120 points
    And the level has the same number of pacgums

  Scenario: A pacgum is only counted once
    Given Pac-Man has already eaten the pacgum on a cell
    When Pac-Man comes back to that cell
    Then the player gets no more points
