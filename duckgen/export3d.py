"""3D export: OBJ + MTL (coloured, low-poly faces) and binary STL (solid, for printing).

The model's axes are left-handed (x goes down-right, y down-left on screen). The export
maps a model point (x, y, z) to (y, z, -x) / 10: a right-handed, Y-up space in which the
duck looks the same as in the SVG and the beak points along -Z. One unit is 1 mm when
printed, so the master duck is about 41 mm tall.
"""
from __future__ import annotations

import struct

from .geometry import box_faces, split_face
from .model import Box, Model

SCALE = 0.1
SKIP = {"shadow"}  # a drawing effect, not a solid
HIDDEN_TONE = {"-x": "right1", "-y": "left0", "-z": "left1"}


def _t(p):
    x, y, z = p
    return (y * SCALE, z * SCALE, -x * SCALE)


def _sub(a, b):
    return tuple(i - j for i, j in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return sum(i * j for i, j in zip(a, b))


def _outward(tri, normal_model):
    """Transform a model triangle and order it so its winding faces the outward normal."""
    a, b, c = (_t(p) for p in tri)
    n = _t(normal_model)  # T is orthogonal (times a scale), so normals transform like points
    if _dot(_cross(_sub(b, a), _sub(c, a)), n) < 0:
        b, c = c, b
    return (a, b, c), n


def _box_triangles(box: Box):
    """Yield (triangle in model space, outward normal, tone key) for all 6 faces."""
    normals = {"top": (0, 0, 1), "left": (0, 1, 0), "right": (1, 0, 0)}
    for face in box_faces(box):
        split, k0, k1 = box.face_spec(face.kind)
        t0, t1 = split_face(face, split)
        yield t0, normals[face.kind], k0
        yield t1, normals[face.kind], k1
    (x1, y1, z1), (x2, y2, z2) = box.lo, box.hi
    hidden = {
        "-x": ((x1, y1, z1), (x1, y2, z1), (x1, y2, z2), (x1, y1, z2), (-1, 0, 0)),
        "-y": ((x1, y1, z1), (x2, y1, z1), (x2, y1, z2), (x1, y1, z2), (0, -1, 0)),
        "-z": ((x1, y1, z1), (x2, y1, z1), (x2, y2, z1), (x1, y2, z1), (0, 0, -1)),
    }
    for key, (a, b, c, d, n) in hidden.items():
        yield (a, b, c), n, HIDDEN_TONE[key]
        yield (a, c, d), n, HIDDEN_TONE[key]


def _flat_triangles(points):
    """A flat as two-sided triangles, lifted 0.5 units off its plane along the positive axis."""
    axis = next((i for i in range(3) if max(p[i] for p in points) - min(p[i] for p in points) < 1e-6), None)
    lift = [0.0, 0.0, 0.0]
    if axis is not None:
        lift[axis] = 0.5
    pts = [tuple(c + d for c, d in zip(p, lift)) for p in points]
    for i in range(1, len(pts) - 1):
        tri = (pts[0], pts[i], pts[i + 1])
        e = _cross(_sub(tri[1], tri[0]), _sub(tri[2], tri[0]))
        yield tri, e
        yield tri, tuple(-v for v in e)


def triangles(model: Model, tones: dict):
    """Yield (part, colour, (a, b, c), normal) in export space (mm), wound outward. No shadow."""
    for pname, part in model.parts.items():
        if pname in SKIP:
            continue
        for box in part.boxes:
            t = tones[box.role]
            for tri, normal, key in _box_triangles(box):
                abc, n = _outward(tri, normal)
                yield pname, t[key], abc, n
        for fl in part.flats:
            for tri, normal in _flat_triangles(fl.points):
                abc, n = _outward(tri, normal)
                yield pname, tones[fl.role][fl.tone], abc, n


def to_obj(model: Model, tones: dict, name: str) -> tuple[str, str]:
    """OBJ and MTL text. One material per colour; the MTL file is named <name>.mtl."""
    verts: list[str] = []
    faces: list[str] = []
    colours: dict[str, str] = {}
    for n, (part, colour, abc, _) in enumerate(triangles(model, tones)):
        mat = "c_" + colour.lstrip("#")
        colours[mat] = colour
        for p in abc:
            verts.append("v {:.4f} {:.4f} {:.4f}".format(*p))
        faces.append((part, mat, f"f {3 * n + 1} {3 * n + 2} {3 * n + 3}"))

    out = [f"# duck-mascot {name}: Y up, 1 unit = 1 mm", f"mtllib {name}.mtl", *verts]
    current = (None, None)
    for part, mat, f in faces:
        if part != current[0]:
            out.append(f"o {part}")
            current = (part, None)
        if mat != current[1]:
            out.append(f"usemtl {mat}")
            current = (part, mat)
        out.append(f)
    mtl = [f"# duck-mascot {name}"]
    for mat, colour in sorted(colours.items()):
        r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
        mtl += [f"newmtl {mat}", f"Kd {r:.4f} {g:.4f} {b:.4f}", "illum 1"]
    return "\n".join(out) + "\n", "\n".join(mtl) + "\n"


def stl_bytes(boxes) -> bytes:
    """Binary STL of closed boxes."""
    tris = []
    for box in boxes:
        for tri, normal, _ in _box_triangles(box):
            (a, b, c), nrm = _outward(tri, normal)
            length = sum(v * v for v in nrm) ** 0.5
            tris.append((tuple(v / length for v in nrm), a, b, c))
    head = b"duck-mascot STL, 1 unit = 1 mm".ljust(80, b" ")
    body = b"".join(struct.pack("<12fH", *n, *a, *b, *c, 0) for n, a, b, c in tris)
    return head + struct.pack("<I", len(tris)) + body


def solid_boxes(model: Model) -> list[Box]:
    """Every box but the shadow's."""
    return [b for pname, part in model.parts.items() if pname not in SKIP for b in part.boxes]


def to_stl(model: Model) -> bytes:
    """Binary STL of every box (no flats, no shadow): closed solids for printing."""
    return stl_bytes(solid_boxes(model))
