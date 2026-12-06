"""Contact sheet: every variant on four backgrounds."""
from __future__ import annotations

import html

GROUPS = {
    "Master": ["duck"],
    "Colour": ["station", "navy", "red", "ink", "night", "pastel", "white", "mallard", "gold", "mint", "green", "purple", "pink", "brown", "invert", "between", "between-navy", "tv-bars"],
    "Deconstruction": ["exploded", "blueprint", "blueprint-white", "blueprint-yellow", "blueprint-red",
                       "blueprint-ink", "name-tile", "name-tile-navy", "parts-sheet"],
    "Expressions": ["blink", "quack", "sleep", "wink", "happy", "surprised", "dizzy", "angry", "sad", "love",
                    "thinking"],
    "Props": ["home", "headphones", "book", "suitcase", "next-stop", "gate", "cancelled", "delayed", "boarding", "moving", "vinyl", "rain", "snow", "hot", "heat", "cold", "storm", "haze", "fog", "sleet", "windy", "icy", "sunny", "partly-cloudy", "cloudy", "clear-night", "arrived", "no-results", "bike", "motorcycle", "manga", "gamer", "grad-cap", "party-hat", "sunglasses", "beanie", "crown", "scarf",
              "winter", "coffee", "laptop"],
    "Work": ["data-engineer", "data-janitor", "janitor", "phd-student", "phd-defended", "epidemiologist", "doctor", "dentist", "researcher", "lab",
             "reviewer-2", "deadline", "blood-donor", "photographer", "popcorn", "writer",
             "imputation", "speaker", "conference", "datathon", "published", "librarian", "web-builder",
             "usage-meter", "archivist", "station-master", "station-master-dark", "ticket-inspector", "migraine", "privacy", "survival", "grant"],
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
