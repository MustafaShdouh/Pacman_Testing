# PACMAN — Top 20 Software Requirements for SE430 Testing

**Source:** the game's original *Pac-Man* project specification (version 1.5), summarised in the README.

**Purpose:** A shortlist of 20 requirements selected for relatively straightforward **equivalence partitioning (EP)**, **boundary value analysis (BVA)**, **statement coverage**, and **branch coverage** testing.

**Note:** Some requirements below are testable refinements of the original specification. The project leaves some exact behaviors and limits to the implementation; choose and document these before writing expected test results. The BVA values are *illustrative*, not complete test suites.

## The 20 selected requirements

| ID | Software requirement | Suggested BVA values | Branches / outcomes to test |
|---|---|---|---|
| **R01** | The system shall accept exactly one command-line argument specifying the configuration file. | 0, **1**, 2 arguments | Valid argument count / invalid count |
| **R02** | The system shall accept player names containing no more than 10 characters. | 9, **10**, 11 characters | Name length valid / invalid |
| **R03** | The system shall ensure that the game contains at least 10 playable levels. | 9, **10**, 11 levels | Number of levels meets minimum / below minimum |
| **R04** | The system shall accept only non-negative integer scores in the highscore system. | -1, **0**, 1 | Score valid / invalid |
| **R05** | The system shall maintain only the top 10 highest scores. | 9, **10**, 11 stored scores | Keep score / exclude score when list is full |
| **R06** | The system shall end the game when the player's remaining lives reach zero. | **0**, 1, 2 lives | Game over / game continues |
| **R07** | The system shall complete a level when all regular pacgums have been collected. | **0**, 1, 2 remaining pacgums | Level complete / incomplete |
| **R08** | The system shall enforce a time limit for each level and apply the defined timeout behavior. | Limit − 1, **limit**, limit + 1 | Timer expired / time remaining |
| **R09** | The system shall increase the player's score when a regular pacgum is collected. | 0, 1, 2 collected pacgums | Pacgum collected / not collected |
| **R10** | The system shall award points and make ghosts temporarily edible when a super-pacgum is collected. | 0, 1, 2 collected super-pacgums | Super-pacgum collected / not collected |
| **R11** | The system shall prevent Pac-Man from moving outside the maze boundaries. | For width 20: -1, **0**, 1, 18, **19**, 20 (x-coordinate) | Position inside maze / outside maze |
| **R12** | The system shall deduct one life when a non-edible ghost collides with Pac-Man. | 1, 2, 3 remaining lives | Collision with dangerous ghost / no such collision |
| **R13** | The system shall prevent Pac-Man from moving through maze walls. | Cell immediately before a wall, wall cell, cell beyond wall | Destination is wall / corridor |
| **R14** | The system shall allow Pac-Man to move in four directions using arrow keys or WASD. | Position at, just inside, and just outside maze edge | Movement accepted / rejected |
| **R15** | The system shall preserve the player's score and remaining lives when advancing to the next level. | First, middle, final level transitions | Next level exists / final level reached |
| **R16** | The system shall declare victory when the player completes the final level. | Penultimate level, **final level** | Final level completed / not yet completed |
| **R17** | The system shall make ghosts non-edible again when the super-pacgum effect expires. | Duration − 1, **duration**, duration + 1 | Effect active / expired |
| **R18** | The system shall respawn an eaten ghost in its original corner after a defined delay. | Delay − 1, **delay**, delay + 1 | Respawn delay elapsed / not elapsed |
| **R19** | The system shall replace missing or invalid configuration values with safe default values. | Minimum allowed − 1, **minimum**, minimum + 1 (for a selected numeric key) | Valid / invalid / missing parameter |
| **R20** | The system shall handle missing or malformed highscore files without crashing. | 0, 1, 2 records; also malformed file | Valid file / missing file / corrupted file |

## Important implementation decisions

1. **R03 — at least 10 levels:** The source explicitly requires a minimum of 10 levels, but **does not prescribe rejecting** a configuration with fewer levels. If you use a validation function with a valid/invalid branch, document whether the system rejects or applies a safe default.
2. **R11 — maze bounds:** This is a testable refinement of the requirement that the player moves through maze corridors only. For a maze of width `20`, valid horizontal coordinates are `0` through `19`. Test vertical coordinates separately against the maze height. A cell inside the maze may still be a wall (covered by R13).
3. **R08 — timeout:** Decide what happens at the level time limit (e.g., restart level or end game). The source allows this decision.
4. **R17 and R18 — durations:** Set explicit power-up and ghost-respawn durations; the source does not mandate exact values.
5. **R19 — defaults and limits:** Document the configuration key, its accepted range, and the fallback value before deriving BVA cases.
6. **BVA applicability:** Character lengths, scores, lives, level counts, coordinates, and timer thresholds have clear numeric boundaries. For event-driven requirements (e.g., R09, R10, R12, R20), BVA is less direct: test any numeric state/limits and also use equivalence classes for the main behavior.

## How to test each requirement

For **each** requirement in the SE430 project, prepare:

- **BDD scenario(s):** `Given` / `When` / `Then` in Gherkin.
- **Equivalence partitioning:** Relevant valid and invalid classes, with test inputs and expected outputs.
- **2-BVA:** Values below, at, and above each defined boundary (for example, `9`, `10`, `11` around a maximum of 10; consider both ends if a range has minimum and maximum).
- **Statement coverage:** Test cases that execute all executable statements in the implementation function(s).
- **Branch coverage:** Test cases that exercise both outcomes of each relevant decision, including exceptions/early-return branches where applicable.

Record **actual** outputs and **Pass/Fail** only after running the tests. Statement and branch coverage percentages must be measured against the implemented code, not inferred from the requirement text.

## Source references

- Original *Pac-Man* specification, **§5.1–5.5**: command-line usage, configuration, maze integration, highscore rules.
- Original *Pac-Man* specification, **§6.1–6.8**: level structure, player movement, ghosts, scoring, progression, interface.
- SE430 *Software Testing Project* (`Project description(1).docx`), pages 1–4: at least 20 Gherkin BDD requirements, EP, 2-BVA, statement coverage, and branch coverage.

**Course compatibility note:** The SE430 document specifies Java/JUnit for software engineering students, while this game was built in Python. Your implementation should follow the requirements for your course and major.
