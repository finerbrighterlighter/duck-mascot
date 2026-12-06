"""out/manifest.json: every variant with its role, tags and file paths (relative to out/).

A site reads it to find ducks by name, role or tag. The kit holds no dates: which duck
shows when is the site's rule.

Change detection: each variant has a "hash" of its metadata and its SVG/JSON files, and
"kit" holds the variant count and one hash over all variant hashes (in manifest order)
and the quack files. A site keeps the "kit.hash" it last synced; a different value means
a duck was added, removed, replaced or reordered. Compare the variant hashes to see which.
PNG and ICO files are left out: they follow from the SVG, and their bytes depend on the
rasterizer version.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .sheet import GROUPS

BLUEPRINT_INKS = {"blueprint": "#00205b", "blueprint-yellow": "#ffdc00"}
SIZES = (16, 32, 180, 512)
HASHED = ("svg", "blueprint", "blueprint-yellow", "scroll", "scrollJson", "views")


def variant_hash(out: Path, entry: dict) -> str:
    """Hash of a variant's group, role, tags and its SVG/JSON files (names and bytes)."""
    h = hashlib.sha256(json.dumps({k: entry[k] for k in ("group", "role", "tags")}, sort_keys=True).encode())
    for key in HASHED:
        path = entry["files"].get(key)
        for p in (sorted(path.values()) if isinstance(path, dict) else [path] if path else []):
            h.update(p.encode() + b"\0" + (out / p).read_bytes() + b"\0")
    return h.hexdigest()[:16]


def is_filled(spec: dict) -> bool:
    return spec.get("style", "fill") == "fill" and not spec.get("explode")


def build_manifest(out: Path, variants: dict, roles: dict) -> dict:
    group_of = {v: g for g, names in GROUPS.items() for v in names}
    entries = {}
    for name, spec in variants.items():
        files: dict = {"svg": f"svg/{name}.svg",
                       "png": {str(s): f"png/{name}-{s}.png" for s in SIZES},
                       "ico": f"ico/{name}.ico"}
        if is_filled(spec):
            for folder in BLUEPRINT_INKS:
                files[folder] = f"svg/{folder}/{name}.svg"
        optional = {"scroll": f"anim/{name}-scroll.svg", "scrollJson": f"anim/{name}-scroll.json",
                    "glb": f"3d/{name}.glb", "obj": f"3d/{name}.obj", "mtl": f"3d/{name}.mtl",
                    "stl": f"3d/{name}.stl", "printStl": f"3d/{name}-print.stl",
                    "views": {v: f"views/{name}-{v}.svg" for v in ("front", "side", "top")}}
        for key, path in optional.items():
            paths = path.values() if isinstance(path, dict) else [path]
            if all((out / p).is_file() for p in paths):
                files[key] = path
        r = roles.get(name, {"role": "", "tags": []})
        entries[name] = {"group": group_of.get(name, "Other"), "role": r["role"], "tags": r["tags"], "files": files}
        entries[name]["hash"] = variant_hash(out, entries[name])
    result = {"canvas": {"width": 512, "height": 512, "viewBox": "0 0 512 512"},
              "lineColours": dict(BLUEPRINT_INKS),
              "variants": entries}
    kit = hashlib.sha256("".join(f"{n}:{e['hash']}\n" for n, e in entries.items()).encode())
    q = out / "quack" / "quack.json"
    if q.is_file():  # the quack duck: beak groups a page opens with CSS (duckgen/quack.py)
        result["quack"] = json.loads(q.read_text())
        for f in sorted((out / "quack").glob("*.svg")) + [q]:
            kit.update(f.name.encode() + b"\0" + f.read_bytes() + b"\0")
    result["kit"] = {"count": len(entries), "hash": kit.hexdigest()[:16]}
    return result
