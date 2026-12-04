from PIL import Image

from tests.conftest import REF, raster


def _masks(img, thr):
    return [a > thr for a in img.getchannel("A").getdata()]


def test_master_matches_reference(master_svg):
    got, ref = raster(master_svg, 512), Image.open(REF).convert("RGBA")
    g, r = _masks(got, 128), _masks(ref, 128)
    inter = sum(1 for a, b in zip(g, r) if a and b)
    union = sum(1 for a, b in zip(g, r) if a or b)
    assert inter / union >= 0.97, f"IoU {inter / union:.4f}"
    both = [(p, q) for p, q in zip(got.getdata(), ref.getdata()) if p[3] > 250 and q[3] > 250]
    ok = sum(1 for p, q in both if max(abs(p[i] - q[i]) for i in range(3)) <= 24)
    assert ok / len(both) >= 0.97, f"colour share {ok / len(both):.4f}"


# Points inside each triangle of the head's visible faces (clear of eyes and beak).
# The overall fidelity test cannot see a swapped split here: the eyes and beak cover
# much of the head, so a wrong diagonal costs only a few percent of the pixels.
HEAD_POINTS = [(230, 55), (350, 55), (290, 30),      # top, back triangle
               (230, 85), (350, 85), (290, 110),     # top, front triangle
               (345, 110), (300, 175),               # right face, upper-left triangle
               (400, 140), (360, 180)]               # right face, lower-right triangle


def test_head_faces_match_reference(master_svg):
    got = raster(master_svg, 512).convert("RGB")
    ref = Image.open(REF).convert("RGB")
    bad = [(p, got.getpixel(p), ref.getpixel(p)) for p in HEAD_POINTS
           if max(abs(a - b) for a, b in zip(got.getpixel(p), ref.getpixel(p))) > 8]  # head tones differ by only 18
    assert not bad, bad
