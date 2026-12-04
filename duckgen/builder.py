"""Duck builder export: pre-rendered layers on one shared canvas, plus a catalog.

A builder page stacks layers by their z value: one palette (the duck's parts), one face
(the eyes), one beak, and at most one option per slot (head, body, ground). Every layer
is drawn with the same unit and origin, so the layers line up. compose() does here what
the page does in JavaScript, and returns the variant spec that the kit renders the same.
"""
from __future__ import annotations

import copy
import json
import re

from .colour import palette_tones
from .model import Model
from .ops import _fit, apply_variant
from .render import HEAD, render

PALETTES = ["duck", "station", "navy", "red", "ink", "night", "pastel", "white", "mallard", "gold", "mint", "invert"]
FACES = {
    "open": {}, "blink": {"eye_l": "eye_l_closed", "eye_r": "eye_r_closed"}, "wink": {"eye_l": "eye_l_closed"},
    "happy": "happy", "wide": "wide", "tired": "tired", "love": "love", "thinking": "up",
    "sad": "sad", "angry": "angry", "dizzy": "dizzy",
}
BEAKS = {"closed": {}, "open": {"beak": "beak_open"}}
SLOT_OF = {"head": "head", "beak": "head", "body": "body", "foot_l": "ground"}
SLOTS = ["head", "body", "ground"]
SKIP_PROPS = {"tucked_feet", "wings"}  # pose parts, or parts coloured by the duck's palette
DUCK = ["shadow", "foot_r", "foot_l", "body", "tail", "head", "beak", "eye_l", "eye_r"]
Z = {p: 10 * i for i, p in enumerate(DUCK)}


def _face_swap(face: str) -> dict:
    f = FACES[face]
    return dict(f) if isinstance(f, dict) else {"eye_l": f"eye_l_{f}", "eye_r": f"eye_r_{f}"}


def _groups(svg: str) -> list[tuple[str, str]]:
    """(group id, inner markup) in draw order."""
    return re.findall(r'<g id="([^"]+)">(.*?)</g>', svg)


def _layers(svg: str, keep) -> list[dict]:
    """Layers for the groups keep(id) selects. A duck part keeps its own z. Another group
    (a prop, or a split piece) goes between the duck parts drawn right before and right
    after it; when those two are out of order in this render, just below the next one."""
    seq = _groups(svg)
    zs = []
    for i, (gid, _) in enumerate(seq):
        if gid in Z:
            zs.append(Z[gid])
            continue
        prev = next((Z[g] for g, _ in reversed(seq[:i]) if g in Z), -10)
        nxt = next((Z[g] for g, _ in seq[i + 1:] if g in Z), 100)
        zs.append((prev + nxt) / 2 if prev < nxt else nxt - 2)
    for i in range(1, len(zs)):  # keep the pieces that are not duck parts in draw order
        if seq[i][0] not in Z and zs[i] <= max([z for (g, _), z in zip(seq[:i], zs[:i]) if g not in Z], default=-99):
            zs[i] = max(z for (g, _), z in zip(seq[:i], zs[:i]) if g not in Z) + 0.01
    out = []
    for (gid, inner), z in zip(seq, zs):
        base = gid.split("-")[0]
        if keep(gid, base):
            out.append({"id": gid, "z": round(z, 3), "svg": inner})
    return out


def _render_on(canvas: dict, name: str, spec: dict, base, lib, pals) -> str:
    v = apply_variant(name, spec, base, lib, pals, fit=False)
    m = v.model
    m.unit, m.origin_px = canvas["unit"], tuple(canvas["origin"])
    return render(m, palette_tones(v.palette))


def _resolved_add(item: dict, variant: str, spec: dict, base, lib, pals) -> dict:
    """The add item with every prop colour spelled out, as the variant draws it."""
    v = apply_variant(variant, spec, base, lib, pals, fit=False)
    part = v.model.parts[item["prop"]]
    roles = {r for r in [b.role for b in part.boxes] + [f.role for f in part.flats]}
    colours = {}
    for r in roles:
        base_role = r.split(":")[-1]
        if base_role.startswith("prop_"):
            colours[base_role] = v.palette[r]["base"]
    return {"prop": item["prop"], "at": item["at"], "colours": dict(sorted(colours.items()))}


