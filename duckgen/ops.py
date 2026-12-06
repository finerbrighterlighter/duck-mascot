"""Variant operations: turn the base model and a variant spec into a model, a palette and a style."""
from __future__ import annotations

import copy
from dataclasses import dataclass, replace

from .geometry import COS30
from .render import screen_bounds
from .model import Box, Flat, Model, ModelError, Part, parse_part

OPS = ("palette", "recolour", "explode", "hide", "only", "swap", "add", "copies", "move", "lines", "mirror", "scale", "style",
       "split", "tile")
STYLES = ("fill", "outline", "labels")


BODY_PARTS = ("head", "body", "tail", "foot_l", "foot_r", "eye_l", "eye_r")


class VariantError(ValueError):
    """A variant spec is not valid. The message starts with "variant '<name>':"."""


@dataclass
class Variant:
    name: str
    model: Model
    palette: dict
    style: str


def _move(part: Part, d) -> Part:
    add = lambda p: tuple(a + b for a, b in zip(p, d))  # noqa: E731
    return Part(part.name,
                [replace(b, origin=add(b.origin)) for b in part.boxes],
                [replace(f, points=tuple(add(p) for p in f.points)) for f in part.flats],
                part.explode,
                {k: add(v) for k, v in part.anchors.items()})


def _swap_xy(p):
    return (p[1], p[0], p[2])


_SIDE = {"left": "right", "right": "left"}


def _mirror_box(b: Box) -> Box:
    """Swap x and y. On a side face the split flips ('a' <-> 'b') and the two triangles
    trade places; on the top face an 'a' split trades triangles. The light stays on the
    same screen side: the new left face takes the old left face's tones, and so on."""
    diag = {}
    s, k0, k1 = b.face_spec("top")
    diag["top"] = (s, k1, k0) if s == "a" else (s, k0, k1)
    for face, other in (("left", "right"), ("right", "left")):
        split = b.face_spec(other)[0]  # the geometry comes from the other side
        _, t0, t1 = b.face_spec(face)  # the tones stay with this side
        diag[face] = ("b" if split == "a" else "a", t0, t1)
    return Box(_swap_xy(b.origin), _swap_xy(b.size), b.role, diag)


def _mirror(model: Model) -> Model:
    def centre(m):
        x1, _, x2, _ = screen_bounds(m)
        return (x1 + x2) / 2
    parts = {}
    for name, p in model.parts.items():
        parts[name] = Part(name, [_mirror_box(b) for b in p.boxes],
                           [replace(f, points=tuple(_swap_xy(q) for q in f.points)) for f in p.flats],
                           _swap_xy(p.explode), {k: _swap_xy(v) for k, v in p.anchors.items()})
    out = Model(model.unit, model.origin_px, parts, model.lines)
    d = (centre(model) - centre(out)) / (2 * model.unit * COS30)  # move along (+x, -y): screen x only
    out.parts = {n: _move(p, (d, -d, 0)) for n, p in out.parts.items()}
    return out


def _scale(model: Model, part: str, axis: int, f: float) -> Model:
    names = list(model.parts) if part == "*" else [part]
    pts = [c for n in names for b in model.parts[n].boxes for c in (b.lo, b.hi)]
    pts += [q for n in names for fl in model.parts[n].flats for q in fl.points]
    centre = (min(p[axis] for p in pts) + max(p[axis] for p in pts)) / 2
    sc = lambda p: tuple(centre + (c - centre) * f if i == axis else c for i, c in enumerate(p))  # noqa: E731
    for n in names:
        p = model.parts[n]
        boxes = []
        for b in p.boxes:
            lo, hi = sc(b.lo), sc(b.hi)
            boxes.append(replace(b, origin=lo, size=tuple(h - l for h, l in zip(hi, lo))))
        model.parts[n] = Part(n, boxes, [replace(fl, points=tuple(sc(q) for q in fl.points)) for fl in p.flats],
                              # a duck made bigger explodes further, so its parts still clear each other
                              tuple(e * max(f, 1.0) for e in p.explode), {k: sc(v) for k, v in p.anchors.items()})
    return model


