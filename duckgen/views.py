"""Orthographic views of a variant: front (from +x, the beak side), side (from +y) and top.

Each view draws one face kind per box (the face that looks at the viewer) with the same
two-tone split as the isometric duck, back to front by the box's depth on the view axis.
All three views of a model share one scale, so they line up on a character sheet.
"""
from __future__ import annotations

from .geometry import box_faces, split_face
from .model import Model
from .render import HEAD, _num

VIEWS = ("front", "side", "top")
# face kind, view axis (0=x, 1=y, 2=z), screen mapping (u right, v down) of a model point
_SPEC = {
    "front": ("right", 0, lambda p: (-p[1], -p[2])),
    "side": ("left", 1, lambda p: (p[0], -p[2])),
    "top": ("top", 2, lambda p: (p[0], p[1])),
}
SIZE, MARGIN = 512, 8


def _all_points(model: Model):
    for part in model.parts.values():
        for b in part.boxes:
            yield b.lo
            yield b.hi
        for f in part.flats:
            yield from f.points


def render_view(model: Model, tones: dict, view: str) -> str:
    kind, axis, to2d = _SPEC[view]
    pts = list(_all_points(model))
    extent = max(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))
    scale = (SIZE - 2 * MARGIN) / extent

    shapes = []  # (depth, is_flat, order, part, polygon points 3D, colour)
    order = 0
    for pname, part in model.parts.items():
        for b in part.boxes:
            face = next(f for f in box_faces(b) if f.kind == kind)
            split, k0, k1 = b.face_spec(kind)
            t = tones[b.role]
            if t[k0] == t[k1]:
                shapes.append((b.hi[axis], 0, order, pname, face.corners, t[k0]))
            else:
                for tri, key in zip(split_face(face, split), (k0, k1)):
                    shapes.append((b.hi[axis], 0, order, pname, tri, t[key]))
            order += 1
        for f in part.flats:
            vals = [p[axis] for p in f.points]
            if max(vals) - min(vals) < 1e-6:  # only flats that face this viewer
                shapes.append((vals[0], 1, order, pname, f.points, tones[f.role][f.tone]))
                order += 1
    shapes.sort(key=lambda s: (round(s[0], 3), s[1], s[2]))  # round: 270.70000000000005 == 270.7

    uv = [to2d(p) for s in shapes for p in s[4]]
    u1, u2 = min(u for u, _ in uv), max(u for u, _ in uv)
    v1, v2 = min(v for _, v in uv), max(v for _, v in uv)
    ou = SIZE / 2 - scale * (u1 + u2) / 2
    ov = SIZE / 2 - scale * (v1 + v2) / 2

    def pts2(points):
        return " ".join(f"{_num(ou + scale * u)},{_num(ov + scale * v)}" for u, v in (to2d(p) for p in points))

    runs: list[tuple[str, list[str]]] = []
    for _, _, _, pname, poly, colour in shapes:
        tag = f'<polygon points="{pts2(poly)}" fill="{colour}" stroke="{colour}"/>'
        if runs and runs[-1][0] == pname:
            runs[-1][1].append(tag)
        else:
            runs.append((pname, [tag]))
    seen: dict[str, int] = {}
    body = []
    for pname, tags in runs:
        seen[pname] = seen.get(pname, 0) + 1
        gid = pname if seen[pname] == 1 else f"{pname}-{seen[pname]}"
        body.append(f'<g id="{gid}">{"".join(tags)}</g>')
    return HEAD + "".join(body) + "</svg>\n"
