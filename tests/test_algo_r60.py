"""第六十轮 A 单验收测试：exprcalc ＋ spiral ＋ palperm。

每个验收要点一个用例（exprcalc 8 个、spiral 6 个、palperm 8 个，共 22 个）。
只新增，不改任何存量文件；标准库。
"""

import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from algo_r60 import can_palindrome, eval_expr, spiral_matrix  # noqa: E402


# ---- 一、exprcalc：中缀整数表达式求值（8 个验收要点） ----


def test_eval_expr_mul_over_add():
    assert eval_expr("2+3*4") == 14


def test_eval_expr_parentheses_and_div():
    assert eval_expr("(8-3)*(6/2)") == 15


def test_eval_expr_negative_division_truncates_toward_zero():
    assert eval_expr("-7/2") == -3


def test_eval_expr_division_by_negative_paren_group():
    assert eval_expr("7/(0-2)") == -3


def test_eval_expr_mul_paren_group_then_add():
    assert eval_expr("3*(2-2)+7") == 7


def test_eval_expr_unary_minus_on_paren_group():
    assert eval_expr("10/-(2-4)") == 5


def test_eval_expr_add_mul_sub_mixed():
    assert eval_expr("12+3*(4-6)") == 6


def test_eval_expr_div_then_mul_left_to_right():
    assert eval_expr("20/3*3") == 18


# ---- 二、spiral：顺时针螺旋矩阵（6 个验收要点，n = 1–6 全矩阵逐格比对） ----


def test_spiral_matrix_1():
    assert spiral_matrix(1) == [[1]]


def test_spiral_matrix_2():
    assert spiral_matrix(2) == [[1, 2], [4, 3]]


def test_spiral_matrix_3():
    assert spiral_matrix(3) == [[1, 2, 3], [8, 9, 4], [7, 6, 5]]


def test_spiral_matrix_4():
    assert spiral_matrix(4) == [
        [1, 2, 3, 4],
        [12, 13, 14, 5],
        [11, 16, 15, 6],
        [10, 9, 8, 7],
    ]


def test_spiral_matrix_5():
    assert spiral_matrix(5) == [
        [1, 2, 3, 4, 5],
        [16, 17, 18, 19, 6],
        [15, 24, 25, 20, 7],
        [14, 23, 22, 21, 8],
        [13, 12, 11, 10, 9],
    ]


def test_spiral_matrix_6():
    assert spiral_matrix(6) == [
        [1, 2, 3, 4, 5, 6],
        [20, 21, 22, 23, 24, 7],
        [19, 32, 33, 34, 25, 8],
        [18, 31, 36, 35, 26, 9],
        [17, 30, 29, 28, 27, 10],
        [16, 15, 14, 13, 12, 11],
    ]


# ---- 三、palperm：回文重排判定（8 个验收要点） ----


def test_can_palindrome_aabbc():
    assert can_palindrome("aabbc") is True


def test_can_palindrome_aabc():
    assert can_palindrome("aabc") is False


def test_can_palindrome_empty():
    assert can_palindrome("") is True


def test_can_palindrome_single_char():
    assert can_palindrome("x") is True


def test_can_palindrome_two_distinct():
    assert can_palindrome("ab") is False


def test_can_palindrome_racecar():
    assert can_palindrome("racecar") is True


def test_can_palindrome_aabbccd():
    assert can_palindrome("aabbccd") is True


def test_can_palindrome_case_sensitive_Aa():
    assert can_palindrome("Aa") is False
