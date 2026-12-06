import json
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
VARIANTS = json.loads((ROOT / "model" / "variants.json").read_text())
ROLES = json.loads((ROOT / "model" / "roles.json").read_text())
TAG = re.compile(r"^(country:[a-z]{2}|job:[a-z0-9-]+|season|event)$")
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
DATE = re.compile(r"\b(1[89]|20)\d\d\b"                                   # a year
                  rf"|\b({MONTHS})\b"                                       # a month name
                  r"|\b(jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\.?\s*\d"   # 'Dec 25'
                  r"|\b\d{1,2}\s*(st|nd|rd|th)?\s+(of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", re.I)


def test_every_variant_has_a_role_and_valid_tags():
    assert set(ROLES) == set(VARIANTS)
    for name, r in ROLES.items():
        assert isinstance(r["role"], str) and r["role"], name
        assert all(TAG.match(t) for t in r["tags"]), (name, r["tags"])


def test_no_dates_in_roles():
    for name, r in ROLES.items():
        assert not DATE.search(r["role"]), (name, r["role"])


def test_country_tags():
    want = {"mm": {"burmese", "burmese-longyi", "burmese-flag", "burmese-flag-old", "myanmar-flag", "myanmar-flag-old", "thingyan",
                   "thadingyut", "tazaungdaing", "htamane", "mont-lone-yay-baw", "mohinga", "chinlone"},
            "th": {"thai", "thai-flag", "songkran", "mango-sticky-rice"},
            "no": {"norway", "norway-winter", "viking", "syttende-mai", "nisse", "paaske", "sankthans", "russ", "aurora", "lusekofte", "brunost", "polar-night", "midnight-sun"}}
    for iso, names in want.items():
        got = {n for n, r in ROLES.items() if f"country:{iso}" in r["tags"]}
        assert got == names, (iso, got ^ names)


def test_job_tags_on_work_ducks():
    from duckgen.sheet import GROUPS
    for n in GROUPS["Work"]:
        if n in ("deadline", "popcorn", "blood-donor", "conference"):  # events, not jobs
            continue
        assert any(t.startswith("job:") for t in ROLES[n]["tags"]), n


def _kit(tmp_path, svgs: dict, roles=None):
    from duckgen.manifest import build_manifest
    (tmp_path / "svg").mkdir(exist_ok=True)
    for n, body in svgs.items():
        (tmp_path / "svg" / f"{n}.svg").write_text(body)
    spec = {n: {"style": "outline"} for n in svgs}  # outline: only files.svg is hashed
    return build_manifest(tmp_path, spec, roles or {})


def test_kit_hash_tracks_add_replace_remove(tmp_path):
    a = _kit(tmp_path, {"duck": "<svg/>", "navy": "<svg>n</svg>"})
    assert a["kit"]["count"] == 2 and len(a["kit"]["hash"]) == 16
    assert _kit(tmp_path, {"duck": "<svg/>", "navy": "<svg>n</svg>"})["kit"] == a["kit"]  # same kit, same hash
    replaced = _kit(tmp_path, {"duck": "<svg/>", "navy": "<svg>N</svg>"})
    assert replaced["kit"]["count"] == 2 and replaced["kit"]["hash"] != a["kit"]["hash"]
    assert replaced["variants"]["duck"]["hash"] == a["variants"]["duck"]["hash"]  # only the changed duck differs
    assert replaced["variants"]["navy"]["hash"] != a["variants"]["navy"]["hash"]
    added = _kit(tmp_path, {"duck": "<svg/>", "navy": "<svg>n</svg>", "red": "<svg>r</svg>"})
    assert added["kit"]["count"] == 3 and added["kit"]["hash"] != a["kit"]["hash"]
    renamed_role = _kit(tmp_path, {"duck": "<svg/>", "navy": "<svg>n</svg>"}, {"navy": {"role": "x", "tags": []}})
    assert renamed_role["kit"]["hash"] != a["kit"]["hash"]


def test_built_manifest_hashes_match_files():
    from duckgen.manifest import variant_hash
    m = json.loads((ROOT / "out" / "manifest.json").read_text())
    assert m["kit"]["count"] == len(VARIANTS) == len(m["variants"])
    for name in ("duck", "between", "tv-bars"):
        assert m["variants"][name]["hash"] == variant_hash(ROOT / "out", m["variants"][name])
