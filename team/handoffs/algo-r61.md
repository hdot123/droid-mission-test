# Handoff — algo-r61 (sub-issue #1005, work order #1003 D 单)

## What was requested

Implement three independent widgets in one new module `src/algo_r61.py`, plus a new test file, per process card `algo-r61`:

1. `trap_water(h: list[int]) -> int` — trapped rainwater (heights non-negative ints, length ≤ 30), with 8 acceptance examples.
2. `ttt_state(board: list[list[str]]) -> str` — 3×3 tic-tac-toe verdict: `"X"`/`"O"` winner (winner takes priority over full-board), `"draw"` when full with no three-in-a-row, else `"ongoing"`; 8 acceptance examples.
3. `missing_number(a: list[int]) -> int` — the one missing number in 0..n over an array of length n (≤ 100); 8 acceptance examples.

Constraints: standard library only, no dependencies between the three functions, only the two listed new files, no edits to any existing file.

## What I did

- Created `src/algo_r61.py` with the three functions:
  - `trap_water`: two-pointer scan tracking left/right max heights, O(n) time, O(1) space.
  - `ttt_state`: builds all 8 lines (3 rows, 3 columns, 2 diagonals), checks three-in-a-row first (winner priority), then full-board draw, else ongoing.
  - `missing_number`: arithmetic sum identity `n*(n+1)//2 - sum(a)`.
- Created `tests/test_algo_r61.py` with 24 tests — exactly the 8 acceptance examples per widget, one test case each.

## What I did not do

- Did not edit, move, or delete any existing file; did not touch `team/**` (other than my own two files), `.github/**`, or any other module.
- Did not commit or push (workflow handles that).
- Did not implement anything outside the three functions (no extra helpers, no CLI, no validation beyond the spec's domain assumptions).

## Checks run and results

| Command | Result |
| --- | --- |
| `python3 -m pytest tests/test_algo_r61.py -q` | **24 passed** in 0.02s |
| `python3 -m pytest tests/ -q` | **1772 passed, 58 skipped** in 39.26s (exit 0) |

No `verdict.json` / `verdict.md` by-products were left in the repo root (none were produced by these runs).

## Notes for the validator

- Winner-over-draw priority is explicitly covered by `test_ttt_state_full_board_with_winner`: full board `X X X / O O X / X O O` returns `"X"`, not `"draw"`.
- `trap_water([]) == 0` is covered by `test_trap_water_empty`; the two-pointer loop handles the empty array without indexing.
- The test file inserts `src/` onto `sys.path` relative to its own location, so it works regardless of the pytest rootdir.
- All 24 acceptance examples map 1:1 to test functions (names: `test_trap_water_*`, `test_ttt_state_*`, `test_missing_number_*`).
