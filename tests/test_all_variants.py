"""Checks that run over every variant in model/variants.json."""
import json
from pathlib import Path

import pytest

from duckgen.colour import load_palettes, palette_tones
from duckgen.model import Model, load_model
from duckgen.ops import apply_variant
from duckgen.render import render, screen_bounds
from duckgen.manifest import is_filled
from duckgen.sheet import GROUPS
from tests.conftest import checked, fresh_svgs, raster

ROOT = Path(__file__).parent.parent
BASE = load_model(ROOT / "model" / "duck.json")
PALS = load_palettes(ROOT / "model" / "palettes.json")
LIB = json.loads((ROOT / "model" / "parts_lib.json").read_text())
VARIANTS = json.loads((ROOT / "model" / "variants.json").read_text())
FLOATING = {"zzz", "water", "fire_balloon", "aurora", "low_sun", "storm_cloud", "haze", "sleet_drops", "heat_waves", "sun_disc", "cloud_sun", "cloud", "moon_stars"}  # props that float near the duck on purpose
NEW_SHAPE = {"bust", "tall", "pancake", "chonk", "left", "sitting"}  # change the silhouette on purpose


def var(name):
    return apply_variant(name, VARIANTS[name], BASE, LIB, PALS)


SMALL = {"blink", "quack", "sleep", "headphones", "book", "suitcase", "grad-cap", "party-hat", "left", "chonk"}  # one-prop ducks: 8 KB


def test_out_svg_is_up_to_date():
    """out/svg holds the current render of every duck: run the build before a commit."""
    stale = [n for n, s in fresh_svgs().items() if not (ROOT / "out" / "svg" / f"{n}.svg").is_file()
             or (ROOT / "out" / "svg" / f"{n}.svg").read_text() != s]
    assert not stale, f"run python -m duckgen build: out/svg is stale for {stale}"


@pytest.mark.parametrize("name", checked(list(VARIANTS)))
def test_variant_renders_in_canvas_and_budget(name):
    v = var(name)
    s = render(v.model, palette_tones(v.palette), v.style)
    x1, y1, x2, y2 = screen_bounds(v.model)
    assert 0 <= x1 and 0 <= y1 and x2 <= 512 and y2 <= 512
    limit = 16 * 1024 if VARIANTS[name].get("copies") else 8 * 1024 if name in SMALL else 12 * 1024  # scenes with several ducks
    assert len(s.encode()) < limit, len(s.encode())


def _bbox(part):
    pts = [c for b in part.boxes for c in (b.lo, b.hi)] + [q for f in part.flats for q in f.points]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


PROP_CASES = [(n, a["prop"], a["at"].split(".")[0]) for n, s in VARIANTS.items()
              for a in s.get("add", []) if a["prop"] not in FLOATING]


@pytest.mark.parametrize("name, prop, anchor", checked(PROP_CASES))
def test_prop_touches_its_anchor_part(name, prop, anchor):
    m = var(name).model
    if anchor not in m.parts:  # the anchor part is hidden (sitting tucks the feet away): check the ground only
        assert abs(_bbox(m.parts[prop])[0][2] - _bbox(BASE.parts[anchor])[0][2]) <= 1
        return
    (plo, phi), (alo, ahi) = _bbox(m.parts[prop]), _bbox(m.parts[anchor])
    if anchor.startswith("foot"):  # ground props stand on the ground in front of the feet
        assert abs(plo[2] - alo[2]) <= 1, f"{prop} does not stand on the ground"
        return
    gap = max(max(alo[i] - phi[i], plo[i] - ahi[i], 0) for i in range(3))
    assert gap <= 2 / m.unit + 2, f"{prop} floats {gap:.1f} from {anchor}"


@pytest.mark.parametrize("name", checked([n for n in VARIANTS if n not in NEW_SHAPE and VARIANTS[n].get("style", "fill") == "fill"
                                  and not VARIANTS[n].get("explode")]))
def test_duck_silhouette_survives(name):
    v = var(name)
    duck_only = Model(v.model.unit, v.model.origin_px, {n: p for n, p in v.model.parts.items() if n in BASE.parts})
    ref = Model(v.model.unit, v.model.origin_px, BASE.parts)
    t = palette_tones(PALS["classic"])
    a = [x > 128 for x in raster(render(duck_only, t), 192).getchannel("A").getdata()]
    b = [x > 128 for x in raster(render(ref, t), 192).getchannel("A").getdata()]
    iou = sum(p and q for p, q in zip(a, b)) / sum(p or q for p, q in zip(a, b))
    assert iou >= 0.9, f"{name}: IoU {iou:.3f}"


def test_every_variant_is_in_a_sheet_group():
    grouped = [v for names in GROUPS.values() for v in names]
    assert sorted(grouped) == sorted(VARIANTS) and len(grouped) == len(set(grouped))


def test_place_ducks_exist():
    for n in ("burmese", "burmese-longyi", "myanmar-flag", "myanmar-flag-old", "thai", "thai-flag", "norway",
              "norway-winter", "viking"):
        assert n in VARIANTS and n in GROUPS["Places"]


def test_work_ducks_exist():
    for n in ("data-engineer", "data-janitor", "phd-student", "phd-defended", "epidemiologist", "doctor",
              "researcher", "reviewer-2", "deadline", "blood-donor"):
        assert n in VARIANTS and n in GROUPS["Work"]


# Props that cut into a duck part on purpose. Any other overlap gives the depth sort two
# answers: it can look right alone and break next to another prop (the conductor cap did).
CUTS_IN = {
    "viking_helmet": "wraps the head", "gaung_baung": "wraps the head",
    "santa_hat": "wraps the head", "nisse_cap": "wraps the head", "face_mask": "covers the beak",
    "scarf": "wraps the neck", "rice_ball_bowl": "held against the body", "pie": "held against the body",
    "globe": "held against the body", "porridge": "held against the body", "skis": "under the feet",
    "tucked_feet": "under the body", "heart_balloon": "the string runs up in front of the face",
}


@pytest.mark.parametrize("name", checked([n for n, s in VARIANTS.items() if s.get("add") and is_filled(s)]))
def test_props_do_not_cut_into_the_duck(name):
    m = apply_variant(name, VARIANTS[name], BASE, LIB, PALS, fit=False).model
    duck = [p for p in BASE.parts if p in m.parts and p != "shadow"]
    bad = []
    for pn, part in m.parts.items():
        if pn in BASE.parts or "~" in pn or pn in CUTS_IN:
            continue
        for dn in duck:
            for a in part.boxes:
                for b in m.parts[dn].boxes:
                    depth = min(min(a.hi[i], b.hi[i]) - max(a.lo[i], b.lo[i]) for i in range(3))
                    if depth > 0.5:
                        bad.append(f"{pn} cuts {depth:.1f} into {dn}")
    assert not bad, sorted(set(bad))
