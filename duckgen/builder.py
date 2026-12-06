"""Duck builder export: pre-rendered layers on one shared canvas, curated groups, Start ducks.

The page stacks layers by (z, r): one palette (the duck's parts), one face (the eyes), one
beak, and options from curated groups (model/builder.json). z places a layer between the
duck's parts; r breaks ties by group rank and option order, so the stack never depends on
the order of taps. Every layer is drawn with the same unit and origin, carries its box (for
cropping and thumbnails) and its 2D explode offset (for the assemble animation).
compose() does here what the page does in JavaScript, and returns the variant spec that the
kit renders the same way.
"""
from __future__ import annotations

import copy
import json
import re

from .colour import palette_tones
from .geometry import COS30
from .model import Model
from .ops import _fit, apply_variant
from .quack import OPEN_DEG, TIMING, beak_pieces
from .render import HEAD, render

FACES = {
    "open": {}, "blink": {"eye_l": "eye_l_closed", "eye_r": "eye_r_closed"}, "wink": {"eye_l": "eye_l_closed"},
    "happy": "happy", "wide": "wide", "tired": "tired", "love": "love", "thinking": "up",
    "sad": "sad", "angry": "angry", "dizzy": "dizzy",
}
BEAKS = {"closed": {}, "open": {"beak": "beak_open"}}
# Stage and download backgrounds; builder.js BGS holds the same values (tested).
BACKGROUNDS = {"white": "#ffffff", "grey": "#f2f2f2", "yellow": "#ffdc00", "navy": "#00205b"}
SKIP_PROPS = {"tucked_feet", "wings"}  # pose parts, or parts coloured by the duck's palette
START_OPS = {"palette", "recolour", "swap", "add"}
DUCK = ["shadow", "foot_r", "foot_l", "body", "tail", "head", "beak", "eye_l", "eye_r"]
Z = {p: 10 * i for i, p in enumerate(DUCK)}
FACE_PARTS = ("eye_l", "eye_r", "beak")
# quack: beak layers replace the beak; z keeps them between the head (50) and the eyes (70)
JAW_RIDERS = {"icicles"}  # beak props that hang under the lower beak and turn with it
QUACK_Z = {"beak-mouth": 59.97, "beak-lower": 59.98, "beak-upper": 60, "sound": 99}
# one cycle: open, hold, close, wait, open, hold, close, rest (ms, degrees)
_O, _H, _C, _GAP = TIMING["openMs"], TIMING["holdMs"], TIMING["closeMs"], 80
_Q2 = _O + _H + _C + _GAP  # second quack starts here
QUACK_TIMELINE = {"cycle": 1600, "keys": [[0, 0], [_O, OPEN_DEG], [_O + _H, OPEN_DEG], [_O + _H + _C, 0], [_Q2, 0],
                                          [_Q2 + _O, OPEN_DEG], [_Q2 + _O + _H, OPEN_DEG], [_Q2 + _O + _H + _C, 0], [1600, 0]]}


def _luminance(hexc: str) -> float:
    c = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def default_bg(plumage: dict) -> str:
    """The background with the most contrast to the duck's body (white, yellow or navy).
    Grey stays a manual choice: it is never the best contrast."""
    body = sum(_luminance(v) for v in plumage.values()) / len(plumage)
    ratio = lambda k: (max(body, _luminance(BACKGROUNDS[k])) + 0.05) / (min(body, _luminance(BACKGROUNDS[k])) + 0.05)
    return max(("white", "yellow", "navy"), key=ratio)


def catalog_version(cat: dict) -> str:
    """Short hash of the catalog content (without its own version). Share previews carry it, so a new kit
    gives new cached images."""
    import hashlib
    body = {k: v for k, v in cat.items() if k != "version"}
    return hashlib.sha1(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:10]


