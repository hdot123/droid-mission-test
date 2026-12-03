"""第六十一轮 C 单验收要点测试：islands／groupanagrams／parenmatch（24 例：8+8+8）。"""

import sys
from pathlib import Path

# 裸 pytest（CI 形态）下 repo 根不在 sys.path 时也保证 src.algo_r61 可导入；
# python3 -m pytest 从仓库根运行时根目录已在 sys.path，此处为幂等兜底。
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.algo_r61 import count_islands, group_anagrams, is_balanced


# ---------------------------------------------------------------------------
# 一、islands —— 岛屿计数（难度 H）
# ---------------------------------------------------------------------------


def test_islands_mixed_diagonal_shape():
    assert count_islands([[1, 1, 0], [0, 1, 0], [1, 0, 1]]) == 3


def test_islands_two_diagonal_singles():
    assert count_islands([[1, 0], [0, 1]]) == 2


def test_islands_all_zero_grid():
    assert count_islands([[0, 0], [0, 0]]) == 0


def test_islands_empty_grid():
    assert count_islands([]) == 0


def test_islands_single_cell():
    assert count_islands([[1]]) == 1


def test_islands_full_block_is_one():
    assert count_islands([[1, 1, 1], [1, 1, 1]]) == 1


def test_islands_four_corners():
    assert count_islands([[1, 0, 1], [0, 0, 0], [1, 0, 1]]) == 4


def test_islands_plus_shape_is_one():
    assert count_islands([[0, 1, 0], [1, 1, 1], [0, 1, 0]]) == 1


# ---------------------------------------------------------------------------
# 二、groupanagrams —— 异位词分组（难度 M）
# ---------------------------------------------------------------------------


def test_anagrams_six_words():
    assert group_anagrams(["eat", "tea", "tan", "ate", "nat", "bat"]) == [
        ["ate", "eat", "tea"],
        ["bat"],
        ["nat", "tan"],
    ]


def test_anagrams_empty_input():
    assert group_anagrams([]) == []


def test_anagrams_single_word():
    assert group_anagrams(["abc"]) == [["abc"]]


def test_anagrams_duplicates_each_enter_group():
    assert group_anagrams(["ab", "ba", "ab"]) == [["ab", "ab", "ba"]]


def test_anagrams_single_letters_with_duplicate():
    assert group_anagrams(["a", "b", "a"]) == [["a", "a"], ["b"]]


def test_anagrams_listen_silent_enlist():
    assert group_anagrams(["listen", "silent", "enlist"]) == [
        ["enlist", "listen", "silent"]
    ]


def test_anagrams_two_disjoint_pairs_sorted_by_first():
    assert group_anagrams(["zz", "yy"]) == [["yy"], ["zz"]]


def test_anagrams_cab_abc_bac():
    assert group_anagrams(["cab", "abc", "bac"]) == [["abc", "bac", "cab"]]


# ---------------------------------------------------------------------------
# 三、parenmatch —— 括号匹配判定（难度 L）
# ---------------------------------------------------------------------------


def test_paren_nested_square_paren():
    assert is_balanced("([])") is True


def test_paren_wrong_order():
    assert is_balanced("([)]") is False


def test_paren_empty_string():
    assert is_balanced("") is True


def test_paren_braces_with_square():
    assert is_balanced("{[]}") is True


def test_paren_unclosed_open_parens():
    assert is_balanced("((") is False


def test_paren_lone_close_square():
    assert is_balanced("]") is False


def test_paren_three_pairs_sequential():
    assert is_balanced("()[]{}") is True


def test_paren_deeply_nested_parens():
    assert is_balanced("((()))") is True
