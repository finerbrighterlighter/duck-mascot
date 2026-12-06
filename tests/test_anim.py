import gzip
import json
import re
from pathlib import Path

import pytest
from PIL import Image

from duckgen.anim import animatable, scroll_svg
from duckgen.colour import load_palettes, palette_tones
from duckgen.model import load_model
from duckgen.ops import apply_variant
from duckgen.render import render
from tests.conftest import checked, raster

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
PALS = load_palettes(ROOT / "model" / "palettes.json")
LIB = json.loads((ROOT / "model" / "parts_lib.json").read_text())
VARIANTS = json.loads((ROOT / "model" / "variants.json").read_text())
PARTS = ["head", "beak", "eye_l", "eye_r", "body", "tail", "foot_l", "foot_r", "shadow"]


@pytest.fixture(scope="module")
def anim():
    return scroll_svg("duck", BASE, LIB, PALS, VARIANTS)


def _render_variant(name):
    v = apply_variant(name, VARIANTS[name], BASE, LIB, PALS)
    return render(v.model, palette_tones(v.palette), v.style)


def _with_offsets(svg, meta, f):
    # what the page does on scroll: move each group by f times its offset
    def tr(m):
        part = m.group(1)
        d = meta["parts"][part]
        return f'{m.group(0)} transform="translate({d["dx"] * f} {d["dy"] * f})"'
    return re.sub(r'<g id="dk-([a-z0-9_-]+)"', tr, svg)


def _sized(svg, size=512):
    return svg.replace("<svg ", f'<svg width="{size}" height="{size}" ', 1)


def _compare(a, b):
    g = [p for p in a.getdata()]
    r = [p for p in b.getdata()]
    ga, ra = [p[3] > 128 for p in g], [p[3] > 128 for p in r]
    iou = sum(x and y for x, y in zip(ga, ra)) / sum(x or y for x, y in zip(ga, ra))
    both = [(p, q) for p, q in zip(g, r) if p[3] > 250 and q[3] > 250]
    col = sum(max(abs(p[i] - q[i]) for i in range(3)) <= 24 for p, q in both) / len(both)
    return iou, col


def test_root_is_inline_ready(anim):
    svg, meta = anim
    head = svg.split(">")[0]
    assert svg.startswith("<svg ") and "<?xml" not in svg and "DOCTYPE" not in svg
    assert "viewBox=" in head and " width=" not in head and " height=" not in head
    low = svg.lower()
    for bad in ("<style", "filter", "gradient", "<script", "href"):
        assert bad not in low


def test_groups_ids_classes_and_offsets(anim):
    svg, meta = anim
    for p in PARTS:
        m = re.search(rf'<g id="dk-{p}" class="dk-part" style="--dx:(-?[\d.]+);--dy:(-?[\d.]+)">', svg)
        assert m, p
        assert float(m.group(1)) == meta["parts"][p]["dx"] and float(m.group(2)) == meta["parts"][p]["dy"]
    assert set(meta["parts"]) == set(PARTS)


def test_faces_and_hidden_lines(anim):
    svg, _ = anim
    faces = re.findall(r'<path class="dk-face"[^>]*/>', svg)
    lines = re.findall(r'<path class="dk-line"[^>]*/>', svg)
    assert faces and lines
    for f in faces:
        assert re.search(r'fill="#[0-9a-f]{6}"', f)
    for ln in lines:
        assert 'fill="none"' in ln and 'stroke="currentColor"' in ln
        assert 'vector-effect="non-scaling-stroke"' in ln and 'opacity="0"' in ln
    for p in PARTS:  # every group carries both layers
        body = re.search(rf'<g id="dk-{p}"[^>]*>(.*?)</g>', svg).group(1)
        assert 'class="dk-face"' in body and 'class="dk-line"' in body, p


def test_side_file_content(anim):
    _, meta = anim
    assert len(meta["viewBox"]) == 4
    assert meta["lineColours"] == {"blueprint": "#00205b", "blueprint-white": "#ffffff", "blueprint-yellow": "#ffdc00",
                                   "blueprint-red": "#ba0c2f", "blueprint-ink": "#6e6e6e"}


