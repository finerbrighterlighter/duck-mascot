import json
import struct
from pathlib import Path

import pytest

from duckgen.colour import load_palettes
from duckgen.export3d import to_stl
from duckgen.model import load_model
from duckgen.ops import apply_variant
from duckgen.print3d import components, print_boxes, to_print_stl, variants_3d
from tests.conftest import checked

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
PALS = load_palettes(ROOT / "model" / "palettes.json")
LIB = json.loads((ROOT / "model" / "parts_lib.json").read_text())
VARIANTS = json.loads((ROOT / "model" / "variants.json").read_text())


def _model(name):
    return apply_variant(name, VARIANTS[name], BASE, LIB, PALS, fit=False).model


def test_variants_3d_selects_filled_unexploded():
    got = variants_3d(VARIANTS)
    assert "duck" in got and "sleep" in got and "halloween" in got and "bust" in got
    assert "exploded" not in got and "blueprint" not in got and "parts-sheet" not in got
    assert got == [n for n, v in VARIANTS.items() if v.get("style", "fill") == "fill" and not v.get("explode")]


def test_master_raw_boxes_float():
    # the tail floats above the body: the reason for supports
    raw = [b for n, p in BASE.parts.items() if n != "shadow" for b in p.boxes]
    assert len(components(raw)) > 1


@pytest.mark.parametrize("name", checked(variants_3d(VARIANTS)))
def test_print_is_one_piece(name):
    m = _model(name)
    boxes = print_boxes(m)
    assert len(components(boxes)) == 1, name
    raw = [b for n, p in m.parts.items() if n != "shadow" for b in p.boxes]
    assert len(boxes) >= len(raw)
    shadow = m.parts.get("shadow")
    if shadow:
        assert not any(b in boxes for b in shadow.boxes)


def test_supports_are_thin():
    m = _model("duck")
    raw = [b for n, p in m.parts.items() if n != "shadow" for b in p.boxes]
    extra = print_boxes(m)[len(raw):]
    assert extra, "the tail needs a pillar"
    for b in extra:
        assert sorted(b.size)[1] <= 15  # two thin sides, about 1.2 mm


def test_print_stl_valid():
    m = _model("duck")
    data = to_print_stl(m)
    n = struct.unpack("<I", data[80:84])[0]
    assert len(data) == 84 + 50 * n
    assert n == 12 * len(print_boxes(m))
    assert n > struct.unpack("<I", to_stl(m)[80:84])[0]
