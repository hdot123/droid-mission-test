"""Round 60 widgets: lifegame, intervals, isogram.

Three independent functions, standard library only, no cross-dependencies.
"""

__all__ = ["life_step", "merge_intervals", "is_isogram"]


def life_step(grid: list[list[int]], steps: int) -> list[list[int]]:
    """Evolve ``grid`` for ``steps`` generations under Conway B3/S23 rules.

    Domain: grid is at most 6x6 of 0/1 values, ``steps`` in [0, 10].
    Cells outside the boundary count as dead (no wrap-around).
    Returns the new grid; the input grid is never mutated.
    """
    current = [row[:] for row in grid]
    if steps <= 0 or not current or not current[0]:
        return current
    rows = len(current)
    cols = len(current[0])
    for _ in range(steps):
        nxt = [[0] * cols for _ in range(rows)]
        for r in range(rows):
            for c in range(cols):
                alive = 0
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr == 0 and dc == 0:
                            continue
                        nr = r + dr
                        nc = c + dc
                        if 0 <= nr < rows and 0 <= nc < cols and current[nr][nc]:
                            alive += 1
                if current[r][c]:
                    nxt[r][c] = 1 if alive in (2, 3) else 0
                else:
                    nxt[r][c] = 1 if alive == 3 else 0
        current = nxt
    return current


def merge_intervals(iv: list[list[int]]) -> list[list[int]]:
    """Merge overlapping or adjacent 1-D intervals, sorted by start.

    ``[start, end]`` pairs of integers with ``start <= end``; touching
    intervals (``end == next start``) merge. Empty input returns empty
    output. The input list is not mutated.
    """
    if not iv:
        return []
    ordered = sorted(([s, e] for s, e in iv), key=lambda p: p[0])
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
    """True when no letter repeats, ignoring case and non-letters."""
    seen: set[str] = set()
    for ch in s:
        if not ch.isalpha():
            continue
        low = ch.lower()
        if low in seen:
            return False
        seen.add(low)
    return True
