import json
import re
from pathlib import Path

import pytest

from duckgen.colour import load_palettes, palette_tones
from duckgen.geometry import project
from duckgen.model import load_model
from duckgen.ops import VariantError, apply_variant
from duckgen.render import render

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
PALS = load_palettes(ROOT / "model" / "palettes.json")
LIB = json.loads((ROOT / "model" / "parts_lib.json").read_text())
LIB_T = {"swaps": {"tiny_beak": {"boxes": [{"origin": [0, 0, 0], "size": [5, 5, 5], "role": "bill",
                                            "diag": {"top": "a", "left": "a", "right": "a"}}]}},
         "props": {"cube": {"boxes": [{"origin": [0, 0, 0], "size": [10, 10, 10], "role": "prop_accent",
                                       "diag": {"top": "a", "left": "a", "right": "a"}}]}}}


def ap(spec, name="x", lib=LIB_T):
    return apply_variant(name, spec, BASE, lib, PALS)


def svg(v):
    return render(v.model, palette_tones(v.palette), v.style)


@pytest.mark.parametrize("spec, needle", [
    ({"palette": "classic", "wobble": 1}, "unknown operation 'wobble'"),
    ({"hide": ["wing"]}, "wing"),
    ({"add": [{"prop": "cube", "at": "head.hat"}]}, "head.hat"),
    ({"add": [{"prop": "nope", "at": "head.top"}]}, "nope"),
    ({"palette": "plaid"}, "plaid"),
    ({"recolour": {"fur": "#ffffff"}}, "fur"),
    ({"swap": {"beak": "nope"}}, "nope"),
    ({"style": "glitter"}, "glitter"),
    ({"scale": {"part": "wing", "axis": "x", "factor": 2}}, "wing"),
])
def test_bad_variant_names_the_problem(spec, needle):
    with pytest.raises(VariantError, match=r"^variant 'bad': .*" + re.escape(needle)):
        apply_variant("bad", spec, BASE, LIB_T, PALS)


def test_default_is_classic_fill():
    v = ap({})
    assert v.style == "fill" and v.palette == PALS["classic"] and v.model.parts.keys() == BASE.parts.keys()


def test_recolour_changes_only_that_role():
    v = ap({"recolour": {"bill": "#00ff00"}})
    assert v.palette["bill"]["base"] == "#00ff00"
    assert v.palette["plumage"] == PALS["classic"]["plumage"]
    assert PALS["classic"]["bill"]["base"] != "#00ff00"  # the shared palette is untouched


def test_only_keeps_listed_parts():
    assert list(ap({"only": ["head", "beak"]}).model.parts) == ["head", "beak"]


def test_hide_drops_parts():
    assert "tail" not in ap({"hide": ["tail"]}).model.parts


def test_swap_replaces_part_keeping_name():
    v = ap({"swap": {"beak": "tiny_beak"}})
    assert v.model.parts["beak"].boxes[0].size == (5, 5, 5)
    assert BASE.parts["beak"].boxes[0].size != (5, 5, 5)


def test_add_attaches_prop_at_anchor():
    v = ap({"add": [{"prop": "cube", "at": "head.top"}]})
    a = BASE.parts["head"].anchors["top"]
    assert v.model.parts["cube"].boxes[0].origin == a


def test_explode_moves_parts_by_vector():
    v = ap({"explode": 2.0})
    for name, part in BASE.parts.items():
        if part.boxes:
            o, o2 = part.boxes[0].origin, v.model.parts[name].boxes[0].origin
            assert o2 == tuple(a + 2.0 * e for a, e in zip(o, part.explode))


def _centroid_px(model, part):
    pts = [project(c, model.unit, model.origin_px) for b in model.parts[part].boxes for c in (b.lo, b.hi)]
    return sum(p[0] for p in pts) / len(pts)


def test_mirror_keeps_light_side():
    v = ap({"mirror": True})
    assert _centroid_px(v.model, "beak") < 256 < _centroid_px(BASE, "beak")
    head = v.model.parts["head"].boxes[0]
    assert head.face_spec("left")[1].startswith("left") and head.face_spec("right")[1].startswith("right")


def test_mirror_keeps_horizontal_centre():
    from duckgen.render import screen_bounds
    def centre(m):
        x1, _, x2, _ = screen_bounds(m)
        return (x1 + x2) / 2
    assert abs(centre(ap({"mirror": True}).model) - centre(BASE)) < 0.5


def test_mirror_twice_is_identity():
    once = ap({"mirror": True})
    twice = apply_variant("y", {"mirror": True}, once.model, LIB_T, PALS)
    assert svg(twice) == svg(ap({}))


COLOUR_VARIANTS = ["duck", "station", "navy", "red", "ink", "night", "pastel"]


@pytest.mark.parametrize("name", COLOUR_VARIANTS)
def test_colour_variants_render(name):
    spec = json.loads((ROOT / "model" / "variants.json").read_text())[name]
    s = svg(apply_variant(name, spec, BASE, LIB, PALS))
    assert 'width="512" height="512" viewBox="0 0 512 512"' in s and len(s.encode()) < 4096


def test_add_with_own_colours_does_not_touch_other_props():
    lib = {"swaps": {}, "props": {
        "a": {"boxes": [{"origin": [0, 0, 0], "size": [10, 10, 10], "role": "prop_accent",
                         "diag": {"top": "a", "left": "a", "right": "a"}}]},
        "b": {"boxes": [{"origin": [0, 0, 20], "size": [10, 10, 10], "role": "prop_accent",
                         "diag": {"top": "a", "left": "a", "right": "a"}}]}}}
    v = apply_variant("x", {"add": [{"prop": "a", "at": "head.top", "colours": {"prop_accent": "#f3b3c2"}},
                                    {"prop": "b", "at": "head.top"}]}, BASE, lib, PALS)
    ra, rb = v.model.parts["a"].boxes[0].role, v.model.parts["b"].boxes[0].role
    assert ra != rb and rb == "prop_accent"
    assert v.palette[ra] == {"base": "#f3b3c2", "rule": PALS["classic"]["prop_accent"]["rule"]}
    assert v.palette["prop_accent"] == PALS["classic"]["prop_accent"]
    svg(v)  # renders with the new role


@pytest.mark.parametrize("colours, needle", [
    ({"plumage": "#ffffff"}, "plumage"),
    ({"prop_accent": "pink"}, "pink"),
])
def test_add_colours_are_checked(colours, needle):
    with pytest.raises(VariantError, match=needle):
        apply_variant("bad", {"add": [{"prop": "cube", "at": "head.top", "colours": colours}]}, BASE, LIB_T, PALS)
