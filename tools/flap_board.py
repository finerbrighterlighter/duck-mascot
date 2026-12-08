"""Write a flap-board prop to model/parts_lib.json: a departure board on two legs with
two or three flap cards. Each card shows one glyph of a 5-row block font (3 columns; M and N have 4)
and a flap split line.

Usage: tools/flap_board.py TEXT [PROP_NAME]   (TEXT: 2 or 3 glyphs)   (default prop name: flap_board)

The board stands on the ground beside the duck (anchor foot_l.base), facing the
viewer's right. Roles: prop_dark = frame and legs, prop_light = cards, prop_accent = glyphs.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLAT = {"top": ["a", "top0", "top0"], "left": ["a", "left0", "left0"], "right": ["a", "right0", "right0"]}
GLYPHS = {
    "A": ["111", "101", "111", "101", "101"], "C": ["111", "100", "100", "100", "111"],
    "D": ["110", "101", "101", "101", "110"], "E": ["111", "100", "110", "100", "111"], "K": ["101", "101", "110", "101", "101"], "L": ["100", "100", "100", "100", "111"],
    "M": ["1001", "1111", "1111", "1001", "1001"], "N": ["1001", "1101", "1011", "1001", "1001"],
    "O": ["111", "101", "101", "101", "111"], "P": ["110", "101", "110", "100", "100"],
    "Q": ["111", "101", "101", "111", "001"], "R": ["110", "101", "110", "101", "101"],
    "S": ["111", "100", "111", "001", "111"], "T": ["111", "010", "010", "010", "010"],
    "U": ["101", "101", "101", "101", "111"], "X": ["101", "101", "010", "101", "101"], "Y": ["101", "101", "010", "010", "010"],
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
    "7": ["111", "001", "010", "010", "010"], "-": ["000", "000", "111", "000", "000"],
}
X0, Y0 = 54, -90                 # board position beside the duck, from the anchor
PANEL_T, CARD_W, GAP = 8, 42, 5
Z0, CARD_H, CELL = 96, 62, 9


def box(o, s, role):
    return {"origin": [round(c, 2) for c in o], "size": list(s), "role": role, "diag": FLAT}


def xrect(x, y0, y1, z0, z1, role):
    return {"points": [[x, y0, z0], [x, y1, z0], [x, y1, z1], [x, y0, z1]], "role": role, "tone": "right0"}


def board(text: str) -> dict:
    if len(text) not in (2, 3) or any(ch not in GLYPHS for ch in text):
        raise SystemExit(f"text must be 2 or 3 of: {''.join(GLYPHS)}")
    width = len(text) * (CARD_W + GAP) + GAP
    boxes = [box((X0 + 2, Y0 - 14, 0), (4, 4, Z0), "prop_dark"),
             box((X0 + 2, Y0 - width + 10, 0), (4, 4, Z0), "prop_dark"),
             box((X0, Y0 - width, Z0 - 6), (PANEL_T, width, CARD_H + 12), "prop_dark")]
    flats, front = [], X0 + PANEL_T + 3
    for i, ch in enumerate(text):  # screen left to right = y decreasing
        y1 = Y0 - GAP - i * (CARD_W + GAP)
        y0 = y1 - CARD_W
        boxes.append(box((X0 + PANEL_T, y0, Z0), (3, CARD_W, CARD_H), "prop_light"))
        gy1, gz1 = y1 - (CARD_W - len(GLYPHS[ch][0]) * CELL) / 2, Z0 + (CARD_H + 5 * CELL) / 2
        for r, row in enumerate(GLYPHS[ch]):
            for c, bit in enumerate(row):
                if bit == "1":
                    ya, za = gy1 - (c + 1) * CELL, gz1 - (r + 1) * CELL
                    flats.append(xrect(front + 0.01, ya, ya + CELL + 0.2, za, za + CELL + 0.2, "prop_accent"))
        mid = Z0 + CARD_H / 2
        flats.append(xrect(front + 0.02, y0, y1, mid - 0.8, mid + 0.8, "prop_dark"))  # flap split
    return {"boxes": boxes, "flats": flats}


if __name__ == "__main__":
    text, name = sys.argv[1].upper(), (sys.argv[2] if len(sys.argv) > 2 else "flap_board")
    path = ROOT / "model" / "parts_lib.json"
    lib = json.loads(path.read_text())
    lib["props"][name] = board(text)
    path.write_text(json.dumps(lib, indent=1) + "\n")
