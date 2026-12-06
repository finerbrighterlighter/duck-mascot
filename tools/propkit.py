"""Helpers for writing props into model/parts_lib.json from a small script.

    import sys; sys.path.insert(0, "tools")
    from propkit import box, xrect, write
    write({"my_prop": {"boxes": [box((0, -40, 0), (40, 80, 30), "prop_dark")]}})

Coordinates are relative to the anchor the variant names ("at": "head.top", "body.front",
"foot_l.base", "beak.tip", "head.side"). x points to the beak, y to the duck's left, z up.
On screen, +x faces sit on the right side, +y faces on the left side. Roles: prop_dark,
prop_light, prop_accent, prop_extra (a variant can pin their colours with "colours").
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLAT = {"top": ["a", "top0", "top0"], "left": ["a", "left0", "left0"], "right": ["a", "right0", "right0"]}


def box(o, s, role):
    """A box: origin (lowest corner) and size, one flat colour per face."""
    return {"origin": [round(c, 2) for c in o], "size": [round(c, 2) for c in s], "role": role, "diag": FLAT}


def xrect(x, y0, y1, z0, z1, role, tone="right0"):
    """A flat rectangle on a +x face (screen right side). Put it 0.01 outside the face."""
    return {"points": [[x, y0, z0], [x, y1, z0], [x, y1, z1], [x, y0, z1]], "role": role, "tone": tone}


def yrect(y, x0, x1, z0, z1, role, tone="left0"):
    """A flat rectangle on a +y face (screen left side)."""
    return {"points": [[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]], "role": role, "tone": tone}


def zrect(z, x0, x1, y0, y1, role):
    """A flat rectangle on a top face."""
    return {"points": [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], "role": role, "tone": "top0"}


def xpoly(x, pts, role, tone="right0"):
    """A flat polygon on the plane x: pts are (y, z). Screen left to right is y decreasing."""
    return {"points": [[x, y, z] for y, z in pts], "role": role, "tone": tone}


def ypoly(y, pts, role, tone="left0"):
    """A flat polygon on the plane y: pts are (x, z). Use it for side views (bike, motorcycle)."""
    return {"points": [[x, y, z] for x, z in pts], "role": role, "tone": tone}


def octagon(c0, c1, r):
    """Eight points round (c0, c1): a round shape for xpoly or ypoly."""
    return [(c0 + r * math.cos((i + 0.5) * math.pi / 4), c1 + r * math.sin((i + 0.5) * math.pi / 4)) for i in range(8)]


def glyph_x(x, rows, y1, z1, cell, role):
    """A block glyph (rows of '0'/'1') on a +x face, top-left corner at (y1, z1)."""
    out = []
    for i, row in enumerate(rows):
        for j, bit in enumerate(row):
            if bit == "1":
                ya, za = y1 - (j + 1) * cell, z1 - (i + 1) * cell
                out.append(xrect(x, ya, ya + cell + 0.2, za, za + cell + 0.2, role))
    return out


def scale(prop, k):
    """Scale a prop about its anchor."""
    for b in prop.get("boxes", []):
        b["origin"] = [round(c * k, 2) for c in b["origin"]]
        b["size"] = [round(c * k, 2) for c in b["size"]]
    for f in prop.get("flats", []):
        f["points"] = [[round(c * k, 2) for c in q] for q in f["points"]]
    return prop


def write(props, path=ROOT / "model/parts_lib.json"):
    """Add or replace props in parts_lib.json (other props keep their place)."""
    p = Path(path)
    lib = json.loads(p.read_text())
    lib["props"].update(props)
    p.write_text(json.dumps(lib, indent=1) + "\n")
