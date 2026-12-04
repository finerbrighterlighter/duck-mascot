import json
import re
from pathlib import Path

import pytest

from duckgen.colour import load_palettes, palette_tones
from duckgen.model import load_model
from duckgen.ops import apply_variant
from duckgen.render import render, screen_bounds
from duckgen.geometry import project

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
PALS = load_palettes(ROOT / "model" / "palettes.json")
LIB = json.loads((ROOT / "model" / "parts_lib.json").read_text())
VARIANTS = json.loads((ROOT / "model" / "variants.json").read_text())
CUBE = {"swaps": {}, "props": {"cube": {"boxes": [{"origin": [-10, -10, 0], "size": [20, 20, 20], "role": "prop_accent",
                                                   "diag": {"top": "a", "left": "a", "right": "a"}}]}}}


def var(name, spec=None, lib=LIB):
    return apply_variant(name, spec if spec is not None else VARIANTS[name], BASE, lib, PALS)


def svg_of(v):
    return render(v.model, palette_tones(v.palette), v.style)


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts
    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out
    lower, upper = half(pts), half(reversed(pts))
    return lower[:-1] + upper[:-1]


def area(poly):
    return abs(sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly)))) / 2


def clip(subject, clipper):
    def inside(p, a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0
    def inter(p, q, a, b):
        x1, y1, x2, y2, x3, y3, x4, y4 = *p, *q, *a, *b
        d = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / d
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    out = subject
    for i in range(len(clipper)):
        a, b = clipper[i - 1], clipper[i]
        inp, out = out, []
        for j in range(len(inp)):
            p, q = inp[j - 1], inp[j]
            if inside(q, a, b):
                if not inside(p, a, b):
                    out.append(inter(p, q, a, b))
                out.append(q)
            elif inside(p, a, b):
                out.append(inter(p, q, a, b))
        if not out:
            return []
    return out


def part_hull(model, name):
    p = model.parts[name]
    pts = []
    for b in p.boxes:
        (x1, y1, z1), (x2, y2, z2) = b.lo, b.hi
        pts += [(x, y, z) for x in (x1, x2) for y in (y1, y2) for z in (z1, z2)]
    for f in p.flats:
        pts += list(f.points)
    h = hull([project(q, model.unit, model.origin_px) for q in pts])
    return h if area(h) > 0 and (h[1][0] - h[0][0]) * (h[2][1] - h[0][1]) - (h[1][1] - h[0][1]) * (h[2][0] - h[0][0]) > 0 else h[::-1]


def test_exploded_parts_do_not_overlap():
    m = var("exploded").model
    names = [n for n, p in m.parts.items() if p.boxes or n == "shadow"]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ha, hb = part_hull(m, a), part_hull(m, b)
            inter = clip(ha, hb)
            share = area(inter) / min(area(ha), area(hb)) if len(inter) >= 3 else 0
            assert share < 0.02, f"{a} and {b} overlap {share:.1%}"


def test_exploded_eyes_leave_the_head_face():
    m = var("exploded").model
    head_x2 = m.parts["head"].boxes[0].hi[0]
    for eye in ("eye_l", "eye_r"):
        assert min(q[0] for f in m.parts[eye].flats for q in f.points) > head_x2 + 5


@pytest.mark.parametrize("name", ["exploded", "blueprint", "parts-sheet"])
def test_deconstruction_fits_canvas(name):
    v = var(name)
    x1, y1, x2, y2 = screen_bounds(v.model)
    assert 0 <= x1 and 0 <= y1 and x2 <= 512 and y2 <= 512


def test_master_is_not_refitted():
    assert var("duck").model.unit == BASE.unit and var("duck").model.origin_px == BASE.origin_px


def test_explode_mirror_prop_combo_sorts():
    v = var("combo", {"mirror": True, "explode": 1.0, "add": [{"prop": "cube", "at": "head.top"}]}, lib=CUBE)
    s = svg_of(v)
    assert s.index('<g id="head">') < s.index('<g id="cube">')  # the prop flies with the head
    m = v.model
    assert m.parts["cube"].boxes[0].lo[2] >= m.parts["head"].boxes[0].hi[2] - 1e-6
    flat = svg_of(var("combo2", {"mirror": True, "add": [{"prop": "cube", "at": "head.top"}]}, lib=CUBE))
    assert flat.index('<g id="head">') < flat.index('<g id="beak">')


def test_blueprint_has_no_fills():
    s = svg_of(var("blueprint"))
    polys = re.findall(r"<polygon [^>]*/>", s)
    assert polys and all('fill="none"' in p for p in polys)
    assert all('stroke="#00205b"' in p for p in polys)


def test_parts_sheet_labels():
    v = var("parts-sheet")
    s = svg_of(v)
    texts = re.findall(r'<text x="([\d.]+)" y="([\d.]+)"[^>]*>([^<]+)</text>', s)
    assert sorted(t[2] for t in texts) == sorted({"head", "beak", "eye", "body", "tail", "foot", "shadow"})
    for x, y, _ in texts:
        assert 0 <= float(x) <= 512 and 0 <= float(y) <= 512


@pytest.mark.parametrize("name, ink", [
    ("blueprint", "#00205b"),
    ("blueprint-white", "#ffffff"),
    ("blueprint-yellow", "#ffdc00"),
    ("blueprint-red", "#ba0c2f"),
    ("blueprint-ink", "#6e6e6e"),
])
def test_blueprint_colours(name, ink):
    s = svg_of(var(name))
    polys = re.findall(r"<polygon [^>]*/>", s)
    assert polys and all('fill="none"' in p and f'stroke="{ink}"' in p for p in polys)


def test_sheet_shows_blueprint_colours():
    from duckgen.sheet import GROUPS
    assert [v for v in GROUPS["Deconstruction"] if v.startswith("blueprint")] == [
        "blueprint", "blueprint-white", "blueprint-yellow", "blueprint-red", "blueprint-ink"]
