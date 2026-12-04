"""Isometric projection (true 30 degrees) and box faces."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .model import Box, Vec3

COS30 = math.cos(math.radians(30))


def project(p: Vec3, unit: float, origin_px: tuple[float, float]) -> tuple[float, float]:
    """x goes down-right, y goes down-left, z goes up."""
    x, y, z = p
    return (origin_px[0] + (x - y) * unit * COS30,
            origin_px[1] + (x + y) * unit * 0.5 - z * unit)


@dataclass(frozen=True)
class Face:
    kind: str  # top, left (+y), right (+x)
    corners: tuple[Vec3, Vec3, Vec3, Vec3]  # screen-clockwise, from the top-left corner


def box_faces(box: Box) -> list[Face]:
    (x1, y1, z1), (x2, y2, z2) = box.lo, box.hi
    return [
        Face("top", ((x1, y1, z2), (x2, y1, z2), (x2, y2, z2), (x1, y2, z2))),
        Face("left", ((x1, y2, z2), (x2, y2, z2), (x2, y2, z1), (x1, y2, z1))),
        Face("right", ((x2, y2, z2), (x2, y1, z2), (x2, y1, z1), (x2, y2, z1))),
    ]


def split_face(face: Face, diag: str):
    """'a' splits along corner 0 to 2, 'b' along corner 1 to 3. Returns (tone 0, tone 1) triangles."""
    c0, c1, c2, c3 = face.corners
    if diag == "a":
        return (c0, c1, c2), (c0, c2, c3)
    return (c1, c2, c3), (c1, c3, c0)
