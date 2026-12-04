import subprocess
from pathlib import Path

import pytest
from PIL import Image
import io

ROOT = Path(__file__).parent.parent
REF = ROOT / "reference" / "duck_mascot.png"


def raster(svg_text: str, size: int = 512, bg: str | None = None) -> Image.Image:
    cmd = ["rsvg-convert", "-w", str(size), "-h", str(size)]
    if bg:
        cmd += ["-b", bg]
    out = subprocess.run(cmd, input=svg_text.encode(), capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(out)).convert("RGBA")


@pytest.fixture(scope="session")
def master_svg() -> str:
    from duckgen.colour import load_palettes, palette_tones
    from duckgen.model import load_model
    from duckgen.render import render
    m = load_model(ROOT / "model" / "duck.json")
    t = palette_tones(load_palettes(ROOT / "model" / "palettes.json")["classic"])
    return render(m, t)
