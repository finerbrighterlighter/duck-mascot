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
    assert len(json.dumps(cat, separators=(",", ":")).encode()) < 640 * 1024  # raw; served brotli (about 74 KB gzip at 618 KB raw)


# ---- quack ---------------------------------------------------------------
from duckgen.builder import compose_quack  # noqa: E402

QUACK_SELS = [
    {"palette": "duck", "face": "open", "beak": "closed", "picks": {}},
    {"palette": "navy", "face": "happy", "beak": "open", "picks": {"hat": ["santa_hat"], "ground": ["house"]}},
    {"palette": "mallard", "face": "wink", "beak": "closed", "picks": {"holding": ["book"], "flag": ["norway_flag"]}},
    {"palette": "duck", "face": "wide", "beak": "closed", "picks": {"extras": ["icicles"]}},  # icicles turn with the lower beak
]


def test_quack_catalog(cat):
    q = cat["quack"]
    assert 15 <= q["openDeg"] <= 20 and len(q["hinge"]) == 2
    for p in cat["palettes"]:
        assert [l["id"] for l in q["layers"][p]] == ["beak-mouth", "beak-lower", "beak-upper", "sound"]
    assert {"face_mask", "magnifier"} <= set(q["blocks"])
    assert q["riders"] == ["icicles"] and "icicles" not in q["blocks"]  # hangs under the lower beak: may quack
    keys = q["timeline"]["keys"]
    assert keys[0] == [0, 0] and keys[-1][0] == q["timeline"]["cycle"] and max(d for _, d in keys) == q["openDeg"]


def test_icicles_turn_with_the_lower_beak(cat):
    sel = {"palette": "duck", "face": "open", "beak": "closed", "picks": {"extras": ["icicles"]}}
    svg = compose_quack(cat, sel, cat["quack"]["openDeg"], True)
    turn = re.findall(r'<g id="(beak-lower|icicles)" transform="(rotate\([^)]*\))">', svg)
    assert [i for i, _ in turn] == ["icicles", "beak-lower"] and turn[0][1] == turn[1][1]  # one hinge, one angle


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


# Safari's AudioEncoder (AAC) hands over a whole ES descriptor as `description`, not the 2-byte
# AudioSpecificConfig; muxed as is, players read "0 channels" and play no sound (owner's iPhone, 2026-12-05)
SAFARI_AAC_DESCRIPTION = "038080802200000004808080144014001800000000000000000005808080021190068080800102"


def test_video_aac_header_is_readable(tmp_path):
    node = shutil.which("node") or str(Path.home() / ".config/nvm/versions/node/v25.9.0/bin/node")
    if not Path(node).exists() or not shutil.which("ffprobe"):
        pytest.skip("node or ffprobe not installed")
    out = tmp_path / "a.mp4"
    js = f"""
import {{ createRequire }} from "module";
import {{ writeFileSync }} from "fs";
const {{ aacMeta }} = createRequire(import.meta.url)({json.dumps(str(ROOT / "duckgen/builder_web/builder.js"))});
const {{ Muxer, ArrayBufferTarget }} = await import({json.dumps(str(ROOT / "duckgen/builder_web/vendor/mp4-muxer.mjs"))});
const m = new Muxer({{ target: new ArrayBufferTarget(), fastStart: "in-memory", audio: {{ codec: "aac", numberOfChannels: 2, sampleRate: 48000 }} }});
const meta = aacMeta({{ decoderConfig: {{ codec: "mp4a.40.2", sampleRate: 48000, numberOfChannels: 2,
  description: Uint8Array.from(Buffer.from({json.dumps(SAFARI_AAC_DESCRIPTION)}, "hex")) }} }}, 48000, 2);
const silent = Uint8Array.from(Buffer.from("21200340681c", "hex"));
for (let i = 0; i < 50; i++) m.addAudioChunkRaw(silent, "key", i * 1024 / 48000 * 1e6, 1024 / 48000 * 1e6, i ? undefined : meta);
m.finalize(); writeFileSync({json.dumps(str(out))}, Buffer.from(m.target.buffer));
"""
    subprocess.run([node, "--input-type=module", "-e", js], check=True, capture_output=True, text=True)
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out)],
                                      capture_output=True, text=True, check=True).stdout)["streams"][0]
    assert (probe["codec_name"], int(probe["sample_rate"]), probe["channels"]) == ("aac", 48000, 2)


