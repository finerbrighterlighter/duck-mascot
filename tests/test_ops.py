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
    assert 'width="512" height="512" viewBox="0 0 512 512"' in s and len(s.encode()) < 4608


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


def test_copies_duplicate_the_duck_with_own_palette_and_offset():
    v = ap({"copies": [{"offset": [260, -260, 0], "palette": "ink"}]})
    names = list(v.model.parts)
    assert "head" in names and "head~1" in names and len(names) == 2 * len(BASE.parts)
    h, h1 = v.model.parts["head"].boxes[0], v.model.parts["head~1"].boxes[0]
    assert h1.size == h.size
    assert tuple(b - a for a, b in zip(h.lo, h1.lo)) == pytest.approx((260, -260, 0))
    assert h1.role.startswith("c1:") and v.palette[h1.role]["base"] == PALS["ink"][h.role]["base"]
    assert v.palette[h.role] == PALS["classic"][h.role]
    svg(v)


def test_copies_scale_makes_ducklings():
    v = apply_variant("x", {"copies": [{"offset": [300, 0, 0], "scale": 0.5}]}, BASE, LIB_T, PALS, fit=False)
    big = v.model.parts["body"].boxes[0].size
    small = v.model.parts["body~1"].boxes[0].size
    assert small == pytest.approx(tuple(s * 0.5 for s in big))
    assert v.model.parts["foot_l~1"].boxes[0].lo[2] == pytest.approx(v.model.parts["foot_l"].boxes[0].lo[2])  # stands on the ground


@pytest.mark.parametrize("spec, needle", [
    ({"copies": [{"offset": [1, 2]}]}, "offset"),
    ({"copies": [{"offset": [1, 2, 3], "scale": 0}]}, "scale"),
    ({"copies": [{"offset": [1, 2, 3], "palette": "plaid"}]}, "plaid"),
])
def test_copies_are_checked(spec, needle):
    with pytest.raises(VariantError, match=needle):
        apply_variant("bad", spec, BASE, LIB_T, PALS)


def test_two_copies_clone_only_the_original_duck():
    v = apply_variant("x", {"copies": [{"offset": [250, 0, 0], "scale": 0.5}, {"offset": [0, -250, 0], "scale": 0.5}]},
                      BASE, LIB_T, PALS, fit=False)
    assert len(v.model.parts) == 3 * len(BASE.parts)
    assert not any("~1~" in n or n.count("~") > 1 for n in v.model.parts)
    assert v.model.parts["body~2"].boxes[0].size == pytest.approx(v.model.parts["body~1"].boxes[0].size)


def test_lines_draw_listed_parts_as_blueprint_lines():
    v = ap({"lines": ["tail", "beak"]})
    s = svg(v)
    tail = re.search(r'<g id="tail">(.*?)</g>', s).group(1)
    head = re.search(r'<g id="head">(.*?)</g>', s).group(1)
    assert "<path" in tail and "<polygon" not in tail and 'fill="none"' in tail
    assert "<polygon" in head  # other parts stay filled
    assert v.model.lines == {"tail", "beak"}


def test_lines_survive_mirror_and_fit():
    v = ap({"lines": ["tail"], "mirror": True, "add": [{"prop": "cube", "at": "head.top"}]})
    assert v.model.lines == {"tail"}


def test_lines_unknown_part():
    with pytest.raises(VariantError, match="wing"):
        ap({"lines": ["wing"]}, name="bad")


def test_move_shifts_listed_parts_only():
    v = apply_variant("x", {"move": [{"parts": ["body", "head"], "by": [0, 0, -50]}]}, BASE, LIB_T, PALS, fit=False)
    assert v.model.parts["body"].boxes[0].lo[2] == pytest.approx(BASE.parts["body"].boxes[0].lo[2] - 50)
    assert v.model.parts["head"].anchors["top"][2] == pytest.approx(BASE.parts["head"].anchors["top"][2] - 50)
    assert v.model.parts["tail"].boxes[0].lo == BASE.parts["tail"].boxes[0].lo


