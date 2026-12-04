"""Print fidelity numbers and write out/debug/{render,diff}.png. Usage: python3 -I tools/fidelity.py"""
import io
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PIL import Image, ImageChops  # noqa: E402

from duckgen.colour import load_palettes, palette_tones  # noqa: E402
from duckgen.model import load_model  # noqa: E402
from duckgen.render import render  # noqa: E402

svg = render(load_model(ROOT / "model/duck.json"), palette_tones(load_palettes(ROOT / "model/palettes.json")["classic"]))
png = subprocess.run(["rsvg-convert", "-w", "512", "-h", "512"], input=svg.encode(), capture_output=True, check=True).stdout
got = Image.open(io.BytesIO(png)).convert("RGBA")
ref = Image.open(ROOT / "reference/duck_mascot.png").convert("RGBA")
g = [a > 128 for a in got.getchannel("A").getdata()]
r = [a > 128 for a in ref.getchannel("A").getdata()]
inter = sum(a and b for a, b in zip(g, r)); union = sum(a or b for a, b in zip(g, r))
both = [(p, q) for p, q in zip(got.getdata(), ref.getdata()) if p[3] > 250 and q[3] > 250]
ok = sum(max(abs(p[i] - q[i]) for i in range(3)) <= 24 for p, q in both)
print(f"IoU {inter / union:.4f}  colour {ok / len(both):.4f}  bytes {len(svg.encode())}")
out = ROOT / "out/debug"; out.mkdir(parents=True, exist_ok=True)
white = lambda im: Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB")  # noqa: E731
got_w, ref_w = white(got), white(ref)
got_w.save(out / "render.png")
diff = ImageChops.difference(got_w, ref_w).point(lambda v: 255 if v > 24 else 0)
side = Image.new("RGB", (1536, 512), "white"); side.paste(ref_w, (0, 0)); side.paste(got_w, (512, 0)); side.paste(diff, (1024, 0))
side.save(out / "diff.png")
