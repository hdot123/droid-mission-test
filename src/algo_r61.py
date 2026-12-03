"""algo_r61 — rainwater / tictactoe / missingnum widgets (work order #1003 D).

Three independent functions, standard library only, no inter-dependencies.
"""


def trap_water(h: list[int]) -> int:
    """Return total rainwater trapped by a bar-height map (two-pointer scan)."""
    left, right = 0, len(h) - 1
    left_max = right_max = 0
    total = 0
    while left <= right:
        if h[left] <= h[right]:
            left_max = max(left_max, h[left])
            total += left_max - h[left]
            left += 1
        else:
            right_max = max(right_max, h[right])
            total += right_max - h[right]
            right -= 1
    return total


def ttt_state(board: list[list[str]]) -> str:
    """Return the 3x3 board verdict: 'X'/'O' winner, 'draw', or 'ongoing'."""
    lines = []
    for i in range(3):
        lines.append([board[i][0], board[i][1], board[i][2]])
        lines.append([board[0][i], board[1][i], board[2][i]])
    lines.append([board[0][0], board[1][1], board[2][2]])
    lines.append([board[0][2], board[1][1], board[2][0]])
    for line in lines:
        if line[0] == line[1] == line[2] and line[0] != "":
            return line[0]
    if all(cell != "" for row in board for cell in row):
        return "draw"
    return "ongoing"


def missing_number(a: list[int]) -> int:
    """Return the one missing value from 0..n over an array of length n."""
    n = len(a)
    return n * (n + 1) // 2 - sum(a)
