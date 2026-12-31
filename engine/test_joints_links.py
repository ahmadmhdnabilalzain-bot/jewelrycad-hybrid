"""Self-check for the loose joints: the tennis link (and the bug it fixes, SURFACE-01), the jump ring and the loops
for a bought clasp, on the finished solids at small, medium and large size, 18k and 22k."""
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402

import bracelet as B  # noqa: E402
import joints as J  # noqa: E402
import parts as P  # noqa: E402
from joints import check  # noqa: E402
from joints import rings as R  # noqa: E402
from joints import tennis as T  # noqa: E402
from joints.base import box, rotation_about, union  # noqa: E402

PITCHES = {18: (3.18, 4.24, 5.3), 22: (4.24, 5.3, 6.9)}  # box_tab 3/4/5 mm stones; bar style 6.9
WRAP_DEG = 25.0  # each joint bends at least this far round the wrist (stones outward)
CHAIN = 6


def refused(build, words: str):
    try:
        build()
    except J.JointError as e:
        assert words in str(e), e
    else:
        raise AssertionError(f"not refused: {words}")


def todays_line_link_comes_apart():
    """SURFACE-01: bracelet.line_link holds its neighbour by nothing."""
    for stone in (4.0, 5.0):
        link = B.line_link(stone)
        off = J.escape_offset(link.manifold, link.manifold.translate([link.pitch, 0, 0]))
        assert off is not None, f"line_link({stone}) now holds: update this test and brief 03"
        print(f"  today's line_link {stone} mm: neighbour comes out, free at {off} mm")


def checks_the_tennis_joint(pitch: float, karat: int):
    t0 = time.monotonic()
    j = T.tennis_joint(pitch, karat)
    assert J.failures(j) == [], J.failures(j)
    assert j.motion.hi >= WRAP_DEG and not j.bought and j.dims["engagement"] >= J.MIN_ENGAGE
    print(f"  tennis joint pitch {pitch} {karat}k: ok, ±{j.motion.hi:.0f} deg ({time.monotonic() - t0:.1f} s)")


def open_eye_is_caught():
    """The same joint with the eye sawn open (the catch removed) must be reported as coming apart."""
    j = T.tennis_joint(4.24)
    slot = box((-2, 2), (-3, 0), (-0.75, 0.75))  # wider than the 0.8 pin
    bodies = tuple(replace(b, solid=b.solid - slot) if b.name == "eye" else b for b in j.bodies)
    assert any("comes out" in f for f in J.failures(replace(j, bodies=bodies))), "a slotted eye still holds?"


def a_large_body_is_judged_as_a_small_one():
    """joints.check looks only at the metal near the joint once a pair has over LARGE triangles. A link that escapes and one
    that holds, each with a long bar of far metal: the same verdict and offset with and without the crop, and again with
    both bodies split into more than LARGE triangles each."""
    line, joint = B.line_link(4.0), T.tennis_joint(4.24)
    bar = lambda x: box((x, x + 30), (-0.5, 0.5), (-0.5, 0.5))
    held = [union(b.solid for b in joint.bodies if b.side == side) for side in "ab"]
    pairs = {"escapes": (line.manifold + bar(-32), line.manifold.translate([line.pitch, 0, 0])),
             "holds": (held[0] + bar(held[0].bounding_box()[0] - 29.9), held[1])}
    usual = check.LARGE
    for name, (fixed, moving) in pairs.items():
        found = {}
        try:
            for road, check.LARGE in (("whole", 10**12), ("cropped", 0)):
                found[road] = J.escape_offset(fixed, moving)
        finally:
            check.LARGE = usual
        near = check._meeting(fixed, moving, check.REACH + 2 * check.STEP)
        assert near.volume() < 0.8 * fixed.volume(), "the bar is not far metal: this tests no crop"
        many = [m.refine(int(np.ceil(np.sqrt(1.05 * usual / m.num_tri())))) for m in (fixed, moving)]
        assert min(m.num_tri() for m in many) > usual
        found["many triangles"] = J.escape_offset(*many)
        assert (found["whole"] is not None) == (name == "escapes"), found
        assert len(set(found.values())) == 1, f"{name}: the crop changes the answer: {found}"
        print(f"  {name}: {found['whole']} whole, cropped, and at {[m.num_tri() for m in many]} triangles")


def basket(pitch: float) -> m3d.Manifold:
    """A stand-in stone basket: a frame as wide as the stone's, 0.3 short of the next one, 1.6 above the pin axis."""
    half = (pitch - 0.3) / 2
    wide = max(half, 1.9)
    outer = box((-wide, wide), (-half, half), (0.35, 1.6))
    return outer - box((-wide + 0.7, wide - 0.7), (-half + 0.7, half - 0.7), (0, 2))


def bend(links: list, k: int, pitch: float, deg: float) -> float:
    """Overlap when everything after joint k is turned `deg` about its axis."""
    turn = rotation_about((0, (k + 0.5) * pitch, 0), (1, 0, 0), deg)
    return abs((union(links[:k + 1]) ^ union(links[k + 1:]).transform(turn)).volume())


