"""Self-check for engine/cad/eternity.py: a full shared-prong eternity in one call.

- the stones go all the way round the finger, evenly, the closing gap like every other, nearly touching
- between the claws the side wall is cut out in a U down past the girdle, right through, and no claw foot steps out of
  the side face; stones are trimmed 0.1 mm at most (the reading of a photo), else the gap widens and the asset says so
- the band is no wider than the stone; no stone open over 150 deg; 0.8 mm over the finger under the culet and 0.5 mm
  of metal beside every light hole
- on the exported STL every stone is held and the ring casts (setting_proof), stones 1.5 to 3.5 mm, inside 14 to 22 mm
- a size outside the range is refused with what to change
Run: cd engine && PYTHONPATH=. python -P cad/test_eternity.py"""
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

import seats
from cad import eternity as E, heads as H, quality as Q, setting_proof as SP
from cad.types import PlanGap

warnings.filterwarnings("ignore")

CASES = [(1.5, 17.3), (2.0, 17.3), (2.5, 14.0), (3.0, 22.0), (3.5, 17.3)]


def test_stones_go_all_round_and_hold_on_the_exported_ring():
    for d, id_mm in CASES:
        ring = E.build(d, id_mm)
        stones = ring.stones()
        pos = np.array([s.position for s in stones])
        pos = pos[np.argsort(np.arctan2(pos[:, 0], pos[:, 2]))]
        steps = np.linalg.norm(pos - np.roll(pos, -1, axis=0), axis=1)
        asked, d = d, stones[0].size_mm[0]
        assert d <= asked + 1e-6 and asked - d <= 0.1 + 1e-6, (asked, d, "trimmed past the photo's reading")
        assert np.ptp(steps) < 1e-6 and d + 0.05 <= steps[0] <= asked + 0.45, (d, id_mm, len(stones), steps.min(), steps.max())
        problems = SP.problems(ring)
        assert not problems, (d, id_mm, len(stones), problems[:4])


def runs_beside_hole(mesh, id_mm: float, up_to: float) -> float:
    """The shortest run of metal along the finger, on radial planes all round, from the inside out to up_to mm."""
    metal = seats.trimesh_to_manifold(mesh)
    least = 99.0
    for deg in np.arange(0.0, 360.0, 1.7):
        cut = metal.rotate((0, -deg, 0)).rotate((0, -90, 0)).slice(0.0).to_polygons()
        for r in np.arange(id_mm / 2 + 0.15, id_mm / 2 + up_to, 0.1):
            ys = []
            for loop in cut:
                for p, q in zip(loop, np.roll(loop, -1, axis=0)):
                    if (-p[0] > r) != (-q[0] > r):
                        ys.append(p[1] + (q[1] - p[1]) * (r + p[0]) / (p[0] - q[0]))
            ys = sorted(ys)
            least = min([least] + [b - a for a, b in zip(ys[::2], ys[1::2]) if b - a > 1e-6])
    return least


def test_looks_and_floors():
    for asked, id_mm in CASES:
        ring = E.build(asked, id_mm)
        mesh, stones = SP._exported(ring)
        d = stones[0].size_mm[0]
        y = mesh.vertices[:, 1]
        radius = np.hypot(mesh.vertices[:, 0], mesh.vertices[:, 2])
        band = np.abs(y[radius < id_mm / 2 + 0.3])
        assert 2 * band.max() <= d + 0.02, (d, "band wider than the stone", 2 * band.max())
        under = ring.meta["culet_over_finger_mm"]
        assert under >= 0.8, (d, "under the culet", under)
        wall = runs_beside_hole(mesh, id_mm, under - 0.1)
        assert wall >= 0.48, (d, "beside the light hole", round(wall, 3))
        rows = Q.stone_checks(seats.trimesh_to_manifold(mesh), stones, expected=len(stones))["rows"]
        worst = max(max(r["max_gap_deg"], r["hold_gap_deg"]) for r in rows)
        assert worst <= 150.0, (d, "open arc", worst)
        print("   stone", d, "n", len(stones), "open arc", worst, "under culet", round(under, 2), "wall", round(wall, 2))


def test_side_wall_is_scalloped_and_claw_feet_are_flush():
    for asked, id_mm in CASES:
        ring = E.build(asked, id_mm)
        band, claws = (part.shape for part in ring.parts)
        stones = ring.stones()
        d, n = stones[0].size_mm[0], len(stones)
        r = float(np.linalg.norm(stones[0].position))
        pr = H.proportions("round", d)
        half = band.bounding_box()[4]
        for y in (0.0, half - 0.08):  # looking from the side: the middle and the side face
            flat = band.rotate((-90, 0, 0)).slice(y).to_polygons()  # (x, ring height): the side view
            a = np.radians((0 - (n - 1) / 2) * 360.0 / n)
            under, joint = (reach(flat, a + k * np.pi / n) for k in (0, 1))
            assert under <= r - 0.55 * pr["pavilion"], (asked, y, "no scallop under the stone", under, r)
            assert joint >= r - 0.35 * pr["pavilion"], (asked, y, "no wall left for the claw", joint, r)  # its rounded edge
        v = np.asarray(claws.to_mesh().vert_properties)[:, :3]
        low = v[np.hypot(v[:, 0], v[:, 2]) < r - 0.55 * pr["pavilion"]]
        assert np.abs(low[:, 1]).max() <= half + 0.03, (asked, "a claw's foot steps out of the side face")
        assert d <= asked + 1e-6 and asked - d <= 0.1 + 1e-6, (asked, d)
        gap = np.linalg.norm(np.subtract(stones[0].position, stones[1].position)) - d
        assert gap <= 0.16 or "gap" in ring.meta.get("said", ""), (asked, gap, ring.meta)


def reach(loops, angle: float) -> float:
    """How far out the outline reaches along the ray at `angle` from the top of the ring."""
    u = np.array([np.sin(angle), np.cos(angle)])
    far = 0.0
    for loop in loops:
        for p, q in zip(loop, np.roll(loop, -1, axis=0)):
            sp, sq = p[0] * u[1] - p[1] * u[0], q[0] * u[1] - q[1] * u[0]
            if (sp > 0) != (sq > 0):
                at = p + (q - p) * sp / (sp - sq)
                far = max(far, float(at @ u))
    return far


def refused(what, *args, **kw):
    try:
        E.build(*args, **kw)
    except PlanGap as e:
        assert what in str(e), (what, str(e))
        return
    raise AssertionError(f"not refused: {args} ({what})")


def test_refusals_say_what_to_change():
    refused("1.5 to 3.5", 1.0, 17.3)
    refused("1.5 to 3.5", 4.5, 17.3)
    refused("14 to 22", 2.0, 30.0)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