def _copy_duck(model: Model, palette: dict, i: int, offset, k: float, pal: dict | None, names: list) -> Model:
    """Add copy i of every part: scaled by k about the duck's foot point (centre x, y; lowest z),
    then moved by offset. With a palette, the copy's roles become 'c<i>:<role>' in that palette."""
    src = {n: model.parts[n] for n in names}
    pts = [c for p in src.values() for b in p.boxes for c in (b.lo, b.hi)]
    pts += [q for p in src.values() for f in p.flats for q in f.points]
    pivot = ((min(p[0] for p in pts) + max(p[0] for p in pts)) / 2,
             (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2, min(p[2] for p in pts))
    move = lambda p: tuple(pv + (c - pv) * k + o for c, pv, o in zip(p, pivot, offset))  # noqa: E731

    def role(r):
        if pal is None:
            return r
        new = f"c{i}:{r}"
        base = r.split(":")[-1]
        palette[new] = copy.deepcopy(pal[base]) if base in pal else copy.deepcopy(palette[r])
        return new

    for name, p in src.items():
        boxes = [Box(move(b.lo), tuple(s * k for s in b.size), role(b.role), b.diag) for b in p.boxes]
        flats = [Flat(tuple(move(q) for q in f.points), role(f.role), f.tone) for f in p.flats]
        model.parts[f"{name}~{i}"] = Part(f"{name}~{i}", boxes, flats, p.explode,
                                          {a: move(v) for a, v in p.anchors.items()})
    return model


def _is_hex(colour) -> bool:
    return (isinstance(colour, str) and len(colour) == 7 and colour[0] == "#"
            and all(c in "0123456789abcdefABCDEF" for c in colour[1:]))


def apply_variant(name: str, spec: dict, base: Model, lib: dict, palettes: dict, fit: bool = True) -> Variant:
    def fail(msg):
        raise VariantError(f"variant '{name}': {msg}")

    if not isinstance(spec, dict):
        fail(f"spec must be an object, got {type(spec).__name__}")
    for k in spec:
        if k not in OPS:
            fail(f"unknown operation '{k}'")
    model = copy.deepcopy(base)

    def need_part(p, what):
        if p not in model.parts:
            fail(f"{what}: unknown part '{p}'")

    pal_name = spec.get("palette", "classic")
    if pal_name not in palettes:
        fail(f"unknown palette '{pal_name}'")
    palette = copy.deepcopy(palettes[pal_name])
    for role, colour in spec.get("recolour", {}).items():
        if role not in palette:
            fail(f"recolour: unknown role '{role}'")
        if not _is_hex(colour):
            fail(f"recolour: colour for '{role}' must be '#rrggbb', got {colour!r}")
        palette[role]["base"] = colour
    for key in ("hide", "only"):
        if key in spec and not (isinstance(spec[key], list) and all(isinstance(p, str) for p in spec[key])):
            fail(f"{key} must be a list of part names")
    for key in ("add",):
        if key in spec and not (isinstance(spec[key], list) and all(isinstance(i, dict) for i in spec[key])):
            fail('add must be a list of {"prop": ..., "at": "part.anchor"} objects')
    style = spec.get("style", "fill")
    if style not in STYLES:
        fail(f"unknown style '{style}'")

    try:
        for part, lib_name in spec.get("swap", {}).items():
            need_part(part, "swap")
            if lib_name not in lib.get("swaps", {}):
                fail(f"swap: unknown library part '{lib_name}'")
            new = parse_part(part, lib["swaps"][lib_name])
            old = model.parts[part]
            new.explode, new.anchors = (new.explode if any(new.explode) else old.explode), (new.anchors or old.anchors)
            model.parts[part] = new
        for item in spec.get("add", []):
            prop, at = item.get("prop"), item.get("at", "")
            if prop not in lib.get("props", {}):
                fail(f"add: unknown prop '{prop}'")
            pname, _, anchor = at.partition(".")
            if pname not in model.parts or anchor not in model.parts[pname].anchors:
                fail(f"add: unknown anchor '{at}'")
            p = _move(parse_part(prop, lib["props"][prop]), model.parts[pname].anchors[anchor])
            if not any(p.explode):
                p.explode = model.parts[pname].explode  # a prop flies with its anchor part
            # "colours": this prop's own colours. Its boxes and flats get private roles
            # ("<prop>:<role>"), so other props with the same role keep the palette colour.
            own = item.get("colours", {})
            for role, colour in own.items():
                if not role.startswith("prop_") or role not in palette:
                    fail(f"add: colours for '{prop}' may only set prop roles, got '{role}'")
                if not _is_hex(colour):
                    fail(f"add: colour for '{prop}' {role} must be '#rrggbb', got {colour!r}")
                palette[f"{prop}:{role}"] = {"base": colour, "rule": palette[role]["rule"]}
            if own:
                rename = lambda r: f"{prop}:{r}" if r in own else r  # noqa: E731
                p.boxes = [replace(b, role=rename(b.role)) for b in p.boxes]
                p.flats = [replace(f, role=rename(f.role)) for f in p.flats]
            model.parts[prop] = p
    except ModelError as e:
        fail(str(e))

    originals = list(model.parts)  # copies clone the duck as it is now, never an earlier copy
    for i, c in enumerate(spec.get("copies", []), start=1):
        if not isinstance(c, dict):
            fail("copies must be a list of objects")
        off = c.get("offset")
        if not (isinstance(off, list) and len(off) == 3 and all(isinstance(v, (int, float)) for v in off)):
            fail(f"copies[{i - 1}]: offset must be [x, y, z], got {off!r}")
        k = c.get("scale", 1)
        if isinstance(k, bool) or not isinstance(k, (int, float)) or k <= 0:
            fail(f"copies[{i - 1}]: scale must be a number > 0, got {k!r}")
        pal = c.get("palette")
        if pal is not None and pal not in palettes:
            fail(f"copies[{i - 1}]: unknown palette '{pal}'")
        model = _copy_duck(model, palette, i, off, k, palettes.get(pal) if pal else None, originals)
    for m in spec.get("move", []):
        if not isinstance(m, dict) or not isinstance(m.get("parts"), list):
            fail('move must be a list of {"parts": [...], "by": [x, y, z]} objects')
        by = m.get("by")
        if not (isinstance(by, list) and len(by) == 3 and all(isinstance(v, (int, float)) for v in by)):
            fail(f"move: by must be [x, y, z], got {by!r}")
        for p in m["parts"]:
            need_part(p, "move")
            model.parts[p] = _move(model.parts[p], tuple(by))
    scales = spec.get("scale", [])
    for s in ([scales] if isinstance(scales, dict) else scales):
        if not isinstance(s, dict):
            fail("scale must be an object or a list of objects")
        f = s.get("factor")
        if isinstance(f, bool) or not isinstance(f, (int, float)) or f <= 0:
            fail(f"scale: factor must be a number > 0, got {f!r}")
        if s.get("part") != "*":
            need_part(s.get("part"), "scale")
        if s.get("axis") not in ("x", "y", "z"):
            fail(f"scale: axis must be x, y or z, got {s.get('axis')!r}")
        model = _scale(model, s["part"], "xyz".index(s["axis"]), float(s["factor"]))
    if spec.get("mirror"):
        model = _mirror(model)
    f = spec.get("explode", 0)
    if isinstance(f, bool) or not isinstance(f, (int, float)):
        fail(f"explode must be a number, got {f!r}")
    if f:
        model.parts = {n: _move(p, tuple(f * e for e in p.explode)) for n, p in model.parts.items()}
    for p in spec.get("hide", []):
        need_part(p, "hide")
        del model.parts[p]
    if "only" in spec:
        for p in spec["only"]:
            need_part(p, "only")
        model.parts = {n: p for n, p in model.parts.items() if n in spec["only"]}
    if not model.parts:
        fail("no parts left to draw")
    if "lines" in spec:
        if not (isinstance(spec["lines"], list) and all(isinstance(p, str) for p in spec["lines"])):
            fail("lines must be a list of part names")
        for p in spec["lines"]:
            need_part(p, "lines")
        model.lines = frozenset(spec["lines"])
    if "tile" in spec:
        if not _is_hex(spec["tile"]):
            fail(f"tile must be '#rrggbb', got {spec['tile']!r}")
        model.tile = spec["tile"]
    if "split" in spec:
        sp = dict(spec["split"]) if isinstance(spec["split"], dict) else spec["split"]  # a copy: the spec stays as it is
        across = sp.pop("across", "all") if isinstance(sp, dict) else "all"
        if across not in ("all", "body"):
            fail(f"split: across must be 'all' or 'body', got {across!r}")
        model.split = _split_palettes(sp, palette, palettes, style, fail)
        if across == "body":  # the duck without its beak, shadow and props: the beak no longer gets a thin band
            model.split_parts = frozenset(BODY_PARTS) & frozenset(model.parts)
    return Variant(name, _fit(model) if fit else model, palette, style)


def _shade(colour: str, k: float) -> str:
    return "#" + "".join(f"{round(int(colour[i:i + 2], 16) * k):02x}" for i in (1, 3, 5))


def _split_palettes(sp, palette: dict, palettes: dict, style: str, fail) -> list[dict]:
    """Palettes of the vertical bands, left to right. {"palette": p}: two halves, the variant
    palette and p. {"bands": [...]}: equal bands; an entry is a palette name, or a colour that
    tints the variant palette (plumage that colour, bill and feet a darker shade)."""
    if style != "fill":
        fail("split needs the fill style")
    if isinstance(sp, dict) and set(sp) == {"palette"}:
        entries = [None, sp["palette"]]
    elif isinstance(sp, dict) and set(sp) == {"bands"} and isinstance(sp["bands"], list) and len(sp["bands"]) >= 2:
        entries = sp["bands"]
    else:
        fail('split must be {"palette": <name>} or {"bands": [<palette or #rrggbb>, ...]} (2 or more)')
    out = []
    for e in entries:
        if e is None:
            out.append(palette)
            continue
        if _is_hex(e):
            band = copy.deepcopy(palette)
            band["plumage"]["base"] = e
            band["bill"]["base"] = band["feet"]["base"] = _shade(e, 0.62)
        elif isinstance(e, str) and e in palettes:
            band = copy.deepcopy(palettes[e])
        else:
            fail(f"split: unknown palette '{e}'")
        for role in palette:  # private roles ("<prop>:<role>", "c1:<role>") take the band's base role
            if role not in band:
                band[role] = copy.deepcopy(band.get(role.split(":")[-1], palette[role]))
        out.append(band)
    return out


def _fit(model: Model, size: float = 512, margin: float = 8) -> Model:
    """Shrink and centre a shape that leaves the canvas. A shape inside it stays as it is."""
    x1, y1, x2, y2 = screen_bounds(model)
    if x1 >= 0 and y1 >= 0 and x2 <= size and y2 <= size:
        return model
    k = min((size - 2 * margin) / (x2 - x1), (size - 2 * margin) / (y2 - y1), 1.0)
    ox, oy = model.origin_px
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    model.unit *= k
    model.origin_px = (size / 2 - k * (cx - ox), size / 2 - k * (cy - oy))
    return model
