"""GLB export: binary glTF 2.0, one mesh with flat-shaded, vertex-coloured triangles.

Y is up and one unit is one metre, as glTF expects. The duck stands on y = 0 and its beak
points along +Z, so a default viewer camera sees its front. Open the file in
<model-viewer>, three.js or Blender.
"""
from __future__ import annotations

import json
import struct

from .export3d import triangles
from .model import Model

MM = 0.001  # export units are millimetres
FLOAT, ARRAY_BUFFER = 5126, 34962


def _linear(colour: str) -> tuple[float, float, float]:
    """sRGB '#rrggbb' to linear RGB, as glTF vertex colours need."""
    out = []
    for i in (1, 3, 5):
        c = int(colour[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def to_glb(model: Model, tones: dict, name: str) -> bytes:
    pos, nrm, col = [], [], []
    for _, colour, abc, n in triangles(model, tones):
        length = sum(v * v for v in n) ** 0.5
        if length < 1e-12:  # a degenerate flat triangle: nothing to draw
            continue
        n = (-n[0] / length, n[1] / length, -n[2] / length)  # half turn about Y keeps the winding
        rgb = _linear(colour)
        for p in abc:
            pos.append((-p[0] * MM, p[1] * MM, -p[2] * MM))
            nrm.append(n)
            col.append(rgb)
    floor = min(p[1] for p in pos)
    pos = [(x, y - floor, z) for x, y, z in pos]
    count = len(pos)

    blobs = [b"".join(struct.pack("<3f", *v) for v in data) for data in (pos, nrm, col)]
    views, offset = [], 0
    for blob in blobs:
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(blob), "target": ARRAY_BUFFER})
        offset += len(blob)
    # min/max from the float32 values that are stored, so they match the buffer exactly
    stored = list(struct.iter_unpack("<3f", blobs[0]))
    accessors = [
        {"bufferView": 0, "componentType": FLOAT, "count": count, "type": "VEC3",
         "min": [min(p[k] for p in stored) for k in range(3)],
         "max": [max(p[k] for p in stored) for k in range(3)]},
        {"bufferView": 1, "componentType": FLOAT, "count": count, "type": "VEC3"},
        {"bufferView": 2, "componentType": FLOAT, "count": count, "type": "VEC3"},
    ]
    gltf = {
        "asset": {"version": "2.0", "generator": "duckgen"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": [{
            "attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2}, "material": 0, "mode": 4}]}],
        "materials": [{"name": "duck", "doubleSided": True, "pbrMetallicRoughness": {
            "baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 1}}],
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": offset}],
    }
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    binary = b"".join(blobs)
    binary += b"\0" * (-len(binary) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(binary), 0x004E4942) + binary)
