import re
from pathlib import Path

from duckgen.colour import load_palettes, palette_tones
from duckgen.model import Model, load_model
from duckgen.render import render
from tests.conftest import REF, ROOT, raster

PARTS = ["shadow", "foot_l", "foot_r", "body", "tail", "head", "beak", "eye_l", "eye_r"]


def test_root_attributes(master_svg):
    assert 'width="512" height="512" viewBox="0 0 512 512"' in master_svg
    low = master_svg.lower()
    assert "<image" not in low and "gradient" not in low and "filter" not in low and "href" not in low


def test_part_groups(master_svg):
    for pid in PARTS:
        assert f'<g id="{pid}">' in master_svg


def test_seam_stroke(master_svg):
    # stroke width and join sit on the root and are inherited (saves bytes)
    assert 'stroke-width="0.75"' in master_svg.split(">")[0]
    assert 'stroke-linejoin="round"' in master_svg.split(">")[0]
    polys = re.findall(r"<polygon [^>]*/>", master_svg)
    assert polys
    for p in polys:
        fill = re.search(r'fill="([^"]+)"', p).group(1)
        assert f'stroke="{fill}"' in p


def test_points_rounded_to_half_px(master_svg):
    for pts in re.findall(r'points="([^"]+)"', master_svg):
        for v in re.split(r"[ ,]", pts):
            assert float(v) * 2 == int(float(v) * 2)


def test_size_budget(master_svg):
    assert len(master_svg.encode()) < 4608  # 4.5 KB


def test_deterministic():
    m = load_model(ROOT / "model" / "duck.json")
    t = palette_tones(load_palettes(ROOT / "model" / "palettes.json")["classic"])
    assert render(m, t) == render(load_model(ROOT / "model" / "duck.json"), t)


def test_no_seams_on_black():
    # A seam lets the background through: the same pixel then differs between a black
    # and a white background. Eyes and the night shadow are dark by design and do not.
    from PIL import ImageFilter
    m = load_model(ROOT / "model" / "duck.json")
    t = palette_tones(load_palettes(ROOT / "model" / "palettes.json")["night"])
    svg = render(m, t)
    on_black = raster(svg, 512, bg="#000000").convert("RGB")
    on_white = raster(svg, 512, bg="#ffffff").convert("RGB")
    mask = raster(svg, 512).getchannel("A").point(lambda a: 255 if a > 250 else 0)
    mask = mask.filter(ImageFilter.MinFilter(5))  # erode 2 px: skip the outer edge
    leaks = sum(1 for b, w, mk in zip(on_black.getdata(), on_white.getdata(), mask.getdata())
                if mk and max(abs(x - y) for x, y in zip(b, w)) > 10)
    assert leaks == 0


def test_seams_visible_without_stroke():
    # Guard for the test above: without the seam stroke, the same check finds leaks.
    m = load_model(ROOT / "model" / "duck.json")
    t = palette_tones(load_palettes(ROOT / "model" / "palettes.json")["night"])
    svg = render(m, t).replace('stroke-width="0.75"', 'stroke-width="0"')
    on_black = raster(svg, 512, bg="#000000").convert("RGB")
    on_white = raster(svg, 512, bg="#ffffff").convert("RGB")
    leaks = sum(1 for b, w in zip(on_black.getdata(), on_white.getdata())
                if 0 < max(abs(x - y) for x, y in zip(b, w)) < 200)
    assert leaks > 0


def test_no_hairline_gaps(master_svg):
    # A hairline gap is a see-through pixel with solid pixels 2 px away on two opposite
    # sides: a thin line between two parts that should touch. Wide gaps (between the
    # legs) and the outline are not hairlines.
    from PIL import Image
    a = raster(master_svg, 512).getchannel("A").load()
    ref = Image.open(REF).convert("RGBA").getchannel("A").load()
    hits = []
    for y in range(2, 510):
        for x in range(2, 510):
            if a[x, y] >= 200 or ref[x, y] < 250:  # the reference is see-through here too
                continue
            for dx, dy in ((2, 0), (0, 2), (2, 2), (2, -2)):
                if a[x - dx, y - dy] >= 250 and a[x + dx, y + dy] >= 250:
                    hits.append((x, y))
                    break
    # Corner anti-aliasing leaves a few isolated pixels; the tail seam bug gave 56.
    assert len(hits) <= 20, f"{len(hits)} hairline pixels: {hits}"


def test_tail_meets_body_without_seam(master_svg):
    # The seam the final review found: a 26 px line between the tail and the body top.
    a = raster(master_svg, 512).getchannel("A").load()
    line = [(round(112 + 26 * t / 20), round(114 - 15 * t / 20)) for t in range(21)]
    assert all(a[x, y] >= 250 for x, y in line), [(x, y, a[x, y]) for x, y in line if a[x, y] < 250]