def test_video_aac_priming_delays_the_picture():
    node = shutil.which("node") or str(Path.home() / ".config/nvm/versions/node/v25.9.0/bin/node")
    if not Path(node).exists():
        pytest.skip("node not installed")
    js = (f'const {{videoDelayMs}} = require({json.dumps(str(ROOT / "duckgen/builder_web/builder.js"))});'
          'process.stdout.write(JSON.stringify([videoDelayMs("aac", 48000), videoDelayMs("opus", 48000)]));')
    aac, opus = json.loads(subprocess.run([node, "-e", js], capture_output=True, text=True, check=True).stdout)
    assert aac == pytest.approx(44, abs=0.1) and opus == 0  # AAC: 2112 priming samples; Opus: pre-skip is in its header


def test_csp_lets_the_browser_show_downloads():
    """Safari's "View" opens a download's blob: URL in a page that keeps this CSP; video needs media-src blob:."""
    csp = (ROOT / "duckgen/builder_web/_headers").read_text()
    media = next(d for d in csp.split(";") if d.strip().startswith("media-src")).split()
    assert "blob:" in media and "'self'" in media


def test_download_url_lives_long_enough_to_view():
    js = (ROOT / "duckgen/builder_web/builder.js").read_text()
    body = js[js.index("function download(name, blob)"):]
    body = body[:body.index("\n  }")]
    delay = int(re.search(r"revokeObjectURL\(a\.href\), (\d+)\)", body).group(1))
    assert delay >= 60000  # the Download / View dialog waits for the visitor


def test_theme_color_matches_the_top_bar():
    html = (ROOT / "duckgen/builder_web/index.html").read_text()
    css = (ROOT / "duckgen/builder_web/builder.css").read_text()
    yellow = re.search(r"--yellow:\s*(#[0-9a-f]{6})", css).group(1)
    assert "background: var(--yellow)" in css[css.index(".bar {"):css.index("}", css.index(".bar {"))]
    assert f'<meta name="theme-color" content="{yellow}">' in html


def _lum(hexc):
    c = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def test_each_colour_has_a_default_background(cat):
    from duckgen.builder import BACKGROUNDS
    from duckgen.ops import apply_variant
    from duckgen.colour import palette_tones
    for p, entry in cat["palettes"].items():
        assert entry["bg"] in BACKGROUNDS, p
        tones = palette_tones(apply_variant(p, VARIANTS[p], BASE, LIB, PALS, fit=False).palette)["plumage"]
        body = sum(_lum(v) for v in tones.values()) / len(tones)
        bg = _lum(BACKGROUNDS[entry["bg"]])
        assert (max(body, bg) + 0.05) / (min(body, bg) + 0.05) >= 3, (p, entry["bg"])
    assert cat["palettes"]["duck"]["bg"] != "yellow"  # the yellow duck never sits on yellow
    assert cat["palettes"]["navy"]["bg"] != "navy"


def _node(js):
    node = shutil.which("node") or str(Path.home() / ".config/nvm/versions/node/v25.9.0/bin/node")
    if not Path(node).exists():
        pytest.skip("node not installed")
    return json.loads(subprocess.run([node, "-e", js], capture_output=True, text=True, check=True).stdout)


def _with_cat(cat, body):
    """Run `body` in Node with `cat` (the catalog) and builder.js's shared functions in scope."""
    tmp = Path(subprocess.run(["mktemp", "--suffix=.json"], capture_output=True, text=True).stdout.strip())
    tmp.write_text(json.dumps(cat))
    try:
        return _node(f'const B = require({json.dumps(str(ROOT / "duckgen/builder_web/builder.js"))});'
                     f'const cat = JSON.parse(require("fs").readFileSync({json.dumps(str(tmp))}, "utf8"));'
                     f'process.stdout.write(JSON.stringify((() => {{ {body} }})()));')
    finally:
        tmp.unlink()


def test_link_parameters_read_and_write_one_way(cat):
    hat = next(g for g in cat["groups"] if g["id"] == "hat")["options"][0]["id"]
    multi = next(g for g in cat["groups"] if g["multi"])
    a, b = multi["options"][0]["id"], multi["options"][1]["id"]
    q = f"bg=yellow&{multi['id']}={b},{a},nope&c=navy&hat={hat},x&zz=1&f=bogus"
    out = _with_cat(cat, f'const r = B.readSel(cat, {json.dumps(q)}); return [r, B.selQuery(cat, r.sel), B.readSel(cat, B.selQuery(cat, r.sel)).sel];')
    r, canon, again = out
    assert r["sel"]["palette"] == "navy" and r["sel"]["picks"]["hat"] == [hat] and r["sel"]["bg"] == "yellow"
    assert r["sel"]["picks"][multi["id"]] == sorted([a, b])  # stacking never depends on order, so links sort
    assert set(r["dropped"]) == {f"{multi['id']}=nope", "f=bogus", "hat=x"}  # zz is not a builder key: ignored
    assert again == r["sel"] and canon.startswith("c=navy")


