"""The quack duck: an inline SVG whose lower beak a page rotates with CSS."""
import gzip, io, json, re
from pathlib import Path
import pytest
from PIL import Image
from duckgen.colour import load_palettes, palette_tones
from duckgen.model import load_model
from duckgen.ops import apply_variant
from duckgen.quack import quack_svgs, OPEN_DEG
from tests.conftest import raster
from duckgen.render import render

ROOT = Path(__file__).resolve().parent.parent
BASE = load_model(ROOT / "model/duck.json")
LIB = json.loads((ROOT / "model/parts_lib.json").read_text())
PALS = load_palettes(ROOT / "model/palettes.json")
VARIANTS = json.loads((ROOT / "model/variants.json").read_text())
FILES, META = quack_svgs(BASE, LIB, PALS, VARIANTS)


@pytest.mark.parametrize("name", sorted(FILES))
def test_contract(name):
    svg = FILES[name]
    for gid in ("beak-upper", "beak-lower", "beak-mouth", "sound"):
        assert len(re.findall(f'id="{gid}"', svg)) == 1, gid
    assert "<script" not in svg and "<image" not in svg and "<animate" not in svg and "<set" not in svg
    assert len(gzip.compress(svg.encode(), 9)) < 3 * 1024
    assert re.search(r'id="beak-lower" transform-origin="[\d.]+px [\d.]+px"', svg)
    assert re.search(r'id="beak-mouth"[^>]*opacity="0"', svg) and re.search(r'id="sound"[^>]*opacity="0"', svg)


def test_meta():
    assert META["openDeg"] == OPEN_DEG and 15 <= OPEN_DEG <= 20
    x0, y0, w, h = META["viewBox"]
    hx, hy = META["hinge"]
    assert x0 < hx < x0 + w and y0 < hy < y0 + h
    assert set(META["files"]) == set(FILES)


def test_timing_matches_builder_and_sound():
    from duckgen.builder import QUACK_TIMELINE
    t = META["timing"]
    keys = QUACK_TIMELINE["keys"]
    assert (t["openMs"], t["holdMs"], t["closeMs"]) == (keys[1][0], keys[2][0] - keys[1][0], keys[3][0] - keys[2][0])
    assert t["soundStartMs"] == 0  # the sound starts on the frame where the beak starts to open
    assert t["soundStartMs"] < t["soundPeakMs"] < t["openMs"] < t["soundEndMs"] < t["openMs"] + t["holdMs"]
    css = META["css"]
    assert f"transform {t['openMs'] / 1000:g}s linear" in css and f"opacity {t['openMs'] / 1000:g}s linear" in css
    assert ".12s" not in css
    assert META["sound"] == "quack/quack.mp3"


def _alpha(svg, vb=None, size=256):
    if vb:  # render the master in the quack file's frame
        svg = re.sub(r'viewBox="[^"]+"', f'viewBox="{" ".join(f"{v:g}" for v in vb)}"', svg, count=1)
        svg = re.sub(r' width="\d+" height="\d+"', "", svg, count=1)
    return raster(svg, size).getchannel("A")


def test_closed_matches_master():
    v = apply_variant("duck", VARIANTS["duck"], BASE, LIB, PALS)
    master = render(v.model, palette_tones(v.palette), v.style)
    a = [p > 128 for p in _alpha(FILES["quack"]).getdata()]
    b = [p > 128 for p in _alpha(master, META["viewBox"]).getdata()]
    iou = sum(x and y for x, y in zip(a, b)) / sum(x or y for x, y in zip(a, b))
    assert iou > 0.97, iou


def test_build_writes_quack_and_manifest(tmp_path):
    from duckgen.__main__ import build
    build(tmp_path, ROOT / "model/variants.json")
    m = json.loads((tmp_path / "manifest.json").read_text())["quack"]
    assert m["hinge"] == META["hinge"] and m["ids"]["beakLower"] == "beak-lower"
    for f in m["files"].values():
        assert (tmp_path / f["file"]).is_file()
    snd = tmp_path / m["sound"]
    assert snd.read_bytes() == (ROOT / "duckgen/builder_web/sounds/quack.mp3").read_bytes()
