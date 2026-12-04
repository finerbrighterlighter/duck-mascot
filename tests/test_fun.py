import json
from pathlib import Path

import pytest

from duckgen.colour import load_palettes, palette_tones
from duckgen.model import Model, load_model
from duckgen.ops import apply_variant
from duckgen.render import render, screen_bounds
from tests.conftest import raster

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
PALS = load_palettes(ROOT / "model" / "palettes.json")
LIB = json.loads((ROOT / "model" / "parts_lib.json").read_text())
VARIANTS = json.loads((ROOT / "model" / "variants.json").read_text())
FUN = ["blink", "quack", "sleep", "headphones", "book", "suitcase", "grad-cap", "party-hat", "left", "chonk"]
PROPS = {"headphones": ("headphones", "head"), "book": ("book", "body"), "suitcase": ("suitcase", "foot_l"),
         "grad-cap": ("grad_cap", "head"), "party-hat": ("party_hat", "head"), "sleep": ("zzz", "head")}


def var(name):
    return apply_variant(name, VARIANTS[name], BASE, LIB, PALS)


@pytest.mark.parametrize("name", FUN)
def test_fun_variant_renders_in_canvas(name):
    v = var(name)
    s = render(v.model, palette_tones(v.palette), v.style)
    x1, y1, x2, y2 = screen_bounds(v.model)
    assert 0 <= x1 and 0 <= y1 and x2 <= 512 and y2 <= 512
    assert len(s.encode()) < 8192


def _bbox(part):
    pts = [c for b in part.boxes for c in (b.lo, b.hi)] + [q for f in part.flats for q in f.points]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


@pytest.mark.parametrize("name", list(PROPS))
def test_props_sit_on_anchor(name):
    prop, anchor = PROPS[name]
    m = var(name).model
    (plo, phi), (alo, ahi) = _bbox(m.parts[prop]), _bbox(m.parts[anchor])
    gap = max(max(alo[i] - phi[i], plo[i] - ahi[i], 0) for i in range(3))
    assert gap <= 2 / m.unit * BASE.unit + 2, f"{prop} floats {gap:.1f} from {anchor}"


@pytest.mark.parametrize("name", FUN)
def test_silhouette_kept(name):
    v = var(name)
    if name in ("left", "chonk"):
        pytest.skip("poses change the silhouette on purpose")
    duck_only = Model(v.model.unit, v.model.origin_px, {n: p for n, p in v.model.parts.items() if n in BASE.parts})
    ref = Model(v.model.unit, v.model.origin_px, BASE.parts)
    t = palette_tones(PALS["classic"])
    a = [x > 128 for x in raster(render(duck_only, t), 256).getchannel("A").getdata()]
    b = [x > 128 for x in raster(render(ref, t), 256).getchannel("A").getdata()]
    iou = sum(p and q for p, q in zip(a, b)) / sum(p or q for p, q in zip(a, b))
    assert iou >= 0.9, f"{name}: IoU {iou:.3f}"


def test_chonk_feet_under_body():
    m = var("chonk").model
    blo, bhi = _bbox(m.parts["body"])
    for foot in ("foot_l", "foot_r"):
        flo, fhi = _bbox(m.parts[foot])
        assert blo[1] - 1e-6 <= flo[1] and fhi[1] <= bhi[1] + 1e-6
        assert fhi[2] <= blo[2] + 1e-6


def test_blink_closes_both_eyes():
    m = var("blink").model
    for eye in ("eye_l", "eye_r"):
        lo, hi = _bbox(m.parts[eye])
        assert hi[2] - lo[2] < 8  # a thin line, not an open eye (27 units tall)


def test_quack_opens_the_beak():
    m = var("quack").model
    zs = sorted((b.lo[2], b.hi[2]) for b in m.parts["beak"].boxes if b.role == "bill")
    assert len(zs) == 2 and zs[1][0] - zs[0][1] >= 6  # a gap between the jaws


def test_chonk_explodes_cleanly():
    from tests.test_deconstruct import area, clip, part_hull
    spec = dict(VARIANTS["chonk"], explode=VARIANTS["exploded"]["explode"])
    m = apply_variant("chonk-x", spec, BASE, LIB, PALS).model
    names = [n for n, p in m.parts.items() if p.boxes or n == "shadow"]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ha, hb = part_hull(m, a), part_hull(m, b)
            inter = clip(ha, hb)
            share = area(inter) / min(area(ha), area(hb)) if len(inter) >= 3 else 0
            assert share < 0.02, f"{a} and {b} overlap {share:.1%}"
