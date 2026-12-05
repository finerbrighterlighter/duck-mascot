"""Quack duck: the master duck with a beak a page can open with CSS.

The closed beak is split into two halves at mid height. Groups (inline SVG):
  <g id="beak-mouth">  dark wedge behind the beak, opacity 0; fills the gap at OPEN_DEG
  <g id="beak-lower">  lower half; transform-origin="<hinge>" (presentation attribute, CSP-safe) so `rotate(OPEN_DEG deg)` opens it
  <g id="beak-upper">  upper half, never moves
  <g id="sound">       "quack" sound lines at the beak tip, opacity 0
At 0 degrees and with mouth and sound hidden, the file looks like the master duck.
Filled files use a kit palette; blueprint files draw the same groups as lines.
"""
from __future__ import annotations

import copy
import math
import re
from dataclasses import replace

from .colour import palette_tones
from .geometry import box_faces, project, split_face
from .model import Model, Part
from .ops import apply_variant
from .render import items_of
from .sort import depth_order

OPEN_DEG = 18
# One quack, in ms. Shared by the kit CSS, the duck builder and its downloads.
# quack.mp3 starts 5 ms into the file, peaks at 35 ms and ends at 160 ms:
# start it on the frame where the beak starts to open.
TIMING = {"openMs": 80, "holdMs": 120, "closeMs": 80, "soundStartMs": 0, "soundPeakMs": 35, "soundEndMs": 160}
FILLED = {"quack": "duck", "quack-station": "station", "quack-navy": "navy"}
LINES = {"quack-blueprint": "#00205b", "quack-blueprint-white": "#ffffff"}
MARGIN = 8


def _xy(p, m: Model):
    return project(p, m.unit, m.origin_px)


def _f(v: float) -> str:
    r = round(v, 1)
    return str(int(r)) if r == int(r) else str(r)


def _d(xy, close=True) -> str:
    return "M" + "L".join(f"{_f(x)} {_f(y)}" for x, y in xy) + ("Z" if close else "")


def _rot(pt, c, deg):
    a = math.radians(deg)
    x, y = pt[0] - c[0], pt[1] - c[1]
    return (c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a))


