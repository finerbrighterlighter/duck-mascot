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
