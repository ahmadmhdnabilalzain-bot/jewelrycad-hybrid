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
from bench import checklist, closures as C  # noqa: E402
from cad import bracelets as K  # noqa: E402
from cad.bracelets import model  # noqa: E402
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


def test_the_written_box_and_tongue_close_hold_release_and_drain():
    """The founder's lead: a window in the wrist face, proved on the files a caster gets. At 4.3 the box is widened and
    has a guide: its well is flat, and neither hole.blind_deep nor hollow.drain sees it shut, so the vent is proved
    here by probe."""
    assert BC.plan(4.3).guide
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


def test_the_declared_closure_holds_opens_and_springs_on_the_written_files():
    """bench.closures, the piece's own judge of what opens: the written box and tongue, shut."""
    joint = J.box_clasp(4.3, safety=False)
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for name in ("box", "tongue"):
            path = Path(tmp) / f"{name}.stl"
            export.clean_for_stl(seats.manifold_to_trimesh(joint.body(name).solid))[0].export(path)
            parts.append((name, seats.trimesh_to_manifold(trimesh.load(path))))
    order = checklist.Order("bracelet", "18k", bodies=2, bangle=True)

    def judged(closure):
        asm = model.Piece("tennis", parts, 60.0, 60.0, closures=[closure])
        return C.check(seats.manifold_to_trimesh(asm.metal()), order, asm, [])

    cl = BC.closure(4.3)
    bad, said = judged(cl)
    assert not bad, bad
    assert any("snaps" in w or "undercut" in w for w in said), said
    soft, _ = judged(replace(cl, spring=replace(cl.spring, state="cast")))
    assert any("yield" in w for w in soft), soft
    shut, _ = judged(replace(cl, pressed=(("tongue", parts[1][1]),)))  # a button that goes nowhere
    assert shut, "an unpressed tongue was let out"
    for line in said:
        print("   ", line)


def test_no_width_of_box_clasp_takes_a_set():
    """A base leaf thickened to fill a 4.3-5 mm box threw the bend into the catch leaf (0.6-0.8 %): such a box is
    widened for a guide instead (joints.box_clasp.plan)."""
    for karat in (14, 18):
        for width in (4.0, 4.3, 4.6, 5.0, 5.5, 6.36, 10.5):
            p = BC.plan(width, karat)
            assert p.flex.strain <= BC.strain_limit(karat), (karat, width, p.L, p.flex.strain)


if __name__ == "__main__":
    test_no_width_of_box_clasp_takes_a_set()
    print("ok spring")
    test_the_declared_closure_holds_opens_and_springs_on_the_written_files()
    print("ok closure")
    test_the_written_box_and_tongue_close_hold_release_and_drain()
    print("ok written file")
    test_the_box_without_its_core_vent_is_refused()
    print("ok vent")
    test_a_line_bracelet_with_a_box_clasp_has_only_the_judges_line_open()
    print("ok sign-off")
