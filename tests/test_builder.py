"""Duck builder export: layers on one shared canvas, curated groups, Start ducks, page parity."""
import json
import re
import shutil
import subprocess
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
CURATED = json.loads((ROOT / "model" / "builder.json").read_text())


@pytest.fixture(scope="module")
def cat():
    return build_catalog(BASE, LIB, PALS, VARIANTS, CURATED)


def _all_layers(cat):
    for p in cat["palettes"].values():
        yield from p["layers"]
    for f in list(cat["faces"].values()) + list(cat["beaks"].values()):
        for ls in f["layers"].values():
            yield from ls
    for g in cat["groups"]:
        for o in g["options"]:
            yield from o["layers"]


def test_catalog_shape(cat):
    assert cat["canvas"]["viewBox"] == "0 0 512 512" and cat["head"].startswith("<svg")
    assert [g["id"] for g in cat["groups"]] == [g["id"] for g in CURATED["groups"]]
    assert cat["palettes"]["duck"]["label"] == "Classic" and cat["faces"]["happy"]["label"] == "Happy"


def test_every_option_is_curated(cat):
    listed = {o for g in CURATED["groups"] for o in g["options"]}
    built = {o["id"] for g in cat["groups"] for o in g["options"]}
    assert built == listed, ("not curated", built - listed, "curated but gone", listed - built)
    for g in cat["groups"]:
        for o in g["options"]:
            assert o["label"] == CURATED["labels"][o["id"]] and o["layers"], o["id"]


def test_every_layer_has_a_box_and_an_offset(cat):
    for l in _all_layers(cat):
        x0, y0, x1, y1 = l["box"]
        assert 0 <= x0 <= x1 <= 512 and 0 <= y0 <= y1 <= 512, l["id"]
        assert len(l["o"]) == 2
        assert ' id="' not in l["svg"]  # tiles reuse the markup: no ids inside a layer


def _kit_render(cat, spec):
    v = apply_variant("x", spec, BASE, LIB, PALS, fit=False)
    v.model.unit, v.model.origin_px = cat["canvas"]["unit"], tuple(cat["canvas"]["origin"])
    return render(v.model, palette_tones(v.palette))


def _compare(a, b):
    ga, gb = list(a.getdata()), list(b.getdata())
    ma, mb = [p[3] > 128 for p in ga], [p[3] > 128 for p in gb]
    iou = sum(x and y for x, y in zip(ma, mb)) / sum(x or y for x, y in zip(ma, mb))
    both = [(p, q) for p, q in zip(ga, gb) if p[3] > 250 and q[3] > 250]
    col = sum(max(abs(p[i] - q[i]) for i in range(3)) <= 24 for p, q in both) / len(both)
    return iou, col


def test_start_ducks_rebuild_their_variant(cat):
    assert len(cat["starts"]) >= 60
    bad = []
    for s in cat["starts"]:
        svg, _ = compose(cat, s["sel"])
        iou, col = _compare(raster(svg, 256), raster(_kit_render(cat, VARIANTS[s["variant"]]), 256))
        if iou < 0.97 or col < 0.97:
            bad.append((s["variant"], round(iou, 3), round(col, 3)))
    assert not bad, bad


def test_left_out_variants_are_listed(cat):
    named = {s["variant"] for s in cat["starts"]} | set(cat["excluded"])
    assert named == set(VARIANTS)
    for v in ("family", "sitting", "imputation", "exploded", "blueprint"):
        assert v in cat["excluded"]
    for v in ("burmese", "thai", "halloween", "data-engineer", "dentist", "thingyan", "lab"):
        assert v not in cat["excluded"], v


def test_spec_from_choices_is_a_valid_variant(cat):
    sel = {"palette": "gold", "face": "blink", "beak": "open",
           "picks": {"hat": ["grad_cap"], "holding": ["coffee"], "ground": ["suitcase", "laptop"]}}
    svg, spec = compose(cat, sel)
    apply_variant("x", spec, BASE, LIB, PALS)
    iou, col = _compare(raster(svg, 256), raster(_kit_render(cat, spec), 256))
    assert iou >= 0.97 and col >= 0.97


def test_two_ground_items_stack_the_same_in_any_tap_order(cat):
    a, _ = compose(cat, {"palette": "duck", "face": "open", "beak": "closed", "picks": {"ground": ["database", "book_stack"]}})
    b, _ = compose(cat, {"palette": "duck", "face": "open", "beak": "closed", "picks": {"ground": ["book_stack", "database"]}})
    assert a == b


def test_option_layers_keep_their_draw_order(cat):
    for g in cat["groups"]:
        for o in g["options"]:
            zs = [l["z"] for l in o["layers"]]
            assert zs == sorted(zs), o["id"]


