"""Acceptance tests for the round-60 widgets in src/algo_r60.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from algo_r60 import is_isogram, life_step, merge_intervals  # noqa: E402


def _live(grid: list[list[int]]) -> set[tuple[int, int]]:
    return {(r, c) for r, row in enumerate(grid) for c, v in enumerate(row) if v}


def _from_live(rows: int, cols: int, cells: list[tuple[int, int]]) -> list[list[int]]:
    grid = [[0] * cols for _ in range(rows)]
    for r, c in cells:
        grid[r][c] = 1
    return grid


# ---------------------------------------------------------------------------
# lifegame
# ---------------------------------------------------------------------------


def test_lifegame_blinker_one_step():
    grid = _from_live(5, 5, [(1, 2), (2, 2), (3, 2)])
    out = life_step(grid, 1)
    assert _live(out) == {(2, 1), (2, 2), (2, 3)}
    assert len(out) == 5 and all(len(r) == 5 for r in out)


def test_lifegame_blinker_two_steps_returns():
    grid = _from_live(5, 5, [(1, 2), (2, 2), (3, 2)])
    out = life_step(grid, 2)
    assert _live(out) == {(1, 2), (2, 2), (3, 2)}


def test_lifegame_block_still_life():
    grid = _from_live(4, 4, [(1, 1), (1, 2), (2, 1), (2, 2)])
    out = life_step(grid, 1)
    assert out == grid


def test_lifegame_row_of_three_dies_out():
    grid = [[1, 1, 1]]
    out = life_step(grid, 2)
    assert out == [[0, 0, 0]]


def test_lifegame_lone_cell_dies():
    grid = _from_live(3, 3, [(1, 1)])
    out = life_step(grid, 1)
    assert out == [[0, 0, 0], [0, 0, 0], [0, 0, 0]]


def test_lifegame_empty_stays_empty():
    grid = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
    out = life_step(grid, 3)
    assert out == grid


def test_lifegame_glider_one_step():
    cells = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]
    grid = _from_live(5, 5, cells)
    out = life_step(grid, 1)
    assert _live(out) == {(1, 0), (1, 2), (2, 1), (2, 2), (3, 1)}


def test_lifegame_glider_four_steps_translates():
    cells = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]
    grid = _from_live(5, 5, cells)
    out = life_step(grid, 4)
    assert _live(out) == {(1, 2), (2, 3), (3, 1), (3, 2), (3, 3)}


def test_lifegame_zero_steps_returns_copy():
    grid = _from_live(5, 5, [(1, 2), (2, 2), (3, 2)])
    out = life_step(grid, 0)
    assert out == grid
    assert out is not grid


# ---------------------------------------------------------------------------
# intervals
# ---------------------------------------------------------------------------


def test_intervals_basic_merge_and_split():
    assert merge_intervals([[1, 3], [2, 6], [8, 10]]) == [[1, 6], [8, 10]]


def test_intervals_chained_unordered():
    assert merge_intervals([[5, 7], [1, 4], [4, 5]]) == [[1, 7]]


def test_intervals_empty():
    assert merge_intervals([]) == []


def test_intervals_single():
    assert merge_intervals([[1, 4]]) == [[1, 4]]


def test_intervals_contained():
    assert merge_intervals([[1, 10], [2, 3], [4, 5]]) == [[1, 10]]


def test_intervals_disjoint_kept_separate():
    assert merge_intervals([[1, 2], [3, 4]]) == [[1, 2], [3, 4]]


def test_intervals_touching_merges():
    assert merge_intervals([[2, 3], [1, 2]]) == [[1, 3]]


def test_intervals_unordered_overlap():
    assert merge_intervals([[6, 8], [1, 9], [2, 4]]) == [[1, 9]]


# ---------------------------------------------------------------------------
# isogram
# ---------------------------------------------------------------------------


def test_isogram_machine():
    assert is_isogram("machine") is True


def test_isogram_hello():
    assert is_isogram("hello") is False


def test_isogram_dermatoglyphics():
    assert is_isogram("Dermatoglyphics") is True


def test_isogram_case_insensitive():
    assert is_isogram("moOse") is False


def test_isogram_ignores_non_letters():
    assert is_isogram("six-year-old") is True


def test_isogram_letter():
    assert is_isogram("letter") is False


def test_isogram_empty():
    assert is_isogram("") is True


def test_isogram_digits_ignored():
    assert is_isogram("a1b2c3") is True
