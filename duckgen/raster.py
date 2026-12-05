"""PNG and ICO output through rsvg-convert."""
from __future__ import annotations

import shutil
import struct
import subprocess
from pathlib import Path


def rasterize(svg: Path, png: Path, size: int, height: int | None = None) -> None:
    if shutil.which("rsvg-convert") is None:
        raise RuntimeError("rsvg-convert not found (install librsvg)")
    r = subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(height or size), "-o", str(png), str(svg)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"rsvg-convert failed for {svg}: {r.stderr.strip()}")


def _png_size(data: bytes) -> tuple[int, int]:
    return struct.unpack(">II", data[16:24])


def write_ico(pngs: list[bytes], path: Path) -> None:
    """An ICO file whose images are PNG data (Windows Vista and later, all browsers)."""
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries, blobs = b"", b""
    for data in pngs:
        w, h = _png_size(data)
        entries += struct.pack("<BBBBHHII", w % 256, h % 256, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    Path(path).write_bytes(header + entries + blobs)
