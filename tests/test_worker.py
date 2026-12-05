"""The share-view Worker (worker/share.js) in Node, with the real catalog and a fake asset binding."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "out/builder/catalog.json"

HARNESS = """
import {{ readFileSync }} from "fs";
import {{ createRequire }} from "module";
import {{ handle }} from {share};
const B = createRequire(import.meta.url)({builder});
const cat = JSON.parse(readFileSync({cat}, "utf8"));
const asked = [];
const env = {{ ASSETS: {{ fetch: async (r) => (asked.push(new URL(r.url).pathname), new Response("<html><head><title>Duck builder</title></head><body></body></html>",
  {{ headers: {{ "Content-Type": "text/html", "Content-Security-Policy": "default-src 'self'" }} }})) }} }};
const out = {{}};
for (const p of {paths}) {{
  const r = await handle(new Request("https://duck.example" + p), env, {{ cat, B }});
  out[p] = {{ status: r.status, headers: Object.fromEntries(r.headers), body: await r.text() }};
}}
out.asked = asked; out.version = cat.version;
process.stdout.write(JSON.stringify(out));
"""


def run(paths):
    node = shutil.which("node") or str(Path.home() / ".config/nvm/versions/node/v25.9.0/bin/node")
    if not Path(node).exists() or not CAT.is_file():
        pytest.skip("node or the built catalog is missing")
    js = HARNESS.format(share=json.dumps(str(ROOT / "worker/share.js")), builder=json.dumps(str(ROOT / "duckgen/builder_web/builder.js")),
                        cat=json.dumps(str(CAT)), paths=json.dumps(paths))
    r = subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_share_view_adds_chat_card_tags():
    cat = json.loads(CAT.read_text())
    hat = next(g for g in cat["groups"] if g["id"] == "hat")["options"][0]
    path = f"/q?zz=1&hat={hat['id']}&c=red"
    out = run([path])
    r = out[path]
    assert r["status"] == 200 and "noindex" in r["headers"]["x-robots-tag"]
    assert r["headers"]["content-security-policy"] == "default-src 'self'"  # the page keeps its policy
    bg = cat["palettes"]["red"]["bg"]
    assert f'<meta property="og:image" content="https://duck.example/previews/red-{bg}.png?v={out["version"]}">' in r["body"]
    assert '<meta property="og:title" content="Someone sent you a duck">' in r["body"]
    assert '<meta property="og:description" content="Tap it to hear it quack. It has 1 thing to show you.">' in r["body"]
    assert hat["label"].lower() not in r["body"].lower()  # the card does not spoil the reveal
    assert '<meta property="og:image:width" content="1200">' in r["body"]
    assert f'<meta property="og:url" content="https://duck.example/q?c=red&amp;hat={hat["id"]}">' in r["body"]
    assert r["body"].index("og:image") < r["body"].index("</head>")
    assert (ROOT / f"out/builder/previews/red-{bg}.png").is_file()  # the picture exists as a static file


def test_chosen_background_picks_its_picture():
    out = run(["/q?c=navy&bg=yellow"])
    assert f'/previews/navy-yellow.png?v={out["version"]}"' in out["/q?c=navy&bg=yellow"]["body"]


def test_other_paths_go_straight_to_the_static_files():
    out = run(["/builder.js"])
    assert out["asked"] == ["/builder.js"] and "og:image" not in out["/builder.js"]["body"]
