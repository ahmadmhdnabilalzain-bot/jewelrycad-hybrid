"""Self-check for the latching box clasp and the bangle's hinge and catch, on the finished solids: latched they hold,
pressed they open, the safety holds on its own, and every check reports the clasp that lacks the part it tests."""
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import joints as J  # noqa: E402
from joints.bangle import bangle_joints, nominal_band  # noqa: E402
from joints.base import box  # noqa: E402
from joints.box_clasp import box_clasp, safety_failures, spring_length, strain_limit  # noqa: E402
from joints.catches import spring_limit  # noqa: E402

CLASPS = {"small": (4.0, None), "medium": (6.36, None), "large": (10.5, 4.5)}  # width, height
# large is 18, not 16: joints.hinge cannot build a 22k hinge between 12 and 15 mm (it insists on 5 knuckles there)
BANGLES = {"small": (8.0, 1.5, (54.0, 45.5)), "medium": (10.5, 1.6, (60.3, 50.8)), "large": (18.0, 2.2, (69.9, 58.9))}


def with_body(joint, name, solid):
    return replace(joint, bodies=tuple(replace(b, solid=solid) if b.name == name else b for b in joint.bodies))


def checks_the_clasp(width, height, karat):
    t0 = time.monotonic()
    j = box_clasp(width, karat, height=height)
    built = time.monotonic() - t0
    assert J.failures(j) == [], J.failures(j)
    assert safety_failures(j) == [], safety_failures(j)
    assert j.dims["engage"] >= J.MIN_ENGAGE and j.dims["safety"]["snap"] >= J.MIN_ENGAGE
    assert j.dims["strain"] <= strain_limit(karat) == j.dims["strain_limit"], j.dims["strain"]
    plain = box_clasp(width, karat, height=height, safety=False)
    assert J.failures(plain) == [], J.failures(plain)
    print(f"  box clasp {width:>5} mm {karat}k: ok (box {j.dims['box']}, spring strain {100 * j.dims['strain']:.2f} %, "
          f"built in {built:.2f} s, checked in {time.monotonic() - t0:.1f} s)")


def no_default_box_takes_a_set():
    """A box with a little spare width thickened its base leaf, which bends worse: 1.1 % strain from 4.3 to 5.4 mm."""
    for karat in (14, 18, 22):
        for width in (4.0, 4.4, 4.6, 5.0, 5.3, 5.5, 6.0):
            j = box_clasp(width, karat)
            assert j.dims["strain"] <= strain_limit(karat), (width, karat, j.dims["strain"])
    for width in (4.4, 5.0):  # the widened boxes still latch, release and hold on the safety
        j = box_clasp(width)
        assert J.failures(j) == [] and safety_failures(j) == [], (width, J.failures(j), safety_failures(j))
    print("  box clasp: no default width takes a set")


def every_width_keeps_its_spring_and_its_tongue():
    """A default box from 3 to 8 mm in every karat offered: the spring stays elastic, the closed tongue stays in at
    every offset and the pressed one still comes out. A box widened for its guide left the guide where the narrow box
    had it, 0.4 short of the wall, and the tongue slid sideways off its catch."""
    for karat in (14, 18, 21, 22):
        for width in [3.0 + 0.25 * i for i in range(21)]:
            joint = J.box_clasp(width, karat, safety=False)
            d = joint.dims
            assert d["strain"] <= d["strain_limit"] + 1e-6, (karat, width, d["strain"], d["strain_limit"])
            box = joint.body("box").solid
            free = J.escape_offset(box, joint.body("tongue").solid)
            assert free is None, f"{karat}k {width}: the closed tongue comes out at offset {free}"
            assert J.escape_offset(box, joint.release.shapes["tongue"], tilts=False) is not None, \
                f"{karat}k {width}: the pressed tongue does not come out"


def rejects_a_clasp_without_its_catch():
    """The old clasp: no lip in the mouth, so the tongue slides out (SURFACE-02)."""
    j = box_clasp(6.36, safety=False)
    L, W, H = j.dims["box"]
    w = j.dims["wall"]
    no_lip = j.body("box").solid - box((-W / 2 + w, W / 2 - w), (-j.dims["lip"] - 1, 1), (-H / 2 + w, H / 2 - w))
    bad = J.failures(with_body(j, "box", no_lip))
    assert any("tongue comes out" in b for b in bad), bad
    # and a tongue that is not pressed does not leave
    stuck = replace(j, release=replace(j.release, shapes={}))
    assert any("released" in b for b in J.failures(stuck))


