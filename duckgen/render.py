"""SVG writer."""
from __future__ import annotations

import re

from .colour import palette_tones
from .geometry import box_faces, project, split_face
from .model import Box, Flat, Model
from .sort import PlacedBox, depth_order

HEAD = ('<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512" '
        'stroke-width="0.75" stroke-linejoin="round">')


def _num(v: float) -> str:
    r = round(v * 2) / 2
    return str(int(r)) if r == int(r) else str(r)


def _pts(points, model: Model) -> str:
    return " ".join(",".join(_num(c) for c in project(p, model.unit, model.origin_px)) for p in points)


def _flat_box(f: Flat) -> Box:
    lo = tuple(min(p[i] for p in f.points) for i in range(3))
    hi = tuple(max(p[i] for p in f.points) for i in range(3))
    return Box(lo, tuple(h - l for h, l in zip(hi, lo)), f.role, {})


def items_of(model: Model) -> tuple[list[PlacedBox], dict[int, Flat]]:
    items, flats = [], {}
    for part in model.parts.values():
        for b in part.boxes:
            items.append(PlacedBox(part.name, b))
        for f in part.flats:
            flats[len(items)] = f
            items.append(PlacedBox(part.name, _flat_box(f)))
    return items, flats


def screen_bounds(model: Model) -> tuple[float, float, float, float]:
    """(min px, min py, max px, max py) of every box corner and flat point."""
    pts = []
    for part in model.parts.values():
        for b in part.boxes:
            (x1, y1, z1), (x2, y2, z2) = b.lo, b.hi
            pts += [(x, y, z) for x in (x1, x2) for y in (y1, y2) for z in (z1, z2)]
        for f in part.flats:
            pts += list(f.points)
    xy = [project(p, model.unit, model.origin_px) for p in pts]
    return (min(p[0] for p in xy), min(p[1] for p in xy), max(p[0] for p in xy), max(p[1] for p in xy))


def _poly(points: str, colour: str) -> str:
    return f'<polygon points="{points}" fill="{colour}" stroke="{colour}"/>'


def _d(points, model: Model, close: bool = True) -> str:
    """Compact path data in whole pixels: 'M x y x y ... Z' (implicit line-to)."""
    xy = [project(p, model.unit, model.origin_px) for p in points]
    return "M" + " ".join(f"{round(x)} {round(y)}" for x, y in xy) + ("Z" if close else "")


def _area(points, model: Model) -> float:
    xy = [project(p, model.unit, model.origin_px) for p in points]
    return abs(sum(xy[i][0] * xy[i - 1][1] - xy[i - 1][0] * xy[i][1] for i in range(len(xy)))) / 2


DIAGONAL_MIN_AREA = 900  # px²: smaller faces get no dashed diagonal (noise at that size)


def blueprint_svg(model: Model, ink: str) -> str:
    """Blueprint line drawing of a model: every visible box face outlined (2 px), its split
    diagonal dashed (1 px), flats outlined (1.5 px). Lines only, transparent background.
    Same canvas and placement as the filled render of the same model."""
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512" '
            f'fill="none" stroke="{ink}" stroke-linejoin="round">')
    body = []
    for name, part in model.parts.items():
        faces, diags, flats = [], [], []
        for b in part.boxes:
            for face in box_faces(b):
                faces.append(_d(face.corners, model))
                if _area(face.corners, model) >= DIAGONAL_MIN_AREA:
                    tri = split_face(face, b.face_spec(face.kind)[0])[0]
                    diags.append(_d((tri[0], tri[2]), model, close=False))
        for f in part.flats:
            flats.append(_d(f.points, model))
        paths = []
        if faces:
            paths.append(f'<path stroke-width="2" d="{"".join(faces)}"/>')
        if diags:
            paths.append(f'<path stroke-width="1" stroke-dasharray="4 4" d="{"".join(diags)}"/>')
        if flats:
            paths.append(f'<path stroke-width="1.5" d="{"".join(flats)}"/>')
        body.append(f'<g id="{name}">{"".join(paths)}</g>')
    return head + "".join(body) + "</svg>\n"


def _line_shapes(item: PlacedBox, flat: Flat | None, model: Model, ink: str) -> list[str]:
    """One part drawn in the blueprint line style inside a filled render (e.g. imputed parts)."""
    if flat is not None:
        return [f'<path fill="none" stroke="{ink}" stroke-width="1.5" d="{_d(flat.points, model)}"/>']
    faces, diags = [], []
    for face in box_faces(item.box):
        faces.append(_d(face.corners, model))
        if _area(face.corners, model) >= DIAGONAL_MIN_AREA:
            tri = split_face(face, item.box.face_spec(face.kind)[0])[0]
            diags.append(_d((tri[0], tri[2]), model, close=False))
    out = [f'<path fill="none" stroke="{ink}" stroke-width="2" d="{"".join(faces)}"/>']
    if diags:
        out.append(f'<path fill="none" stroke="{ink}" stroke-width="1" stroke-dasharray="4 4" d="{"".join(diags)}"/>')
    return out


