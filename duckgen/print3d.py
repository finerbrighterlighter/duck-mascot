"""Print-ready 3D: one connected solid per variant.

Some parts float on purpose (the tail above the body, sunglasses in front of the head) or
stand apart on the ground (a suitcase, a flag). A printer needs one piece, so this module
adds thin pillars and bars that join every loose group of boxes to the main body. Flats
(eyes, painted details) and the shadow are dropped: they are not solids.
"""
from __future__ import annotations

from .export3d import solid_boxes, stl_bytes
from .model import Box, Model

TOL = 0.01      # boxes closer than this touch
PILLAR = 12.0   # side of a support, in model units (1.2 mm printed)
EMBED = 1.0     # how far a support reaches into the boxes it joins
DIAG = {"top": "a", "left": "a", "right": "a"}


def variants_3d(variants: dict) -> list[str]:
    """Variants with a 3D model: filled ducks that are not exploded (props included)."""
    return [n for n, v in variants.items() if v.get("style", "fill") == "fill" and not v.get("explode")]


def _touch(a: Box, b: Box, tol: float = TOL) -> bool:
    return all(a.lo[i] <= b.hi[i] + tol and b.lo[i] <= a.hi[i] + tol for i in range(3))


def components(boxes: list[Box], tol: float = TOL) -> list[list[int]]:
    """Groups of box indices that touch or overlap, directly or through other boxes."""
    parent = list(range(len(boxes)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(boxes)):
        for j in range(i):
            if _touch(boxes[i], boxes[j], tol):
                parent[root(i)] = root(j)
    groups: dict[int, list[int]] = {}
    for i in range(len(boxes)):
        groups.setdefault(root(i), []).append(i)
    return list(groups.values())


def _gaps(a: Box, b: Box) -> list[float]:
    """Gap between two boxes per axis (0 where they overlap)."""
    return [max(b.lo[k] - a.hi[k], a.lo[k] - b.hi[k], 0.0) for k in range(3)]


def _connector(a: Box, b: Box) -> Box:
    """A thin box that joins a and b: centred on their overlap, spanning each gap."""
    lo, hi = [], []
    for k in range(3):
        o1, o2 = max(a.lo[k], b.lo[k]), min(a.hi[k], b.hi[k])
        if o2 >= o1:  # overlap on this axis: a thin side, centred on the overlap
            c = (o1 + o2) / 2
            lo.append(c - PILLAR / 2)
            hi.append(c + PILLAR / 2)
        else:  # a gap: span it, reaching a little into each box
            low, high = (a, b) if a.hi[k] < b.lo[k] else (b, a)
            lo.append(low.hi[k] - min(EMBED, low.size[k] / 2))
            hi.append(high.lo[k] + min(EMBED, high.size[k] / 2))
    return Box(tuple(lo), tuple(h - l for h, l in zip(hi, lo)), "plumage", DIAG)


def _cost(a: Box, b: Box):
    g = _gaps(a, b)
    pillar = g[0] == 0 and g[1] == 0 and a.lo[2] >= b.hi[2] - TOL  # a stands on b
    return (0 if pillar else 1, sum(v * v for v in g) ** 0.5)


def print_boxes(model: Model) -> list[Box]:
    """The model's solid boxes, then the supports that make them one piece."""
    boxes = solid_boxes(model)
    if not boxes:
        return boxes
    while True:
        comps = components(boxes)
        if len(comps) == 1:
            return boxes
        main = max(comps, key=lambda c: sum(boxes[i].size[0] * boxes[i].size[1] * boxes[i].size[2] for i in c))
        best = None
        for comp in comps:
            if comp is main:
                continue
            for i in comp:
                for j in main:
                    cost = _cost(boxes[i], boxes[j])
                    if best is None or cost < best[0]:
                        best = (cost, i, j)
        _, i, j = best
        boxes.append(_connector(boxes[i], boxes[j]))


def to_print_stl(model: Model) -> bytes:
    """Binary STL of one connected solid: boxes plus supports, no flats, no shadow."""
    return stl_bytes(print_boxes(model))
