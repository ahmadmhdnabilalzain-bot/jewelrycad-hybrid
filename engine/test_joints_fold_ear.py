"""Self-check for the fold-over clasp, the lever back and the omega back at small, medium and large size, 18k and 22k,
on the finished solids: each works, each really opens, and each is reported open or coming apart without its catch."""
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402

import joints as J  # noqa: E402
from joints.base import box, union  # noqa: E402
from joints.check import OVERLAP_MM3, overlap, pull_failures  # noqa: E402
from joints.earwire import LEVER_SIZES, OMEGA_SIZES, lever_back, omega_back  # noqa: E402
from joints.fold_clasp import SIZES as FOLD_SIZES, fold_clasp  # noqa: E402

KARATS = (18, 22)
LOOP_SEAL = 0.11  # offset that closes the cup's running gap; a remaining gap would be under 0.22 mm
LOBE_MM2 = np.pi * 1.8 ** 2  # the thickest lobe (3.6, sizing_findings earlobe_thickness)


def with_body(joint, name: str, solid):
    return replace(joint, bodies=tuple(replace(b, solid=solid) if b.name == name else b for b in joint.bodies))


def without(joint, name: str):
    return replace(joint, bodies=tuple(b for b in joint.bodies if b.name != name), release=None)


# -- fold-over clasp --------------------------------------------------------------------------------------------------

def swing_hits(joint, cover, others, degrees) -> list:
    """The angles at which the cover, turned about its pin, runs into the other bodies."""
    fixed = union(others)
    return [float(a) for a in degrees
            if overlap(fixed, cover.transform(J.rotation_about(joint.dims["pin_axis"], (1, 0, 0), float(a))))
            > OVERLAP_MM3]


def catches(joint):
    """The cover without its spring tongue, and the base without its ears."""
    d, width = joint.dims, joint.dims["width"]
    y_pin = d["pin_axis"][1]
    bar_low = joint.body("frame").solid.bounding_box()[2]
    no_tongue = joint.body("cover").solid - box((-width / 2 + 0.3, width / 2 - 0.3), (-0.2, 9.0),
                                                (-9.0, -bar_low + 0.2))
    base = joint.body("base").solid
    no_ears = base
    half = d["outer"][0] / 2
    for side in (-1, 1):  # everything outside the frame's width above the base plate: the ears and their bumps
        no_ears -= box(sorted((side * (width / 2 + 0.35), side * (half + 1))), (y_pin + 2.0, 9.0), (-0.5, 9.0))
    return no_tongue, no_ears


def checks_the_fold_clasp(width: float, karat: int):
    t0 = time.monotonic()
    j = fold_clasp(width, karat)
    built = time.monotonic() - t0
    assert J.failures(j) == [], J.failures(j)
    assert j.dims["engage"] >= J.MIN_ENGAGE and j.dims["detent"] >= J.MIN_ENGAGE
    base, cover, frame, pin = (j.body(n).solid for n in ("base", "cover", "frame", "pin"))
    no_tongue, no_ears = catches(j)
    rigid = np.linspace(0, 20, 11)
    assert swing_hits(j, cover, [base, frame, pin], rigid), "the closed cover swings open"
    assert swing_hits(j, cover, [no_ears, frame, pin], rigid), "the tongue alone does not hold the cover"
    assert swing_hits(j, no_tongue, [base, frame, pin], rigid), "the safety detent alone does not hold the cover"
    assert not swing_hits(j, no_tongue, [no_ears, frame, pin], rigid), "the test did not remove both catches"
    out = pull_failures(with_body(j, "cover", no_tongue))
    assert any(m.startswith("frame comes out") for m in out), f"without the tongue the frame must come out: {out}"
    opened = j.release.shapes["cover"]
    sprung = opened.transform(J.rotation_about(j.dims["pin_axis"], (1, 0, 0), -j.dims["open_deg"]))
    hits = swing_hits(j, sprung, [j.release.shapes["base"], frame, pin], np.linspace(0, j.dims["open_deg"], 61))
    assert hits == [], f"the sprung cover does not swing open: hits at {hits}"
    print(f"  fold clasp {width:>4} mm {karat}k: ok (built {built:.2f} s, checked {time.monotonic() - t0:.1f} s)")


# -- lever back -------------------------------------------------------------------------------------------------------

def ear_loop_mm2(solid) -> float:
    """The largest hole that stays enclosed in the YZ section once the cup's running gap is sealed."""
    section = solid.rotate([0, 90, 0]).slice(0.0).offset(LOOP_SEAL, m3d.JoinType.Round)
    areas = []
    for loop in section.to_polygons():
        p = np.asarray(loop)
        areas.append(0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])))
    return -min(areas + [0.0])


