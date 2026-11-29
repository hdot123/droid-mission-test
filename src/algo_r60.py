"""第六十轮三个独立算法小组件：lifegame / intervals / isogram。

三件彼此独立、互不依赖，仅用标准库。
"""

from __future__ import annotations

__all__ = ["life_step", "merge_intervals", "is_isogram"]


def life_step(grid: list[list[int]], steps: int) -> list[list[int]]:
    """生命游戏演化：按 B3/S23 规则演化 ``steps`` 步，返回演化后的新网格。

    域口径：网格 ≤ 6×6、元素 0/1、steps ∈ [0, 10]；边界外按死细胞处理
    （不环绕）。入参网格不被改动。
    """
    rows = len(grid)
    cols = len(grid[0]) if rows > 0 else 0
    current = [list(row) for row in grid]
    for _ in range(steps if steps > 0 else 0):
        nxt = [[0] * cols for _ in range(rows)]
        for r in range(rows):
            for c in range(cols):
                live = 0
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr == 0 and dc == 0:
                            continue
                        nr = r + dr
                        nc = c + dc
                        if 0 <= nr < rows and 0 <= nc < cols:
                            live += current[nr][nc]
                if current[r][c] == 1:
                    # 活细胞：2 或 3 个活邻居则存活，否则死。
                    nxt[r][c] = 1 if live in (2, 3) else 0
                elif live == 3:
                    # 死细胞：恰好 3 个活邻居则诞生。
                    nxt[r][c] = 1
        current = nxt
    return current


def merge_intervals(iv: list[list[int]]) -> list[list[int]]:
    """合并重叠或相接的区间，结果按起点升序返回。

    域口径：区间 ``[start, end]`` 为整数且 start ≤ end，个数 ≤ 20；
    重叠或相接（end == 后者 start）即合并；空入空出。输入可乱序，
    合并可链式传递。
    """
    if not iv:
        return []
    ordered = sorted((list(pair) for pair in iv), key=lambda p: p[0])
    merged = [ordered[0]]
    for start, end in ordered[1:]:
        last = merged[-1]
        if start <= last[1]:
            if end > last[1]:
                last[1] = end
        else:
            merged.append([start, end])
    return merged


def is_isogram(s: str) -> bool:
    """判字符串中无重复字母即 True。

    域口径：大小写不敏感、只计字母（非字母字符忽略）；
    空串与无字母串为 True。
    """
    seen: set[str] = set()
    for ch in s:
        if not ch.isalpha():
            continue
        key = ch.lower()
        if key in seen:
            return False
        seen.add(key)
    return True
