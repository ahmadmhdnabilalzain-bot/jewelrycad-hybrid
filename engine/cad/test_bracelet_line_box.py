"""uv run python -P engine/cad/test_bracelet_line_box.py: below 18k the box carries the row's stones (split from test_bracelet_line)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0]))

import manifold3d as m3d  # noqa: E402
import final_check  # noqa: E402
import findings as F  # noqa: E402
from cad.bracelets import line  # noqa: E402
from cad.bracelets import seat  # noqa: E402

_spec = importlib.util.spec_from_file_location("line_cases", HERE / "test_bracelet_line.py")
LINE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(LINE)
read = LINE.read
metal_failures = LINE.metal_failures
build = LINE.build


def the_row_runs_on_over_the_box_below_18k():
    """The longer box of a sheet tongue takes links: the box carries their stones, so the count is the 18k order's. No
    seat reaches the tongue's room (a casting wall of floor under every culet) and the box stays one body."""
    for key in ("glbr0013", "glbr0031"):
        at18 = build(read("readings.json", key, 170.0))
        assert not [n for n in at18.notes if "the box carries" in n], "18k stays as it was signed"
        for karat in (14, 21, 22):
            design = read("readings.json", key, 170.0, karat)
            piece = build(design)
            said = [n for n in piece.notes if n.startswith("the box carries")]
            on_box = int(said[0].split()[3]) if said else 0
            assert on_box >= 1 and "tongue out" in said[0], (key, karat, said)
            # 22k's knuckles set the tennis links 5.9 mm apart: 28 do not fit 170 mm, and the sheet says how many do
            wanted = 27 if (key, karat) == ("glbr0031", 22) else len(at18.stones)
            assert len(piece.stones) == wanted, (key, karat, len(piece.stones), wanted)
            assert bool([n for n in piece.notes if n.startswith("the order's 18k count")]) == (wanted < len(at18.stones))
            assert len(piece.parts) == len(piece.stones) - on_box, (key, karat)
            assert "the clasp carries no stone" not in piece.notes
            wall = F.karat_value(F.RULES["box_wall"], "flat", karat)
            box_link = piece.parts[-1][1]
            for stone in piece.stones[-on_box:]:       # solid under the culet, as deep as a casting wall
                x, y, _ = stone.position
                culet = seat.gem_solid(stone).bounding_box()[2]
                floor = m3d.Manifold.cylinder(wall - 0.05, 0.25, 0.25, 24).translate([x, y, culet - line.CULET_RELIEF - wall])
                assert (floor ^ box_link).volume() > 0.999 * floor.volume(), (key, karat, x, "no floor under the culet")
            last = piece.stones[-1]                     # a casting wall of box beyond the outermost box stone
            past = box_link.bounding_box()[3] - (last.position[0] + last.dims[0] / 2)
            assert past >= wall - 0.01, (key, karat, "box end wall", round(float(past), 3), wall)
            whole = m3d.Manifold.batch_boolean([m for _n, m in piece.parts], m3d.OpType.Add)
            buried = [r["what"] for r in final_check._buried_culets(whole, piece.stones)]
            assert buried == [], (key, karat, buried)
            assert metal_failures(piece) == [], (key, karat, metal_failures(piece))


if __name__ == "__main__":
    the_row_runs_on_over_the_box_below_18k()
    print("test_bracelet_line_box: OK")