def _face_swap(face: str) -> dict:
    f = FACES[face]
    return dict(f) if isinstance(f, dict) else {"eye_l": f"eye_l_{f}", "eye_r": f"eye_r_{f}"}


def _groups(svg: str) -> list[tuple[str, str]]:
    return re.findall(r'<g id="([^"]+)">(.*?)</g>', svg)


def _box(markup: str) -> list[float]:
    nums = [float(v) for pts in re.findall(r'points="([^"]+)"', markup) for v in re.split(r"[ ,]", pts)]
    xs, ys = nums[0::2], nums[1::2]
    return [min(xs), min(ys), max(xs), max(ys)]


def _offset(model: Model, part: str, factor: float) -> list[float]:
    ex, ey, ez = (factor * e for e in model.parts[part].explode)
    u = model.unit
    return [round((ex - ey) * u * COS30, 1), round((ex + ey) * u * 0.5 - ez * u, 1)]


def _layers(svg: str, model: Model, keep, factor: float, r: int = 0) -> list[dict]:
    """Layers for the groups keep(id, part) selects. A duck part keeps its own z. Another group
    (a prop, or a split piece) goes between the duck parts drawn right before and right after
    it; when those two are out of order in this render, just below the next one."""
    seq = _groups(svg)
    zs = []
    for i, (gid, _) in enumerate(seq):
        if gid in Z:
            zs.append(Z[gid])
            continue
        prev = next((Z[g] for g, _ in reversed(seq[:i]) if g in Z), -10)
        nxt = next((Z[g] for g, _ in seq[i + 1:] if g in Z), 100)
        zs.append((prev + nxt) / 2 if prev < nxt else nxt - 2)
    for i in range(1, len(zs)):  # the pieces that are not duck parts keep their draw order
        before = [z for (g, _), z in zip(seq[:i], zs[:i]) if g not in Z]
        if seq[i][0] not in Z and before and zs[i] <= max(before):
            zs[i] = max(before) + 0.01
    out = []
    for (gid, inner), z in zip(seq, zs):
        part = gid.rsplit("-", 1)[0] if gid not in model.parts and "-" in gid else gid
        if keep(gid, part):
            out.append({"id": gid, "z": round(z, 3), "r": r, "box": _box(inner),
                        "o": _offset(model, part, factor), "svg": inner})
    return out


def _render_on(canvas: dict, name: str, spec: dict, base, lib, pals):
    v = apply_variant(name, spec, base, lib, pals, fit=False)
    m = v.model
    m.unit, m.origin_px = canvas["unit"], tuple(canvas["origin"])
    return render(m, palette_tones(v.palette)), m


def _resolved_add(item: dict, variant: str, spec: dict, base, lib, pals) -> dict:
    """The add item with every prop colour spelled out, as the variant draws it."""
    v = apply_variant(variant, spec, base, lib, pals, fit=False)
    part = v.model.parts[item["prop"]]
    roles = {b.role for b in part.boxes} | {f.role for f in part.flats}
    colours = {r.split(":")[-1]: v.palette[r]["base"] for r in roles if r.split(":")[-1].startswith("prop_")}
    return {"prop": item["prop"], "at": item["at"], "colours": dict(sorted(colours.items()))}


def _key(add: dict) -> str:
    return json.dumps(add, sort_keys=True)


def _options(base, lib, pals, variants) -> tuple[list[dict], dict]:
    """Every distinct (prop, colours) that a variant adds, and a map from add key to option id."""
    keys, out = {}, []
    for vname, spec in variants.items():
        for item in spec.get("add", []):
            if item["prop"] in SKIP_PROPS:
                continue
            add = _resolved_add(item, vname, spec, base, lib, pals)
            k = _key(add)
            if k in keys:
                continue
            pid = add["prop"] if add["prop"] not in {o["add"]["prop"] for o in out} else f'{add["prop"]}-{vname}'
            keys[k] = pid
            out.append({"id": pid, "add": add})
    return out, keys


