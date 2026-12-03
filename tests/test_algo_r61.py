"""Tests for src/algo_r61.py (work order #1003 D: rainwater/tictactoe/missingnum).

Every acceptance example from the work order has a corresponding test case.
"""

import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from algo_r61 import missing_number, ttt_state, trap_water


# --- one: rainwater (trap_water) ---

def test_trap_water_basic_trough():
    assert trap_water([3, 0, 3]) == 3


def test_trap_water_two_troughs():
    assert trap_water([2, 0, 2, 0, 2]) == 4


def test_trap_water_classic_example():
    assert trap_water([0, 1, 0, 2, 1, 0, 1, 3, 2, 1, 2, 1]) == 6


def test_trap_water_ascending():
    assert trap_water([1, 2, 3]) == 0


def test_trap_water_descending():
    assert trap_water([3, 2, 1]) == 0


def test_trap_water_empty():
    assert trap_water([]) == 0


def test_trap_water_mixed():
    assert trap_water([4, 2, 0, 3, 2, 5]) == 9


def test_trap_water_single_trough():
    assert trap_water([2, 0, 2]) == 2


# --- two: tictactoe (ttt_state) ---

def test_ttt_state_x_row():
    assert ttt_state([["X", "X", "X"], ["O", "O", ""], ["", "", ""]]) == "X"


def test_ttt_state_o_column():
    assert ttt_state([["X", "O", ""], ["X", "O", ""], ["", "O", "X"]]) == "O"


def test_ttt_state_x_diagonal():
    assert ttt_state([["X", "O", ""], ["O", "X", ""], ["", "", "X"]]) == "X"


def test_ttt_state_full_draw():
    assert ttt_state([["X", "O", "X"], ["X", "O", "O"], ["O", "X", "X"]]) == "draw"


def test_ttt_state_empty_board():
    assert ttt_state([["", "", ""], ["", "", ""], ["", "", ""]]) == "ongoing"


def test_ttt_state_sparse_ongoing():
    assert ttt_state([["X", "", ""], ["", "O", ""], ["", "", ""]]) == "ongoing"


def test_ttt_state_o_anti_diagonal():
    assert ttt_state([["X", "", "O"], ["", "O", ""], ["O", "", "X"]]) == "O"


def test_ttt_state_full_board_with_winner():
    assert ttt_state([["X", "X", "X"], ["O", "O", "X"], ["X", "O", "O"]]) == "X"


# --- three: missingnum (missing_number) ---

def test_missing_number_middle():
    assert missing_number([0, 1, 3]) == 2


def test_missing_number_zero():
    assert missing_number([1, 2, 3]) == 0


def test_missing_number_from_single_zero():
    assert missing_number([0]) == 1


def test_missing_number_from_single_one():
    assert missing_number([1]) == 0


def test_missing_number_high_value():
    assert missing_number([0, 1, 2, 3, 4, 5, 6, 7, 9]) == 8


def test_missing_number_rotated():
    assert missing_number([3, 0, 1]) == 2


def test_missing_number_pair():
    assert missing_number([0, 1]) == 2


def test_missing_number_unordered():
    assert missing_number([9, 6, 4, 2, 3, 5, 7, 0, 1]) == 8
