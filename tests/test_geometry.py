import math

from duckgen.geometry import box_faces, project, split_face
from duckgen.model import Box


def test_project_axes():
    u, o = 10.0, (100.0, 100.0)
    assert project((0, 0, 0), u, o) == (100.0, 100.0)
    x = project((1, 0, 0), u, o)
    assert x[0] > 100 and x[1] == 105.0  # +x goes down-right
    y = project((0, 1, 0), u, o)
    assert y[0] < 100 and y[1] == 105.0  # +y goes down-left
    assert project((0, 0, 1), u, o) == (100.0, 90.0)  # +z goes up
    assert abs((x[1] - 100) / (x[0] - 100) - math.tan(math.radians(30))) < 1e-9


def test_box_faces_kinds_and_split():
    b = Box((0, 0, 0), (2, 3, 4), "plumage", {"top": "a", "left": "b", "right": "a"})
    faces = box_faces(b)
    assert [f.kind for f in faces] == ["top", "left", "right"]
    top, left, right = faces
    assert all(c[2] == 4 for c in top.corners)
    assert all(c[1] == 3 for c in left.corners)  # +y face
    assert all(c[0] == 2 for c in right.corners)  # +x face
    for face in faces:
        for diag in ("a", "b"):
            t0, t1 = split_face(face, diag)
            assert set(t0) | set(t1) == set(face.corners)
            assert len(set(t0) & set(t1)) == 2
    a0, _ = split_face(top, "a")
    b0, _ = split_face(top, "b")
    assert set(a0) != set(b0)
