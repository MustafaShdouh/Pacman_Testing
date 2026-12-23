# Decisions log

Limits that the requirements file leaves to the implementation. Each owner
adds their own rows.

| Req. | Owner | Question | Decision |
| --- | --- | --- | --- |
| R06 | Mustafa | Are negative lives a valid class, and is it a bug that `is_game_over(-1)` returns `False`? | Invalid and unreachable, so not a bug. Lives start at 1 or more, are lost one at a time, and are checked after each loss, so the game stops at exactly 0. |
