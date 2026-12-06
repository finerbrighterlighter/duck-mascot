import json
from pathlib import Path

from duckgen.colour import load_palettes
from duckgen.model import load_model
from duckgen.ops import apply_variant

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
PALS = load_palettes(ROOT / "model" / "palettes.json")
LIB = json.loads((ROOT / "model" / "parts_lib.json").read_text())
VARIANTS = json.loads((ROOT / "model" / "variants.json").read_text())


def var(name):
    return apply_variant(name, VARIANTS[name], BASE, LIB, PALS)


# Canvas, size, prop anchor and silhouette of these ducks: test_all_variants.py (SMALL keeps the 8 KB limit).


def _bbox(part):
    pts = [c for b in part.boxes for c in (b.lo, b.hi)] + [q for f in part.flats for q in f.points]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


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
