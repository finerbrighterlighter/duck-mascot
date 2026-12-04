"""Write the 3D files of every variant that has a 3D model."""
from __future__ import annotations

from pathlib import Path

from .colour import palette_tones
from .export3d import to_obj, to_stl
from .gltf3d import to_glb
from .model import Model
from .ops import apply_variant
from .print3d import to_print_stl, variants_3d


def write_3d(out: Path, variants: dict, base: Model, lib: dict, palettes: dict) -> list[str]:
    """<name>.obj/.mtl/.stl/.glb and <name>-print.stl per variant. Returns the variant names."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    names = variants_3d(variants)
    for name in names:
        v = apply_variant(name, variants[name], base, lib, palettes, fit=False)
        tones = palette_tones(v.palette)
        obj, mtl = to_obj(v.model, tones, name)
        (out / f"{name}.obj").write_text(obj)
        (out / f"{name}.mtl").write_text(mtl)
        (out / f"{name}.stl").write_bytes(to_stl(v.model))
        (out / f"{name}.glb").write_bytes(to_glb(v.model, tones, name))
        (out / f"{name}-print.stl").write_bytes(to_print_stl(v.model))
    return names
