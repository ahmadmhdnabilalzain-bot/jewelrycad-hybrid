"""Run: python -P cad/test_locket.py. A locket that opens: two hollow cast halves, a riveted hinge and a snap, checked
on the finished solids at every size of each outline, and each way of being wrong named."""
from __future__ import annotations

import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import rhino3dm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import castability  # noqa: E402
import handed_over  # noqa: E402
import render  # noqa: E402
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


def test_the_file_for_the_caster_lays_the_lid_clear_of_the_case(out=None):
    import tempfile

    from bench import checklist
    from bench.bail import Bail
    from cad import pendant_intent as PI
    from cad.bracelets.model import Piece
    from cad import plan as CP
    from cad import test_pendant_types as T
    from understand import parse_spec

    asm, rep = CP.build(PI.design(parse_spec(T.WRITTEN["locket"])), karat=18)
    cast = CP.to_mesh(asm)
    halves = [seats.trimesh_to_manifold(b) for b in cast.split()]
    assert len(halves) == 2 and halves[0].min_gap(halves[1], 2.0) > 0.4, [len(halves)]

    shut = L.shut(cast, rep["shut_mm"])  # what the pictures and the length checks see
    a, b = (seats.trimesh_to_manifold(q) for q in shut.split())
    assert a.min_gap(b, 1.0) <= 0.2 and shut.extents[2] < cast.extents[2] - 3, (a.min_gap(b, 1.0), shut.extents)

    hung = next(q for q in asm.parts if q.role == "finding").meta
    design = PI.design(parse_spec(T.WRITTEN["locket"]))
    size = next(e.params for e in design.elements if e.params.get("kind") == "locket")["size"]
    order = checklist.Order("pendant", bodies=2, design="locket", bail=Bail(tuple(hung["centre"]), "X", 1.2),
                            length_mm=size)
    # worn: shut, on the bought pin of its hinge; neither half may come off it
    it = L.build(float(size))
    worn = Piece("locket", [("case", it.case), ("lid", it.lid)], float(size), float(size), hardware=[("pin", it.pin)],
                 links=[("case", "pin"), ("case", "lid")], castings=(("case",), ("lid",)))    # laid clear, cast apart
    report = checklist.sign_off(cast, [], order, out or tempfile.mkdtemp(), photo_stones=[], assembly=worn)
    assert report["castable"], report["failing"]

def test_the_job_pictures_and_judges_the_locket_shut():
    import types

    import job

    it = L.build(25.0)
    cast = seats.manifold_to_trimesh(it.case + it.lid.translate([0.0, 0.0, 4.0]))
    steps = types.SimpleNamespace(records=[{"step": "cad_build", "report": {"shut_mm": 4.0}}])
    assert abs(job.pictured(steps, cast).extents[2] - (cast.extents[2] - 4.0)) < 1e-3
    assert job.pictured(types.SimpleNamespace(records=[]), cast) is cast  # every other piece is shown as cast

def shut_refusals(it) -> list[str]:
    """bench/closures over the shut locket, with the snap the builder declares."""
    from bench import checklist
    from cad.bracelets.model import Piece
    from bench import closures as C

    worn = Piece("locket", [("case", it.case), ("lid", it.lid)], 25.0, 25.0, hardware=[("pin", it.pin)],
                 closures=[it.closure])
    metal = seats.manifold_to_trimesh(it.case + it.lid)
    return C.check(metal, checklist.Order("pendant", bodies=2, design="locket"), worn)[0]


def test_the_snap_is_a_leaf_that_gives_without_staying_bent():
    for outline in ("oval", "round"):
        it = L.build(25.0, outline=outline)
        assert not shut_refusals(it), (outline, shut_refusals(it))
        assert not L.failures(it), L.failures(it)


