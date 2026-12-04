import re
from pathlib import Path

import pytest

from duckgen.colour import load_palettes, palette_tones
from duckgen.model import load_model
from duckgen.views import VIEWS, render_view
from tests.conftest import raster

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
TONES = palette_tones(load_palettes(ROOT / "model" / "palettes.json")["classic"])


@pytest.mark.parametrize("view", VIEWS)
def test_view_is_a_drop_in_svg(view):
    s = render_view(BASE, TONES, view)
    assert s.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512"')
    img = raster(s, 128).getchannel("A")
    edge = [img.getpixel((i, j)) for i in range(128) for j in (0, 127)] + \
           [img.getpixel((i, j)) for j in range(128) for i in (0, 127)]
    assert img.getbbox() and max(edge) == 0


def _part_box(svg, part):
    pts = [tuple(map(float, p.split(","))) for m in re.findall(rf'<g id="{part}">(.*?)</g>', svg)
           for poly in re.findall(r'points="([^"]+)"', m) for p in poly.split()]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def test_side_view_beak_points_right_and_feet_below():
    s = render_view(BASE, TONES, "side")
    beak, head, feet = _part_box(s, "beak"), _part_box(s, "head"), _part_box(s, "foot_l")
    assert beak[2] > head[2]          # the beak sticks out to the right of the head
    assert feet[3] > head[3]          # the feet are lower on screen than the head


def test_front_view_shows_both_eyes_and_beak_in_front():
    s = render_view(BASE, TONES, "front")
    assert '<g id="eye_l">' in s and '<g id="eye_r">' in s
    assert s.index('<g id="head">') < s.index('<g id="beak">')


def test_top_view_has_no_eyes_but_a_shadow():
    s = render_view(BASE, TONES, "top")
    assert '<g id="eye_l">' not in s and '<g id="shadow">' in s


def test_views_are_deterministic():
    assert render_view(BASE, TONES, "front") == render_view(BASE, TONES, "front")


def test_front_view_draws_eyes_over_the_head():
    s = render_view(BASE, TONES, "front")
    assert s.index('<g id="head">') < s.index('<g id="eye_l">')
