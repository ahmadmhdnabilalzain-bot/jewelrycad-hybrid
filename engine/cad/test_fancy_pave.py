"""Self-check for engine/cad/fancy_pave.py: square-cut stones paved in a grid on a band, a shared claw at every corner.

- rows x columns of stones stand on the band, none touching its neighbour
- beads 0.45 mm at most up to 2 mm stones, 0.6 at 3 mm, all inside the band, which keeps a raised edge on both sides
- on the exported STL every stone is held and the ring casts (setting_proof), princess, radiant, asscher and emerald
- a cut, a size, a row count or an arc outside the range is refused with what to change
Run: cd engine && PYTHONPATH=. python -P cad/test_fancy_pave.py"""
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

import seats
from cad import fancy_pave as FP, quality as Q, setting_proof as SP
from cad.types import PlanGap

warnings.filterwarnings("ignore")

CASES = [("princess", 1.3, 1.3, 2, 100.0), ("princess", 2.0, 2.0, 3, 160.0), ("princess", 3.0, 3.0, 2, 200.0),
         ("asscher", 2.0, 2.0, 2, 120.0), ("radiant", 2.4, 2.0, 1, 120.0), ("emerald", 3.0, 2.2, 2, 120.0)]


def test_grid_holds_and_casts_on_the_exported_ring():
    for shape, L, W, rows, arc in CASES:
        ring = FP.build(shape, L, W, 17.3, rows=rows, arc_deg=arc)
        pos = np.array([s.position for s in ring.stones()])
        assert len(pos) == rows * ring.meta["columns"] and ring.meta["columns"] >= 3, (shape, len(pos), ring.meta)
        near = min(np.linalg.norm(p - q) for i, p in enumerate(pos) for q in pos[i + 1:])
        assert near >= min(L, W) + 0.1, (shape, L, W, near)
        problems = SP.problems(ring)
        assert not problems, (shape, L, W, rows, arc, problems[:4])


def test_the_edge_is_a_rail_and_not_a_knife():
    """bench_setting pave.border: 0.45 mm at least. Read just under the rail's top, which it must still be wide at."""
    for shape, L, W, rows, arc in CASES:
        ring = FP.build(shape, L, W, 17.3, rows=rows, arc_deg=arc)
        band = ring.parts[0].shape
        half = np.abs(band.to_mesh().vert_properties[:, :3][:, 1]).max()
        floor, top = top_at(band, 0.0), top_at(band, half - 0.1)
        assert top_at(band, half - 0.26) >= top - 0.01 > floor + 0.05, (shape, "no flat top on the rail")


def top_at(shape, y: float) -> float:
    """The band's outer radius at the top of the ring, `y` along the finger."""
    top = []
    for loop in shape.rotate((0, -90, 0)).slice(0.0).to_polygons():  # (radius, finger axis), the radius as -x
        for p, q in zip(loop, np.roll(loop, -1, axis=0)):
            if (p[1] > y) != (q[1] > y):
                top.append(-(p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1])))
    return max(top)


def test_small_beads_on_the_metal_between_two_edges():
    for shape, L, W, rows, arc in CASES:
        ring = FP.build(shape, L, W, 17.3, rows=rows, arc_deg=arc)
        side = max(L, W)
        assert ring.meta["bead_d"] <= (0.45 if side <= 2.0 else 0.45 + 0.15 * (side - 2.0)) + 1e-6, (shape, side, ring.meta)
        band, beads = (p.shape.to_mesh().vert_properties[:, :3] for p in ring.parts)
        half = np.abs(band[:, 1]).max()
        assert np.abs(beads[:, 1]).max() <= half - FP.EDGE_MM + 1e-3, (shape, "a bead hangs over the edge")
        edge = top_at(ring.parts[0].shape, half - 0.06) - top_at(ring.parts[0].shape, 0.0)
        assert edge >= 0.08, (shape, "no raised edge along the sides", round(float(edge), 3))
        mesh, stones = SP._exported(ring)
        rows_ = Q.stone_checks(seats.trimesh_to_manifold(mesh), stones, expected=len(stones))["rows"]
        worst = max(max(r["max_gap_deg"], r["hold_gap_deg"]) for r in rows_)
        assert worst <= 150.0, (shape, "open arc", worst)
        print("  ", shape, side, "rows", rows, "bead", ring.meta["bead_d"], "open arc", worst)


def refused(what, *args, **kw):
    try:
        FP.build(*args, **kw)
    except PlanGap as e:
        assert what in str(e), (what, str(e))
        return
    raise AssertionError(f"not refused: {args} {kw} ({what})")


def test_refusals_say_what_to_change():
    refused("princess, radiant", "pear", 3.0, 2.0, 17.3)
    refused("1.3 to 3", "princess", 1.0, 1.0, 17.3)
    refused("1.3 to 3", "princess", 4.0, 4.0, 17.3)
    refused("1 to 4 rows", "princess", 2.0, 2.0, 17.3, rows=6)
    refused("30 to 200", "princess", 2.0, 2.0, 17.3, arc_deg=360.0)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