def _canvas(base, lib, pals, options) -> dict:
    """One unit and origin for every layer: the fit of the duck with every option at once."""
    lib2 = copy.deepcopy(lib)
    adds = []
    for i, o in enumerate(options):
        name = f'{o["add"]["prop"]}__{i}'
        lib2["props"][name] = lib["props"][o["add"]["prop"]]
        adds.append(dict(o["add"], prop=name))
    v = apply_variant("canvas", {"add": adds}, base, lib2, pals, fit=False)
    m = _fit(Model(v.model.unit, v.model.origin_px, v.model.parts))
    return {"viewBox": "0 0 512 512", "unit": m.unit, "origin": list(m.origin_px)}


def _norm_base(spec: dict) -> dict:
    """The duck itself (palette, duck-role colours, head swaps), without props, eyes or beak."""
    return {"palette": spec.get("palette", "classic"),
            "recolour": {k: v for k, v in spec.get("recolour", {}).items() if not k.startswith("prop_")},
            "swap": {k: v for k, v in spec.get("swap", {}).items() if k not in FACE_PARTS}}


def _starts(variants, palettes, faces, beaks, keys, group_of, singles, base, lib, pals):
    starts, excluded = [], []
    pal_by_norm = {json.dumps(_norm_base(p["spec"]), sort_keys=True): pid for pid, p in palettes.items()}
    for vname, spec in variants.items():
        if set(spec) - START_OPS:
            excluded.append(vname)
            continue
        pal = pal_by_norm.get(json.dumps(_norm_base(spec), sort_keys=True))
        swap = spec.get("swap", {})
        eyes = {k: v for k, v in swap.items() if k in ("eye_l", "eye_r")}
        face = next((f for f, d in faces.items() if d["swap"] == eyes), None)
        beak = next((b for b, d in beaks.items() if d["swap"] == ({"beak": swap["beak"]} if "beak" in swap else {})), None)
        picks, ok = {}, pal is not None and face is not None and beak is not None
        for item in spec.get("add", []) if ok else []:
            oid = None if item["prop"] in SKIP_PROPS else keys.get(_key(_resolved_add(item, vname, spec, base, lib, pals)))
            if oid is None:
                ok = False
                break
            g = group_of[oid]
            if g in singles and picks.get(g):
                raise ValueError(f"builder: variant '{vname}' needs two items from the single-choice group '{g}' "
                                 f"({picks[g][0]}, {oid}); move one of them to another group in model/builder.json")
            picks.setdefault(g, []).append(oid)
        if ok:
            starts.append({"variant": vname, "sel": {"palette": pal, "face": face, "beak": beak, "picks": picks}})
        else:
            excluded.append(vname)
    return starts, excluded


