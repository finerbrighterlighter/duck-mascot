"""python3 -m duckgen build [--out out] [--variants model/variants.json]"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

from .anim import animatable, scroll_svg
from .quack import quack_svgs
from .builder import CARD_H, CARD_W, build_catalog, quack_card_svg
from .colour import load_palettes, palette_tones
from .build3d import write_3d
from .model import load_model
from .views import VIEWS, render_view
from .ops import VariantError, apply_variant
from .sort import CycleError
from .raster import rasterize, write_ico
from .manifest import BLUEPRINT_INKS, build_manifest, is_filled
from .render import blueprint_svg, render
from .sheet import contact_sheet, sheet_svg

ROOT = Path(__file__).resolve().parent.parent
SIZES = (16, 32, 180, 512)
FAVICONS = {"favicon-16x16.png": 16, "favicon-32x32.png": 32, "apple-touch-icon.png": 180,
            "android-chrome-192x192.png": 192, "android-chrome-512x512.png": 512}


ICO_SIZES = (16, 32, 48, 256)


def _ico_images(svg: Path, tmpdir: Path, sizes) -> list[bytes]:
    """PNG data of the SVG at each size, for an ICO file."""
    images = []
    for s in sizes:
        tmp = tmpdir / f".ico-{s}.png"
        rasterize(svg, tmp, s)
        images.append(tmp.read_bytes())
        tmp.unlink()
    return images


def _stamp_module():
    """tools/stamp.py (format stamp/1, tools/STAMP.md): a copy kept the same in each repo, so it is loaded by path."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("stamp", ROOT / "tools" / "stamp.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


QUACK_ITEM = "quack-files"  # one stamp item for out/quack/ (a duck is already called "quack")


def write_kit_stamp(out: Path, manifest: dict) -> dict:
    """out/stamp.json: one item per duck (its manifest hash) and one for the quack files."""
    st = _stamp_module()
    items = {name: v["hash"] for name, v in manifest["variants"].items()}
    qdir = out / "quack"
    if qdir.is_dir():
        data = b"".join(f.name.encode() + b"\0" + f.read_bytes() + b"\0" for f in sorted(qdir.iterdir()) if f.is_file())
        items[QUACK_ITEM] = st.item_hash(data)
    return st.write_stamp(out / "stamp.json", "duck-mascot", items)


class BuildError(ValueError):
    """The variants file cannot be read."""


