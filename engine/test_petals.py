"""Self-check for engine/petals.py (offline, synthetic): a CB09-like lotus, two rings of eight pavé blades,
the upper ring turned half a petal. Each rule is measured back:

1. A blade is one watertight body; its outline is the asked length and width; the rim stands proud of
   the field by RIM['proud']; it is a skin (open underside), not a solid: its volume sits between the
   field at skin thickness and the field at skin + rim height.
2. Two rings built at the same height overlap; stack_layers lifts the upper ring until the clear gap
   outside the hub is ≥ GAP_MIN (0.3), measured again here with manifold's own min_gap.
3. The flower is one body (every blade runs into the hub), and the upper ring's blades sit between
   the lower ring's (half-petal phase) in the top view.
4. A blade too narrow for its rim is refused.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import petals as P  # noqa: E402
import seats  # noqa: E402


def main():
    # 1. one blade
    L_, W_ = 9.0, 4.2
    blade = P.petal_blade(L_, W_, cup=0.0, curl=0.0)
    tm = seats.manifold_to_trimesh(blade)
    assert tm.is_watertight and len(blade.decompose()) == 1
    lo, hi = tm.bounds
    assert abs((hi[0] - lo[0]) - L_) < 0.02 and abs((hi[1] - lo[1]) - W_) < 0.05, (lo, hi)
    assert abs(hi[2] - (P.SKIN + P.RIM["proud"])) < 1e-6 and abs(lo[2]) < 1e-6, (lo, hi)
    ol = P.outline(L_, W_)
    area = 0.5 * abs(np.dot(ol[:, 0], np.roll(ol[:, 1], -1)) - np.dot(ol[:, 1], np.roll(ol[:, 0], -1)))
    assert area * P.SKIN < blade.volume() < area * (P.SKIN + P.RIM["proud"]), (area, blade.volume())
    # the field inside the rim stays at skin height: a point on the midrib, mid-length
    hits = tm.ray.intersects_location([[L_ / 2, 0, 5]], [[0, 0, -1]])[0]
    assert abs(hits[:, 2].max() - P.SKIN) < 1e-6, hits
    cupped = seats.manifold_to_trimesh(P.petal_blade(L_, W_, cup=0.5, curl=0.6))
    assert cupped.bounds[1][2] > hi[2] + 0.5  # the edges and the tip rise

    # 2. two rings at the same height collide; the stack separates them
    rings = [P.Ring(8, 9.0, 4.2, tilt_deg=10), P.Ring(8, 7.5, 3.8, tilt_deg=25, phase_deg=22.5)]
    hub_r = 2.2
    for r in rings:
        r.r0 = hub_r * 0.6
    g0 = P.ring_gap(P.ring_solid(rings[0]), P.ring_solid(rings[1]), hub_r)
    assert g0 < P.GAP_MIN, g0
    man, rep = P.flower(rings, hub_r=hub_r)
    up = rep["rings"][1]
    assert up["lift"] > 0 and up["gap"] >= P.GAP_MIN - 1e-6, rep
    g = P.ring_gap(P.ring_solid(rings[0]), P.ring_solid(rings[1]), hub_r)
    assert g >= P.GAP_MIN - 1e-6, g

    # 3. one body; the upper ring's blades between the lower ring's in the top view
    assert rep["bodies"] == 1 and seats.manifold_to_trimesh(man).is_watertight, rep
    def tip_angles(ring):
        pts = np.asarray(seats.manifold_to_trimesh(P.ring_solid(ring)).vertices)
        r = np.hypot(pts[:, 0], pts[:, 1])
        far = pts[r > np.percentile(r, 99.5)]
        return np.sort(np.round(np.degrees(np.arctan2(far[:, 1], far[:, 0])) % 360 / 22.5) * 22.5 % 360)
    a0, a1 = set(tip_angles(rings[0])), set(tip_angles(rings[1]))
    assert a0 and a1 and not (a0 & a1), (a0, a1)
    assert all(abs((a - 22.5) % 45) < 1e-6 for a in a1) and all(abs(a % 45) < 1e-6 for a in a0), (a0, a1)

    # 4. refuse a blade with no field
    try:
        P.petal_blade(4.0, 1.2)
        raise AssertionError("a 1.2 wide blade with a 0.5 rim was accepted")
    except ValueError:
        pass
    print("test_petals OK", {"gap_before": round(g0, 3), "gap_after": round(g, 3), "lift": up["lift"],
                             "volume_mm3": rep["volume_mm3"], "genus": rep["genus"],
                             "blade_mm3": round(blade.volume(), 2), "field_mm2": round(float(area), 2)})


if __name__ == "__main__":
    main()