@pytest.mark.parametrize("spec, needle", [
    ({"move": [{"parts": ["wing"], "by": [0, 0, 1]}]}, "wing"),
    ({"move": [{"parts": ["body"], "by": [0, 1]}]}, "by"),
])
def test_move_is_checked(spec, needle):
    with pytest.raises(VariantError, match=needle):
        apply_variant("bad", spec, BASE, LIB_T, PALS)


@pytest.mark.parametrize("split, needle", [
    ("ink", "split must be"),
    ({"palette": "plaid"}, "plaid"),
    ({"palette": "ink", "side": "left"}, "split must be"),
    ({"bands": ["#ff0000"]}, "split must be"),
    ({"bands": ["#ff0000", "plaid"]}, "plaid"),
])
def test_split_errors(split, needle):
    with pytest.raises(VariantError, match=needle):
        ap({"split": split})


def _bands(s):
    parts = re.split(r'<g clip-path="url\(#band\d+\)">', s)[1:]
    cuts = [tuple(map(float, m)) for m in re.findall(r'<clipPath id="band\d+"><rect x="([\d.]+)" width="([\d.]+)"', s)]
    return parts, cuts


def test_split_halves_use_two_palettes():
    from duckgen.render import screen_bounds
    v = ap({"split": {"palette": "ink"}, "add": [{"prop": "cube", "at": "head.top"}]})
    s = svg(v)
    (left, right), cuts = _bands(s)
    x1, _, x2, _ = screen_bounds(v.model)
    assert cuts[0][0] == 0 and abs(cuts[1][0] - (x1 + x2) / 2) <= 0.5 and cuts[1][0] + cuts[1][1] == 512
    ink, classic = palette_tones(PALS["ink"]), palette_tones(PALS["classic"])
    assert classic["plumage"]["top0"] in left and classic["plumage"]["top0"] not in right
    assert ink["plumage"]["top0"] in right
    assert ink["prop_accent"]["top0"] in right  # props follow the band palette too
    assert len(re.findall(r'<g id="head"', s)) == 1 and '<g id="s1~head"' in s  # ids stay unique


def test_split_colour_bands_tint_the_duck():
    from duckgen.colour import tones
    cols = ["#c00000", "#00c000", "#0000c0"]
    s = svg(ap({"split": {"bands": cols}}))
    parts, cuts = _bands(s)
    assert len(parts) == 3 and len(cuts) == 3
    for body, c in zip(parts, cols):
        assert tones(c, "plumage")["top0"] in body
    for (x, w), (nx, _) in zip(cuts, cuts[1:]):
        assert abs(x + w - nx) <= 0.5  # bands touch: no gap, no overlap


def test_split_across_body_ignores_the_beak():
    from duckgen.render import screen_bounds
    from duckgen.model import Model
    spec = {"split": {"bands": ["#c00000", "#00c000", "#0000c0"], "across": "body"}}
    v = ap(spec)
    assert spec["split"]["across"] == "body"  # the spec is not changed by the build
    body = Model(v.model.unit, v.model.origin_px, {k: p for k, p in v.model.parts.items() if k != "beak" and k != "shadow"})
    x1, _, x2, _ = screen_bounds(body)
    cuts = [float(x) for x in re.findall(r'<clipPath id="band\d+"><rect x="([\d.]+)"', svg(v))]
    assert abs(cuts[1] - (x1 + (x2 - x1) / 3)) <= 0.5 and abs(cuts[2] - (x1 + 2 * (x2 - x1) / 3)) <= 0.5
    with pytest.raises(VariantError, match="across"):
        ap({"split": {"bands": ["#c00000", "#00c000"], "across": "beak"}})


def test_tile_draws_a_square_behind_an_inset_duck():
    plain, tiled = svg(ap({})), svg(ap({"tile": "#ffdc00"}))
    assert '<rect width="512" height="512" fill="#ffdc00" stroke="none"/>' in tiled
    assert tiled.index("<rect") < tiled.index("<polygon")  # behind every part
    assert 'scale(0.75)' in tiled and plain.count("<polygon") == tiled.count("<polygon")
    out = svg(ap({"tile": "#00205b", "style": "outline"}))
    assert out.index("<rect") < out.index("<path")
    with pytest.raises(VariantError, match="tile"):
        ap({"tile": "navy"})
