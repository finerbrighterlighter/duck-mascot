"""Compare a start duck as the builder page draws it (left) with the kit render (right).

Usage: tools/builder_diff.py VARIANT [OUT.png]
Use it when test_start_ducks_rebuild_their_variant fails: the difference shows which prop
the builder draws at another depth (a prop that cuts into the duck, or one prop with parts
in front of and behind the duck).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PIL import Image, ImageChops  # noqa: E402

import tests.test_builder as T  # noqa: E402

name = sys.argv[1]
out = Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / "out/debug/builder-diff.png")
cat = T.build_catalog(T.BASE, T.LIB, T.PALS, T.VARIANTS, T.CURATED)
start = next((s for s in cat["starts"] if s["variant"] == name), None)
if start is None:
    sys.exit(f"{name}: not a start duck (see catalog 'excluded')")
svg, _ = T.compose(cat, start["sel"])
a, b = T.raster(svg, 256), T.raster(T._kit_render(cat, T.VARIANTS[name]), 256)
sheet = Image.new("RGBA", (512, 256), "white")
sheet.paste(a, (0, 0), a)
sheet.paste(b, (256, 0), b)
out.parent.mkdir(parents=True, exist_ok=True)
sheet.save(out)
diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).convert("L").point(lambda v: 255 if v > 40 else 0)
print(out, "difference box (256 px):", diff.getbbox())
