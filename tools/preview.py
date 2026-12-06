"""Render variants side by side to out/debug/preview.png (or --out).

Usage: tools/preview.py [options] NAME[:JSON-SPEC | :@FILE.json] ...
  NAME             a variant from model/variants.json
  NAME:{...}       a spec given inline (the variant need not exist yet)
  NAME:@specs.json the spec for NAME from a JSON file of {name: spec}
Options:
  --bg '#ffffff,#0d1117'  one row per background (default #e9ebee)
  --size 256              tile size in px
  --zoom x0,y0,x1,y1      render each duck at 1024 px and keep this box (1024 px coordinates)
  --out FILE              output PNG
"""
import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PIL import Image  # noqa: E402

from duckgen.colour import load_palettes, palette_tones  # noqa: E402
from duckgen.model import load_model  # noqa: E402
from duckgen.ops import apply_variant  # noqa: E402
from duckgen.render import render  # noqa: E402

args, opts = [], {"--bg": "#e9ebee", "--size": "256", "--zoom": None, "--out": str(ROOT / "out/debug/preview.png")}
it = iter(sys.argv[1:])
for a in it:
    if a in opts:
        opts[a] = next(it)
    elif a.startswith("#"):  # old form: first argument is the background
        opts["--bg"] = a
    else:
        args.append(a)
base = load_model(ROOT / "model/duck.json")
pals = load_palettes(ROOT / "model/palettes.json")
lib = json.loads((ROOT / "model/parts_lib.json").read_text())
variants = json.loads((ROOT / "model/variants.json").read_text())
bgs, size = opts["--bg"].split(","), int(opts["--size"])
zoom = [int(c) for c in opts["--zoom"].split(",")] if opts["--zoom"] else None


def spec_of(a):
    name, _, extra = a.partition(":")
    if extra.startswith("@"):
        return name, json.loads(Path(extra[1:]).read_text())[name]
    return name, (json.loads(extra) if extra else variants[name])


tiles = []
for bg in bgs:
    row = []
    for a in args:
        name, spec = spec_of(a)
        v = apply_variant(name, spec, base, lib, pals)
        svg = render(v.model, palette_tones(v.palette), v.style)
        w = 1024 if zoom else size
        png = subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(w), "-b", bg], input=svg.encode(), capture_output=True, check=True).stdout
        im = Image.open(io.BytesIO(png)).convert("RGB")
        row.append(im.crop(tuple(zoom)) if zoom else im)
    tiles.append(row)
tw, th = tiles[0][0].size
sheet = Image.new("RGB", (tw * len(args), th * len(bgs)), "white")
for r, row in enumerate(tiles):
    for c, im in enumerate(row):
        sheet.paste(im, (c * tw, r * th))
Path(opts["--out"]).parent.mkdir(parents=True, exist_ok=True)
sheet.save(opts["--out"])
print(opts["--out"])