def build(out: Path, variants_path: Path) -> None:
    base = load_model(ROOT / "model/duck.json")
    pals = load_palettes(ROOT / "model/palettes.json")
    lib = json.loads((ROOT / "model/parts_lib.json").read_text())
    try:
        variants = json.loads(Path(variants_path).read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise BuildError(f"variants file {variants_path}: {e}") from None
    if not isinstance(variants, dict):
        raise BuildError(f"variants file {variants_path}: must be an object of name: spec")
    svgs = {}
    for name, spec in variants.items():  # validate and render all before writing anything
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            raise VariantError(f"variant '{name}': name must use a-z, 0-9 and '-'")
        v = apply_variant(name, spec, base, lib, pals)
        try:
            svgs[name] = render(v.model, palette_tones(v.palette), v.style)
        except (CycleError, ValueError, KeyError) as e:
            raise VariantError(f"variant '{name}': {e}") from None
    for d in ("svg", "png", "favicon", "ico"):
        (out / d).mkdir(parents=True, exist_ok=True)
    for name, svg in svgs.items():
        path = out / "svg" / f"{name}.svg"
        path.write_text(svg)
        for s in SIZES:
            rasterize(path, out / "png" / f"{name}-{s}.png", s)
        write_ico(_ico_images(path, out / "ico", ICO_SIZES), out / "ico" / f"{name}.ico")
    if "duck" in svgs:
        master = out / "svg" / "duck.svg"
        for fname, s in FAVICONS.items():
            rasterize(master, out / "favicon" / fname, s)
        write_ico(_ico_images(master, out / "favicon", (16, 32, 48)), out / "favicon" / "favicon.ico")
    if "exploded" in variants:
        (out / "anim").mkdir(parents=True, exist_ok=True)
        for name in animatable(variants):
            anim_svg, anim_meta = scroll_svg(name, base, lib, pals, variants)
            (out / "anim" / f"{name}-scroll.svg").write_text(anim_svg)
            (out / "anim" / f"{name}-scroll.json").write_text(json.dumps(anim_meta, indent=1) + "\n")
    if "duck" in variants:
        qfiles, qmeta = quack_svgs(base, lib, pals, variants)
        (out / "quack").mkdir(parents=True, exist_ok=True)
        for qname, qsvg in qfiles.items():
            (out / "quack" / f"{qname}.svg").write_text(qsvg)
        (out / "quack" / "quack.json").write_text(json.dumps(qmeta, indent=1) + "\n")
        (out / "quack" / "quack.mp3").write_bytes((Path(__file__).parent / "builder_web/sounds/quack.mp3").read_bytes())
    (out / "views").mkdir(parents=True, exist_ok=True)
    for name in write_3d(out / "3d", variants, base, lib, pals):
        v = apply_variant(name, variants[name], base, lib, pals, fit=False)
        tones = palette_tones(v.palette)
        for view in VIEWS:
            (out / "views" / f"{name}-{view}.svg").write_text(render_view(v.model, tones, view))
    for folder, ink in BLUEPRINT_INKS.items():
        (out / "svg" / folder).mkdir(parents=True, exist_ok=True)
    for name, spec in variants.items():
        if is_filled(spec):
            model = apply_variant(name, spec, base, lib, pals).model  # same fit as svg/<name>.svg
            for folder, ink in BLUEPRINT_INKS.items():
                (out / "svg" / folder / f"{name}.svg").write_text(blueprint_svg(model, ink))
    roles = json.loads((ROOT / "model/roles.json").read_text())
    manifest = build_manifest(out, variants, roles)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")
    write_kit_stamp(out, manifest)
    if all(p in variants for p in ("duck", "navy")):  # the builder needs the base colours
        bdir = out / "builder"
        bdir.mkdir(parents=True, exist_ok=True)
        for f in (ROOT / "duckgen" / "builder_web").rglob("*"):
            if f.is_file():
                dest = bdir / f.relative_to(ROOT / "duckgen" / "builder_web")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(f.read_bytes())
        for f in ("favicon.ico", "favicon-32x32.png"):
            if (out / "favicon" / f).is_file():
                (bdir / f).write_bytes((out / "favicon" / f).read_bytes())
        cat = build_catalog(base, lib, pals, variants, json.loads((ROOT / "model/builder.json").read_text()))
        (bdir / "catalog.json").write_text(json.dumps(cat, separators=(",", ":")) + "\n")
        # /share (the sharer's page) is the same page as / and /q: the script picks the mode from the path
        (bdir / "share.html").write_text((bdir / "index.html").read_text())
        # chat-preview pictures for the share view: one per colour and background (static, made once here)
        pdir = bdir / "previews"; pdir.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            for p in cat["palettes"]:
                for bg in cat["backgrounds"]:
                    svg = Path(tmp) / f"{p}-{bg}.svg"
                    svg.write_text(quack_card_svg(cat, p, bg))
                    rasterize(svg, pdir / f"{p}-{bg}.png", CARD_W, CARD_H)
    (out / "index.html").write_text(contact_sheet(list(svgs)))
    sheet, sw, sh = sheet_svg(svgs)  # the README picture
    (out / "debug").mkdir(parents=True, exist_ok=True)  # the SVG is only a step: git ignores out/debug/
    (out / "debug" / "contact-sheet.svg").write_text(sheet)
    rasterize(out / "debug" / "contact-sheet.svg", out / "contact-sheet.png", sw, sh)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="duckgen")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write every variant to the output folder")
    b.add_argument("--out", type=Path, default=ROOT / "out")
    b.add_argument("--variants", type=Path, default=ROOT / "model/variants.json")
    args = ap.parse_args(argv)
    try:
        build(args.out, args.variants)
    except (VariantError, BuildError, RuntimeError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
