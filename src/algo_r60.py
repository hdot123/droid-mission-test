"""Round 60 work order A components: exprcalc, spiral, palperm.

Three independent implementations, standard library only, no cross-calls.
"""


def eval_expr(expr: str) -> int:
    """Evaluate an infix integer expression with truncation-toward-zero division.

    Grammar (arithmetic convention):
      expr    := term (('+' | '-') term)*
      term    := factor (('*' | '/') factor)*
      factor  := '-' factor | primary
      primary := number | '(' expr ')'

    Unary minus binds tighter than binary +/- and */, so ``-7*2`` is ``-14``
    and ``-a/b`` divides the negated value. Division truncates toward zero
    (``-7/2 == -3``), unlike Python's floor division.

    Domain: length <= 40, every intermediate result has absolute value <= 1e9,
    every divisor is nonzero.
    """
    i = 0
    n = len(expr)

    def parse_expr() -> int:
        nonlocal i
        value = parse_term()
        while i < n and expr[i] in "+-":
            op = expr[i]
            i += 1
            rhs = parse_term()
            value = value + rhs if op == "+" else value - rhs
        return value

    def parse_term() -> int:
        nonlocal i
        value = parse_factor()
        while i < n and expr[i] in "*/":
            op = expr[i]
            i += 1
            rhs = parse_factor()
            if op == "*":
                value = value * rhs
            else:
                value = int(value / rhs)  # truncation toward zero
        return value

    def parse_factor() -> int:
        nonlocal i
        if expr[i] == "-":
            i += 1
            return -parse_factor()
        if expr[i] == "(":
            i += 1
            value = parse_expr()
            i += 1  # consume ')'
            return value
        start = i
        while i < n and expr[i].isdigit():
            i += 1
        return int(expr[start:i])

    return parse_expr()


def spiral_matrix(n: int) -> list[list[int]]:
    """Generate an n x n matrix filled with 1..n*n, clockwise, spiraling inward.

    Domain: n in [1, 10].
    """
    grid = [[0] * n for _ in range(n)]
    num = 1
    left, right = 0, n - 1
    top, bottom = 0, n - 1
    while left <= right and top <= bottom:
        for col in range(left, right + 1):
            grid[top][col] = num
            num += 1
        top += 1
        for row in range(top, bottom + 1):
            grid[row][right] = num
            num += 1
        right -= 1
        if top <= bottom:
            for col in range(right, left - 1, -1):
                grid[bottom][col] = num
                num += 1
            bottom -= 1
        if left <= right:
            for row in range(bottom, top - 1, -1):
                grid[row][left] = num
                num += 1
            left += 1
    return grid


def can_palindrome(s: str) -> bool:
    """Return True iff some rearrangement of s is a palindrome.

    Case-sensitive: 'Aa' has two odd-frequency characters. Empty string is True.
    """
    counts: dict[str, int] = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    odd = 0
    for freq in counts.values():
        if freq % 2 == 1:
            odd += 1
            if odd > 1:
                return False
    return True
