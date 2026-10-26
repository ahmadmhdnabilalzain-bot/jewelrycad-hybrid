"""Self-check for surface_pave's off-centre cavities (#67, CB21's cuff arm). Offline, no Tripo credits.

A seat near a side wall of a solid arm (a slab 2.6 thick): its centred open-back cavity comes within the
0.45 cavity wall of the arm's side, so before #67 its back stayed closed (a blind seat over the whole arm,
skin ≈ 2.6). `_cavity_off_wall` moves the cavity in the seat plane, away from that side:
1. a seat 1.0 off the centre of a 4.0 arm: the cavity moves ≈ 0.4 away from the near side, keeps the wall
   everywhere, and still holds the seat's through-hole;
2. on a 2.0 arm the walls are on both sides: no move fits, None;
3. a seat 1.25 off the centre needs more than the room: None;
4. the moved cavity cut into the arm: one watertight body, and the arm's near side keeps ≥ the wall
   (measured on the cut metal, sideways rays).
On CB21 itself (cached mesh, analysis/COMPLEX_SEATS.md §7): field 1's open backs 29 → 43, skin median
1.55 → 0.87.

    uv run python engine/test_cavity_off_wall.py
"""
import math
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import complex_seats as CS  # noqa: E402
import seats  # noqa: E402
import surface_pave as sp  # noqa: E402

T, WALL = 2.6, sp.SURFACE_RULES["cavity_wall"]


def arm(w):
    box = trimesh.creation.box([24.0, w, T])
    return box, sp.SurfaceRegion(box, lambda p: p[:, 2] > T / 2 - 0.01, smooth=1.0, outward=[0, 0, 1])


def _mesh(man):
    m = man.to_mesh()
    return np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts)


def disc(f, r=0.93):
    skin = 0.8
    zs = np.linspace(skin + 0.15, T - 0.3, 5)
    ang = np.linspace(0, 2 * math.pi, 12, endpoint=False)
    return r, zs, ang


def main():
    ok = True
    # 1. one side close
    box, reg = arm(4.0)
    f = seats.frame_at(np.array([0.0, 1.0, T / 2]), np.array([0.0, 0.0, 1.0]))
    r, zs, ang = disc(f)
    assert sp._cavity_thin(reg, f, r, zs, ang, WALL) is not None, "the centred cavity should reach the side"
    g = sp._cavity_off_wall(reg, f, r, zs, ang, WALL, room=0.49)
    assert g is not None, "a move away from one side should fit"
    mv = g[:3, 3] - f[:3, 3]
    assert abs(mv[2]) < 1e-9 and mv[1] < -0.3 and abs(mv[0]) < 0.05, mv
    assert sp._cavity_thin(reg, g, r, zs, ang, WALL) is None
    assert np.linalg.norm(mv) <= r - 0.45 * 1.5 / 2 - 0.1 + 1e-9, "the cavity must still hold the through-hole"
    print(f"  ok   one side: moved {np.round(mv, 3).tolist()}, wall kept")
    # 2. both sides
    _b2, reg2 = arm(2.0)
    f2 = seats.frame_at(np.array([0.0, 0.0, T / 2]), np.array([0.0, 0.0, 1.0]))
    assert sp._cavity_off_wall(reg2, f2, r, zs, ang, WALL, room=0.49) is None
    print("  ok   both sides: None")
    # 3. not enough room
    f3 = seats.frame_at(np.array([0.0, 1.25, T / 2]), np.array([0.0, 0.0, 1.0]))
    assert sp._cavity_off_wall(reg, f3, r, zs, ang, WALL, room=0.49) is None
    print("  ok   too close for the room: None")
    # 4. cut it: the side keeps the wall
    cav = sp._prism(r, -(T - 0.3) - 0.3, -0.95, g)
    metal = box.difference(trimesh.Trimesh(*_mesh(cav)))
    assert metal.is_watertight and CS._bodies(metal) == 1
    xs = np.linspace(-1.0, 1.0, 41) + 0.0137  # off the box triangles' shared edges
    zz = np.linspace(-T / 2 + 0.2, T / 2 - 1.0, 6) + 0.0071
    o = np.array([[x, 2.05, z] for x in xs for z in zz])
    d = np.tile([0.0, -1.0, 0.0], (len(o), 1))
    locs, ri, _ = metal.ray.intersects_location(o, d, multiple_hits=True)
    t = (locs - o[ri]) @ np.array([0.0, -1.0, 0.0])
    # the first metal run along each ray: from the side face (t ≈ 0.05) to the next face met
    runs = [np.sort(t[ri == i])[1] - np.sort(t[ri == i])[0] for i in range(len(o)) if (ri == i).sum() >= 2]
    assert len(runs) >= 0.95 * len(o) and min(runs) >= WALL - 0.02, (len(runs), len(o), min(runs))
    print(f"  ok   cut: one watertight body, near side wall ≥ {min(runs):.3f}")
    print("cavity_off_wall OK")
    return ok


if __name__ == "__main__":
    main()
