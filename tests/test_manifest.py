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
                   "thadingyut", "tazaungdaing", "htamane", "mont-lone-yay-baw"},
            "th": {"thai", "thai-flag", "songkran"},
            "no": {"norway", "norway-winter", "viking", "syttende-mai", "nisse", "paaske", "sankthans", "russ", "aurora"}}
    for iso, names in want.items():
        got = {n for n, r in ROLES.items() if f"country:{iso}" in r["tags"]}
        assert got == names, (iso, got ^ names)


def test_job_tags_on_work_ducks():
    from duckgen.sheet import GROUPS
    for n in GROUPS["Work"]:
        if n in ("deadline", "popcorn", "blood-donor", "conference"):  # events, not jobs
            continue
        assert any(t.startswith("job:") for t in ROLES[n]["tags"]), n