def checks_a_chain(pitch: float, karat: int):
    t0 = time.monotonic()
    links = T.tennis_chain(CHAIN, pitch, karat, basket(pitch))
    assert len(links) == CHAIN and all(len(x.decompose()) == 1 for x in links)
    built = time.monotonic() - t0
    for k in range(CHAIN - 1):
        gap = links[k].min_gap(links[k + 1], 1.0)
        assert gap >= J.CLEARANCE - 0.01, f"links {k}, {k + 1}: gap {gap:.3f}"
        for deg in np.linspace(-WRAP_DEG, 0, 6):
            assert bend(links, k, pitch, deg) < 1e-5, f"joint {k} collides at {deg} deg"
    for k, link in enumerate(links):
        rest = union(o for i, o in enumerate(links) if i != k)
        off = J.escape_offset(rest, link)
        assert off is None, f"link {k} of the chain comes out at {off}"
    back = next(d for d in range(1, 90) if bend(links, 2, pitch, d) > 1e-5) - 1
    print(f"  chain {CHAIN} x {pitch} {karat}k: all held, wraps {WRAP_DEG:.0f} deg a joint, back {back} deg with "
          f"the test basket (build {built:.2f} s, checks {time.monotonic() - t0 - built:.1f} s)")


def checks_the_jump_ring(karat: int):
    assert R.joint_sizes(karat) == P.joint_sizes(karat), "rings.py and parts.py size the jump ring differently"
    for name, kwargs in (("soldered", {}), ("open", {"saw_gap": R.SAW_GAP}), ("cast", {"cast_in_place": True})):
        t0 = time.monotonic()
        j = R.jump_ring(karat, **kwargs)
        assert J.failures(j, j.dims["reach"]) == [], J.failures(j, j.dims["reach"])
        assert j.body("ring").cast == (name == "cast") and bool(j.bought) == (name != "cast")
        ring = j.body("ring").solid
        for eye in ("eye_a", "eye_b"):  # check.py only measures gaps across the two sides
            assert ring.min_gap(j.body(eye).solid, 1.0) >= J.CLEARANCE, f"ring to {eye} would fuse"
        print(f"  jump ring {name} {karat}k: ok (reach {j.dims['reach']}, {time.monotonic() - t0:.1f} s)")


def wide_slit_is_caught():
    refused(lambda: R.jump_ring(18, saw_gap=0.8), "saw gap 0.8")
    j = R.jump_ring(18)
    slot = box((-3, 3), (-3, 3), (0, 4)) - box((-3, 3), (-3, -0.6), (0, 4)) - box((-3, 3), (0.6, 3), (0, 4))
    bodies = tuple(replace(b, solid=b.solid - slot) if b.name == "ring" else b for b in j.bodies)
    bad = J.failures(replace(j, bodies=bodies), j.dims["reach"])
    assert any("comes out" in f for f in bad), f"a 1.2 slit still holds the eyes: {bad}"


def checks_the_clasp(name: str, karat: int):
    t0 = time.monotonic()
    j = R.clasp_loops(name, karat)
    assert J.failures(j, j.dims["reach"]) == [], J.failures(j, j.dims["reach"])
    assert [b.name for b in j.bodies if b.cast] == ["loop_a", "loop_b"]
    shut = replace(j, release=replace(j.release, shapes={}))
    assert J.failures(shut, j.dims["reach"]) != [], "the loop leaves with the gate shut"
    for side in ("a", "b"):
        a = j.anchors[side]
        host = m3d.Manifold.sphere(3.0, 48).translate(list(np.asarray(a.point) + 2.7 * np.asarray(a.outward)))
        fused = j.fuse(host, side)
        for other in j.bodies:
            if other.side != side or not other.cast:
                assert abs((fused ^ other.solid).volume()) < 1e-5, f"host {side} runs into {other.name}"
    print(f"  {name} {karat}k: held, opens with the gate (loop {j.dims['loop_id']} / wire {j.dims['loop_wire']}, "
          f"{time.monotonic() - t0:.1f} s)")


def main():
    todays_line_link_comes_apart()
    a_large_body_is_judged_as_a_small_one()
    for karat, pitches in PITCHES.items():
        for pitch in pitches:
            checks_the_tennis_joint(pitch, karat)
            checks_a_chain(pitch, karat)
    open_eye_is_caught()
    refused(lambda: T.tennis_joint(3.0), "pitch 3.0")
    for karat in (18, 22):
        checks_the_jump_ring(karat)
        for name in ("spring ring 5", "lobster 10.25", "lobster 11.75"):
            checks_the_clasp(name, karat)
    checks_the_clasp("lobster 8.5", 18)
    wide_slit_is_caught()
    refused(lambda: R.clasp_loops("toggle"), "unknown clasp")
    print("test_joints_links: OK")


if __name__ == "__main__":
    main()
