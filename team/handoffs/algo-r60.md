# Handoff: algo-r60 (sub-issue #989)

## What was requested

Process card for work order #979 (第六十轮 A 单：exprcalc＋spiral＋palperm, retry round 2 after a round-1 machine-gate rejection): implement three independent components in one new module `src/algo_r60.py` plus one new test file `tests/test_algo_r60.py`:

1. `eval_expr(expr: str) -> int` — infix integer expression evaluator (difficulty H): non-negative decimal literals, binary `+ - * /`, parentheses, unary minus on literals or parenthesized groups, optional spaces, `/` as truncation-toward-zero integer division (`-7/2 == -3`, `7/(0-2) == -3`, `10/-(2-4) == 5`). Domain: length ≤ 40, intermediates ≤ 10^9 in absolute value, divisor always nonzero (division by zero out of domain, not accepted).
2. `spiral_matrix(n: int) -> list[list[int]]` — clockwise inward spiral matrix, 1 upward (difficulty M). Domain: n ∈ [1, 10]; acceptance compares full matrices for n = 1–6.
3. `can_palindrome(s: str) -> bool` — True iff at most one character has odd frequency; case-sensitive (`"Aa"` → False); empty string True (difficulty L).

Constraints: standard library only; the three implementations mutually independent (no cross-calls); every acceptance example must have a test case (8 + 6 + 8 = 22 examples); create only the two code/test files plus exactly one handoff and one status file; edit no pre-existing file; never create/edit/move/delete the repo-root harness byproducts `session-config.json`, `worker-prompt.txt`, `worker-stream.jsonl`; round-level gates (a)–(k) of the work order body are out of scope for this card; no conflict note required (body and acceptance agree).

Round-1 rejection context baked into the card: check 2 is pinned with `--deselect tests/test_wall_v3_must_die.py::TestFamilyRegistry::test_samples_write_only_inside_tmp` because that test asserts the repo root has no untracked `session-config.json`, which the worker-session wrapper preflight plants before every session — an environment condition, not a card failure. Both pinned checks must run from the repository root and exit 0, with verbatim output and exit codes recorded in status.json.

## What I did

- Wrote `team/status/algo-r60.json` as a status skeleton first (state `in_progress`, empty checks), per the session-discipline mandate, then updated it as milestones completed.
- Created `src/algo_r60.py` with all three components:
  - `eval_expr`: recursive-descent parser with precedence chain `expr → term → factor → primary`. Unary minus lives in `parse_factor` (binds tighter than `*` `/`, right-associative, so it applies to literals and parenthesized groups: `10/-(2-4)` → `10/2` → `5`). Division uses `trunc_div` (`abs(a) // abs(b)` with sign reapplied), giving truncation toward zero instead of Python floor division. Spaces skipped before every token; full-consumption check rejects trailing junk.
  - `spiral_matrix`: layer-by-layer four-edge walk over a preallocated `n×n` matrix with explicit guards (`top <= bottom`, `left <= right`) so odd/even `n` and the innermost single row/column all fill correctly.
  - `can_palindrome`: `collections.Counter(s)`, True iff `sum(count % 2 ...) <= 1` (case-sensitive by construction; empty string → 0 → True).
- Created `tests/test_algo_r60.py` with exactly 22 test functions, one per acceptance example: 8 `eval_expr`, 6 `spiral_matrix` (n = 1–6 full-matrix cell-by-cell), 8 `can_palindrome`. The test file adds `src/` to `sys.path` before importing `algo_r60` (there is no `conftest.py`/pytest config in the repo, and `src/` is a new directory).
- Ran the two pinned checks from the repository root; both exit 0 (results below). Recorded verbatim output and exit codes in `team/status/algo-r60.json` (state `done`).
- Verified `git status --short`: only my additions (`src/`, `tests/test_algo_r60.py`, `team/`) plus the three pre-existing untracked harness byproducts. No `verdict.json`/`verdict.md` were produced by the test runs (nothing to delete).

## What I did NOT do

- Did not edit, move, or delete any pre-existing file; did not create, edit, move, or delete `session-config.json`, `worker-prompt.txt`, `worker-stream.jsonl`.
- Did not touch the round-level gates (a)–(k): no board changes, no ledger writes, no conflicts/replan/re-validation/accounting work, no wall-face observation — out of scope for this card.
- Did not add `conftest.py`, `pytest.ini`, `pyproject.toml`, or any repo config; did not commit or push.
- Did not implement anything beyond the three components: no extra public functions, no extra tests beyond the 22 acceptance cases (the spec-required "spaces optional" behavior is implemented in `eval_expr` but has no acceptance example, so it has no dedicated test).
- Division-by-zero, out-of-domain lengths/intermediates, and malformed-expression inputs are not tested (explicitly out of domain per the card).

## Checks I ran and results

Both run from the repository root, exactly as pinned in the card:

1. `python3 -m pytest tests/test_algo_r60.py -q` → **22 passed in 0.03s** (exit code 0). Verbatim:
   ```
   ......................                                                   [100%]
   22 passed in 0.03s
   ```
2. `python3 -m pytest tests/ -q --deselect tests/test_wall_v3_must_die.py::TestFamilyRegistry::test_samples_write_only_inside_tmp` → **1693 passed, 58 skipped, 1 deselected in 39.10s** (exit code 0). Verbatim tail:
   ```
   .......................                                                  [100%]
   1693 passed, 58 skipped, 1 deselected in 39.10s
   ```
   (Full dot-progress output recorded verbatim in `team/status/algo-r60.json`.)

The 58 skips and 1 deselect are pre-existing suite state; the deselected test is the harness-artifact test the card pins out. Zero failures.

## What the validator must pay attention to

- **Round-1 conflict is resolved by the card's own pin**: check 2 now deselects exactly `tests/test_wall_v3_must_die.py::TestFamilyRegistry::test_samples_write_only_inside_tmp` (confirmed present at `tests/test_wall_v3_must_die.py:351`), the sole test whose failure in round 1 (1 failed, 1693 passed) was caused by the wrapper-planted `session-config.json`. This round recorded **1693 passed, 58 skipped, 1 deselected, exit 0** — same 1693 as round 1 with the failure removed by deselection, and `tests/test_algo_r60.py` at 22 passed, matching the round-1 evidence count.
- **The repo-root byproducts are untouched**: `session-config.json`, `worker-prompt.txt`, `worker-stream.jsonl` were already untracked at session start and remain so; their presence is the environment condition item 6 names, not a card failure. I did not try to "fix" the deselected test.
- **Import path**: `tests/test_algo_r60.py` inserts `repo_root/src` into `sys.path` before `from algo_r60 import ...`, since the repo has no conftest/pytest path config and `src/` is a brand-new directory. This mirrors existing repo practice of plain top-level imports (e.g. `from roman import ...`).
- **status.json `files`** lists the two card deliverables exactly as the card's own `files` field does (`src/algo_r60.py`, `tests/test_algo_r60.py`); the two team artifacts (`team/handoffs/algo-r60.md`, this file's sibling `team/status/algo-r60.json`) are the card's meta-contract, item 5.
- **No conflict note**: body examples and acceptance values agree for all three components (verified: every body example equals the acceptance example), so per the card no conflict note was required.
- **No verdict byproducts**: neither check produced `verdict.json`/`verdict.md`; nothing was deleted beyond confirming their absence.
