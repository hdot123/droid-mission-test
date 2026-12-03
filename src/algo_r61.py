"""第六十一轮 C 单三件小组件：islands／groupanagrams／parenmatch。

三件彼此独立、无依赖：无共享 helper、无互相调用、仅用标准库（本模块实际零 import）。
"""


def count_islands(grid: list[list[int]]) -> int:
    """按四连通（上下左右）计 1 的连通分量个数。

    域口径：矩形网格 ≤ 8×8、元素 0/1；空网格返回 0。
    不修改入参网格。
    """
    if not grid:
        return 0
    rows = len(grid)
    cols = len(grid[0])
    seen: set[tuple[int, int]] = set()
    islands = 0
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] != 1 or (r, c) in seen:
                continue
            islands += 1
            stack = [(r, c)]
            seen.add((r, c))
            while stack:
                cr, cc = stack.pop()
                for nr, nc in (
                    (cr - 1, cc),
                    (cr + 1, cc),
                    (cr, cc - 1),
                    (cr, cc + 1),
                ):
                    if (
                        0 <= nr < rows
                        and 0 <= nc < cols
                        and (nr, nc) not in seen
                        and grid[nr][nc] == 1
                    ):
                        seen.add((nr, nc))
                        stack.append((nr, nc))
    return islands


def group_anagrams(words: list[str]) -> list[list[str]]:
    """按字母多重集分组（重复词各自入组）。

    域口径：words 为小写英文字母串、个数 ≤ 20、单长 ≤ 12。
    输出口径钉死：每组内升序、组间按组内首元素升序；空入空出。
    """
    buckets: dict[tuple[str, ...], list[str]] = {}
    for word in words:
        key = tuple(sorted(word))
        buckets.setdefault(key, []).append(word)
    groups = [sorted(bucket) for bucket in buckets.values()]
    groups.sort(key=lambda group: group[0])
    return groups


def is_balanced(s: str) -> bool:
    """括号正确嵌套匹配即 True。

    域口径：s 仅由 `(` `)` `[` `]` `{` `}` 六种字符组成、长度 ≤ 40；空串为 True。
    """
    opening_for = {")": "(", "]": "[", "}": "{"}
    stack: list[str] = []
    for ch in s:
        if ch in "([{":
            stack.append(ch)
        elif not stack or stack.pop() != opening_for[ch]:
            return False
    return not stack
