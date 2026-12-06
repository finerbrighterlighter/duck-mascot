import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from duckgen.sheet import contact_sheet
from tests.conftest import REF

ROOT = Path(__file__).parent.parent
VARIANTS = list(json.loads((ROOT / "model" / "variants.json").read_text()))
FAVICONS = ["favicon.ico", "favicon-16x16.png", "favicon-32x32.png", "apple-touch-icon.png",
            "android-chrome-192x192.png", "android-chrome-512x512.png"]


def build(out, *extra):
    return subprocess.run([sys.executable, "-m", "duckgen", "build", "--out", str(out), *extra],
                          cwd=ROOT, capture_output=True, text=True)


def test_build_writes_everything(built):
    for v in VARIANTS:
        assert (built / "svg" / f"{v}.svg").is_file()
        for s in (16, 32, 180, 512):
            assert Image.open(built / "png" / f"{v}-{s}.png").size == (s, s)
    for f in FAVICONS:
        assert (built / "favicon" / f).is_file()
    assert Image.open(built / "favicon" / "apple-touch-icon.png").size == (180, 180)
    assert Image.open(built / "favicon" / "android-chrome-512x512.png").size == (512, 512)


def test_ico_parses(built):
    ico = Image.open(built / "favicon" / "favicon.ico")
    assert {(16, 16), (32, 32), (48, 48)} <= set(ico.info["sizes"])


def test_favicon_16_is_filled(built):
    got = Image.open(built / "favicon" / "favicon-16x16.png").convert("RGBA").getchannel("A")
    ref = Image.open(REF).convert("RGBA").resize((16, 16), Image.LANCZOS).getchannel("A")
    g = [a > 128 for a in got.getdata()]
    r = [a > 128 for a in ref.getdata()]
    assert 0.8 <= sum(g) / sum(r) <= 1.2
    assert sum(a and b for a, b in zip(g, r)) / sum(a or b for a, b in zip(g, r)) >= 0.85


def test_bad_variant_exit_code(tmp_path):
    bad = tmp_path / "variants.json"
    bad.write_text(json.dumps({"oops": {"wobble": 1}}))
    r = build(tmp_path / "o", "--variants", str(bad))
    assert r.returncode == 1 and r.stderr.startswith("variant 'oops':")


def test_build_is_deterministic(built, tmp_path):
    r = build(tmp_path)
    assert r.returncode == 0
    for v in VARIANTS:
        assert (built / "svg" / f"{v}.svg").read_bytes() == (tmp_path / "svg" / f"{v}.svg").read_bytes()


def test_master_svg_is_drop_in(built):
    s = (built / "svg" / "duck.svg").read_text()
    assert s.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512"')


def test_sheet_lists_all_variants():
    html = contact_sheet(VARIANTS)
    for v in VARIANTS:
        assert f'src="svg/{v}.svg"' in html
    for group in ("Master", "Colour", "Deconstruction", "Expressions", "Props", "Poses"):
        assert f">{group}<" in html
    for bg in ("#ffffff", "#f2f2f2", "#00205b", "#000000"):
        assert bg in html


@pytest.mark.parametrize("content, needle", [
    ("{not json", "variants file"),
    ("[1, 2]", "variants file"),
    ('{"x": 5}', "variant 'x':"),
    ('{"x": {"add": ["party_hat"]}}', "variant 'x':"),
    ('{"x": {"recolour": {"bill": "yellow"}}}', "variant 'x':"),
    ('{"x": {"scale": {"part": "body", "axis": "y", "factor": "big"}}}', "variant 'x':"),
    ('{"x": {"scale": {"part": "body", "axis": "y"}}}', "variant 'x':"),
    ('{"x": {"scale": {"part": "body", "axis": "y", "factor": 0}}}', "variant 'x':"),
    ('{"x": {"scale": {"part": "body", "axis": "y", "factor": -1}}}', "variant 'x':"),
    ('{"x": {"explode": "lots"}}', "variant 'x':"),
    ('{"x": {"only": []}}', "variant 'x':"),
    ('{"x": {"hide": "head"}}', "variant 'x':"),
    ('{"../evil": {}}', "variant '../evil':"),
])
def test_bad_input_gives_clean_error(tmp_path, content, needle):
    bad = tmp_path / "variants.json"
    bad.write_text(content)
    r = build(tmp_path / "o", "--variants", str(bad))
    assert r.returncode == 1, r.stderr
    assert "Traceback" not in r.stderr and r.stderr.startswith(needle), r.stderr