def _shapes(item: PlacedBox, flat: Flat | None, model: Model, tones, style: str = "fill") -> list[str]:
    if flat is not None:
        return [_poly(_pts(flat.points, model), tones[flat.role][flat.tone])]
    out = []
    t = tones[item.box.role]
    for face in box_faces(item.box):
        split, k0, k1 = item.box.face_spec(face.kind)
        if t[k0] == t[k1]:
            out.append(_poly(_pts(face.corners, model), t[k0]))
            continue
        for tri, key in zip(split_face(face, split), (k0, k1)):
            out.append(_poly(_pts(tri, model), t[key]))
    return out


TILE_SCALE = 0.75


def render(model: Model, tones: dict[str, dict[str, str]], style: str = "fill") -> str:
    svg = _render(model, tones, style)
    if model.tile is None:
        return svg
    # A solid square first, behind every part (no stroke from the root). The duck sits at
    # TILE_SCALE in the centre, so the tile shows a margin round it, as the site's Name tile does.
    head_end, tail = svg.index(">") + 1, svg.rindex("</svg>")
    off = _num(256 * (1 - TILE_SCALE))
    return (svg[:head_end] + f'<rect width="512" height="512" fill="{model.tile}" stroke="none"/>'
            f'<g transform="translate({off} {off}) scale({TILE_SCALE})">' + svg[head_end:tail] + "</g>" + svg[tail:])


def _render(model: Model, tones: dict[str, dict[str, str]], style: str = "fill") -> str:
    if style == "outline":
        return blueprint_svg(model, tones["shadow"]["top0"])
    if model.split is not None and style == "fill":
        return _split_render(model, tones)
    return HEAD + _body(model, tones, style) + "</svg>\n"


def _split_render(model: Model, tones) -> str:
    """The duck cut into equal vertical bands across its width (or across split_parts), one palette per band.
    One clip path per band; the outer bands reach the canvas edges. Band i > 0 prefixes
    its group ids with 's<i>~', so ids stay unique."""
    span = model if model.split_parts is None else Model(
        model.unit, model.origin_px, {k: v for k, v in model.parts.items() if k in model.split_parts})
    x1, _, x2, _ = screen_bounds(span)
    n = len(model.split)
    cuts = [0.0] + [x1 + (x2 - x1) * i / n for i in range(1, n)] + [512.0]
    defs, groups = [], []
    for i, pal in enumerate(model.split):
        lo, hi = _num(cuts[i]), _num(cuts[i + 1])
        defs.append(f'<clipPath id="band{i}"><rect x="{lo}" width="{_num(float(hi) - float(lo))}" height="512"/></clipPath>')
        body = _cull(_body(model, palette_tones(pal), "fill"), float(lo), float(hi))
        if i:
            body = body.replace('<g id="', f'<g id="s{i}~')
        groups.append(f'<g clip-path="url(#band{i})">{body}</g>')
    return HEAD + "<defs>" + "".join(defs) + "</defs>" + "".join(groups) + "</svg>\n"


_POLY = re.compile(r'<polygon points="([^"]*)"[^>]*/>')


def _cull(body: str, lo: float, hi: float) -> str:
    """Drop the polygons that lie fully outside the band [lo, hi], then the empty groups."""
    def keep(m):
        xs = [float(pt.split(",")[0]) for pt in m.group(1).split()]
        return m.group(0) if max(xs) > lo and min(xs) < hi else ""
    return re.sub(r'<g id="[^"]*"></g>', "", _POLY.sub(keep, body))


def _body(model: Model, tones, style: str) -> str:
    items, flats = items_of(model)
    index = {id(it): i for i, it in enumerate(items)}
    ordered = depth_order(items)
    runs: list[tuple[str, list[str]]] = []
    for it in ordered:
        if it.part in model.lines:
            shapes = _line_shapes(it, flats.get(index[id(it)]), model, tones["prop_dark"]["top0"])
        else:
            shapes = _shapes(it, flats.get(index[id(it)]), model, tones, style)
        if runs and runs[-1][0] == it.part:
            runs[-1][1].extend(shapes)
        else:
            runs.append((it.part, shapes))
    seen: dict[str, int] = {}
    body = []
    for part, shapes in runs:
        seen[part] = seen.get(part, 0) + 1
        gid = part if seen[part] == 1 else f"{part}-{seen[part]}"
        body.append(f'<g id="{gid}">{"".join(shapes)}</g>')
    if style == "labels":
        body.append(_labels(model, tones["prop_dark"]["top0"]))
    return "".join(body)


def _label_name(part: str) -> str:
    return part[:-2] if part.endswith(("_l", "_r")) else part


def _labels(model: Model, ink: str) -> str:
    groups: dict[str, list] = {}
    for name in model.parts:
        sub = Model(model.unit, model.origin_px, {name: model.parts[name]})
        groups.setdefault(_label_name(name), []).append(screen_bounds(sub))
    out = []
    for label, bounds in groups.items():
        x = sum((b[0] + b[2]) / 2 for b in bounds) / len(bounds)
        y = sum((b[1] + b[3]) / 2 for b in bounds) / len(bounds)
        x, y = min(max(x, 30), 482), min(max(y + 5, 16), 504)
        out.append(f'<text x="{_num(x)}" y="{_num(y)}" font-family="system-ui, sans-serif" font-size="14" '
                   f'text-anchor="middle" fill="{ink}" stroke="#ffffff" stroke-width="3" paint-order="stroke">{label}</text>')
    return '<g id="labels">' + "".join(out) + "</g>"
