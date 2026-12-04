"""Pick the split and the two tone keys of every box face from the reference PNG.

For each split ('a', 'b') it renders an id map (one unique colour per visible
triangle), reads the reference pixels under each triangle, and maps their most
common colour to the nearest tone key of the box's role. It writes the best
split per face back into model/duck.json.
"""
import io
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PIL import Image  # noqa: E402

from duckgen.colour import MEASURED  # noqa: E402
from duckgen.geometry import box_faces, split_face  # noqa: E402
from duckgen.model import load_model  # noqa: E402
from duckgen.render import HEAD, _pts, items_of  # noqa: E402
from duckgen.sort import depth_order  # noqa: E402

model = load_model(ROOT / "model/duck.json")
ref = Image.open(ROOT / "reference/duck_mascot.png").convert("RGBA")
items, flats = items_of(model)
index = {id(it): i for i, it in enumerate(items)}
order = depth_order(items)


def idmap(split):
    polys, keys = [], {}
    n = 1
    for it in order:
        i = index[id(it)]
        if i in flats:
            continue
        for face in box_faces(it.box):
            for t, tri in enumerate(split_face(face, split)):
                c = f"#{n:06x}"
                keys[n] = (it.part, it.box, face.kind, t)
                polys.append(f'<polygon points="{_pts(tri, model)}" fill="{c}"/>')
                n += 1
    svg = HEAD.replace('stroke-width="0.75"', 'shape-rendering="crispEdges"') + "".join(polys) + "</svg>"
    png = subprocess.run(["rsvg-convert", "-w", "512", "-h", "512"], input=svg.encode(), capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(png)).convert("RGBA"), keys


def nearest(role, rgb):
    table = MEASURED[role]
    k = min((k for k in table if k != "base"), key=lambda k: sum((a - b) ** 2 for a, b in zip(table[k], rgb)))
    err = max(abs(a - b) for a, b in zip(table[k], rgb))
    return k, err


result = {}
for split in ("a", "b"):
    img, keys = idmap(split)
    buckets = {}
    for p, q in zip(img.getdata(), ref.getdata()):
        if p[3] == 255 and q[3] > 250:
            n = (p[0] << 16) | (p[1] << 8) | p[2]
            if n in keys:
                buckets.setdefault(n, Counter())[q[:3]] += 1
    for n, cnt in buckets.items():
        part, box, kind, t = keys[n]
        total = sum(cnt.values())
        mode, _ = cnt.most_common(1)[0]
        key, err = nearest(box.role, mode)
        pure = sum(c for col, c in cnt.items() if max(abs(a - b) for a, b in zip(col, MEASURED[box.role][key])) <= 24)
        result.setdefault((part, box.origin, kind), {}).setdefault(split, {})[t] = (key, pure, total, err)

data = json.loads((ROOT / "model/duck.json").read_text())
for (part, origin, kind), by_split in sorted(result.items(), key=lambda kv: str(kv[0])):
    def score(s):
        return sum(v[1] for v in by_split.get(s, {}).values())
    best = max(("a", "b"), key=score)
    tris = by_split[best]
    k0 = tris.get(0, tris.get(1))[0]
    k1 = tris.get(1, tris.get(0))[0]
    tot = sum(v[2] for v in tris.values())
    print(f"{part:7} {str(origin):24} {kind:5} split={best} {k0}/{k1}  pure={score(best)}/{tot}  other={score('b' if best == 'a' else 'a')}")
    for b in data["parts"][part]["boxes"]:
        if tuple(b["origin"]) == tuple(origin):
            b["diag"][kind] = [best, k0, k1]
(ROOT / "model/duck.json").write_text(json.dumps(data, indent=1) + "\n")