def build_catalog(base, lib, pals, variants, curated) -> dict:
    factor = float(variants.get("exploded", {}).get("explode", 1.0))
    options, keys = _options(base, lib, pals, variants)
    by_id = {o["id"]: o for o in options}
    listed = [oid for g in curated["groups"] for oid in g["options"]]
    missing, unknown = set(by_id) - set(listed), set(listed) - set(by_id)
    if missing or unknown:
        raise ValueError(f"builder: model/builder.json is out of date: not grouped {sorted(missing)}, "
                         f"gone {sorted(unknown)}")
    canvas = _canvas(base, lib, pals, options)
    cat = {"canvas": canvas, "head": HEAD, "backgrounds": BACKGROUNDS, "palettes": {}, "faces": {}, "beaks": {}, "groups": [],
           "credit": "Duck mascot by Htun Teza, CC BY 4.0, https://github.com/finerbrighterlighter/duck-mascot"}
    for p, label in curated["palettes"].items():
        svg, m = _render_on(canvas, p, variants[p], base, lib, pals)
        plumage = palette_tones(apply_variant(p, variants[p], base, lib, pals, fit=False).palette)["plumage"]
        cat["palettes"][p] = {"label": label, "spec": variants[p], "bg": default_bg(plumage),
                              "layers": _layers(svg, m, lambda g, part: g in Z and g not in FACE_PARTS, factor)}
    for face, label in curated["faces"].items():
        cat["faces"][face] = {"label": label, "swap": _face_swap(face), "layers": {}}
        for p in curated["palettes"]:
            spec = copy.deepcopy(variants[p])
            spec["swap"] = {**spec.get("swap", {}), **_face_swap(face)}
            svg, m = _render_on(canvas, p, spec, base, lib, pals)
            cat["faces"][face]["layers"][p] = _layers(svg, m, lambda g, part: part in ("eye_l", "eye_r"), factor)
    for beak, swap in BEAKS.items():
        cat["beaks"][beak] = {"label": beak.capitalize(), "swap": swap, "layers": {}}
        for p in curated["palettes"]:
            spec = copy.deepcopy(variants[p])
            spec["swap"] = {**spec.get("swap", {}), **swap}
            svg, m = _render_on(canvas, p, spec, base, lib, pals)
            cat["beaks"][beak]["layers"][p] = _layers(svg, m, lambda g, part: part == "beak", factor)
    cat["quack"] = {"openDeg": OPEN_DEG, "timeline": QUACK_TIMELINE, "layers": {}, "blocks": [], "riders": []}
    for p in curated["palettes"]:
        v = apply_variant(p, variants[p], base, lib, pals, fit=False)
        v.model.unit, v.model.origin_px = canvas["unit"], tuple(canvas["origin"])
        q = beak_pieces(v.model, palette_tones(v.palette))
        cat["quack"]["hinge"] = q["hinge"]
        layers = []
        for gid, z in QUACK_Z.items():
            svg = q["pieces"][gid]
            if gid == "sound":
                svg = f'<g fill="none" stroke="{q["soundInk"]}" stroke-width="5" stroke-linecap="round">{svg}</g>'
            box = q["boxes"]["open"] if gid == "beak-lower" else q["boxes"][gid]
            layers.append({"id": gid, "z": z, "r": 0, "box": [round(b, 1) for b in box], "o": [0, 0], "svg": svg})
        cat["quack"]["layers"][p] = layers
    group_of, singles = {}, set()
    for gi, g in enumerate(curated["groups"]):
        group = {"id": g["id"], "label": g["label"], "multi": g["multi"], "options": []}
        if not g["multi"]:
            singles.add(g["id"])
        for oi, oid in enumerate(g["options"]):
            o = by_id[oid]
            group_of[oid] = g["id"]
            svg, m = _render_on(canvas, oid, {"add": [o["add"]]}, base, lib, pals)
            prop = o["add"]["prop"]
            layers = _layers(svg, m, lambda gid, part, prop=prop: part == prop, factor, r=(gi + 1) * 100 + oi)
            group["options"].append({"id": oid, "label": curated["labels"][oid], "add": o["add"], "layers": layers})
            if o["add"]["at"].startswith("beak."):
                if prop in JAW_RIDERS:  # hangs under the lower beak: turns with it when the duck quacks
                    cat["quack"]["riders"] += sorted({l["id"] for l in layers} - set(cat["quack"]["riders"]))
                else:  # sits on the whole beak: the quack would cut through it
                    cat["quack"]["blocks"].append(oid)
        cat["groups"].append(group)
    cat["starts"], cat["excluded"] = _starts(variants, cat["palettes"], cat["faces"], cat["beaks"], keys,
                                             group_of, singles, base, lib, pals)
    cat["version"] = catalog_version(cat)
    return cat


