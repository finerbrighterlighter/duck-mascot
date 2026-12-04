import json
import struct
from collections import Counter
from pathlib import Path

from duckgen.colour import load_palettes, palette_tones
from duckgen.export3d import to_obj, to_stl
from duckgen.model import load_model

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
TONES = palette_tones(load_palettes(ROOT / "model" / "palettes.json")["classic"])
N_BOXES = sum(len(p.boxes) for n, p in BASE.parts.items() if n != "shadow")


def _parse_obj(text):
    v, f, mats = [], [], set()
    for line in text.splitlines():
        if line.startswith("v "):
            v.append(tuple(map(float, line.split()[1:])))
        elif line.startswith("f "):
            f.append([int(i.split("/")[0]) for i in line.split()[1:]])
        elif line.startswith("usemtl "):
            mats.add(line.split()[1])
    return v, f, mats


def test_obj_indices_and_materials():
    obj, mtl = to_obj(BASE, TONES, "duck")
    v, f, used = _parse_obj(obj)
    assert obj.startswith("# duck-mascot") and "mtllib duck.mtl" in obj
    assert all(1 <= i <= len(v) for face in f for i in face)
    defined = {line.split()[1] for line in mtl.splitlines() if line.startswith("newmtl ")}
    assert used <= defined
    # each material colour is a real tone of the palette
    tones = {c for role in TONES.values() for c in role.values()}
    for line in mtl.splitlines():
        if line.startswith("Kd "):
            r, g, b = (round(float(x) * 255) for x in line.split()[1:])
            assert "#{:02x}{:02x}{:02x}".format(r, g, b) in tones


def test_obj_y_up_and_beak_forward():
    # OBJ is Y-up. The beak points along the model's +x, which becomes -Z in the OBJ.
    obj, _ = to_obj(BASE, TONES, "duck")
    v, _, _ = _parse_obj(obj)
    ys = [p[1] for p in v]
    assert min(ys) < 0 < max(ys)  # feet below the body bottom (z < 0), head above
    beak = BASE.parts["beak"].boxes[0]
    tip_x = beak.hi[0] / 10
    assert any(abs(p[2] + tip_x) < 1e-6 for p in v)


def test_stl_is_closed_boxes():
    data = to_stl(BASE)
    n = struct.unpack("<I", data[80:84])[0]
    assert n == 12 * N_BOXES and len(data) == 84 + 50 * n
    edges = Counter()
    for i in range(n):
        off = 84 + 50 * i + 12
        tri = [struct.unpack("<3f", data[off + 12 * k: off + 12 * k + 12]) for k in range(3)]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            edges[tuple(sorted((tuple(round(c, 4) for c in tri[a]), tuple(round(c, 4) for c in tri[b]))))] += 1
    assert all(c % 2 == 0 for c in edges.values())  # every edge is shared: closed solids


def test_stl_normals_point_out():
    data = to_stl(BASE)
    n = struct.unpack("<I", data[80:84])[0]
    for i in range(n):
        off = 84 + 50 * i
        nx, ny, nz = struct.unpack("<3f", data[off:off + 12])
        tri = [struct.unpack("<3f", data[off + 12 + 12 * k: off + 24 + 12 * k]) for k in range(3)]
        e1 = [tri[1][j] - tri[0][j] for j in range(3)]
        e2 = [tri[2][j] - tri[0][j] for j in range(3)]
        cr = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        assert cr[0] * nx + cr[1] * ny + cr[2] * nz > 0  # winding agrees with the normal
