"""uv run python -P engine/cad/test_box_clasp_signoff.py: a tennis bracelet with a box clasp, signed off as a finished
piece. The one line left is the stones' height, which no machine reads off these seats: an open line for a judge, so the
sign-off does not call the piece castable, and this test allows that line and nothing else. Planted: the box without its
core vent is refused."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0]))

import final_check as F  # noqa: E402
import seats  # noqa: E402
from bench import checklist  # noqa: E402
from cad import bracelets as K  # noqa: E402
BC = importlib.import_module("joints.box_clasp")  # the package hands out the function under the same name

_spec = importlib.util.spec_from_file_location("line_cases", HERE / "test_bracelet_line.py")
LINE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(LINE)


def test_a_line_bracelet_with_a_box_clasp_has_only_the_judges_line_open():
    d = replace(LINE.tennis("round", 4, 4), order=K.Order(length_mm=178.0), findings=frozenset({"clasp.box"}))
    piece = K.build(d)
    stones = list(piece.stones)
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(m) for _, m in piece.parts])
    order = checklist.Order("bracelet", bodies=len(piece.parts), length_mm=piece.target_mm, design="tennis",
                            before_casting=True)
    rep = checklist.sign_off(metal, stones, order, tempfile.mkdtemp(), assembly=piece,
                             photo_stones=checklist.read_stones(stones),
                             findings=[(n, seats.manifold_to_trimesh(m)) for n, m in piece.hardware])
    assert rep["failing"] and all(f.startswith("stones: open:") and "height not read" in f for f in rep["failing"]), \
        rep["failing"]
    assert not rep["castable"], "an open line was counted as a pass"


def test_the_box_without_its_core_vent_is_refused():
    def wells(vent):
        was, BC.VENT_MM = BC.VENT_MM, vent
        try:
            # 4.0: the widest box whose spring fills it; a wider one gets a guide, and its well is flat, not round
            box = seats.manifold_to_trimesh(BC.clasp_solids(4.0).box)
        finally:
            BC.VENT_MM = was
        return F.check_blind_wells(F._surface(box))

    assert wells(0.001).status == F.FAIL, wells(0.001)
    assert wells(BC.VENT_MM).status == F.PASS, wells(BC.VENT_MM)


if __name__ == "__main__":
    test_the_box_without_its_core_vent_is_refused()
    print("ok vent")
    test_a_line_bracelet_with_a_box_clasp_has_only_the_judges_line_open()
    print("ok sign-off")