def test_the_same_snap_with_its_slit_closed_is_refused():
    keep, L.SLIT = L.SLIT, 0.0
    try:
        said = shut_refusals(L.build(25.0))
    finally:
        L.SLIT = keep
    assert any("spring" in line and ("joined" in line or "slit" in line) for line in said), said


def drawn_from(told_more: dict, kind: str) -> list:
    """What handed_over.render draws from a delivered folder of this reading and hand-over."""
    case = m3d.Manifold.cube([10, 10, 2], True)
    cast = seats.manifold_to_trimesh(case + case.translate([0, 0, 6]))
    with tempfile.TemporaryDirectory() as tmp:
        job = Path(tmp)
        folder = job / "handover/try_1/standard"
        folder.mkdir(parents=True)
        cast.export(folder / "locket.stl")
        (folder / "manifest.json").write_text(json.dumps({"stone_placements": []}))
        rhino3dm.File3dm().Write(str(folder / "locket.3dm"), 7)         # render reads the inlay fills from it: none
        told = {"accepted": True, **told_more, "files": {"stl": "locket.stl", "manifest": "manifest.json",
                                                         "3dm": "locket.3dm"}}
        (job / "handover/try_1/reading.yaml").write_text(f"kind: {kind}\n")
        (job / "handover/try_1/handover.json").write_text(json.dumps(told))
        (job / "result.json").write_text(json.dumps({"status": "delivered", "folder": "try_1"}))
        (job / "order.json").write_text(json.dumps({"kind": "pendant", "karat": "18k"}))
        drawn = []
        kept, render.render_job = render.render_job, lambda mesh, stones, out, **_: (drawn.append(mesh),
                                                                                    Path(out).mkdir(parents=True))
        try:
            handed_over.render(job)
        finally:
            render.render_job = kept
    return [m.extents[2] - cast.extents[2] for m in drawn]


def test_the_handed_over_locket_is_drawn_shut():
    """The catalogue pictures of the agent's folder: cast with the lid laid clear (the entry's shut_mm), drawn shut."""
    [shorter] = drawn_from({"shut_mm": 4.0}, "pendant.locket")
    assert abs(shorter + 4.0) < 1e-3, shorter


def test_a_locket_nobody_can_shut_is_refused():
    try:
        drawn_from({}, "pendant.locket")
    except handed_over.NotDeliverable as e:
        assert "shut_mm" in str(e), e
    else:
        raise AssertionError("a locket with no shut position was delivered")


def test_a_lid_that_does_not_shut_is_named():
    """The check a delivered locket must pass: the file's castings, moved home by shut_mm, meet without overlapping."""
    it = L.build(30.0)
    dz = float(it.case.bounding_box()[5] - it.lid.bounding_box()[2] + L.LAY_MM)    # as cad.pendant_build lays it
    cast = seats.manifold_to_trimesh(it.case + it.lid.translate([0.0, 0.0, dz]))
    assert L.closing_failures(cast, dz) == []
    assert "does not shut" in L.closing_failures(cast, dz - 1.0)[0]
    assert "overlap" in L.closing_failures(cast, dz + 1.0)[0]
    assert "shut_mm" in L.closing_failures(cast, 0.0)[0]


def test_the_agents_hand_over_checks_that_its_locket_shuts():
    from types import SimpleNamespace

    from jeweller import handover

    it = L.build(30.0)
    dz = float(it.case.bounding_box()[5] - it.lid.bounding_box()[2] + L.LAY_MM)
    cast = seats.manifold_to_trimesh(it.case + it.lid.translate([0.0, 0.0, dz]))
    said = lambda shut_mm: handover.locket_failures("kind: pendant.locket\n", SimpleNamespace(metal=cast, shut_mm=shut_mm))
    assert said(dz) == [] and "shut_mm" in said(0.0)[0] and "does not shut" in said(dz - 1.0)[0]
    assert handover.locket_failures("kind: pendant.bar\n", SimpleNamespace(metal=cast, shut_mm=0.0)) == []


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