def test_background_follows_the_colour_until_chosen(cat):
    out = _with_cat(cat, 'return [B.bgOf(cat, B.readSel(cat, "c=navy").sel), B.bgOf(cat, B.readSel(cat, "c=navy&bg=grey").sel),'
                         ' B.readSel(cat, "c=navy").sel.bg, B.selQuery(cat, B.readSel(cat, "c=navy").sel), B.BGS];')
    auto, chosen, stored, query, bgs = out
    assert auto == cat["palettes"]["navy"]["bg"] and chosen == "grey" and stored is None and "bg" not in query
    assert bgs == cat["backgrounds"]


def test_quack_svg_frames_the_open_beak_on_a_background(cat):
    svg = _with_cat(cat, 'return B.quackSvg(cat, B.readSel(cat, "c=red").sel, 18, true, "#00205b", false);')
    vb = re.search(r'viewBox="([^"]+)"', svg).group(1).split()
    assert vb[2] == vb[3]  # square
    assert '<rect' in svg and 'fill="#00205b"' in svg and 'id="sound" opacity="1"' in svg


def test_catalog_version_follows_the_content(cat):
    import copy, hashlib
    from duckgen.builder import catalog_version
    assert re.fullmatch(r"[0-9a-f]{10}", cat["version"])
    assert catalog_version(cat) == cat["version"]  # the version does not hash itself
    other = copy.deepcopy(cat); other["palettes"]["duck"]["bg"] = "grey"
    assert catalog_version(other) != cat["version"]


def test_preview_svg_matches_the_page(cat):
    from duckgen.builder import quack_preview_svg
    for p, bg in (("red", "white"), ("navy", "yellow"), ("duck", "navy")):
        js = _with_cat(cat, f'return B.quackSvg(cat, B.readSel(cat, "c={p}&bg={bg}").sel, cat.quack.openDeg, true, B.BGS["{bg}"], false);')
        assert quack_preview_svg(cat, p, bg) == js


def test_duck_title_names_colour_and_items(cat):
    hat = next(g for g in cat["groups"] if g["id"] == "hat")["options"][0]
    out = _with_cat(cat, f'return [B.duckTitle(cat, B.readSel(cat, "c=red&hat={hat["id"]}").sel), B.duckTitle(cat, B.readSel(cat, "").sel)];')
    red = cat["palettes"]["red"]["label"].lower()
    assert out[0] == f"A quacking {red} duck: {hat['label'].lower()}"
    assert out[1] == f"A quacking {cat['palettes']['duck']['label'].lower()} duck"


def test_build_writes_a_preview_per_colour_and_background(built):
    import struct
    cat = json.loads((built / "builder/catalog.json").read_text())
    files = sorted((built / "builder/previews").glob("*.png"))
    assert len(files) == len(cat["palettes"]) * len(cat["backgrounds"])
    head = files[0].read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", head[16:24]) == (1200, 630)  # the wide link-card shape


def test_hidden_attribute_always_hides():
    """A class with its own display (.share, .bgs label) must not show an element that has `hidden`."""
    css = (ROOT / "duckgen/builder_web/builder.css").read_text()
    assert re.search(r"\[hidden\]\s*\{\s*display:\s*none\s*!important;?\s*\}", css)


def test_phone_header_is_the_top_sticky_element():
    """iOS Safari 26 tints its top bar from the sticky element at the top edge: on phones that is the yellow header."""
    css = (ROOT / "duckgen/builder_web/builder.css").read_text()
    phone = css[css.index("@media (max-width: 760px)"):]
    assert re.search(r"\.bar \{ position: sticky; top: 0;", phone)
    assert re.search(r"\.side \{ position: sticky; top: var\(--bar", phone)


def test_file_share_sends_only_the_file():
    """iOS: with a title next to the file, the share sheet's Copy copies the title text, not the video."""
    js = (ROOT / "duckgen/builder_web/builder.js").read_text()
    calls = re.findall(r"navigator\.share\(\{[^}]*files[^}]*\}\)", js)
    assert calls and all(re.fullmatch(r"navigator\.share\(\{ files: \[shareFile\] \}\)", c) for c in calls)


