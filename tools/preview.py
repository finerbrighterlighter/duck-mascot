"""Render variants side by side to out/debug/preview.png. Usage: tools/preview.py [bg] name[:json-spec] ..."""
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

args = sys.argv[1:]
bg = args.pop(0) if args and args[0].startswith("#") else "#ffffff"
base = load_model(ROOT / "model/duck.json")
pals = load_palettes(ROOT / "model/palettes.json")
lib = json.loads((ROOT / "model/parts_lib.json").read_text())
variants = json.loads((ROOT / "model/variants.json").read_text())
tiles = []
for a in args:
    name, _, extra = a.partition(":")
    spec = json.loads(extra) if extra else variants[name]
    v = apply_variant(name, spec, base, lib, pals)
    svg = render(v.model, palette_tones(v.palette), v.style)
    png = subprocess.run(["rsvg-convert", "-w", "256", "-h", "256", "-b", bg], input=svg.encode(), capture_output=True, check=True).stdout
    tiles.append(Image.open(io.BytesIO(png)).convert("RGB"))
sheet = Image.new("RGB", (256 * len(tiles), 256), bg)
for i, t in enumerate(tiles):
    sheet.paste(t, (256 * i, 0))
(ROOT / "out/debug").mkdir(parents=True, exist_ok=True)
sheet.save(ROOT / "out/debug/preview.png")
