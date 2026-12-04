import json
from pathlib import Path

from duckgen.build3d import write_3d
from duckgen.colour import load_palettes
from duckgen.model import load_model

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
PALS = load_palettes(ROOT / "model" / "palettes.json")
LIB = json.loads((ROOT / "model" / "parts_lib.json").read_text())
ALL = json.loads((ROOT / "model" / "variants.json").read_text())


def test_write_3d(tmp_path):
    variants = {k: ALL[k] for k in ("duck", "sleep", "suitcase", "exploded", "blueprint")}
    names = write_3d(tmp_path, variants, BASE, LIB, PALS)
    assert names == ["duck", "sleep", "suitcase"]
    for v in names:
        for f in (f"{v}.obj", f"{v}.mtl", f"{v}.stl", f"{v}.glb", f"{v}-print.stl"):
            assert (tmp_path / f).stat().st_size > 0, f
        assert (tmp_path / f"{v}.glb").read_bytes()[:4] == b"glTF"
    assert not (tmp_path / "exploded.glb").exists()
