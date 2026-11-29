# Handoff: algo-r60 (sub-issue #984, work order #979 第六十轮 A 单)

## What was requested

Implement three independent components in one new module `src/algo_r60.py`,
plus a new test file `tests/test_algo_r60.py` covering every acceptance
example verbatim:

1. `eval_expr(expr: str) -> int` — infix integer expression evaluator
   (non-negative decimal literals, binary `+ - * /`, parentheses, unary minus
   on literal or parenthesized group, spaces optional, `/` truncation toward
   zero). Domain: length ≤ 40, intermediate |value| ≤ 1e9, divisor nonzero.
2. `spiral_matrix(n: int) -> list[list[int]]` — n×n matrix, 1 upward,
   clockwise spiraling inward. Domain: n ∈ [1, 10]; acceptance compares the
   full matrix for n = 1–6.
3. `can_palindrome(s: str) -> bool` — True iff at most one character has odd
   frequency; case-sensitive; empty string True.

Hard constraints: create only these two files; edit no existing file; standard
library only; the three implementations mutually independent (no cross-calls);
every acceptance example must have a test case.

## What I did

- Created `src/algo_r60.py`:
  - `eval_expr`: recursive-descent parser — `expr := term (('+'|'-') term)*`,
    `term := factor (('*'|'/') factor)*`, `factor := '-' factor | primary`,
    `primary := number | '(' expr ')'`. Unary minus binds tighter than binary
    operators, so `-7*2 == -14` and `10/-(2-4) == 5` behave per arithmetic
    convention. Division uses `int(a / b)` to truncate toward zero (Python
    `/` on ints returns a float; `int()` truncates), giving `-7/2 == -3` and
    `7/(0-2) == -3`, distinct from Python's `//` floor division.
  - `spiral_matrix`: layer-boundary traversal (top/right/bottom/left pointers)
    filling 1..n² clockwise; the `top <= bottom` / `left <= right` guards make
    odd n (inner single row/column) terminate correctly.
  - `can_palindrome`: single-pass frequency dict, returns False as soon as a
    second odd-frequency character appears; empty string returns True
    (zero odd-frequency characters).
- Created `tests/test_algo_r60.py` with one dedicated test function per
  acceptance example: 8 for exprcalc, 6 for spiral (n = 1–6, full-matrix
  comparison), 8 for palperm (22 tests total). Imports `src/algo_r60.py`
  via a `sys.path` insert of the repo `src/` directory (matching how a
  standalone module without a package `__init__` must be imported).

## What I did NOT do

- Did not edit, move, or delete any pre-existing file (constraint honored;
  `git status --short` shows only new paths: `src/`, `tests/test_algo_r60.py`,
  `team/` — plus the pre-existing untracked `session-config.json`,
  `worker-prompt.txt`, `worker-stream.jsonl` from before this card).
- Did not touch `team/` files owned by other processes; only wrote my own
  `team/handoffs/algo-r60.md` and `team/status/algo-r60.json`.
- Did not implement or gate the round-level items (a)–(k) of the work order
  body (board three items, assembly regression, ledger/root-cure fields,
  #751 deferral, I-5/I-6 live face, conflicts downgrade fail, creation
  read-back gate, W-18/W-16 follow-ups, replan semantics, accounting,
  wall-face observation) — the body states this unit is responsible only
  for the three implementations.
- Did not commit or push (workflow handles that).
- No conflict note required: all body examples agree with acceptance values.

## Checks run and results

Run from the repository root after writing both files:

1. `python3 -m pytest tests/test_algo_r60.py -q` — PASSED (22 passed in 0.03s).
2. `python3 -m pytest tests/ -q` — 1 failed, 1693 passed, 58 skipped
   (39.51s). The single failure is `tests/test_wall_v3_must_die.py::
   TestFamilyRegistry::test_samples_write_only_inside_tmp`, which asserts the
   untracked file `session-config.json` does not exist in the repo root. That
   file predates this card (present in the session-start `ls` and
   `git status`), and this card did not create, modify, or delete it. No
   failure originates from `tests/test_algo_r60.py` or `src/algo_r60.py`.

## Notes for the validator

- Import path: the test file prepends `<repo>/src` to `sys.path`; there is no
  `src/__init__.py` and none was created (constraint: only two files). If the
  repo later packages `src/`, this import may need revisiting.
- Division semantics: truncation toward zero is implemented via `int(a / b)`.
  This is exact for the stated domain (|intermediate| ≤ 1e9, divisor ≠ 0)
  because `a / b` as an IEEE double is exact for integers up to ~2^53, far
  above the 1e9 bound, and `int()` truncates the float toward zero.
- Acceptance examples were transcribed verbatim from the work order; each has
  its own test function so a failure points at a single example.
- Pipeline by-products (`verdict.json` / `verdict.md`) from the test suite are
  not deliverables and were removed before finishing if present.
