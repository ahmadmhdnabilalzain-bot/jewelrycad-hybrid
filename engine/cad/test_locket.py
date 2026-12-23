"""Run: python -P cad/test_locket.py. A locket that opens: two hollow cast halves, a riveted hinge and a snap, checked
on the finished solids at every size of each outline, and each way of being wrong named."""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import castability  # noqa: E402
import seats  # noqa: E402
from cad import locket as L  # noqa: E402

CASES = (("oval", 18.0, 18), ("oval", 25.0, 18), ("round", 25.0, 22), ("heart", 25.0, 18), ("oval", 35.0, 14))


def test_a_locket_opens_shuts_and_has_room_inside():
    for outline, size, karat in CASES:
        it = L.build(size, outline=outline, karat=karat)
        assert L.failures(it) == [], (outline, size, L.failures(it))
        assert len(it.case.decompose()) == 1 and len(it.lid.decompose()) == 1, (outline, size)
        assert 0.1 - 1e-4 <= it.case.min_gap(it.lid, 1.0) <= 0.2, (outline, size, it.case.min_gap(it.lid, 1.0))
        assert it.cavity_mm3 > 0.01 * size ** 3, (outline, size, it.cavity_mm3)
        bb = (it.case + it.lid).bounding_box()
        assert abs(max(bb[4] - bb[1], bb[3] - bb[0]) - size) < 2.5, (outline, size, bb)  # the hinge stands out
        print(f"  {outline} {size:g} {karat}k: {it.case.volume() + it.lid.volume():.0f} mm3, "
              f"cavity {it.cavity_mm3:.0f} mm3")


def test_both_halves_are_castable():
    it = L.build(25.0)
    for name, half in (("case", it.case), ("lid", it.lid)):
        mesh = seats.manifold_to_trimesh(half)
        rep, _ = castability.analyse(mesh.triangles, kind="pendant", karat=18, scale=1.0)
        assert rep["verdict"] != "fail", (name, {k: v["reasons"] for k, v in rep["checks"].items()
                                                 if v["verdict"] == "fail"})


def test_a_locket_that_does_not_work_is_named():
    it = L.build(25.0)

    def one(word, **change):
        bad = L.failures(replace(it, **change))
        assert any(word in line for line in bad), (word, bad)

    one("catch", case=it.sprung)                                     # no bead: the lid falls open
    one("pin", pin=m3d.Manifold())                                   # no pin: the lid comes off
    one("swing", lid=it.lid + m3d.Manifold.cube([3, 3, 3], True).translate([it.pivot[0] + 2, 0, -0.5]) - it.case)
    one("play", lid=it.lid.translate([0, 0, -0.1]))                  # the halves touch


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