def test_share_page_is_the_same_page_under_its_own_name(built):
    b = built / "builder"
    assert (b / "share.html").read_text() == (b / "index.html").read_text()  # the script picks the mode from the path


def test_page_modes_and_links():
    js = (ROOT / "duckgen/builder_web/builder.js").read_text()
    assert 'location.href = "share" + (q ? "?" + q : "")' in js  # builder Share -> the sharer's page
    assert "q${q ? \"?\" + q : \"\"}" in js  # the link a friend gets opens the stage (/q)
    assert 'let shareFmt = "link"' in js  # Link is ready at once, nothing to make


def test_stage_lines_reveal_the_duck_part_by_part(cat):
    hat = next(g for g in cat["groups"] if g["id"] == "hat")["options"][0]
    multi = next(g for g in cat["groups"] if g["multi"])
    a, b = sorted(o["id"] for o in multi["options"][:2])
    label = {o["id"]: o["label"] for o in multi["options"]}
    q = f"c=red&f=wink&b=open&l=1&hat={hat['id']}&{multi['id']}={a},{b}"
    lines = _with_cat(cat, f'return [B.stageLines(cat, B.readSel(cat, "{q}").sel), B.stageLines(cat, B.readSel(cat, "").sel)];')
    full, plain = lines
    assert full[0] == ["Colour", cat["palettes"]["red"]["label"]]
    assert ["Face", cat["faces"]["wink"]["label"]] in full and ["Beak", "Open"] in full
    assert ["Hat", hat["label"]] in full
    assert [multi["label"], f"{label[a]}, {label[b]}"] in full
    assert full[-1] == ["Facing", "Left"]
    assert plain == [["Colour", cat["palettes"]["duck"]["label"]]]  # the plain duck: one line, then the button


def test_stage_line_lists_at_most_three_names(cat):
    ground = next(g for g in cat["groups"] if g["id"] == "ground")
    ids = sorted(o["id"] for o in ground["options"])[:6]
    names = {o["id"]: o["label"] for o in ground["options"]}
    lines = _with_cat(cat, f'return B.stageLines(cat, B.readSel(cat, "ground={",".join(ids)}").sel);')
    assert [ground["label"], ", ".join(names[i] for i in ids[:3]) + " +3 more"] in lines


def test_card_picture_is_wide_with_a_bubble(cat):
    from duckgen.builder import quack_card_svg
    svg = quack_card_svg(cat, "gold", "yellow")
    w, h = (float(v) for v in re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', svg).groups())
    assert abs(w / h - 1200 / 630) < 0.01
    assert ">Quack!</text>" in svg and 'fill="#ffdc00"' in svg  # the background colour fills the card
    assert 'width="1200" height="630"' in svg


def test_card_text_teases_without_spoiling(cat):
    hat = next(g for g in cat["groups"] if g["id"] == "hat")["options"][0]
    out = _with_cat(cat, f'return [B.cardText(cat, B.readSel(cat, "c=gold&f=sad&hat={hat["id"]}").sel), B.cardText(cat, B.readSel(cat, "c=gold").sel)];')
    (t1, d1), (t2, d2) = out
    assert t1 == t2 == "Someone sent you a duck"
    assert d1 == "Tap it to hear it quack. It has 2 things to show you." and hat["label"].lower() not in d1.lower()
    assert d2 == "Tap it to hear it quack."


def test_share_buttons_fit_the_device():
    js = f'const B = require({json.dumps(str(ROOT / "duckgen/builder_web/builder.js"))}); const f = B.shareButtons;' + \
         'process.stdout.write(JSON.stringify([' \
         'f("link", {touch: true, share: true, files: false}), f("link", {touch: false, share: true, files: false}),' \
         'f("link", {touch: false, share: false, files: false}), f("video", {touch: true, share: true, files: true}),' \
         'f("gif", {touch: false, share: false, files: false})]));'
    phone_link, desktop_link, plain_link, phone_video, desktop_gif = _node(js)
    assert phone_link == [["Share link", "share-link"], ["Copy link", "copy-link"]]
    assert desktop_link == [["Copy link", "copy-link"], ["Share…", "share-link"]]  # macOS share menu has no Copy
    assert plain_link == [["Copy link", "copy-link"], None]
    assert phone_video == [["Share", "share-file"], ["Download", "download"]]
    assert desktop_gif == [["Download", "download"], None]
