"""uv run python -P engine/cad/test_bracelet_line_tongue.py: below 18k the box clasp tongue is made of sheet (split from
test_bracelet_line, which passed its time limit)."""
from __future__ import annotations

import importlib.util
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0]))

from bench import split  # noqa: E402
from cad import bracelets as K  # noqa: E402
from cad.bracelets import line  # noqa: E402
from cad.bracelets import check  # noqa: E402

_spec = importlib.util.spec_from_file_location("line_cases", HERE / "test_bracelet_line.py")
LINE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(LINE)
read = LINE.read
metal_failures = LINE.metal_failures
build = LINE.build
SHORT_MM = LINE.SHORT_MM


def the_tongue_below_18k_is_made_of_sheet():
    """The cast tongue holds at 18k only. At 14k, 21k and 22k it is a body of its own, of cold worked sheet, soldered to
    its cast plate: in the piece's bought list and on the sheet with its own line and its place in the order of work."""
    for karat in (14, 18, 21, 22):
        design = replace(read("readings.json", "glbr0013", karat=karat), order=K.Order(length_mm=SHORT_MM))
        piece = build(design)
        made = [b for b in piece.bought if b["item"].startswith("tongue spring")]
        names = [n for n, _ in piece.hardware]
        said = " | ".join(piece.notes)
        assert "clasp measured apart: holds" in said, (karat, said)
        if karat == 18:
            assert not made and "tongue" not in names and not piece.soldered, (karat, made, names)
        else:
            assert len(made) == 1 and f"{karat}k sheet" in made[0]["spec"] and "tongue" in names, (karat, made, names)
            assert piece.soldered == [(names_of(piece)[0], "tongue")], piece.soldered
            own = [n for n in piece.notes if n.startswith("made by hand")]
            order = [n for n in piece.notes if n.startswith("bench order")]
            assert len(own) == 1 and f"{karat}k" in own[0] and " g" in own[0], (karat, own)
            assert len(order) == 1 and "solder" in order[0] and "laser" in order[0], (karat, order)
        assert not [n for n in piece.notes if split.SPEAKS_OF_PARTS.search(n)], "the delivery check would refuse the folder"
        assert metal_failures(piece) == [] and check.connection_failures(piece) == [], (karat, metal_failures(piece))
        away = replace(piece, hardware=[(n, m.translate([0, 0, 6.0]) if n == "tongue" else m) for n, m in piece.hardware])
        if karat != 18:                                   # planted: a sheet that sits nowhere near its plate
            assert any("tongue" in f for f in check.link_failures(away)), check.link_failures(away)


def names_of(piece: K.Piece) -> list:
    return [n for n, _ in piece.parts]


if __name__ == "__main__":
    the_tongue_below_18k_is_made_of_sheet()
    print("test_bracelet_line_tongue: OK")
