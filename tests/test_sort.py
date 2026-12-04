import pytest

from duckgen.model import Box
from duckgen.sort import CycleError, PlacedBox, depth_order

D = {"top": "a", "left": "a", "right": "a"}


def pb(part, origin, size):
    return PlacedBox(part, Box(origin, size, "plumage", D))


def names(items):
    return [i.part for i in items]


def test_front_box_draws_after_back_box():
    a, b = pb("A", (0, 0, 0), (2, 2, 2)), pb("B", (2, 0, 0), (2, 2, 2))
    assert names(depth_order([b, a])) == ["A", "B"]


def test_upper_box_draws_after_lower_box():
    a, b = pb("A", (0, 0, 2), (2, 2, 2)), pb("B", (0, 0, 0), (2, 2, 2))
    assert names(depth_order([a, b])) == ["B", "A"]


def test_tall_thin_vs_wide_flat():
    # Origin-sum sort draws the slab (origin sum -5) first and the tall box over it,
    # although the slab sits in front of the tall box along y.
    tall = pb("tall", (0, 0, 0), (1, 1, 8))
    slab = pb("slab", (-6, 1, 0), (12, 2, 1))
    assert names(depth_order([tall, slab])) == ["tall", "slab"]
    assert names(depth_order([slab, tall])) == ["tall", "slab"]


def test_non_overlapping_keep_model_order():
    a, b = pb("A", (0, 0, 0), (1, 1, 1)), pb("B", (20, -20, 0), (1, 1, 1))
    assert names(depth_order([b, a])) == ["B", "A"]


def test_cycle_raises():
    # A is behind B along x, B behind C along y, C behind A along z.
    a = pb("A", (0, 0, 1), (1, 2, 1))
    b = pb("B", (1, 0, 0), (1, 1, 2))
    c = pb("C", (0, 1, 0), (2, 1, 1))
    with pytest.raises(CycleError, match="A|B|C"):
        depth_order([a, b, c])
