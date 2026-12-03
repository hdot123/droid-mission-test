# Handoff: algo-r61 (sub-issue #1007)

## What was requested

Process card for work order #1002 第六十一轮 C 单: implement three mutually
independent widgets in one new module file, with one new test file:

- `src/algo_r61.py` — `count_islands(grid: list[list[int]]) -> int`
  (4-connected component count of 1s, empty grid → 0),
  `group_anagrams(words: list[str]) -> list[list[str]]` (group by letter
  multiset, duplicates each enter the group; ordering pinned: ascending within
  each group, groups ascending by their first element; empty in → empty out),
  `is_balanced(s: str) -> bool` (correctly nested brackets, empty → True).
- `tests/test_algo_r61.py` — one test case per acceptance example, 24 total
  (8 + 8 + 8).

Constraints: only these two files may be added, no existing file modified,
standard library only, the three implementations mutually independent (no
shared helpers, no cross-calls), and both checks run verbatim from the repo
root.

## What I did

- Added `src/algo_r61.py` with exactly the three functions:
  - `count_islands`: explicit stack DFS from every unvisited `1`, scanning
    four directions with bounds checks; does not mutate the input grid;
    `if not grid: return 0` for the empty grid. Zero imports.
  - `group_anagrams`: buckets keyed by `tuple(sorted(word))` (letter multiset;
    duplicate words append individually), each bucket `sorted()` (within-group
    ascending), then `groups.sort(key=lambda g: g[0])` (group order pinned by
    first element). Zero imports, no shared helpers.
  - `is_balanced`: stack of openers with `")([{]"`-style mapping; any mismatch
    or leftover opener → False; empty string → True. Zero imports, no
    cross-calls.
- Added `tests/test_algo_r61.py` with 24 test functions, one per acceptance
  example, names mapping 1:1 to the spec bullets (8 islands + 8 anagrams +
  8 parenmatch). The test file seeds the repo root onto `sys.path` only if
  absent (idempotent, matches the pattern already used in
  `tests/test_caps_ci_wiring.py` / `tests/test_r58d_e2e_replay.py`) so the
  import works under bare `pytest` as well as `python3 -m pytest`; with the
  prescribed check command the root is already on `sys.path`.
- Wrote `team/status/algo-r61.json` as a status skeleton (state
  `in_progress`, empty checks) before any other work, then updated it to
  `done` with the check results after both checks passed.

## What I did NOT do

- Did not modify, move, or delete any pre-existing file. Final
  `git status --short --untracked-files=all` shows only:
  `src/algo_r61.py`, `tests/test_algo_r61.py`,
  `team/status/algo-r61.json`, `team/handoffs/algo-r61.md` (both team files
  are this card's required writes), plus `worker-prompt.txt` /
  `worker-stream.jsonl` which were already untracked before I started.
- Did not create `src/__init__.py`, `conftest.py`, `pytest.ini`, or any other
  config — none is needed (`src` resolves as a namespace package).
- Did not add extra test cases beyond the 24 mandated acceptance points, did
  not touch other cards' modules or tests, did not commit or push.
- No `verdict.json` / `verdict.md` was produced by my test runs (checked
  after both runs: absent), so nothing to delete.

## Checks I ran and results

1. `python3 -m pytest tests/test_algo_r61.py -q` → **24 passed in 0.02s**
   (exit 0).
2. `python3 -m pytest tests/ -q` → **1772 passed, 58 skipped in 38.43s**
   (exit 0). The skips are pre-existing suite skips (observed in the run
   output at ~31%, 62%, and 90%), unrelated to this card.

## What the validator must pay attention to

- Ordering pin for `group_anagrams` is implemented literally: within-group
  ascending via `sorted(bucket)`, group order via `sort(key=g[0])`. The
  acceptance example `[["yy"], ["zz"]]` (input `["zz", "yy"]`) proves groups
  are ordered by first element, not by input order or by group key.
- Duplicate words ("ab", "ba", "ab" → `[["ab", "ab", "ba"]]`) are preserved
  as individual members because buckets append, never set-deduplicate.
- The three functions share no helpers and the module has zero import
  statements, satisfying "standard library only, mutually independent"
  trivially.
- Test count is exactly 24 (8+8+8), one function per spec bullet, so the
  acceptance list audits 1:1 against test names.
