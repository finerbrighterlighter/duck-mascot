"""Painter's order for isometric boxes, by projected overlap."""
from __future__ import annotations

import heapq
from dataclasses import dataclass

from .model import Box


class CycleError(ValueError):
    """The boxes cannot be drawn back to front. The message names the parts."""


@dataclass(frozen=True)
class PlacedBox:
    part: str
    box: Box


def _ranges(b: Box):
    (x1, y1, z1), (x2, y2, z2) = b.lo, b.hi
    # The view direction is (1, 1, 1); x - y, x - z and y - z are constant along it.
    return ((x1 - y2, x2 - y1), (x1 - z2, x2 - z1), (y1 - z2, y2 - z1))


def _overlap(a: Box, b: Box, eps: float = 1e-9) -> bool:
    return all(lo1 < hi2 - eps and lo2 < hi1 - eps
               for (lo1, hi1), (lo2, hi2) in zip(_ranges(a), _ranges(b)))


def _behind(a: Box, b: Box, eps: float = 1e-9) -> bool:
    return any(ah <= bl + eps for ah, bl in zip(a.hi, b.lo))


def depth_order(items: list[PlacedBox], unit: float = 1.0, origin_px=(0.0, 0.0)) -> list[PlacedBox]:
    n = len(items)
    after: list[set[int]] = [set() for _ in range(n)]
    indeg = [0] * n
    for i in range(n):
        for j in range(i + 1, n):
            a, b = items[i].box, items[j].box
            if not _overlap(a, b):
                continue
            ab, ba = _behind(a, b), _behind(b, a)
            if ab and not ba:
                after[i].add(j)
            elif ba and not ab:
                after[j].add(i)
    for i in range(n):
        for j in after[i]:
            indeg[j] += 1
    ready = [i for i in range(n) if indeg[i] == 0]
    heapq.heapify(ready)
    out = []
    while ready:
        i = heapq.heappop(ready)  # ties keep model order
        out.append(items[i])
        for j in sorted(after[i]):
            indeg[j] -= 1
            if indeg[j] == 0:
                heapq.heappush(ready, j)
    if len(out) != n:
        stuck = sorted({items[i].part for i in range(n) if indeg[i] > 0})
        raise CycleError(f"cannot order parts: {', '.join(stuck)}")
    return out
