"""第六十轮三件小组件验收测试：lifegame / intervals / isogram。

覆盖 work order #981 逐字验收要点（每条要点一个用例）。
"""

from src.algo_r60 import is_isogram, life_step, merge_intervals


def grid_from_live(rows: int, cols: int, live: list[tuple[int, int]]) -> list[list[int]]:
    """按活细胞坐标构造全 0 网格（坐标为 (行, 列)、零起）。"""
    grid = [[0] * cols for _ in range(rows)]
    for r, c in live:
        grid[r][c] = 1
    return grid


def live_coords(grid: list[list[int]]) -> list[tuple[int, int]]:
    """抽取网格中的活细胞坐标（行序）。"""
    return [
        (r, c)
        for r, row in enumerate(grid)
        for c, v in enumerate(row)
        if v == 1
    ]


# ---------------------------------------------------------------------------
# 一、lifegame —— 生命游戏演化（B3/S23，边界外按死处理）
# ---------------------------------------------------------------------------


def test_lifegame_blinker_steps1():
    """5×5 竖置 blinker，steps=1 → 横置 (2,1)(2,2)(2,3)。"""
    grid = grid_from_live(5, 5, [(1, 2), (2, 2), (3, 2)])
    out = life_step(grid, 1)
    assert live_coords(out) == [(2, 1), (2, 2), (2, 3)]


def test_lifegame_blinker_steps2_returns():
    """5×5 blinker，steps=2 → 振子回位 (1,2)(2,2)(3,2)。"""
    grid = grid_from_live(5, 5, [(1, 2), (2, 2), (3, 2)])
    out = life_step(grid, 2)
    assert live_coords(out) == [(1, 2), (2, 2), (3, 2)]


def test_lifegame_block_still_life():
    """4×4 方块静物，steps=1 → 不变。"""
    grid = grid_from_live(4, 4, [(1, 1), (1, 2), (2, 1), (2, 2)])
    out = life_step(grid, 1)
    assert out == grid_from_live(4, 4, [(1, 1), (1, 2), (2, 1), (2, 2)])


def test_lifegame_row_of_three_dies_in_two():
    """1×3 [[1,1,1]]，steps=2 → [[0,0,0]]（边缘格无界外补给）。"""
    assert life_step([[1, 1, 1]], 2) == [[0, 0, 0]]


def test_lifegame_lone_cell_dies():
    """3×3 活 (1,1)，steps=1 → 全 0（孤格死）。"""
    grid = grid_from_live(3, 3, [(1, 1)])
    assert life_step(grid, 1) == [[0, 0, 0], [0, 0, 0], [0, 0, 0]]


def test_lifegame_empty_stays_empty():
    """3×3 全 0，steps=3 → 全 0。"""
    grid = [[0] * 3 for _ in range(3)]
    assert life_step(grid, 3) == [[0, 0, 0], [0, 0, 0], [0, 0, 0]]


def test_lifegame_glider_steps1_second_phase():
    """5×5 glider，steps=1 → 第二相 (1,0)(1,2)(2,1)(2,2)(3,1)。"""
    grid = grid_from_live(5, 5, [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)])
    out = life_step(grid, 1)
    assert live_coords(out) == [(1, 0), (1, 2), (2, 1), (2, 2), (3, 1)]


def test_lifegame_glider_steps4_translated():
    """5×5 glider，steps=4 → 平移 (1,1)：(1,2)(2,3)(3,1)(3,2)(3,3)。"""
    grid = grid_from_live(5, 5, [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)])
    out = life_step(grid, 4)
    assert live_coords(out) == [(1, 2), (2, 3), (3, 1), (3, 2), (3, 3)]


def test_lifegame_steps0_returns_equivalent_grid():
    """域口径 steps=0：返回等价新网格，入参不被改动。"""
    grid = grid_from_live(5, 5, [(1, 2), (2, 2), (3, 2)])
    out = life_step(grid, 0)
    assert out == grid
    assert out is not grid


# ---------------------------------------------------------------------------
# 二、intervals —— 区间合并（重叠或相接即合并，按起点升序）
# ---------------------------------------------------------------------------


def test_intervals_overlap_example():
    assert merge_intervals([[1, 3], [2, 6], [8, 10]]) == [[1, 6], [8, 10]]


def test_intervals_chaining_unordered():
    assert merge_intervals([[5, 7], [1, 4], [4, 5]]) == [[1, 7]]


def test_intervals_empty():
    assert merge_intervals([]) == []


def test_intervals_single():
    assert merge_intervals([[1, 4]]) == [[1, 4]]


def test_intervals_contained():
    assert merge_intervals([[1, 10], [2, 3], [4, 5]]) == [[1, 10]]


def test_intervals_disjoint_adjacent_not_merged():
    """[1,2] 与 [3,4] 不相接（end != start），保持两段。"""
    assert merge_intervals([[1, 2], [3, 4]]) == [[1, 2], [3, 4]]


def test_intervals_touching_end_equals_start_merges():
    """end == 后者 start 即相接，合并为 [1,3]。"""
    assert merge_intervals([[2, 3], [1, 2]]) == [[1, 3]]


def test_intervals_unordered_full_cover():
    assert merge_intervals([[6, 8], [1, 9], [2, 4]]) == [[1, 9]]


# ---------------------------------------------------------------------------
# 三、isogram —— 同构词判定（大小写不敏感、只计字母）
# ---------------------------------------------------------------------------


def test_isogram_machine():
    assert is_isogram("machine") is True


def test_isogram_hello():
    assert is_isogram("hello") is False


def test_isogram_dermatoglyphics():
    assert is_isogram("Dermatoglyphics") is True


def test_isogram_moose_case_insensitive():
    assert is_isogram("moOse") is False


def test_isogram_six_year_old_ignores_non_letters():
    assert is_isogram("six-year-old") is True


def test_isogram_letter():
    assert is_isogram("letter") is False


def test_isogram_empty():
    assert is_isogram("") is True


def test_isogram_digits_ignored():
    assert is_isogram("a1b2c3") is True