def test_size_budget(anim):
    svg, _ = anim
    assert len(gzip.compress(svg.encode(), 9)) <= 6 * 1024


def test_offset_zero_matches_master(anim):
    svg, meta = anim
    x, y, w, h = meta["viewBox"]
    master = re.sub(r'viewBox="[^"]+"', f'viewBox="{x} {y} {w} {h}"', _render_variant("duck"))
    iou, col = _compare(raster(_sized(_with_offsets(svg, meta, 0)), 512), raster(master, 512))
    assert iou >= 0.97 and col >= 0.97, (iou, col)


def test_full_offsets_match_exploded(anim):
    svg, meta = anim
    iou, col = _compare(raster(_sized(_with_offsets(svg, meta, 1)), 512), raster(_render_variant("exploded"), 512))
    assert iou >= 0.97 and col >= 0.97, (iou, col)


def test_nothing_clipped_at_any_offset(anim):
    svg, meta = anim
    for f in (0, 0.5, 1):
        img = raster(_sized(_with_offsets(svg, meta, f)), 256).getchannel("A")
        edge = [img.getpixel((i, j)) for i in range(256) for j in (0, 255)] + \
               [img.getpixel((i, j)) for j in range(256) for i in (0, 255)]
        assert max(edge) == 0, f


def test_lines_follow_blueprint_geometry(anim):
    # with faces hidden and lines shown, the outline covers the same box as the master
    svg, meta = anim
    shown = svg.replace('opacity="0"', 'opacity="1"').replace('class="dk-face"', 'class="dk-face" opacity="0"')
    shown = shown.replace("<svg ", '<svg color="#00205b" ', 1)
    img = raster(_sized(_with_offsets(shown, meta, 0)), 512)
    assert img.getchannel("A").getbbox() is not None


ANIMATABLE = ["duck", "station", "navy", "red", "ink", "night", "pastel", "blink", "quack", "left", "chonk"]


def test_animatable_list():
    # base ducks only: filled, not exploded, no accessories (props)
    got = animatable(VARIANTS)
    assert set(got) == {n for n, v in VARIANTS.items()
                        if v.get("style", "fill") == "fill" and not v.get("explode") and not v.get("add")
                        and not v.get("copies") and not v.get("lines") and not v.get("split")}
    assert "duck" in got and "headphones" not in got and "burmese" not in got and "family" not in got
    assert "between" not in got  # two palettes: the scroll SVG has one


def _states(name):
    """The variant at full size before fitting: assembled and exploded, drawn with render()."""
    spec = VARIANTS[name]
    a = apply_variant(name, spec, BASE, LIB, PALS, fit=False)
    e = apply_variant(name, dict(spec, explode=VARIANTS["exploded"]["explode"]), BASE, LIB, PALS, fit=False)
    t = palette_tones(a.palette)
    return render(a.model, t), render(e.model, t)


@pytest.mark.parametrize("name", checked(animatable(VARIANTS)))
def test_every_animatable_variant(name):
    svg, meta = scroll_svg(name, BASE, LIB, PALS, VARIANTS)
    x, y, w, h = meta["viewBox"]
    vb = f'viewBox="{x:g} {y:g} {w:g} {h:g}"'
    assembled, exploded = (re.sub(r'viewBox="[^"]+"', vb, s) for s in _states(name))
    for f, ref in ((0, assembled), (1, exploded)):
        iou, col = _compare(raster(_sized(_with_offsets(svg, meta, f)), 256), raster(ref, 256))
        assert iou >= 0.97 and col >= 0.97, (name, f, iou, col)
    for f in (0, 0.5, 1):
        img = raster(_sized(_with_offsets(svg, meta, f)), 128).getchannel("A")
        edge = [img.getpixel((i, j)) for i in range(128) for j in (0, 127)] + \
               [img.getpixel((i, j)) for j in range(128) for i in (0, 127)]
        assert img.getbbox() and max(edge) == 0, (name, f)
    assert len(gzip.compress(svg.encode(), 9)) <= 6 * 1024
    ids = re.findall(r'<g id="dk-([a-z0-9_-]+)"', svg)
    assert len(ids) == len(set(ids)) and set(ids) == set(meta["parts"])
