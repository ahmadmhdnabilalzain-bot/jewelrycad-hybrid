"""Self-check for engine/joints: the checks themselves (they must reject a slot that lets its tab out) and the pin
hinge at small, medium and large size, on the finished solids."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402

import joints as J  # noqa: E402
from joints.base import box  # noqa: E402

SIZES = {"small": 6.0, "medium": 9.0, "large": 16.0}


def rejects_a_loose_slot():
    """SURFACE-01: a tab in an open eye slides straight out; a closed eye with a headed tab does not."""
    eye = box((-2, 2), (-1, 1), (-2, 2)) - box((-0.8, 0.8), (-2, 2), (-0.8, 0.8))
    tab = box((-0.5, 0.5), (-3, 3), (-0.5, 0.5))
    assert J.escape_offset(eye, tab) is not None, "the search did not find the open slot"
    heads = tab + box((-1.2, 1.2), (-3, -2), (-1.2, 1.2)) + box((-1.2, 1.2), (2, 3), (-1.2, 1.2))
    assert J.escape_offset(eye, heads) is None, "a captive tab was reported as free"


def checks_the_hinge(length: float, karat: int):
    t0 = time.monotonic()
    j = J.hinge(length, karat)
    assert J.failures(j) == [], J.failures(j)
    assert [b.name for b in j.bodies if not b.cast] == ["pin"] and j.bought[0]["item"] == "hinge pin wire"
    print(f"  hinge {length:>4} mm {karat}k: ok ({j.dims['scale']}, {j.dims['n']} knuckles, {time.monotonic() - t0:.1f} s)")


def joins_hosts_and_moves():
    j = J.hinge(9.0)
    place = np.hstack([J.rotation_about((0, 0, 0), (0, 0, 1), 30)[:, :3], [[10], [5], [2]]])
    p = j.placed(place)
    assert J.failures(p) == [], "a placed joint must still work"
    for side in ("a", "b"):
        a = p.anchors[side]
        host = m3d.Manifold.sphere(3.0, 48).translate(list(np.asarray(a.point) + 2.7 * np.asarray(a.outward)))
        assert len(p.fuse(host, side).decompose()) == 1
        far = host.translate(list(20 * np.asarray(a.outward)))
        try:
            p.fuse(far, side)
        except J.JointError:
            pass
        else:
            raise AssertionError("a host that does not reach the joint must be refused")


def refuses_too_short():
    try:
        J.hinge(3.0)
    except J.JointError as e:
        assert "too short" in str(e), e
    else:
        raise AssertionError("a 3 mm hinge cannot hold 3 knuckles")


def main():
    rejects_a_loose_slot()
    for length in SIZES.values():
        for karat in (18, 22):
            checks_the_hinge(length, karat)
    checks_the_hinge(13.0, 22)  # five 22k knuckles do not fit: three are used
    joins_hosts_and_moves()
    refuses_too_short()
    print("test_joints_hinge: OK")


if __name__ == "__main__":
    main()