def test_every_variant_has_an_ico(built):
    for v in VARIANTS:
        ico = Image.open(built / "ico" / f"{v}.ico")
        assert {(16, 16), (32, 32), (48, 48), (256, 256)} <= set(ico.info["sizes"]), v


def test_build_writes_scroll_duck(built):
    svg = (built / "anim" / "duck-scroll.svg").read_text()
    meta = json.loads((built / "anim" / "duck-scroll.json").read_text())
    assert svg.startswith("<svg ") and 'id="dk-head"' in svg
    assert set(meta) == {"viewBox", "parts", "lineColours"}


def test_build_writes_3d_and_views(built):
    from duckgen.anim import animatable
    names = animatable(json.loads((ROOT / "model" / "variants.json").read_text()))
    for v in names:
        for ext in ("obj", "mtl", "stl"):
            assert (built / "3d" / f"{v}.{ext}").stat().st_size > 0, (v, ext)
        for view in ("front", "side", "top"):
            assert (built / "views" / f"{v}-{view}.svg").read_text().startswith("<svg "), (v, view)


def test_build_writes_blueprints_and_manifest(built):
    from duckgen.anim import animatable
    variants = json.loads((ROOT / "model" / "variants.json").read_text())
    man = json.loads((built / "manifest.json").read_text())
    assert man["canvas"] == {"width": 512, "height": 512, "viewBox": "0 0 512 512"}
    assert man["lineColours"] == {"blueprint": "#00205b", "blueprint-yellow": "#ffdc00"}
    assert set(man["variants"]) == set(variants)
    for name, entry in man["variants"].items():
        assert entry["role"] and isinstance(entry["tags"], list) and entry["group"]
        for key, path in entry["files"].items():
            paths = path.values() if isinstance(path, dict) else [path]
            for p in paths:
                assert (built / p).is_file(), (name, key, p)
        filled = variants[name].get("style", "fill") == "fill" and not variants[name].get("explode")
        assert ("blueprint" in entry["files"]) == filled, name
        assert ("scroll" in entry["files"]) == (name in animatable(variants)), name
    for ink, folder in (("#00205b", "blueprint"), ("#ffdc00", "blueprint-yellow")):
        s = (built / "svg" / folder / "santa.svg").read_text()
        assert f'stroke="{ink}"' in s.split(">")[0]


def test_build_writes_the_builder(built):
    b = built / "builder"
    for f in ("index.html", "builder.js", "builder.css", "_headers", "catalog.json", "favicon.ico", "favicon-32x32.png", "fonts/AtkinsonHyperlegibleNext.woff2"):
        assert (b / f).is_file(), f
    cat = json.loads((b / "catalog.json").read_text())
    assert cat["head"].startswith("<svg") and cat["groups"] and cat["starts"]


def test_build_writes_a_stamp(built):
    """out/stamp.json, format stamp/1 (tools/STAMP.md): one item per duck and one for the quack files."""
    sys.path.insert(0, str(ROOT / "tools"))
    import stamp
    s = json.loads((built / "stamp.json").read_text())
    m = json.loads((built / "manifest.json").read_text())
    assert s["format"] == "stamp/1" and s["source"] == "duck-mascot" and s["inputs"] == {}
    assert {n: h for n, h in s["items"].items() if n != "quack-files"} == {n: v["hash"] for n, v in m["variants"].items()}
    assert "quack-files" in s["items"] and s["count"] == len(m["variants"]) + 1
    assert s["hash"] == stamp.stamp_hash(s["items"], {})
    assert stamp.read_stamp(built / "stamp.json")["hash"] == s["hash"]


def test_stamp_tools_match_the_master_copy():
    """tools/stamp.py and tools/STAMP.md are kept the same in each repo; duck_screens holds the master.
    Skipped where that repo is not on the machine (a public clone)."""
    master = Path.home() / "Sandbox" / "duck_screens" / "tools"
    if not master.is_dir():
        pytest.skip("duck_screens is not on this machine")
    for f in ("stamp.py", "STAMP.md"):
        assert (ROOT / "tools" / f).read_bytes() == (master / f).read_bytes(), f"tools/{f} differs from {master / f}: copy it again"


def test_build_writes_the_contact_sheet(built):
    """out/contact-sheet.png (the README picture): every duck in one grid, made by the build."""
    from duckgen.sheet import SHEET_COLS, SHEET_TILE
    data = (built / "contact-sheet.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    w, h = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    assert (w, h) == (SHEET_COLS * SHEET_TILE, -(-len(VARIANTS) // SHEET_COLS) * SHEET_TILE)
    assert not (built / "contact-sheet.svg").exists()  # the SVG step stays in out/debug/