def rejects_a_broken_safety():
    j = box_clasp(6.36)
    mo = j.dims["safety_motion"]
    lifted = with_body(j, "safety", j.body("safety").solid.transform(mo.matrix(mo.hi)))
    assert any("still comes out" in b for b in safety_failures(lifted)), "an open safety was accepted"
    loose = with_body(j, "safety", j.dims["safety_sprung"])
    assert any("without snapping" in b for b in safety_failures(loose)), "a safety that falls open was accepted"
    stiff = replace(j, dims=dict(j.dims, safety_sprung=j.body("safety").solid))
    assert any("it hits the clasp" in b for b in safety_failures(stiff)), "a safety that cannot open was accepted"
    assert safety_failures(box_clasp(6.36, safety=False)), "a clasp without a safety must say so"


def holds_the_spring_to_the_one_rule():
    """The limit of the state it is delivered in (joints.catches.spring_limit), no number of its own."""
    assert strain_limit(18) == spring_limit('hardened', 18, 'yellow')[0]
    assert abs(strain_limit(18) - 360 / 85000) < 1e-9
    for karat in (14, 21, 22):
        assert strain_limit(karat) == spring_limit('cold worked', karat, 'yellow')[0], karat
    assert strain_limit(22) < strain_limit(21) < strain_limit(14) < strain_limit(18)
    assert spring_length(22) > spring_length(21) > spring_length(18)
    assert any('after the last soldering' in n for n in box_clasp(10.5, safety=False).notes)
    assert any('not cast' in n for n in box_clasp(10.5, karat=22, safety=False).notes)


def says_when_the_spring_is_too_short():
    j = box_clasp(10.5, length=6.0, height=3.2, safety=False)
    assert J.failures(j) == [] and j.dims["strain"] > strain_limit(18)
    assert any("too short" in n and str(spring_length(18)) in n for n in j.notes), j.notes
    try:
        box_clasp(10.5, length=3.5)
    except J.JointError as e:
        assert "of spring" in str(e), e
    else:
        raise AssertionError("a 3.5 mm box has no room for a spring")


def joins_its_hosts():
    j = box_clasp(6.36)
    for side in ("a", "b"):
        a = j.anchors[side]
        y = sorted((a.point[1] - a.outward[1] * 0.35, a.point[1] + a.outward[1] * 5))
        host = box((-2, 2), y, (-1, 1))
        assert len(j.fuse(host, side).decompose()) == 1


def checks_the_bangle(band_w, thick, inner, karat):
    t0 = time.monotonic()
    pair = bangle_joints(band_w, thick, inner, karat)
    band = nominal_band(inner, band_w, thick)
    bottom, top = pair.split(band)
    built = time.monotonic() - t0
    for j in (pair.hinge, pair.catch, pair.catch_placed):
        assert J.failures(j) == [], J.failures(j)
    assert safety_failures(pair.catch) == [], safety_failures(pair.catch)
    assert pair.failures(band) == [], pair.failures(band)
    wrist = nominal_band((inner[0] - 2, inner[1] - 2), band_w + 4, 0.98)
    for name, half in (("bottom", bottom), ("top", top)):
        assert abs((half ^ wrist).volume()) < 1e-3, f"the {name} half reaches into the wrist opening"
    assert {b["item"] for b in pair.bought} == {"hinge pin wire", "safety catch (figure-8 or hook)"}
    print(f"  bangle {band_w:>5} mm {karat}k: ok (box {pair.dims['clasp']['box']}, {pair.hinge.dims['scale']} hinge, opens "
          f"{pair.motion.hi:.0f}°, built in {built:.2f} s, checked in {time.monotonic() - t0:.1f} s)")


def rejects_a_bangle_that_does_not_latch():
    pair = bangle_joints(10.5)
    placed = pair.catch_placed
    open_catch = replace(placed, bodies=tuple(replace(b, solid=placed.release.shapes[b.name]) if b.name == "tongue" else b
                                              for b in placed.bodies))
    bad = replace(pair, catch_placed=open_catch).failures(nominal_band((60.3, 50.8), 10.5, 1.6))
    assert any("without pressing" in b for b in bad), bad


def a_straight_catch_jams_in_a_bangle():
    pair = bangle_joints(10.5)
    straight = box_clasp(10.5, length=pair.dims["clasp"]["box"][0], height=3.6, safety=False)
    turning = replace(straight, release=replace(straight.release, motion=pair.catch.release.motion))
    assert any("released" in b for b in J.failures(turning)), "a straight tongue was said to swing out"


def main():
    for width, height in CLASPS.values():
        for karat in (18, 22):
            checks_the_clasp(width, height, karat)
    rejects_a_clasp_without_its_catch()
    rejects_a_broken_safety()
    holds_the_spring_to_the_one_rule()
    says_when_the_spring_is_too_short()
    no_default_box_takes_a_set()
    every_width_keeps_its_spring_and_its_tongue()
    joins_its_hosts()
    for size in BANGLES.values():
        for karat in (18, 22):
            checks_the_bangle(*size, karat)
    rejects_a_bangle_that_does_not_latch()
    a_straight_catch_jams_in_a_bangle()
    print("test_joints_clasp: OK")


if __name__ == "__main__":
    main()
