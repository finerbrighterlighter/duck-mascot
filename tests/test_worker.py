"""The share-view Worker (worker/share.js) in Node, with the real catalog and resvg, and a fake cache."""
import json
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "out/builder/catalog.json"

HARNESS = """
import {{ readFileSync }} from "fs";
import {{ createRequire }} from "module";
import {{ handle }} from {share};
import {{ initWasm, Resvg }} from {resvg};
const B = createRequire(import.meta.url)({builder});
const cat = JSON.parse(readFileSync({cat}, "utf8"));
await initWasm(readFileSync({wasm}));
let renders = 0;
const store = new Map();
const deps = {{ cat, B, cache: {{ match: async (u) => store.get(u)?.clone(), put: async (u, r) => store.set(u, r) }},
  renderPng: async (svg, size) => (renders++, new Resvg(svg, {{ fitTo: {{ mode: "width", value: size }} }}).render().asPng()) }};
const waits = [];
const ctx = {{ waitUntil: (p) => waits.push(p) }};
const env = {{ ASSETS: {{ fetch: async (r) => new Response("<html><head><title>Duck builder</title></head><body></body></html>",
  {{ headers: {{ "Content-Type": "text/html", "Content-Security-Policy": "default-src 'self'" }} }}) }} }};
const go = async (path) => {{ const r = await handle(new Request("https://duck.example" + path), env, ctx, deps); await Promise.all(waits);
  const body = r.headers.get("Content-Type")?.startsWith("image/") ? Buffer.from(await r.arrayBuffer()).toString("base64") : await r.text();
  return {{ status: r.status, headers: Object.fromEntries(r.headers), body }}; }};
const out = {{}};
for (const p of {paths}) out[p] = await go(p);
out.renders = renders; out.version = cat.version;
process.stdout.write(JSON.stringify(out));
"""


def run(paths):
    node = shutil.which("node") or str(Path.home() / ".config/nvm/versions/node/v25.9.0/bin/node")
    if not Path(node).exists() or not CAT.is_file():
        pytest.skip("node or the built catalog is missing")
    js = HARNESS.format(share=json.dumps(str(ROOT / "worker/share.js")), resvg=json.dumps(str(ROOT / "worker/vendor/resvg/index.mjs")),
                        builder=json.dumps(str(ROOT / "duckgen/builder_web/builder.js")), cat=json.dumps(str(CAT)),
                        wasm=json.dumps(str(ROOT / "worker/vendor/resvg/index_bg.wasm")), paths=json.dumps(paths))
    r = subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def version():
    return json.loads(CAT.read_text())["version"]


def test_preview_redirects_to_one_address_per_duck():
    out = run(["/preview.png?zz=1&c=red&hat=nope"])
    r = out["/preview.png?zz=1&c=red&hat=nope"]
    assert r["status"] == 301 and r["headers"]["location"] == f"/preview.png?c=red&v={out['version']}"


def test_preview_draws_once_then_serves_the_cache():
    p = f"/preview.png?c=red&v={version()}"
    out = run([p, p])
    import base64
    png = base64.b64decode(out[p]["body"])
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", png[16:24]) == (400, 400)
    assert out[p]["headers"]["content-type"] == "image/png" and "immutable" in out[p]["headers"]["cache-control"]
    assert "noindex" in out[p]["headers"]["x-robots-tag"]
    assert out["renders"] == 1


def test_share_view_adds_chat_preview_tags():
    out = run(["/q?hat=nope&c=red"])
    r = out["/q?hat=nope&c=red"]
    assert r["status"] == 200 and "noindex" in r["headers"]["x-robots-tag"]
    assert r["headers"]["content-security-policy"] == "default-src 'self'"  # the page keeps its policy
    assert f'<meta property="og:image" content="https://duck.example/preview.png?c=red&amp;v={out["version"]}">' in r["body"]
    assert '<meta property="og:url" content="https://duck.example/q?c=red">' in r["body"]
    assert r["body"].index("og:image") < r["body"].index("</head>")


def test_preview_of_a_duck_that_cannot_quack_keeps_the_beak_shut():
    cat = json.loads(CAT.read_text())
    block = cat["quack"]["blocks"][0]
    group = next(g["id"] for g in cat["groups"] if any(o["id"] == block for o in g["options"]))
    node = shutil.which("node") or str(Path.home() / ".config/nvm/versions/node/v25.9.0/bin/node")
    js = (f'import {{ previewSvg }} from {json.dumps(str(ROOT / "worker/share.js"))};'
          f'import {{ createRequire }} from "module"; import {{ readFileSync }} from "fs";'
          f'const B = createRequire(import.meta.url)({json.dumps(str(ROOT / "duckgen/builder_web/builder.js"))});'
          f'const cat = JSON.parse(readFileSync({json.dumps(str(CAT))}, "utf8"));'
          f'process.stdout.write(JSON.stringify([previewSvg(cat, B, "{group}={block}"), previewSvg(cat, B, "")]));')
    shut, open_ = json.loads(subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert 'id="sound" opacity="0"' in shut and 'id="sound" opacity="1"' in open_
