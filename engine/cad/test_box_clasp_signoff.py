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

import manifold3d as m3d
import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0]))

import export  # noqa: E402
import final_check as F  # noqa: E402
import joints as J  # noqa: E402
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
            box = seats.manifold_to_trimesh(BC.clasp_solids(4.3).box)
        finally:
            BC.VENT_MM = was
        return F.check_blind_wells(F._surface(box))

    assert wells(0.001).status == F.FAIL, wells(0.001)
    assert wells(BC.VENT_MM).status == F.PASS, wells(BC.VENT_MM)


def test_the_written_box_and_tongue_close_hold_release_and_drain():
    """The founder's lead: a window in the wrist face, proved on the files a caster gets."""
    joint = J.box_clasp(4.3)
    with tempfile.TemporaryDirectory() as tmp:
        back = {}
        for name in ("box", "tongue"):
            path = Path(tmp) / f"{name}.stl"
            clean, rep = export.clean_for_stl(seats.manifold_to_trimesh(joint.body(name).solid))
            assert not rep["rods"], f"{name}: {rep}"
            clean.export(path)
            mesh = trimesh.load(path)
            assert mesh.is_watertight, f"{name}: the written file is open"
            back[name] = seats.trimesh_to_manifold(mesh)
    written = replace(joint, bodies=tuple(replace(b, solid=back.get(b.name, b.solid)) for b in joint.bodies))
    assert J.failures(written) == [], J.failures(written)  # tongue in, catches, lets go when pressed
    assert BC.safety_failures(written) == [], BC.safety_failures(written)
    shell = back["box"]
    lo, hi = np.array(shell.bounding_box()[:3]), np.array(shell.bounding_box()[3:])
    p, wall = BC.plan(4.3), BC.plan(4.3).wall
    top = lo[2] + p.H
    centre = [0.0, joint.anchors["a"].point[1] + wall + BC.VENT_MM / 2]
    probe = m3d.Manifold.cylinder(wall + 0.6, 0.995, 0.995, 64).translate([*centre, lo[2] - 0.3])
    assert (probe ^ shell).volume() < 1e-6, "a 2.0 mm probe does not pass the vent"
    roof = m3d.Manifold.cylinder(wall / 2, 0.995, 0.995, 64).translate([*centre, top - 0.75 * wall])
    assert abs((roof ^ shell).volume() - roof.volume()) < 1e-6, "the vent shows from above"
    for side in (-1, 1):  # the floor beside the vent, out to the box's side
        x0 = side * BC.VENT_MM / 2
        floor = m3d.Manifold.cube((wall, 1.0, wall - 0.02), True).translate(
            [x0 + side * (wall / 2 + 0.01), centre[1], lo[2] + wall / 2])
        assert abs((floor ^ shell).volume() - floor.volume()) < 1e-6, f"no {wall} mm of floor beside the vent"


if __name__ == "__main__":
    test_the_written_box_and_tongue_close_hold_release_and_drain()
    print("ok written file")
    test_the_box_without_its_core_vent_is_refused()
    print("ok vent")
    test_a_line_bracelet_with_a_box_clasp_has_only_the_judges_line_open()
    print("ok sign-off")
