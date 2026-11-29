"""algo_r60: 第六十轮 B 单三件组件（N 皇后计数、最少硬币数、Armstrong 判定）。

三件彼此独立、无依赖，只用标准库：

- ``n_queens(n)``：n×n 棋盘上 n 个皇后互不攻击的摆法总数（域 n ∈ [1, 8]）。
- ``min_coins(coins, amount)``：凑出 amount 的最少硬币数；凑不出返回 -1；
  amount = 0 返回 0（面额为互不相同的正整数，amount ∈ [0, 1000]）。
- ``is_armstrong(n)``：判定 n 是否等于其十进制各位的 k 次幂之和
  （k 为位数，域 n ∈ [0, 99999]）。

注意：本模块与 kaprekar（排序例程）、happy（平方和迭代）规则全异，
规格自成一体、不互引。
"""

__all__ = ["n_queens", "min_coins", "is_armstrong"]


def n_queens(n: int) -> int:
    """返回 n×n 棋盘上 n 个皇后互不攻击的摆法总数。

    域口径：n ∈ [1, 8]。按行逐行放置，用列、主对角线、副对角线
    三个占用集合做回溯计数。
    """
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 8:
        raise ValueError("n must be an int in [1, 8], got %r" % (n,))
    total = 0
    columns = set()
    diag_main = set()   # r - c 常量
    diag_anti = set()   # r + c 常量

    def place(row: int) -> None:
        nonlocal total
        if row == n:
            total += 1
            return
        for col in range(n):
            main = row - col
            anti = row + col
            if col in columns or main in diag_main or anti in diag_anti:
                continue
            columns.add(col)
            diag_main.add(main)
            diag_anti.add(anti)
            place(row + 1)
            columns.remove(col)
            diag_main.remove(main)
            diag_anti.remove(anti)

    place(0)
    return total


def min_coins(coins: list[int], amount: int) -> int:
    """凑出 amount 的最少硬币数；凑不出返回 -1；amount = 0 返回 0。

    面额为互不相同的正整数（可乱序），amount ∈ [0, 1000]。
    贪心在一般面额下不成立（如 [1, 3, 4] 凑 6 贪心 3 枚、正解 2 枚），
    故按动态规划逐金额求最小枚数。
    """
    if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
        raise ValueError("amount must be a non-negative int, got %r" % (amount,))
    for coin in coins:
        if not isinstance(coin, int) or isinstance(coin, bool) or coin <= 0:
            raise ValueError("coins must be positive ints, got %r" % (coin,))
    if amount == 0:
        return 0
    unreachable = amount + 1  # 大于任何可行枚数的哨兵
    best = [0] + [unreachable] * amount
    for target in range(1, amount + 1):
        for coin in coins:
            if coin <= target and best[target - coin] + 1 < best[target]:
                best[target] = best[target - coin] + 1
    return -1 if best[amount] >= unreachable else best[amount]


def is_armstrong(n: int) -> bool:
    """判定 n 是否为 Armstrong 数：等于其十进制各位的 k 次幂之和（k 为位数）。

    域口径：n ∈ [0, 99999]。0 视为一位数，0^1 == 0，故返回 True。
    """
    if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= 99999:
        raise ValueError("n must be an int in [0, 99999], got %r" % (n,))
    digits = [int(d) for d in str(n)]
    k = len(digits)
    return sum(d**k for d in digits) == n