def checks_the_lever_back(size: str, karat: int):
    t0 = time.monotonic()
    j = lever_back(karat, size)
    built = time.monotonic() - t0
    assert J.failures(j) == [], J.failures(j)
    frame, lever = j.body("frame").solid, j.body("lever").solid
    assert ear_loop_mm2(frame + lever) > LOBE_MM2, "the closed lever does not close the ear loop"
    swung = lever.transform(j.motion.matrix(j.motion.lo))
    assert ear_loop_mm2(frame + swung) < LOBE_MM2, "the open lever leaves the ear loop closed"
    assert ear_loop_mm2(frame) < LOBE_MM2, "the frame alone must not count as a closed loop"
    split_ring = frame - box((-1, 1), (-3, 0.0), (-0.7, 0.7))
    out = pull_failures(with_body(j, "frame", split_ring))
    assert any(m.startswith("eye comes out") for m in out), f"an open ring must let the piece go: {out}"
    assert [b.name for b in j.bodies if b.cast] == ["eye"] and j.bought[0]["item"] == "lever-back ear wire"
    print(f"  lever back {size:>6} {karat}k: ok (built {built:.2f} s, checked {time.monotonic() - t0:.1f} s)")


# -- omega back -------------------------------------------------------------------------------------------------------

def checks_the_omega_back(size: str, karat: int):
    t0 = time.monotonic()
    j = omega_back(karat, size)
    built = time.monotonic() - t0
    assert J.failures(j) == [], J.failures(j)
    loose = J.failures(replace(j, soldered=()))
    assert loose and all(m.startswith("seat comes out") for m in loose), f"only the solder may be missing: {loose}"
    assert j.dims["engage"] >= J.MIN_ENGAGE
    piece, arm = union([j.body("seat").solid, j.body("post").solid]), j.body("arm").solid
    clip = [j.body("plate").solid, j.body("pin").solid]
    no_tongue = arm - box((-0.45, 0.45), (-1.5, 1.0), (-20.0, 0.0))
    assert J.escape_offset(union(clip + [no_tongue]), piece) is not None, "without its tongue the clip still holds"
    open_arm = arm.transform(j.motion.matrix(j.motion.lo))
    assert J.escape_offset(union(clip + [open_arm]), piece) is not None, "the open clip does not let the post go"
    drawn = [piece.translate([0, 0, float(z)]) for z in np.linspace(0, 12, 49)]
    assert all(overlap(union(clip + [open_arm]), p) <= OVERLAP_MM3 for p in drawn), "the post cannot be drawn out"
    assert [b.name for b in j.bodies if b.cast] == ["seat"]
    assert {b["item"] for b in j.bought} == {"omega-back post", "omega clip"}
    print(f"  omega back {size:>6} {karat}k: ok (built {built:.2f} s, checked {time.monotonic() - t0:.1f} s)")


def joins_hosts():
    for j in (fold_clasp(), lever_back(), omega_back()):
        sides = [s for s in J.base.SIDES if any(b.cast and b.side == s for b in j.bodies)]
        place = np.hstack([J.rotation_about((0, 0, 0), (0, 0, 1), 30)[:, :3], [[10], [5], [2]]])
        p = j.placed(place)
        for side in sides:
            a = p.anchors[side]
            host = m3d.Manifold.sphere(1.5, 48).translate(list(np.asarray(a.point) + 1.1 * np.asarray(a.outward)))
            parts = sum(1 for b in p.bodies if b.cast and b.side == side)  # the cover stays its own casting
            assert len(p.fuse(host, side).decompose()) == parts, f"{j.kind}: side {side} host does not join"


def refuses_what_cannot_work():
    for call, word in ((lambda: fold_clasp(3.0), "spring tongue"), (lambda: lever_back(size="huge"), "unknown size"),
                       (lambda: omega_back(size="huge"), "unknown size")):
        try:
            call()
        except J.JointError as e:
            assert word in str(e), e
        else:
            raise AssertionError(f"expected a JointError about {word!r}")


def main():
    assert list(FOLD_SIZES) == list(LEVER_SIZES) == list(OMEGA_SIZES) == ["small", "medium", "large"]
    for size, width in FOLD_SIZES.items():
        for karat in KARATS:
            checks_the_fold_clasp(width, karat)
            checks_the_lever_back(size, karat)
            checks_the_omega_back(size, karat)
    joins_hosts()
    refuses_what_cannot_work()
    print("test_joints_fold_ear: OK")


if __name__ == "__main__":
    main()
