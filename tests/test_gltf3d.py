import json
import struct
from pathlib import Path

from duckgen.colour import load_palettes, palette_tones
from duckgen.gltf3d import to_glb
from duckgen.model import load_model

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
TONES = palette_tones(load_palettes(ROOT / "model" / "palettes.json")["classic"])
SIZES = {5126: 4, 5125: 4, 5123: 2, 5121: 1}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def _parse(data):
    magic, version, length = struct.unpack("<4sII", data[:12])
    assert magic == b"glTF" and version == 2 and length == len(data)
    jlen, jtype = struct.unpack("<II", data[12:20])
    assert jtype == 0x4E4F534A and jlen % 4 == 0
    gltf = json.loads(data[20:20 + jlen])
    off = 20 + jlen
    blen, btype = struct.unpack("<II", data[off:off + 8])
    assert btype == 0x004E4942 and blen % 4 == 0 and off + 8 + blen == len(data)
    return gltf, data[off + 8:off + 8 + blen]


def test_glb_container():
    gltf, binary = _parse(to_glb(BASE, TONES, "duck"))
    assert gltf["asset"]["version"] == "2.0"
    assert gltf["buffers"][0]["byteLength"] <= len(binary)
    assert len(gltf["meshes"]) == 1
    for acc in gltf["accessors"]:
        bv = gltf["bufferViews"][acc["bufferView"]]
        need = acc["count"] * NCOMP[acc["type"]] * SIZES[acc["componentType"]]
        assert bv["byteLength"] == need
        assert bv["byteOffset"] + bv["byteLength"] <= gltf["buffers"][0]["byteLength"]
        assert bv["byteOffset"] % 4 == 0


def test_glb_position_bounds_and_scale():
    gltf, binary = _parse(to_glb(BASE, TONES, "duck"))
    prim = gltf["meshes"][0]["primitives"][0]
    acc = gltf["accessors"][prim["attributes"]["POSITION"]]
    bv = gltf["bufferViews"][acc["bufferView"]]
    vals = struct.unpack(f"<{acc['count'] * 3}f", binary[bv["byteOffset"]:bv["byteOffset"] + bv["byteLength"]])
    pts = [vals[i:i + 3] for i in range(0, len(vals), 3)]
    for k in range(3):
        assert abs(min(p[k] for p in pts) - acc["min"][k]) < 1e-6
        assert abs(max(p[k] for p in pts) - acc["max"][k]) < 1e-6
    height = acc["max"][1] - acc["min"][1]
    assert 0.03 < height < 0.06  # metres: the master is about 41 mm tall
    assert abs(acc["min"][1]) < 1e-6  # stands on y = 0
    for name in ("NORMAL", "COLOR_0"):
        assert gltf["accessors"][prim["attributes"][name]]["count"] == acc["count"]
    assert acc["count"] % 3 == 0


def test_glb_beak_faces_plus_z():
    gltf, binary = _parse(to_glb(BASE, TONES, "duck"))
    acc = gltf["accessors"][gltf["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
    # the beak is the part with the largest model x: it ends at max z in the GLB
    tip = BASE.parts["beak"].boxes[0].hi[0]
    tail = min(b.lo[0] for p in BASE.parts.values() for b in p.boxes)
    # model x maps to GLB +z (0.1 mm per model unit, in metres): the duck faces a default camera
    assert abs(acc["max"][2] - tip * 1e-4) < 1e-6
    assert abs(acc["min"][2] - tail * 1e-4) < 1e-6


def test_glb_colours_from_palette():
    gltf, binary = _parse(to_glb(BASE, TONES, "duck"))
    acc = gltf["accessors"][gltf["meshes"][0]["primitives"][0]["attributes"]["COLOR_0"]]
    assert acc["type"] in ("VEC3", "VEC4")
    assert gltf["materials"][0]["pbrMetallicRoughness"]["metallicFactor"] == 0


def _floats(gltf, binary, attr):
    acc = gltf["accessors"][gltf["meshes"][0]["primitives"][0]["attributes"][attr]]
    bv = gltf["bufferViews"][acc["bufferView"]]
    return list(struct.iter_unpack("<3f", binary[bv["byteOffset"]:bv["byteOffset"] + bv["byteLength"]]))


def test_glb_winding_matches_normals():
    gltf, binary = _parse(to_glb(BASE, TONES, "duck"))
    pos, nrm = _floats(gltf, binary, "POSITION"), _floats(gltf, binary, "NORMAL")
    for i in range(0, len(pos), 3):
        a, b, c = pos[i:i + 3]
        e1 = [b[k] - a[k] for k in range(3)]
        e2 = [c[k] - a[k] for k in range(3)]
        cr = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        n = nrm[i]
        assert abs(sum(v * v for v in n) - 1) < 1e-5
        assert sum(cr[k] * n[k] for k in range(3)) > 0