def compose(cat: dict, sel: dict) -> tuple[str, dict]:
    """The stacked SVG and the variant spec for one set of choices (what the page does).
    sel: {palette, face, beak, picks: {group id: [option ids]}}. Order of picks does not matter."""
    p = sel["palette"]
    layers = list(cat["palettes"][p]["layers"]) + cat["faces"][sel["face"]]["layers"][p] + cat["beaks"][sel["beak"]]["layers"][p]
    spec = copy.deepcopy(cat["palettes"][p]["spec"])
    swap = {**spec.get("swap", {}), **cat["faces"][sel["face"]]["swap"], **cat["beaks"][sel["beak"]]["swap"]}
    if swap:
        spec["swap"] = swap
    adds = []
    for g in cat["groups"]:
        chosen = set(sel.get("picks", {}).get(g["id"], []))
        for o in g["options"]:
            if o["id"] in chosen:
                layers += o["layers"]
                adds.append(copy.deepcopy(o["add"]))
    if adds:
        spec["add"] = adds
    order = sorted(range(len(layers)), key=lambda i: (layers[i]["z"], layers[i]["r"], i))
    body = "".join(f'<g id="{layers[i]["id"]}">{layers[i]["svg"]}</g>' for i in order)
    return cat["head"] + body + "</svg>\n", spec


def compose_quack(cat: dict, sel: dict, deg: float, show: bool) -> str:
    """The stacked SVG with the quack beak at `deg` degrees; mouth and sound shown when `show`.
    The page's quackFrame() builds the same string."""
    p = sel["palette"]
    q = cat["quack"]
    rest = [l for l in _sorted_layers(cat, sel) if not re.fullmatch(r"beak(-\d+)?", l["id"])]
    lay = sorted(rest + q["layers"][p], key=lambda l: (l["z"], l["r"]))
    hx, hy = q["hinge"]
    body = []
    for l in lay:
        if l["id"] == "beak-lower" or l["id"] in q.get("riders", ()):
            body.append(f'<g id="{l["id"]}" transform="rotate({deg:g} {hx:g} {hy:g})">{l["svg"]}</g>')
        elif l["id"] in ("beak-mouth", "sound"):
            body.append(f'<g id="{l["id"]}" opacity="{1 if show else 0}">{l["svg"]}</g>')
        else:
            body.append(f'<g id="{l["id"]}">{l["svg"]}</g>')
    return cat["head"] + "".join(body) + "</svg>\n"


def quack_preview_svg(cat: dict, palette: str, bg: str) -> str:
    """The chat-preview picture of a plain duck of `palette`: mid-quack (beak open, sound lines) on the
    background `bg`, framed like the page's quackSvg() (same string; tested in Node)."""
    q = cat["quack"]
    sel = {"palette": palette, "face": "open", "beak": "closed", "picks": {}}
    rest = [l for l in _sorted_layers(cat, sel) if not re.fullmatch(r"beak(-\d+)?", l["id"])]
    lay = sorted(rest + q["layers"][palette], key=lambda l: (l["z"], l["r"]))
    x0 = min(l["box"][0] for l in lay); y0 = min(l["box"][1] for l in lay)
    x1 = max(l["box"][2] for l in lay); y1 = max(l["box"][3] for l in lay)
    size = max(x1 - x0, y1 - y0) * 1.1
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    vb = f"{_fixed1(cx - size / 2)} {_fixed1(cy - size / 2)} {_fixed1(size)} {_fixed1(size)}"
    head = cat["head"].replace('viewBox="0 0 512 512"', f'viewBox="{vb}"')
    vx, vy, vw, vh = vb.split(" ")
    rect = f'<rect x="{vx}" y="{vy}" width="{vw}" height="{vh}" fill="{cat["backgrounds"][bg]}"/>'
    hx, hy = q["hinge"]
    body = []
    for l in lay:
        if l["id"] == "beak-lower":
            body.append(f'<g id="beak-lower" transform="rotate({_js(q["openDeg"])} {_js(hx)} {_js(hy)})">{l["svg"]}</g>')
        elif l["id"] in ("beak-mouth", "sound"):
            body.append(f'<g id="{l["id"]}" opacity="1">{l["svg"]}</g>')
        else:
            body.append(f'<g id="{l["id"]}">{l["svg"]}</g>')
    return f"{head}{rect}<g>{''.join(body)}</g></svg>"


