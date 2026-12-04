"""Face tones from one base colour.

Each rule stores the classic tones measured from reference/duck_mascot.png.
For another base colour the generator keeps the measured hue offset and the
saturation ratio of each tone, then sets HSL lightness so that the tone's
relative luminance keeps the measured ratio to the base. A grey base gets the
luminance steps only.
"""
from __future__ import annotations

import colorsys
import json
from pathlib import Path

KEYS = ("top0", "top1", "left0", "left1", "right0", "right1")

# Measured from reference/duck_mascot.png (pixel counts in docs/design, "Current state").
MEASURED = {
    "plumage": {"base": (255, 194, 0),
                "top0": (255, 194, 0), "top1": (255, 206, 0),
                "right0": (255, 176, 0), "right1": (255, 157, 0),
                "left0": (255, 103, 0), "left1": (221, 94, 0)},
    "bill": {"base": (255, 103, 0),
             "top0": (255, 103, 0), "top1": (255, 66, 0),
             "right0": (255, 139, 0), "right1": (255, 103, 0),
             "left0": (186, 44, 0), "left1": (226, 58, 5)},
    "feet": {"base": (255, 103, 0),
             "top0": (255, 103, 0), "top1": (255, 103, 0),
             "right0": (255, 66, 0), "right1": (226, 58, 5),
             "left0": (186, 44, 0), "left1": (226, 58, 5)},
}
RULES = (*MEASURED, "flat")


def _hex(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, round(c))) for c in rgb))


def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"bad colour {h!r}")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _lum(rgb) -> float:
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


def _from_hls(h, l, s):
    return tuple(c * 255 for c in colorsys.hls_to_rgb(h % 1.0, l, s))


def _offsets(rule: str):
    m = MEASURED[rule]
    bh, bl, bs = _hls(m["base"])
    blum = _lum(m["base"])
    return {k: (_hls(m[k])[0] - bh, (_hls(m[k])[2] / bs) if bs else 1.0, _lum(m[k]) / blum) for k in KEYS}


_OFFSETS = {r: _offsets(r) for r in MEASURED}


def _tone(base, dh, sratio, lratio):
    h, l, s = _hls(base)
    grey = s < 0.08
    h2 = h if grey else h + dh
    s2 = s if grey else min(1.0, s * sratio)
    target = _lum(base) * lratio
    lo, hi = 0.0, 1.0
    for _ in range(40):  # bisect HSL lightness until the luminance matches
        mid = (lo + hi) / 2
        if _lum(_from_hls(h2, mid, s2)) < target:
            lo = mid
        else:
            hi = mid
    return _from_hls(h2, (lo + hi) / 2, s2)


def tones(base: str, rule: str) -> dict[str, str]:
    if rule == "flat":
        return {k: base.lower() for k in KEYS}
    if rule not in _OFFSETS:
        raise ValueError(f"unknown shading rule {rule!r}")
    b = _rgb(base)
    return {k: _hex(_tone(b, *_OFFSETS[rule][k])) for k in KEYS}


def load_palettes(path: Path) -> dict[str, dict[str, dict]]:
    data = json.loads(Path(path).read_text())
    for name, roles in data.items():
        for role, spec in roles.items():
            if spec.get("rule") not in RULES:
                raise ValueError(f"palette {name!r}: role {role!r} has unknown rule {spec.get('rule')!r}")
            _rgb(spec["base"])
    return data


def palette_tones(palette: dict) -> dict[str, dict[str, str]]:
    return {role: tones(spec["base"], spec["rule"]) for role, spec in palette.items()}