def _hull(pts):
    pts = sorted(set(pts))
    def half(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    lo, up = half(pts), half(pts[::-1])
    return lo[:-1] + up[:-1]


def split_beak(model: Model) -> tuple[Model, dict]:
    """Replace the beak with beak_lower + beak_upper (split at mid height). Returns geometry for hinge, mouth, sound."""
    m = copy.deepcopy(model)
    beak = m.parts.pop("beak")
    (b,) = beak.boxes
    (x0, y0, z0), (sx, sy, sz) = b.origin, b.size
    zs = z0 + sz / 2
    lower = replace(b, size=(sx, sy, sz / 2))
    upper = replace(b, origin=(x0, y0, zs), size=(sx, sy, sz / 2))
    m.parts["beak_lower"] = Part("beak_lower", [lower], [], beak.explode, {})
    m.parts["beak_upper"] = Part("beak_upper", [upper], [], beak.explode, dict(beak.anchors))
    geo = {"split": [(x0, y0, zs), (x0 + sx, y0, zs), (x0 + sx, y0 + sy, zs), (x0, y0 + sy, zs)],
           "hinge": (x0, y0 + sy / 2, zs), "tip": (x0 + sx, y0 + sy / 2, zs), "back": (x0, y0 + sy / 2, zs)}
    return m, geo


def _sound(tip, direction, r0):
    """Three arcs fanning out from the beak tip along the beak direction."""
    ang = math.atan2(direction[1], direction[0])
    out = []
    for k, r in enumerate((r0, r0 * 1.7, r0 * 2.4)):
        a0, a1 = ang - math.radians(32), ang + math.radians(32)
        p0 = (tip[0] + r * math.cos(a0), tip[1] + r * math.sin(a0))
        p1 = (tip[0] + r * math.cos(a1), tip[1] + r * math.sin(a1))
        out.append((f"M{_f(p0[0])} {_f(p0[1])}A{_f(r)} {_f(r)} 0 0 1 {_f(p1[0])} {_f(p1[1])}", [p0, p1,
                    (tip[0] + r * math.cos(ang), tip[1] + r * math.sin(ang))]))
    return out


def _build(model: Model, geo: dict, tones: dict | None, ink: str | None, want_pieces: bool = False):
    """One SVG body. tones -> filled faces; ink -> blueprint lines."""
    H = _xy(geo["hinge"], model)
    tip, back = _xy(geo["tip"], model), _xy(geo["back"], model)
    split = [_xy(p, model) for p in geo["split"]]
    mouth = _hull(split + [_rot(p, H, OPEN_DEG) for p in split])
    direction = (tip[0] - back[0], tip[1] - back[1])
    sound = _sound((tip[0] + direction[0] * 0.12, tip[1] + direction[1] * 0.12), direction, math.hypot(*direction) * 0.28)

    items, flats = items_of(model)
    index = {id(it): i for i, it in enumerate(items)}
    runs: list[tuple[str, list[str]]] = []
    allxy = []
    lower_xy = []
    for it in depth_order(items):
        key = {"beak_lower": "beak-lower", "beak_upper": "beak-upper"}.get(it.part, "")
        if not runs or runs[-1][0] != key:
            runs.append((key, []))
        shapes = runs[-1][1]
        flat = flats.get(index[id(it)])
        if flat is not None:
            xy = [_xy(p, model) for p in flat.points]; allxy += xy
            if tones:
                c = tones[flat.role][flat.tone]
                shapes.append(f'<path fill="{c}" stroke="{c}" d="{_d(xy)}"/>')
            else:
                shapes.append(f'<path stroke-width="1.5" d="{_d(xy)}"/>')
            continue
        t = tones[it.box.role] if tones else None
        outl, diags = [], []
        for face in box_faces(it.box):
            xy = [_xy(p, model) for p in face.corners]; allxy += xy
            if key == "beak-lower":
                lower_xy += xy
            split_kind, k0, k1 = it.box.face_spec(face.kind)
            if not tones:
                outl.append(_d(xy))
                if k0 != k1:  # two-tone face: its split line, dashed, as in the kit's blueprint style
                    tri0, _ = split_face(face, split_kind)
                    diags.append(_d([_xy(tri0[0], model), _xy(tri0[2], model)], close=False))
                continue
            if t[k0] == t[k1]:
                shapes.append(f'<path fill="{t[k0]}" stroke="{t[k0]}" d="{_d(xy)}"/>')
                continue
            for tri, tone in zip(split_face(face, split_kind), (k0, k1)):
                txy = [_xy(p, model) for p in tri]
                shapes.append(f'<path fill="{t[tone]}" stroke="{t[tone]}" d="{_d(txy)}"/>')
        if not tones:
            shapes.append(f'<path stroke-width="2" d="{"".join(outl)}"/>')
            if diags:
                shapes.append(f'<path stroke-width="1" stroke-dasharray="4 4" d="{"".join(diags)}"/>')
    if [k for k, _ in runs if k].count("beak-lower") != 1 or [k for k, _ in runs if k].count("beak-upper") != 1:
        raise ValueError(f"beak halves are not contiguous in the depth order: {[k for k, _ in runs]}")

    mouth_fill = tones["eye"]["top0"] if tones else "none"
    mouth_el = (f'<path fill="{mouth_fill}" stroke="{mouth_fill}" d="{_d(mouth)}"/>' if tones
                else f'<path stroke-width="1.5" stroke-dasharray="4 4" d="{_d(mouth)}"/>')
    sound_ink = ink or tones["bill"]["right0"]
    sound_el = "".join(f'<path d="{d}"/>' for d, _ in sound)

    body = []
    for key, shapes in runs:
        if key == "beak-lower":
            body.append(f'<g id="beak-mouth" opacity="0">{mouth_el}</g>')
            body.append(f'<g id="beak-lower" transform-origin="{_f(H[0])}px {_f(H[1])}px">{"".join(shapes)}</g>')
        elif key:
            body.append(f'<g id="{key}">{"".join(shapes)}</g>')
        else:
            body.append("".join(shapes))
    body.append(f'<g id="sound" opacity="0" fill="none" stroke="{sound_ink}" stroke-width="5" stroke-linecap="round">{sound_el}</g>')

    pieces = {}
    for key, shapes in runs:
        if key:
            pieces[key] = "".join(shapes)
    pieces["beak-mouth"] = mouth_el
    pieces["sound"] = sound_el
    boxes = {"beak-mouth": mouth, "sound": [p for _, ps in sound for p in ps]}
    pts = allxy + mouth + [_rot(p, H, OPEN_DEG) for p in lower_xy] + [p for _, ps in sound for p in ps]
    x1, y1 = min(p[0] for p in pts) - MARGIN, min(p[1] for p in pts) - MARGIN
    x2, y2 = max(p[0] for p in pts) + MARGIN, max(p[1] for p in pts) + MARGIN
    view = [round(x1), round(y1), round(x2 - x1), round(y2 - y1)]
    hinge = (round(H[0], 1), round(H[1], 1))
    if want_pieces:
        return pieces, hinge, {k: [round(min(p[0] for p in v), 1), round(min(p[1] for p in v), 1),
                                   round(max(p[0] for p in v), 1), round(max(p[1] for p in v), 1)] for k, v in boxes.items()}, sound_ink
    return body, view, hinge


def quack_svgs(base0: Model, lib: dict, palettes: dict, variants: dict) -> tuple[dict, dict]:
    files, meta_files = {}, {}
    view = hinge = None
    for name, src in {**FILLED, **{k: "duck" for k in LINES}}.items():
        v = apply_variant(src, variants[src], base0, lib, palettes, fit=False)
        model, geo = split_beak(v.model)
        tones = palette_tones(v.palette) if name in FILLED else None
        body, view, hinge = _build(model, geo, tones, LINES.get(name))
        vb = " ".join(str(x) for x in view)
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{view[2]}" height="{view[3]}" '
                + ('stroke-width="0.75" stroke-linejoin="round">' if tones else
                   f'fill="none" stroke="{LINES[name]}" stroke-linejoin="round" stroke-linecap="round">'))
        note = (f"<!-- quack duck: rotate #beak-lower by {OPEN_DEG}deg around its transform-origin "
                f"(beak hinge {hinge[0]} {hinge[1]}), fade in #beak-mouth and #sound -->")
        files[name] = head + note + "".join(body) + "</svg>\n"
        meta_files[name] = {"file": f"quack/{name}.svg", "style": "fill" if tones else "blueprint",
                            "palette" if tones else "ink": FILLED.get(name) or LINES[name]}
    meta = {"viewBox": view, "hinge": list(hinge), "openDeg": OPEN_DEG,
            "ids": {"beakUpper": "beak-upper", "beakLower": "beak-lower", "mouth": "beak-mouth", "sound": "sound"},
            "timing": TIMING, "sound": "quack/quack.mp3",
            "css": (f"#beak-lower{{transition:transform {TIMING['openMs'] / 1000:g}s linear}} "
                    f"#beak-mouth,#sound{{transition:opacity {TIMING['openMs'] / 1000:g}s linear}} "
                    f".quacking #beak-lower{{transform:rotate({OPEN_DEG}deg)}} .quacking #beak-mouth,.quacking #sound{{opacity:1}}"),
            "files": meta_files}
    return files, meta


def beak_pieces(model: Model, tones: dict) -> dict:
    """The quack beak for one filled duck model (any unit and origin): inner markup per group,
    the hinge, the open angle, and boxes for framing. Used by the duck builder."""
    m, geo = split_beak(model)
    only = Model(m.unit, m.origin_px, {k: m.parts[k] for k in ("beak_lower", "beak_upper")})
    pieces, hinge, boxes, ink = _build(only, geo, tones, None, want_pieces=True)
    lower_box = []
    for g in ("beak-lower", "beak-upper"):
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", " ".join(re.findall(r' d="([^"]+)"', pieces[g])))]
        xs, ys = nums[0::2], nums[1::2]
        boxes[g] = [min(xs), min(ys), max(xs), max(ys)]
        if g == "beak-lower":
            lower_box = [_rot((x, y), hinge, OPEN_DEG) for x, y in zip(xs, ys)]
    boxes["open"] = [min(p[0] for p in lower_box), min(p[1] for p in lower_box), max(p[0] for p in lower_box), max(p[1] for p in lower_box)]
    return {"pieces": pieces, "hinge": list(hinge), "openDeg": OPEN_DEG, "boxes": boxes, "soundInk": ink}
