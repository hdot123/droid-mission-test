"""Tests for round 60 work order A: eval_expr, spiral_matrix, can_palindrome.

Every acceptance example from the work order has a dedicated test case.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from algo_r60 import can_palindrome, eval_expr, spiral_matrix


# --- exprcalc (难度 H) ---

def test_eval_expr_precedence():
    assert eval_expr("2+3*4") == 14


def test_eval_expr_parens_and_division():
    assert eval_expr("(8-3)*(6/2)") == 15


def test_eval_expr_truncation_toward_zero_negative():
    assert eval_expr("-7/2") == -3


def test_eval_expr_negative_denominator_group():
    assert eval_expr("7/(0-2)") == -3


def test_eval_expr_mul_sub_zero_group():
    assert eval_expr("3*(2-2)+7") == 7


def test_eval_expr_unary_minus_on_group():
    assert eval_expr("10/-(2-4)") == 5


def test_eval_expr_add_mul_sub():
    assert eval_expr("12+3*(4-6)") == 6


def test_eval_expr_truncation_left_to_right():
    assert eval_expr("20/3*3") == 18


# --- spiral (难度 M) ---

def test_spiral_1():
    assert spiral_matrix(1) == [[1]]


def test_spiral_2():
    assert spiral_matrix(2) == [[1, 2], [4, 3]]


def test_spiral_3():
    assert spiral_matrix(3) == [[1, 2, 3], [8, 9, 4], [7, 6, 5]]


def test_spiral_4():
    assert spiral_matrix(4) == [
        [1, 2, 3, 4],
        [12, 13, 14, 5],
        [11, 16, 15, 6],
        [10, 9, 8, 7],
    ]


def test_spiral_5():
    assert spiral_matrix(5) == [
        [1, 2, 3, 4, 5],
        [16, 17, 18, 19, 6],
        [15, 24, 25, 20, 7],
        [14, 23, 22, 21, 8],
        [13, 12, 11, 10, 9],
    ]


def test_spiral_6():
    assert spiral_matrix(6) == [
        [1, 2, 3, 4, 5, 6],
        [20, 21, 22, 23, 24, 7],
        [19, 32, 33, 34, 25, 8],
        [18, 31, 36, 35, 26, 9],
        [17, 30, 29, 28, 27, 10],
        [16, 15, 14, 13, 12, 11],
    ]


# --- palperm (难度 L) ---

def test_palperm_aabbc():
    assert can_palindrome("aabbc") is True


def test_palperm_aabc():
    assert can_palindrome("aabc") is False


def test_palperm_empty():
    assert can_palindrome("") is True


def test_palperm_single_char():
    assert can_palindrome("x") is True


def test_palperm_ab():
    assert can_palindrome("ab") is False


def test_palperm_racecar():
    assert can_palindrome("racecar") is True


def test_palperm_aabbccd():
    assert can_palindrome("aabbccd") is True


def test_palperm_case_sensitive_Aa():
    assert can_palindrome("Aa") is False
