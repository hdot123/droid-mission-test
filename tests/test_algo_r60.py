"""tests/test_algo_r60.py: 第六十轮 B 单三件组件验收测试（逐字对应工单验收要点）。"""

import sys
from pathlib import Path

# 仓库根以 `python3 -m pytest tests/ -q` 运行时，把 src/ 放进 sys.path，
# 使本文件能 import 到 src/algo_r60（不新增 src/__init__.py 之外的任何文件）。
_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from algo_r60 import is_armstrong, min_coins, n_queens  # noqa: E402


# ---- 一、nqueens —— N 皇后摆法计数（全域 1–8 逐个比对） ----


def test_nqueens_n1():
    assert n_queens(1) == 1


def test_nqueens_n2():
    assert n_queens(2) == 0


def test_nqueens_n3():
    assert n_queens(3) == 0


def test_nqueens_n4():
    assert n_queens(4) == 2


def test_nqueens_n5():
    assert n_queens(5) == 10


def test_nqueens_n6():
    assert n_queens(6) == 4


def test_nqueens_n7():
    assert n_queens(7) == 40


def test_nqueens_n8():
    assert n_queens(8) == 92


def test_nqueens_domain_1_to_8_sweep():
    """验收面取全域 1–8 逐个比对。"""
    expected = {1: 1, 2: 0, 3: 0, 4: 2, 5: 10, 6: 4, 7: 40, 8: 92}
    for n, want in expected.items():
        assert n_queens(n) == want, n


# ---- 二、coinchange —— 最少硬币数 ----


def test_min_coins_us_coins_30():
    assert min_coins([1, 5, 10, 25], 30) == 2


def test_min_coins_greedy_fails_1_3_4_6():
    """贪心在 [1, 3, 4] 凑 6 给 3 枚，正解 3+3 为 2 枚。"""
    assert min_coins([1, 3, 4], 6) == 2


def test_min_coins_impossible_2_3():
    assert min_coins([2], 3) == -1


def test_min_coins_amount_zero():
    assert min_coins([1], 0) == 0


def test_min_coins_1_2_5_11():
    assert min_coins([1, 2, 5], 11) == 3


def test_min_coins_1_7_10_14():
    assert min_coins([1, 7, 10], 14) == 2


def test_min_coins_impossible_2_4_7():
    assert min_coins([2, 4], 7) == -1


def test_min_coins_exact_single_coin():
    assert min_coins([5], 5) == 1


# ---- 三、armstrong —— Armstrong 数判定 ----


def test_armstrong_zero():
    assert is_armstrong(0) is True


def test_armstrong_single_digit_9():
    assert is_armstrong(9) is True


def test_armstrong_10():
    assert is_armstrong(10) is False


def test_armstrong_153():
    assert is_armstrong(153) is True


def test_armstrong_154():
    assert is_armstrong(154) is False


def test_armstrong_407():
    assert is_armstrong(407) is True


def test_armstrong_9474():
    assert is_armstrong(9474) is True


def test_armstrong_9475():
    assert is_armstrong(9475) is False
