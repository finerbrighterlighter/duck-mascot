from pathlib import Path

import pytest

from duckgen.colour import load_palettes, palette_tones, tones
from tests.helpers import luminance, rgb

PAL = Path(__file__).parent.parent / "model" / "palettes.json"
NAMES = ["classic", "station", "navy", "red", "ink", "night", "pastel"]


def _close(a, b, tol=6):
    return max(abs(x - y) for x, y in zip(a, b)) <= tol


def _pair_matches(t, face, pair):
    got = sorted([rgb(t[f"{face}0"]), rgb(t[f"{face}1"])])
    return all(_close(g, m) for g, m in zip(got, sorted(pair)))


def test_classic_plumage_matches_png():
    t = palette_tones(load_palettes(PAL)["classic"])["plumage"]
    assert _pair_matches(t, "top", [(255, 194, 0), (255, 206, 0)])
    assert _pair_matches(t, "right", [(255, 176, 0), (255, 157, 0)])
    assert _pair_matches(t, "left", [(255, 103, 0), (221, 94, 0)])


def test_classic_bill_matches_png():
    t = palette_tones(load_palettes(PAL)["classic"])["bill"]
    assert _pair_matches(t, "top", [(255, 103, 0), (255, 66, 0)])
    assert _pair_matches(t, "right", [(255, 139, 0), (255, 103, 0)])
    assert _close(rgb(t["left0"]), (186, 44, 0))


def test_classic_feet_matches_png():
    t = palette_tones(load_palettes(PAL)["classic"])["feet"]
    assert _close(rgb(t["top0"]), (255, 103, 0))
    assert _close(rgb(t["right0"]), (255, 66, 0)) and _close(rgb(t["right1"]), (226, 58, 5))
    assert _close(rgb(t["left0"]), (186, 44, 0)) and _close(rgb(t["left1"]), (226, 58, 5))


@pytest.mark.parametrize("name", NAMES)
def test_light_direction_every_palette(name):
    for role, t in palette_tones(load_palettes(PAL)[name]).items():
        if role in ("shadow", "eye", "glint"):
            continue
        mean = lambda face: (luminance(t[f"{face}0"]) + luminance(t[f"{face}1"])) / 2  # noqa: E731
        assert mean("left") < mean("top") and mean("left") <= mean("right"), (name, role)


@pytest.mark.parametrize("name", NAMES)
def test_every_palette_has_all_roles(name):
    roles = set(load_palettes(PAL)[name])
    assert roles == {"plumage", "bill", "feet", "shadow", "eye", "glint", "prop_dark", "prop_light", "prop_accent", "prop_extra"}


def test_grey_base_still_shades():
    t = tones("#808080", "plumage")
    assert t["left0"] != t["top0"]
    assert luminance(t["left0"]) < luminance(t["top0"])


def test_flat_rule_is_constant():
    assert set(tones("#123456", "flat").values()) == {"#123456"}


def test_night_silhouette_contrast_on_black():
    t = palette_tones(load_palettes(PAL)["night"])["plumage"]
    darkest = min(luminance(v) for v in t.values())
    assert (darkest + 0.05) / 0.05 >= 3.0
