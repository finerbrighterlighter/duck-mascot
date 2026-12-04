"""Duck builder export: layers on one shared canvas, a catalog, and specs the kit can render."""
import json
import re
from pathlib import Path

import pytest

from duckgen.builder import build_catalog, compose
from duckgen.colour import load_palettes, palette_tones
from duckgen.model import load_model
from duckgen.ops import apply_variant
from duckgen.render import render
from tests.conftest import raster

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
PALS = load_palettes(ROOT / "model" / "palettes.json")
LIB = json.loads((ROOT / "model" / "parts_lib.json").read_text())
VARIANTS = json.loads((ROOT / "model" / "variants.json").read_text())


@pytest.fixture(scope="module")
def cat():
    return build_catalog(BASE, LIB, PALS, VARIANTS)


def test_catalog_shape(cat):
    assert cat["canvas"]["viewBox"] == "0 0 512 512"
    assert {"duck", "navy", "mallard", "white"} <= set(cat["palettes"])
    assert {"open", "blink", "happy", "wink", "love"} <= set(cat["faces"])
    assert set(cat["beaks"]) == {"closed", "open"}
    assert set(cat["slots"]) == {"head", "body", "ground"}
    heads = {o["id"] for o in cat["slots"]["head"]}
    grounds = {o["id"] for o in cat["slots"]["ground"]}
    assert "santa_hat" in heads and "gaung_baung" in heads and "myanmar_flag" in grounds
    for slot in cat["slots"].values():
        for o in slot:
            assert o["layers"] and all("z" in l and l["svg"].startswith("<") for l in o["layers"]), o["id"]


def _spec_and_svg(cat, palette, face, beak, picks):
    svg, spec = compose(cat, palette, face, beak, picks)
    return svg, spec


def _kit_render(cat, spec):
    v = apply_variant("x", spec, BASE, LIB, PALS, fit=False)
    m = v.model
    m.unit, m.origin_px = cat["canvas"]["unit"], tuple(cat["canvas"]["origin"])
    return render(m, palette_tones(v.palette))


def _compare(a, b):
    ga, gb = list(a.getdata()), list(b.getdata())
    ma, mb = [p[3] > 128 for p in ga], [p[3] > 128 for p in gb]
    iou = sum(x and y for x, y in zip(ma, mb)) / sum(x or y for x, y in zip(ma, mb))
    both = [(p, q) for p, q in zip(ga, gb) if p[3] > 250 and q[3] > 250]
    col = sum(max(abs(p[i] - q[i]) for i in range(3)) <= 24 for p, q in both) / len(both)
    return iou, col


@pytest.mark.parametrize("palette, face, beak, picks", [
    ("duck", "open", "closed", {}),
    ("navy", "happy", "closed", {"head": "santa_hat"}),
    ("mallard", "wink", "open", {"ground": "norway_flag"}),
    ("white", "love", "closed", {"head": "headphones", "body": "book"}),
    ("duck", "open", "closed", {"head": "gaung_baung", "ground": "myanmar_flag"}),
])
def test_layered_duck_matches_the_kit(cat, palette, face, beak, picks):
    svg, spec = _spec_and_svg(cat, palette, face, beak, picks)
    iou, col = _compare(raster(svg, 384), raster(_kit_render(cat, spec), 384))
    assert iou >= 0.97 and col >= 0.97, (palette, face, picks, iou, col)


def test_spec_is_a_valid_variant(cat):
    _, spec = compose(cat, "gold", "blink", "open", {"head": "grad_cap", "body": "coffee", "ground": "suitcase"})
    json.dumps(spec)
    apply_variant("x", spec, BASE, LIB, PALS)  # raises on a bad spec


def test_every_option_composes(cat):
    for slot, opts in cat["slots"].items():
        for o in opts:
            svg, spec = compose(cat, "duck", "open", "closed", {slot: o["id"]})
            assert svg.startswith("<svg") and re.search(r"<polygon", svg), o["id"]


def test_catalog_size(cat):
    assert len(json.dumps(cat).encode()) < 600 * 1024


def test_option_layers_keep_their_draw_order(cat):
    # the pieces of one prop must stack in the order the kit draws them
    for slot in cat["slots"].values():
        for o in slot:
            zs = [l["z"] for l in o["layers"]]
            assert zs == sorted(zs), (o["id"], [(l["id"], l["z"]) for l in o["layers"]])


def test_page_compose_matches_python(cat, tmp_path):
    import shutil
    import subprocess
    node = shutil.which("node") or str(Path.home() / ".config/nvm/versions/node/v25.9.0/bin/node")
    if not Path(node).exists():
        pytest.skip("node not installed")
    sel = {"palette": "mallard", "face": "happy", "beak": "open", "head": "santa_hat", "body": "book", "ground": "norway_flag"}
    (tmp_path / "cat.json").write_text(json.dumps(cat))
    js = (f'const {{compose}} = require({json.dumps(str(ROOT / "duckgen/builder_web/builder.js"))});'
          f'const cat = require({json.dumps(str(tmp_path / "cat.json"))});'
          f'process.stdout.write(JSON.stringify(compose(cat, {json.dumps(sel)})));')
    out = json.loads(subprocess.run([node, "-e", js], capture_output=True, text=True, check=True).stdout)
    svg, spec = compose(cat, sel["palette"], sel["face"], sel["beak"], {k: sel[k] for k in ("head", "body", "ground")})
    assert out["svg"] == svg and out["spec"] == spec


def test_labels_are_unique_and_short(cat):
    for slot, opts in cat["slots"].items():
        labels = [o["label"] for o in opts]
        assert len(labels) == len(set(labels)), slot
        assert "book (book)" not in labels and "santa hat" in labels + [o["label"] for o in cat["slots"]["head"]]
