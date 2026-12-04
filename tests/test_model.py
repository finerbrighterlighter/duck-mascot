import json

import pytest

from duckgen.model import ModelError, load_model


def _write(tmp_path, data):
    p = tmp_path / "m.json"
    p.write_text(json.dumps(data))
    return p


BOX = {"origin": [0, 0, 0], "size": [1, 1, 1], "role": "plumage",
       "diag": {"top": "a", "left": "a", "right": "a"}}


def test_load_minimal_model(tmp_path):
    m = load_model(_write(tmp_path, {"unit": 10, "origin_px": [0, 0], "parts": {"head": {"boxes": [BOX]}}}))
    head = m.parts["head"]
    assert head.boxes[0].size == (1, 1, 1)
    assert head.explode == (0, 0, 0)
    assert head.anchors == {}
    assert m.unit == 10


def test_load_rejects_unknown_role(tmp_path):
    bad = dict(BOX, role="nope")
    with pytest.raises(ModelError, match="head.*nope"):
        load_model(_write(tmp_path, {"unit": 10, "origin_px": [0, 0], "parts": {"head": {"boxes": [bad]}}}))


def test_load_rejects_zero_size(tmp_path):
    bad = dict(BOX, size=[1, 0, 1])
    with pytest.raises(ModelError, match="head.*size"):
        load_model(_write(tmp_path, {"unit": 10, "origin_px": [0, 0], "parts": {"head": {"boxes": [bad]}}}))


def test_load_rejects_bad_diag(tmp_path):
    bad = dict(BOX, diag={"top": "c", "left": "a", "right": "a"})
    with pytest.raises(ModelError, match="head.*diag"):
        load_model(_write(tmp_path, {"unit": 10, "origin_px": [0, 0], "parts": {"head": {"boxes": [bad]}}}))


def test_load_flat(tmp_path):
    flat = {"points": [[0, 0, 0], [1, 0, 0], [1, 1, 0]], "role": "shadow", "tone": "top0"}
    m = load_model(_write(tmp_path, {"unit": 10, "origin_px": [0, 0], "parts": {"shadow": {"flats": [flat]}}}))
    assert m.parts["shadow"].flats[0].points[1] == (1, 0, 0)


def test_diag_with_tone_keys(tmp_path):
    box = dict(BOX, diag={"top": ["b", "top0", "right0"], "left": "a", "right": ["a", "top1", "right0"]})
    m = load_model(_write(tmp_path, {"unit": 1, "origin_px": [0, 0], "parts": {"tail": {"boxes": [box]}}}))
    b = m.parts["tail"].boxes[0]
    assert b.face_spec("top") == ("b", "top0", "right0")
    assert b.face_spec("left") == ("a", "left0", "left1")


def test_diag_with_bad_tone_key(tmp_path):
    box = dict(BOX, diag={"top": ["b", "top9", "top0"], "left": "a", "right": "a"})
    with pytest.raises(ModelError, match="tail.*top9"):
        load_model(_write(tmp_path, {"unit": 1, "origin_px": [0, 0], "parts": {"tail": {"boxes": [box]}}}))
