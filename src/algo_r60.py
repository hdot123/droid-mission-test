"""第六十轮 A 单三件小组件：exprcalc ＋ spiral ＋ palperm。

- ``eval_expr(expr)``：中缀整数表达式求值（非负十进制整数字面量、二元
  ``+ - * /``、括号、一元负号；空格可有可无；``/`` 为向零截断整除）。
- ``spiral_matrix(n)``：n×n 顺时针螺旋矩阵，1 起向内填数。
- ``can_palindrome(s)``：大小写敏感地判定某字符重排后能否成回文。

三件彼此独立、互不调用，仅用 Python 标准库。
"""

from collections import Counter

__all__ = ["eval_expr", "spiral_matrix", "can_palindrome"]


def eval_expr(expr: str) -> int:
    """中缀整数表达式求值（难度 H）。

    支持非负十进制整数字面量、二元 ``+ - * /``、括号、一元负号
    （可作用于字面量或括号组，按算术惯例结合）；空格可有可无；
    ``/`` 为向零截断整除（``-7/2 == -3``、``7/(0-2) == -3``），
    与 Python 的地板除 ``//`` 方向不同。

    域口径：表达式长度 ≤ 40、中间结果绝对值 ≤ 10⁹、除数恒非零
    （除零输入不在域内）。
    """
    text = expr
    pos = 0
    size = len(text)

    def trunc_div(dividend: int, divisor: int) -> int:
        # 向零截断：先取绝对值整除，再按两操作数符号回填负号。
        quotient = abs(dividend) // abs(divisor)
        return -quotient if (dividend < 0) != (divisor < 0) else quotient

    def skip_spaces() -> None:
        nonlocal pos
        while pos < size and text[pos] == " ":
            pos += 1

    def parse_primary() -> int:
        nonlocal pos
        skip_spaces()
        if pos < size and text[pos] == "(":
            pos += 1
            value = parse_expr()
            skip_spaces()
            if pos >= size or text[pos] != ")":
                raise ValueError("missing closing parenthesis")
            pos += 1
            return value
        start = pos
        while pos < size and "0" <= text[pos] <= "9":
            pos += 1
        if start == pos:
            raise ValueError("expected integer literal")
        return int(text[start:pos])

    def parse_factor() -> int:
        # 一元负号优先级高于二元乘除，右结合（如 -7、-(2-4)、10/-(2-4)）。
        nonlocal pos
        skip_spaces()
        if pos < size and text[pos] == "-":
            pos += 1
            return -parse_factor()
        return parse_primary()

    def parse_term() -> int:
        nonlocal pos
        value = parse_factor()
        while True:
            skip_spaces()
            if pos < size and text[pos] == "*":
                pos += 1
                value *= parse_factor()
            elif pos < size and text[pos] == "/":
                pos += 1
                value = trunc_div(value, parse_factor())
            else:
                return value

    def parse_expr() -> int:
        nonlocal pos
        value = parse_term()
        while True:
            skip_spaces()
            if pos < size and text[pos] == "+":
                pos += 1
                value += parse_term()
            elif pos < size and text[pos] == "-":
                pos += 1
                value -= parse_term()
            else:
                return value

    result = parse_expr()
    skip_spaces()
    if pos != size:
        raise ValueError("unexpected trailing characters")
    return result


def spiral_matrix(n: int) -> list[list[int]]:
    """生成 n×n 顺时针向内螺旋矩阵，1 起填数（难度 M）。

    域口径：n ∈ [1, 10]。
    """
    matrix = [[0] * n for _ in range(n)]
    top, bottom = 0, n - 1
    left, right = 0, n - 1
    value = 1
    while top <= bottom and left <= right:
        for col in range(left, right + 1):
            matrix[top][col] = value
            value += 1
        top += 1
        for row in range(top, bottom + 1):
            matrix[row][right] = value
            value += 1
        right -= 1
        if top <= bottom:
            for col in range(right, left - 1, -1):
                matrix[bottom][col] = value
                value += 1
            bottom -= 1
        if left <= right:
            for row in range(bottom, top - 1, -1):
                matrix[row][left] = value
                value += 1
            left += 1
    return matrix


def can_palindrome(s: str) -> bool:
    """逐字符计频次，频次为奇数的字符 ≤ 1 即可重排成回文（难度 L）。

    域口径：大小写敏感（``"Aa"`` 记两个奇数次字符）；空串为 True。
    """
    frequencies = Counter(s)
    odd_count = sum(count % 2 for count in frequencies.values())
    return odd_count <= 1
