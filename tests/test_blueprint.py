"""Blueprint render style: any filled variant, drawn as lines."""
import json
import re
from pathlib import Path

import pytest
from PIL import ImageFilter

from duckgen.colour import load_palettes, palette_tones
from duckgen.model import load_model
from duckgen.ops import apply_variant
from duckgen.render import blueprint_svg, render
from tests.conftest import checked, raster

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
PALS = load_palettes(ROOT / "model" / "palettes.json")
LIB = json.loads((ROOT / "model" / "parts_lib.json").read_text())
VARIANTS = json.loads((ROOT / "model" / "variants.json").read_text())
FILLED = [n for n, v in VARIANTS.items() if v.get("style", "fill") == "fill" and not v.get("explode")]
NAVY, YELLOW = "#00205b", "#ffdc00"
LIMIT = 5632  # "about 5 KB"


def _v(name):
    return apply_variant(name, VARIANTS[name], BASE, LIB, PALS)


def test_root_matches_the_master_and_sets_the_line_style():
    s = blueprint_svg(_v("duck").model, NAVY)
    head = s.split(">")[0]
    assert 'width="512" height="512" viewBox="0 0 512 512"' in head
    assert 'fill="none"' in head and f'stroke="{NAVY}"' in head
    assert "<polygon" not in s and "<rect" not in s  # no fills, no background


@pytest.mark.parametrize("name", checked(FILLED))
def test_blueprint_keeps_the_variant_silhouette_and_size(name):
    v = _v(name)
    lines = raster(blueprint_svg(v.model, NAVY), 256).getchannel("A")
    solid = raster(render(v.model, palette_tones(v.palette)), 256).getchannel("A")
    lb, sb = lines.getbbox(), solid.getbbox()
    assert all(abs(a - b) <= 3 for a, b in zip(lb, sb)), (name, lb, sb)
    grown = solid.point(lambda a: 255 if a > 20 else 0).filter(ImageFilter.MaxFilter(5))
    outside = sum(1 for l, g in zip(lines.getdata(), grown.getdata()) if l > 60 and not g)
    assert outside == 0, (name, outside)
    # no clipping: lines reach the canvas edge only where the filled duck itself does
    # (the master touches the top and bottom edges, so half a line width falls off there)
    border = [(i, j) for i in range(256) for j in (0, 255)] + [(i, j) for j in range(256) for i in (0, 255)]
    grown_edge = solid.point(lambda a: 255 if a > 20 else 0).filter(ImageFilter.MaxFilter(7))
    assert all(lines.getpixel(p) == 0 or grown_edge.getpixel(p) for p in border), name
    limit = LIMIT if not VARIANTS[name].get("copies") else 6144  # scenes with several ducks
    for ink in (NAVY, YELLOW):
        assert len(blueprint_svg(v.model, ink).encode()) <= limit, (name, ink)


def test_blueprint_variants_use_the_same_renderer():
    for name, ink in (("blueprint", NAVY), ("blueprint-yellow", YELLOW)):
        v = _v(name)
        s = render(v.model, palette_tones(v.palette), v.style)
        assert f'stroke="{ink}"' in s.split(">")[0] and "<path" in s
