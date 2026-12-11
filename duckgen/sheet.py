"""Contact sheet: every variant on four backgrounds."""
from __future__ import annotations

import html
import re

GROUPS = {
    "Master": ["duck"],
    "Colour": ["station", "navy", "red", "ink", "night", "pastel", "white", "mallard", "gold", "mint", "green", "purple", "pink", "brown", "invert", "between", "between-navy", "tv-bars"],
    "Deconstruction": ["exploded", "blueprint", "blueprint-white", "blueprint-yellow", "blueprint-red",
                       "blueprint-ink", "name-tile", "name-tile-navy", "parts-sheet"],
    "Expressions": ["blink", "quack", "sleep", "wink", "happy", "surprised", "dizzy", "angry", "sad", "love",
                    "thinking"],
    "Props": ["home", "headphones", "book", "suitcase", "next-stop", "gate", "cancelled", "delayed", "maintenance", "boarding", "moving", "vinyl", "rain", "snow", "hot", "heat", "cold", "storm", "haze", "fog", "sleet", "windy", "icy", "sunny", "partly-cloudy", "cloudy", "clear-night", "arrived", "on-time", "departed", "no-results", "signal-go", "signal-stop", "train-spotter", "bike", "motorcycle", "manga", "gamer", "grad-cap", "party-hat", "sunglasses", "beanie", "crown", "scarf",
              "winter", "coffee", "laptop"],
    "Work": ["data-engineer", "data-janitor", "janitor", "phd-student", "phd-defended", "epidemiologist", "doctor", "dentist", "researcher", "lab",
             "reviewer-2", "deadline", "blood-donor", "photographer", "popcorn", "writer",
             "imputation", "speaker", "conference", "datathon", "published", "librarian", "web-builder",
             "usage-meter", "archivist", "station-master", "station-master-dark", "ticket-inspector", "train-driver", "porter", "porter-luggage", "porter-papers", "porter-trolley", "porter-old-data", "porter-new-data", "porter-sealed", "porter-sealed-old", "porter-sealed-new", "migraine", "privacy", "survival", "grant"],
    "Places": ["burmese", "burmese-longyi", "burmese-flag", "burmese-flag-old", "myanmar-flag", "myanmar-flag-old", "thai", "thai-flag", "norway",
               "norway-winter", "viking", "ghana-visit", "lusekofte", "brunost", "polar-night", "midnight-sun", "mohinga", "chinlone", "mango-sticky-rice"],
    "Seasons": ["thingyan", "songkran", "syttende-mai", "santa", "halloween",
                "thadingyut", "tazaungdaing", "htamane", "mont-lone-yay-baw", "nisse", "paaske", "sankthans", "russ", "aurora", "new-year", "lunar-new-year", "valentine", "womens-day", "earth-day", "mothers-day", "fathers-day", "easter", "thanksgiving", "birthday", "summer", "pride"],
    "Poses": ["left", "sitting", "chonk", "bust", "tall", "pancake", "swimming", "flying", "sceptic", "counterfactual", "family"],
}
BACKGROUNDS = ["#ffffff", "#f2f2f2", "#00205b", "#000000"]

CSS = """
body{margin:0;font-family:system-ui,sans-serif;background:#fff;color:#00205b}
header{background:#ffdc00;padding:1.5rem 2rem}h1{margin:0;font-size:2rem}
section{padding:1rem 2rem}h2{font-size:1.25rem;border-bottom:2px solid #00205b;padding-bottom:.25rem}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(17rem,1fr));gap:1rem}
.card{background:#f2f2f2;padding:.75rem}.card a{color:#00205b;font-weight:600;text-decoration:none}
.bgs{display:grid;grid-template-columns:repeat(2,1fr);gap:2px;margin-top:.5rem}
.bgs div{aspect-ratio:1}.bgs img{width:100%;height:100%;display:block}
"""


def contact_sheet(variants: list[str]) -> str:
    known = {v for names in GROUPS.values() for v in names}
    groups = {g: [v for v in names if v in variants] for g, names in GROUPS.items()}
    groups["Other"] = [v for v in variants if v not in known]
    parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             f"<title>Duck mascot kit</title><style>{CSS}</style></head><body>",
             "<header><h1>Duck mascot kit</h1></header>"]
    for group, names in groups.items():
        if not names:
            continue
        parts.append(f"<section><h2>{group}</h2><div class=\"grid\">")
        for v in names:
            n = html.escape(v)
            cells = "".join(f'<div style="background:{bg}"><img src="svg/{n}.svg" alt="{n} on {bg}"></div>'
                            for bg in BACKGROUNDS)
            parts.append(f'<div class="card"><a href="svg/{n}.svg">{n}</a><div class="bgs">{cells}</div></div>')
        parts.append("</div></section>")
    parts.append("</body></html>\n")
    return "".join(parts)


# The README picture: every duck in one grid (out/contact-sheet.svg, then .png). The build writes
# it, so it never goes stale. Line drawings in light colours sit on navy, all others on light grey.
SHEET_COLS, SHEET_TILE = 14, 96
SHEET_LIGHT, SHEET_DARK = "#f2f2f2", "#00205b"
ON_DARK = {"night", "blueprint-white", "blueprint-yellow"}


def _prefix_ids(svg: str, p: str) -> str:
    """Make the ids of one duck unique inside the sheet (clip paths of split ducks, group ids)."""
    svg = re.sub(r'\bid="([^"]+)"', lambda m: f'id="{p}{m.group(1)}"', svg)
    return re.sub(r"url\(#([^)]+)\)", lambda m: f"url(#{p}{m.group(1)})", svg)


def sheet_svg(svgs: dict[str, str]) -> tuple[str, int, int]:
    """(svg text, width, height) of the grid, in contact-sheet group order."""
    known = [v for names in GROUPS.values() for v in names if v in svgs]
    order = known + [v for v in svgs if v not in known]
    rows = -(-len(order) // SHEET_COLS)
    w, h = SHEET_COLS * SHEET_TILE, rows * SHEET_TILE
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">']
    for i, name in enumerate(order):
        x, y = (i % SHEET_COLS) * SHEET_TILE, (i // SHEET_COLS) * SHEET_TILE
        bg = SHEET_DARK if name in ON_DARK else SHEET_LIGHT
        inner = svgs[name]
        head_end, tail = inner.index(">") + 1, inner.rindex("</svg>")
        attrs = re.search(r"<svg([^>]*)>", inner).group(1)
        keep = " ".join(a for a in re.findall(r'\s(stroke[-\w]*="[^"]*"|fill="[^"]*")', attrs))
        out.append(f'<rect x="{x}" y="{y}" width="{SHEET_TILE}" height="{SHEET_TILE}" fill="{bg}"/>'
                   f'<svg x="{x + 4}" y="{y + 4}" width="{SHEET_TILE - 8}" height="{SHEET_TILE - 8}" viewBox="0 0 512 512" {keep}>'
                   f"{_prefix_ids(inner[head_end:tail], f'd{i}-')}</svg>")
    out.append("</svg>\n")
    return "".join(out), w, h