def test_page_compose_matches_python(cat, tmp_path):
    node = shutil.which("node") or str(Path.home() / ".config/nvm/versions/node/v25.9.0/bin/node")
    if not Path(node).exists():
        pytest.skip("node not installed")
    sel = {"palette": "mallard", "face": "happy", "beak": "open",
           "picks": {"hat": ["santa_hat"], "holding": ["book"], "ground": ["house", "can"], "flag": ["norway_flag"]}}
    (tmp_path / "cat.json").write_text(json.dumps(cat))
    js = (f'const {{compose}} = require({json.dumps(str(ROOT / "duckgen/builder_web/builder.js"))});'
          f'const cat = require({json.dumps(str(tmp_path / "cat.json"))});'
          f'process.stdout.write(JSON.stringify(compose(cat, {json.dumps(sel)})));')
    out = json.loads(subprocess.run([node, "-e", js], capture_output=True, text=True, check=True).stdout)
    svg, spec = compose(cat, sel)
    assert out["svg"] == svg and out["spec"] == spec


def test_catalog_size(cat):
    assert len(json.dumps(cat, separators=(",", ":")).encode()) < 600 * 1024


# ---- quack ---------------------------------------------------------------
from duckgen.builder import compose_quack  # noqa: E402

QUACK_SELS = [
    {"palette": "duck", "face": "open", "beak": "closed", "picks": {}},
    {"palette": "navy", "face": "happy", "beak": "open", "picks": {"hat": ["santa_hat"], "ground": ["house"]}},
    {"palette": "mallard", "face": "wink", "beak": "closed", "picks": {"holding": ["book"], "flag": ["norway_flag"]}},
]


def test_quack_catalog(cat):
    q = cat["quack"]
    assert 15 <= q["openDeg"] <= 20 and len(q["hinge"]) == 2
    for p in cat["palettes"]:
        assert [l["id"] for l in q["layers"][p]] == ["beak-mouth", "beak-lower", "beak-upper", "sound"]
    assert {"face_mask", "magnifier"} <= set(q["blocks"])
    keys = q["timeline"]["keys"]
    assert keys[0] == [0, 0] and keys[-1][0] == q["timeline"]["cycle"] and max(d for _, d in keys) == q["openDeg"]


@pytest.mark.parametrize("i", range(len(QUACK_SELS)))
def test_quack_closed_looks_like_the_duck(cat, i):
    sel = dict(QUACK_SELS[i], beak="closed")
    a = [x > 128 for x in raster(compose_quack(cat, sel, 0, False), 256).getchannel("A").getdata()]
    b = [x > 128 for x in raster(compose(cat, sel)[0], 256).getchannel("A").getdata()]
    assert sum(x and y for x, y in zip(a, b)) / sum(x or y for x, y in zip(a, b)) > 0.98


def test_quack_open_shows_mouth_and_sound(cat):
    svg = compose_quack(cat, QUACK_SELS[0], cat["quack"]["openDeg"], True)
    assert 'id="beak-mouth" opacity="1"' in svg and 'id="sound" opacity="1"' in svg
    assert re.search(r'id="beak-lower" transform="rotate\(18 [\d.]+ [\d.]+\)"', svg)
    assert not re.search(r'<g id="beak(-\d+)?">', svg)  # the normal beak is replaced


def test_page_quack_matches_python(cat, tmp_path):
    node = shutil.which("node") or str(Path.home() / ".config/nvm/versions/node/v25.9.0/bin/node")
    if not Path(node).exists():
        pytest.skip("node not installed")
    (tmp_path / "cat.json").write_text(json.dumps(cat))
    cases = [(s, d, sh) for s in QUACK_SELS for d, sh in ((0, False), (9, True), (18, True))]
    js = (f'const {{quackFrame}} = require({json.dumps(str(ROOT / "duckgen/builder_web/builder.js"))});'
          f'const cat = require({json.dumps(str(tmp_path / "cat.json"))});'
          f'process.stdout.write(JSON.stringify({json.dumps(cases)}.map(([s, d, sh]) => quackFrame(cat, s, d, sh))));')
    out = json.loads(subprocess.run([node, "-e", js], capture_output=True, text=True, check=True).stdout)
    assert out == [compose_quack(cat, s, d, sh) for s, d, sh in cases]


def test_quack_sound_starts_where_the_beak_opens(cat):
    node = shutil.which("node") or str(Path.home() / ".config/nvm/versions/node/v25.9.0/bin/node")
    if not Path(node).exists():
        pytest.skip("node not installed")
    js = (f'const {{quackStarts}} = require({json.dumps(str(ROOT / "duckgen/builder_web/builder.js"))});'
          f'process.stdout.write(JSON.stringify(quackStarts({json.dumps({"quack": cat["quack"]})})));')
    starts = json.loads(subprocess.run([node, "-e", js], capture_output=True, text=True, check=True).stdout)
    keys = cat["quack"]["timeline"]["keys"]
    assert starts == [t for (t, d), (_, d2) in zip(keys, keys[1:]) if d == 0 and d2 > 0] == [0, 360]
