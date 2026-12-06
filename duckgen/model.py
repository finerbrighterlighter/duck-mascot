"""Duck box model: data types and the JSON loader."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

Vec3 = tuple[float, float, float]

ROLES = frozenset({"plumage", "bill", "feet", "shadow", "eye", "glint",
                   "prop_dark", "prop_light", "prop_accent", "prop_extra"})
FACES = ("top", "left", "right")
TONES = frozenset(f"{f}{i}" for f in FACES for i in (0, 1))


class ModelError(ValueError):
    """The model file is not valid. The message names the part and the bad value."""


@dataclass(frozen=True)
class Box:
    origin: Vec3
    size: Vec3
    role: str
    diag: dict[str, str]

    def face_spec(self, face: str) -> tuple[str, str, str]:
        """(split, tone key of triangle 0, tone key of triangle 1) for one face."""
        v = self.diag[face]
        if isinstance(v, str):
            return (v, f"{face}0", f"{face}1")
        return tuple(v)  # type: ignore[return-value]

    @property
    def lo(self) -> Vec3:
        return self.origin

    @property
    def hi(self) -> Vec3:
        return tuple(o + s for o, s in zip(self.origin, self.size))  # type: ignore[return-value]


@dataclass(frozen=True)
class Flat:
    """A flat polygon on a box face or on the ground. `tone` is a key such as 'top0'."""
    points: tuple[Vec3, ...]
    role: str
    tone: str


@dataclass
class Part:
    name: str
    boxes: list[Box] = field(default_factory=list)
    flats: list[Flat] = field(default_factory=list)
    explode: Vec3 = (0, 0, 0)
    anchors: dict[str, Vec3] = field(default_factory=dict)


@dataclass
class Model:
    unit: float
    origin_px: tuple[float, float]
    parts: dict[str, Part]
    lines: frozenset = frozenset()  # parts drawn as blueprint lines inside a filled render
    split: list | None = None  # one palette per vertical band, left to right, across the duck's width
    split_parts: frozenset | None = None  # the parts the bands span (None: every part)
    tile: str | None = None  # solid square background colour behind the duck (None: transparent)


def _vec(v, where: str, n: int = 3) -> tuple:
    if not isinstance(v, list) or len(v) != n or not all(isinstance(c, (int, float)) for c in v):
        raise ModelError(f"{where}: expected a list of {n} numbers, got {v!r}")
    return tuple(v)


def parse_part(name: str, raw: dict, roles=ROLES) -> Part:
    if not isinstance(raw, dict):
        raise ModelError(f"{name}: part must be an object")
    boxes = []
    for i, b in enumerate(raw.get("boxes", [])):
        where = f"{name}.boxes[{i}]"
        size = _vec(b.get("size"), f"{where}.size")
        if any(s <= 0 for s in size):
            raise ModelError(f"{where}: size must be > 0, got {list(size)}")
        role = b.get("role")
        if role not in roles:
            raise ModelError(f"{where}: unknown role {role!r}")
        diag = b.get("diag", {})
        if set(diag) != set(FACES):
            raise ModelError(f"{where}: diag needs top, left and right, got {diag!r}")
        clean = {}
        for face, v in diag.items():
            if isinstance(v, list) and len(v) == 3 and v[0] in ("a", "b") and v[1] in TONES and v[2] in TONES:
                clean[face] = tuple(v)
            elif v in ("a", "b"):
                clean[face] = v
            else:
                raise ModelError(f"{where}: diag.{face} must be 'a', 'b' or [split, tone, tone], got {v!r}")
        boxes.append(Box(_vec(b.get("origin"), f"{where}.origin"), size, role, clean))
    flats = []
    for i, f in enumerate(raw.get("flats", [])):
        where = f"{name}.flats[{i}]"
        pts = f.get("points")
        if not isinstance(pts, list) or len(pts) < 3:
            raise ModelError(f"{where}: points needs 3 or more points")
        if f.get("role") not in roles:
            raise ModelError(f"{where}: unknown role {f.get('role')!r}")
        if f.get("tone", "top0") not in TONES:
            raise ModelError(f"{where}: unknown tone {f.get('tone')!r}")
        flats.append(Flat(tuple(_vec(p, f"{where}.points") for p in pts), f["role"], f.get("tone", "top0")))
    anchors = {k: _vec(v, f"{name}.anchors.{k}") for k, v in raw.get("anchors", {}).items()}
    explode = _vec(raw.get("explode", [0, 0, 0]), f"{name}.explode")
    return Part(name, boxes, flats, explode, anchors)


def parse_model(data: dict, roles=ROLES) -> Model:
    for key in ("unit", "origin_px", "parts"):
        if key not in data:
            raise ModelError(f"model: missing key {key!r}")
    parts = {name: parse_part(name, raw, roles) for name, raw in data["parts"].items()}
    return Model(float(data["unit"]), _vec(data["origin_px"], "origin_px", 2), parts)


def load_model(path: Path, roles=ROLES) -> Model:
    return parse_model(json.loads(Path(path).read_text()), roles)