CARD_W, CARD_H = 1200, 630  # the link-card shape chat apps expect (1.91:1)


def quack_card_svg(cat: dict, palette: str, bg: str) -> str:
    """The chat-card picture: the plain duck mid-quack on a wide `bg` card with a "Quack!" bubble.
    It shows only colour and background, so the stage still has its reveal."""
    square = quack_preview_svg(cat, palette, bg)
    vx, vy, s, _ = (float(v) for v in re.search(r'viewBox="([^"]+)"', square).group(1).split())
    h = s
    w = s * CARD_W / CARD_H
    x0 = vx + s / 2 - w * 0.40  # the duck sits a little left of the middle; the bubble takes the right
    vb = f"{x0:.1f} {vy:.1f} {w:.1f} {h:.1f}"
    out = re.sub(r'width="512" height="512" viewBox="[^"]+"', f'width="{CARD_W}" height="{CARD_H}" viewBox="{vb}"', square, count=1)
    out = re.sub(r'<rect [^>]*/>', f'<rect x="{x0:.1f}" y="{vy:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{cat["backgrounds"][bg]}"/>', out, count=1)
    navy, yellow, white = cat["backgrounds"]["navy"], cat["backgrounds"]["yellow"], cat["backgrounds"]["white"]
    fill = white if bg == "yellow" else yellow
    bw, bh, r = h * 0.40, h * 0.17, h * 0.085
    bx, by = x0 + w * 0.70, vy + h * 0.16
    # a speech bubble with its pointy corner at the bottom left, towards the beak (same look as the stage)
    path = (f"M{bx + r:.1f} {by:.1f}H{bx + bw - r:.1f}A{r:.1f} {r:.1f} 0 0 1 {bx + bw:.1f} {by + r:.1f}V{by + bh - r:.1f}"
            f"A{r:.1f} {r:.1f} 0 0 1 {bx + bw - r:.1f} {by + bh:.1f}H{bx:.1f}V{by + r:.1f}A{r:.1f} {r:.1f} 0 0 1 {bx + r:.1f} {by:.1f}Z")
    bubble = (f'<g transform="rotate(-4 {bx + bw / 2:.1f} {by + bh / 2:.1f})"><path d="{path}" fill="{fill}" stroke="{navy}" stroke-width="{h * 0.012:.2f}"/>'
              f'<text x="{bx + bw / 2:.1f}" y="{by + bh * 0.68:.1f}" text-anchor="middle" font-family="Atkinson Hyperlegible Next, Noto Sans, sans-serif" '
              f'font-weight="800" font-size="{h * 0.095:.1f}" fill="{navy}" stroke="none">Quack!</text></g>')
    return out.replace("</svg>", bubble + "</svg>")


def _fixed1(x: float) -> str:
    """JavaScript's x.toFixed(1)."""
    s = f"{x:.1f}"
    return "0.0" if s == "-0.0" else s


def _js(x: float) -> str:
    """A number as JavaScript prints it in a template string."""
    return str(int(x)) if float(x).is_integer() else repr(float(x))


def _sorted_layers(cat: dict, sel: dict) -> list[dict]:
    p = sel["palette"]
    layers = list(cat["palettes"][p]["layers"]) + cat["faces"][sel["face"]]["layers"][p] + cat["beaks"][sel["beak"]]["layers"][p]
    for g in cat["groups"]:
        chosen = set(sel.get("picks", {}).get(g["id"], []))
        layers += [l for o in g["options"] if o["id"] in chosen for l in o["layers"]]
    order = sorted(range(len(layers)), key=lambda i: (layers[i]["z"], layers[i]["r"], i))
    return [layers[i] for i in order]
