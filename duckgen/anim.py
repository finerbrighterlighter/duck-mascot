"""Scroll duck: one inline SVG whose parts a page can move between assembled and exploded.

Each part is one <g id="dk-<part>" class="dk-part" style="--dx:..;--dy:..">. The offsets
(viewBox units) move the part from its assembled place to its place in the `exploded`
variant. Each group holds the filled faces (class dk-face) and the blueprint outlines
(class dk-line, stroke currentColor, hidden with opacity 0). The page CSS animates both.
"""
from __future__ import annotations

import copy

from .colour import palette_tones
from .geometry import COS30, box_faces, project, split_face
from .model import Model
from .ops import _move, apply_variant
from .render import _num, items_of, screen_bounds
from .sort import depth_order

CANVAS, MARGIN = 512, 8  # the framing of ops._fit, so full offsets match the exploded variant


def _offset(vec, unit: float) -> tuple[float, float]:
    ex, ey, ez = vec
    return (round((ex - ey) * unit * COS30, 1), round((ex + ey) * unit * 0.5 - ez * unit, 1))


def _view_box(model: Model) -> list[float]:
    x1, y1, x2, y2 = screen_bounds(model)
    if x1 >= 0 and y1 >= 0 and x2 <= CANVAS and y2 <= CANVAS:
        return [0, 0, CANVAS, CANVAS]
    k = min((CANVAS - 2 * MARGIN) / (x2 - x1), (CANVAS - 2 * MARGIN) / (y2 - y1), 1.0)
    side = CANVAS / k
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    return [round(cx - side / 2, 1), round(cy - side / 2, 1), round(side, 1), round(side, 1)]


def _d(points, model: Model) -> str:
    xy = [project(p, model.unit, model.origin_px) for p in points]
    return "M" + "L".join(f"{_num(x)} {_num(y)}" for x, y in xy) + "Z"


def _line(width: str, d: str, dash: bool = False) -> str:
    extra = ' stroke-dasharray="4 4"' if dash else ""
    return (f'<path class="dk-line" fill="none" stroke="currentColor" stroke-width="{width}"{extra} '
            f'vector-effect="non-scaling-stroke" opacity="0" d="{d}"/>')


def animatable(variants: dict) -> list[str]:
    """Base ducks a page can animate: one filled duck, not a deconstruction, no props, no copies."""
    return [n for n, v in variants.items()
            if v.get("style", "fill") == "fill" and not v.get("explode") and not v.get("add") and not v.get("copies") and not v.get("lines")
            and not v.get("split")]


def scroll_svg(name: str, base0: Model, lib: dict, palettes: dict, variants: dict) -> tuple[str, dict]:
    v = apply_variant(name, variants[name], base0, lib, palettes, fit=False)
    base = v.model
    tones = palette_tones(v.palette)
    factor = float(variants["exploded"].get("explode", 1.0))

    exploded = copy.deepcopy(base)
    exploded.parts = {n: _move(p, tuple(factor * e for e in p.explode)) for n, p in exploded.parts.items()}
    both = Model(base.unit, base.origin_px,
                 {**{f"a:{n}": p for n, p in base.parts.items()}, **{f"e:{n}": p for n, p in exploded.parts.items()}})
    view = _view_box(both)
    offsets = {n: _offset(tuple(factor * e for e in p.explode), base.unit) for n, p in base.parts.items()}

    items, flats = items_of(base)
    index = {id(it): i for i, it in enumerate(items)}
    # One group per run of a part in the depth order. A part that wraps round another
    # (headphones round the head) has two runs: dk-headphones and dk-headphones-2.
    runs: list[tuple[str, str]] = []  # (group key, part)
    faces: dict[str, list[str]] = {}
    outline: dict[str, list[str]] = {}
    diagonals: dict[str, list[str]] = {}
    for it in depth_order(items):
        part = it.part
        if not runs or runs[-1][1] != part:
            n = sum(1 for _, p in runs if p == part) + 1
            runs.append((part if n == 1 else f"{part}-{n}", part))
        key = runs[-1][0]
        flat = flats.get(index[id(it)])
        if flat is not None:
            c = tones[flat.role][flat.tone]
            d = _d(flat.points, base)
            faces.setdefault(key, []).append(f'<path class="dk-face" fill="{c}" stroke="{c}" d="{d}"/>')
            outline.setdefault(key, []).append(d)
            continue
        t = tones[it.box.role]
        for face in box_faces(it.box):
            split, k0, k1 = it.box.face_spec(face.kind)
            outline.setdefault(key, []).append(_d(face.corners, base))
            if t[k0] == t[k1]:
                faces.setdefault(key, []).append(
                    f'<path class="dk-face" fill="{t[k0]}" stroke="{t[k0]}" d="{_d(face.corners, base)}"/>')
                continue
            tri0, tri1 = split_face(face, split)
            for tri, tone in ((tri0, k0), (tri1, k1)):
                faces.setdefault(key, []).append(
                    f'<path class="dk-face" fill="{t[tone]}" stroke="{t[tone]}" d="{_d(tri, base)}"/>')
            diagonals.setdefault(key, []).append(_d((tri0[0], tri0[2]), base)[:-1])

    groups = []
    for key, part in runs:
        dx, dy = offsets[part]
        lines = _line("1.5", "".join(outline[key]))
        if diagonals.get(key):
            lines += _line("1", "".join(diagonals[key]), dash=True)
        groups.append(f'<g id="dk-{key}" class="dk-part" style="--dx:{dx:g};--dy:{dy:g}">'
                      f'{"".join(faces[key])}{lines}</g>')
    vb = " ".join(f"{v:g}" for v in view)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" stroke-width="0.75" '
           f'stroke-linejoin="round">' + "".join(groups) + "</svg>\n")

    line_colours = {}
    for name, v in variants.items():
        if v.get("style") == "outline" and "tile" not in v:  # a tile duck is a picture, not a line colour
            pal = palettes[v.get("palette", "classic")]
            line_colours[name] = v.get("recolour", {}).get("shadow", pal["shadow"]["base"]).lower()
    meta = {"viewBox": view,
            "parts": {k: {"dx": offsets[p][0], "dy": offsets[p][1]} for k, p in runs},
            "lineColours": line_colours}
    return svg, meta
