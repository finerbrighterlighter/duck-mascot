import functools
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image
import io

ROOT = Path(__file__).parent.parent
REF = ROOT / "reference" / "duck_mascot.png"


def raster(svg_text: str, size: int = 512, bg: str | None = None) -> Image.Image:
    cmd = ["rsvg-convert", "-w", str(size), "-h", str(size)]
    if bg:
        cmd += ["-b", bg]
    out = subprocess.run(cmd, input=svg_text.encode(), capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(out)).convert("RGBA")


@pytest.fixture(scope="session")
def master_svg() -> str:
    from duckgen.colour import load_palettes, palette_tones
    from duckgen.model import load_model
    from duckgen.render import render
    m = load_model(ROOT / "model" / "duck.json")
    t = palette_tones(load_palettes(ROOT / "model" / "palettes.json")["classic"])
    return render(m, t)


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """One full build for every test that reads the build output (marked "build")."""
    out = tmp_path_factory.mktemp("out")
    r = subprocess.run([sys.executable, "-m", "duckgen", "build", "--out", str(out)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return out


BUILD_TESTS = {"test_build_is_deterministic"}  # tests that run a build of their own


def pytest_collection_modifyitems(items):
    for item in items:
        if "built" in getattr(item, "fixturenames", ()) or item.name.split("[")[0] in BUILD_TESTS:
            item.add_marker(pytest.mark.build)


def pytest_configure(config):
    config.addinivalue_line("markers", "build: reads a full build (slow); skip with -m 'not build'")


# --- Duck checks: only for ducks that differ from git HEAD ----------------------------------
# A normal run checks the new and changed ducks only: an unchanged duck has the same SVG as in
# the last commit, so its checks passed then. DUCKS=all checks every duck (before a push, or to
# be sure after an engine change; an engine change also changes the affected SVGs, so those
# ducks are checked anyway). Outside a git checkout every duck is checked.

def _blob(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


@functools.cache
def fresh_svgs() -> dict:
    """Every variant rendered as the build renders it: name -> SVG text."""
    from duckgen.colour import load_palettes, palette_tones
    from duckgen.model import load_model
    from duckgen.ops import apply_variant
    from duckgen.render import render
    base = load_model(ROOT / "model" / "duck.json")
    pals = load_palettes(ROOT / "model" / "palettes.json")
    lib = json.loads((ROOT / "model" / "parts_lib.json").read_text())
    out = {}
    for name, spec in json.loads((ROOT / "model" / "variants.json").read_text()).items():
        v = apply_variant(name, spec, base, lib, pals)
        out[name] = render(v.model, palette_tones(v.palette), v.style)
    return out


@functools.cache
def changed_ducks() -> frozenset:
    svgs = fresh_svgs()
    if os.environ.get("DUCKS") == "all":
        return frozenset(svgs)
    r = subprocess.run(["git", "ls-tree", "HEAD", "out/svg/"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        return frozenset(svgs)
    head = {}
    for line in r.stdout.splitlines():
        meta, path = line.split("\t", 1)
        if path.endswith(".svg") and meta.split()[1] == "blob":  # out/svg/blueprint/ is a folder too
            head[Path(path).stem] = meta.split()[2]
    return frozenset(n for n, s in svgs.items() if head.get(n) != _blob(s.encode()))


def checked(names):
    """The names whose per-duck checks run in this session (see above)."""
    ch = changed_ducks()
    return [n for n in names if (n[0] if isinstance(n, tuple) else n) in ch]


def pytest_report_header(config):
    ch = changed_ducks()
    which = "all" if os.environ.get("DUCKS") == "all" else (", ".join(sorted(ch)) or "none")
    return f"duck checks: {len(ch)} ducks ({which}); DUCKS=all checks every duck"