def _options(base, lib, pals, variants) -> list[dict]:
    seen, out = {}, []
    for vname, spec in variants.items():
        for item in spec.get("add", []):
            if item["prop"] in SKIP_PROPS:
                continue
            slot = SLOT_OF.get(item["at"].split(".")[0])
            if slot is None:
                continue
            add = _resolved_add(item, vname, spec, base, lib, pals)
            key = json.dumps(add, sort_keys=True)
            if key in seen:
                continue
            pid = add["prop"] if add["prop"] not in {o["add"]["prop"] for o in out} else f'{add["prop"]}-{vname}'
            seen[key] = pid
            out.append({"id": pid, "label": add["prop"].replace("_", " "), "from": vname, "slot": slot, "add": add})
    names = [o["add"]["prop"] for o in out]
    for o in out:  # name the source duck only when one prop comes in several colourings
        if names.count(o["add"]["prop"]) > 1:
            o["label"] += f' ({o["from"]})'
        del o["from"]
    return out


def _canvas(base, lib, pals, options) -> dict:
    """One unit and origin for every layer: the fit of the duck with every option at once."""
    spec = {"add": [o["add"] for o in options]}
    # several options share a prop name: give each its own copy through a renamed library entry
    lib2 = copy.deepcopy(lib)
    adds = []
    for i, o in enumerate(options):
        name = f'{o["add"]["prop"]}__{i}'
        lib2["props"][name] = lib["props"][o["add"]["prop"]]
        adds.append(dict(o["add"], prop=name))
    v = apply_variant("canvas", {"add": adds}, base, lib2, pals, fit=False)
    m = _fit(Model(v.model.unit, v.model.origin_px, v.model.parts))
    return {"viewBox": "0 0 512 512", "unit": m.unit, "origin": list(m.origin_px)}


def build_catalog(base, lib, pals, variants) -> dict:
    options = _options(base, lib, pals, variants)
    canvas = _canvas(base, lib, pals, options)
    cat = {"canvas": canvas, "head": HEAD, "palettes": {}, "faces": {}, "beaks": {}, "slots": {s: [] for s in SLOTS},
           "credit": "Duck mascot by Htun Teza, CC BY 4.0, https://github.com/finerbrighterlighter/duck-mascot"}
    for p in PALETTES:
        spec = variants[p]
        svg = _render_on(canvas, p, spec, base, lib, pals)
        cat["palettes"][p] = {"spec": spec, "layers": _layers(svg, lambda g, b: g in Z and g not in ("beak", "eye_l", "eye_r"))}
    for face in FACES:
        cat["faces"][face] = {"swap": _face_swap(face), "layers": {}}
        for p in PALETTES:
            spec = copy.deepcopy(variants[p])
            spec["swap"] = {**spec.get("swap", {}), **_face_swap(face)}
            svg = _render_on(canvas, p, spec, base, lib, pals)
            cat["faces"][face]["layers"][p] = _layers(svg, lambda g, b: b in ("eye_l", "eye_r"))
    for beak, swap in BEAKS.items():
        cat["beaks"][beak] = {"swap": swap, "layers": {}}
        for p in PALETTES:
            spec = copy.deepcopy(variants[p])
            spec["swap"] = {**spec.get("swap", {}), **swap}
            svg = _render_on(canvas, p, spec, base, lib, pals)
            cat["beaks"][beak]["layers"][p] = _layers(svg, lambda g, b: b == "beak")
    for o in options:
        svg = _render_on(canvas, o["id"], {"add": [o["add"]]}, base, lib, pals)
        prop = o["add"]["prop"]
        o["layers"] = _layers(svg, lambda g, b, prop=prop: g == prop or g.startswith(prop + "-"))
        cat["slots"][o.pop("slot")].append(o)
    return cat


def compose(cat: dict, palette: str, face: str, beak: str, picks: dict) -> tuple[str, dict]:
    """The stacked SVG and the variant spec for one set of choices (what the page does)."""
    layers = list(cat["palettes"][palette]["layers"])
    layers += cat["faces"][face]["layers"][palette] + cat["beaks"][beak]["layers"][palette]
    spec = copy.deepcopy(cat["palettes"][palette]["spec"])
    swap = {**spec.get("swap", {}), **cat["faces"][face]["swap"], **cat["beaks"][beak]["swap"]}
    if swap:
        spec["swap"] = swap
    adds = []
    for rank, slot in enumerate(SLOTS):
        oid = picks.get(slot)
        if not oid:
            continue
        o = next(o for o in cat["slots"][slot] if o["id"] == oid)
        layers += [dict(l, z=l["z"] + 0.1 * rank) for l in o["layers"]]
        adds.append(copy.deepcopy(o["add"]))
    if adds:
        spec["add"] = adds
    body = "".join(f'<g id="{l["id"]}">{l["svg"]}</g>' for l in sorted(layers, key=lambda l: l["z"]))
    return HEAD + body + "</svg>\n", spec
