"""Self-check for the crisp raised strokes in engine/surface_detail.py (offline, synthetic, known answer; #76 item 1).

A 16 × 12 signet table whose top is curved (h = 0.015 (x² + z²): a sculpted field, not a plane). On it:
- a soft "H" monogram, 1.0 mm proud, its walls melted over 0.45 mm the way image-to-3D melts a cast bar;
- one crisp bar ("I"), 0.8 mm proud with straight walls, which must be left alone.

The engine must:
1. find exactly the three bars of the H and the I as raised strokes on the curved field (`raised_strokes`);
2. measure the H's walls as soft (> RULES["soft_wall_min"]) and the I's as crisp (`wall_width`);
3. rebuild only the H (`crisp_relief`) into one watertight body: its walls become a step (≤ 0.2 mm run, chamfer
   included), its height stays (± 0.1), the field round it follows the curve (no moat, no pad: ± 0.06 of the
   analytic field), and the I and everything away from the H are untouched (± 0.03).
"""

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seats  # noqa: E402
import surface_detail as SD  # noqa: E402

K = 0.015  # field curvature: y_top = 1.5 + K (x² + z²)
TOP = 1.5


def bar_section(boxes):
    cs = m3d.CrossSection()
    for x0, z0, x1, z1 in boxes:  # extruded along +y below: section (x, -z)
        cs = cs + m3d.CrossSection([np.array([[x0, -z0], [x1, -z0], [x1, -z1], [x0, -z1]], float)], m3d.FillRule.NonZero)
    return cs


def raised(cs, levels):
    """Terraced prisms: [(outward offset, height above the table)], embedded 0.2 below it."""
    out = m3d.Manifold()
    for off, z in levels:
        c = cs.offset(off, m3d.JoinType.Round) if off > 0 else cs
        out = out + m3d.Manifold.extrude(c, z + 0.2).translate([0, 0, TOP - 0.2]).rotate([-90, 0, 0])
    return out


def piece():
    plate = m3d.Manifold.cube([16, 3, 12]).translate([-8, -1.5, -6])
    # H: two posts and a bar, 0.7 wide; soft walls (0.45 mm run from foot to top)
    H = bar_section([(-5.0, -3.0, -4.3, 3.0), (-2.3, -3.0, -1.6, 3.0), (-4.5, -0.35, -2.0, 0.35)])
    soft = [(0.45, 0.12), (0.35, 0.3), (0.25, 0.5), (0.15, 0.7), (0.06, 0.88), (0.0, 1.0)]
    # I: one crisp bar, 0.8 wide, straight walls
    I = bar_section([(3.0, -3.0, 3.8, 3.0)])
    m = (plate + raised(H, soft) + raised(I, [(0.0, 0.8)])).refine_to_length(0.2)
    m = m.warp_batch(lambda X: np.c_[X[:, 0], X[:, 1] + K * (X[:, 0] ** 2 + X[:, 2] ** 2), X[:, 2]])
    t = seats.manifold_to_trimesh(m)
    return trimesh.Trimesh(t.vertices, t.faces, process=True)  # merged, so it reads watertight


def main():
    mesh = piece()
    assert mesh.is_watertight
    face = SD.top_face(mesh, (0.0, 1.0, 0.0), band=3.0)  # the z-buffered top, as CB08 (a sculpted field)
    grid = SD.Grid(face.lo, face.hi, 0.025)
    hm = SD.heightmap(mesh, face, grid)
    valid = face.footprint_mask(grid) & np.isfinite(hm)
    labels, base = SD.raised_strokes(hm, valid, grid.pitch)
    U, V = grid.centres()
    X, _, Z = (face.to3d(U, V)[..., i] for i in range(3))
    n = int(labels.max())
    print("bars", n, [round(float((labels == k).sum() * grid.pitch ** 2), 2) for k in range(1, n + 1)])
    assert n == 2, n  # the H (one connected monogram) and the I
    xs = [float(X[labels == k].mean()) for k in (1, 2)]
    kH, kI = (1, 2) if xs[0] < xs[1] else (2, 1)
    # areas at the half-height edge (0.25 outside the bar): H ≈ 2 posts 6.5 × 1.2 + bar 1.5 × 1.2 ≈ 17 less the
    # corners; I = 6 × 0.8 (a step: its edge is the bar's)
    aH = float((labels == kH).sum() * grid.pitch ** 2)
    aI = float((labels == kI).sum() * grid.pitch ** 2)
    assert 14.0 < aH < 18.0 and 4.4 < aI < 5.4, (aH, aI)

    walls = {w["bar"]: w for w in SD.wall_width(hm, labels, base, grid.pitch)}
    print("walls before", walls)
    assert walls[kH]["wall_mm"] > SD.RULES["soft_wall_min"], walls
    assert walls[kI]["wall_mm"] <= 0.15, walls

    soft = np.where(labels == kH, 1, 0)
    cut, ret, rep = SD.crisp_relief(face, grid, hm, soft, valid)
    print("crisp", rep)
    st, _ = SD.build_detail(mesh, face, [{"kind": "crisp", "cutters": cut, "retainers": ret, "report": rep}],
                            flatten_face=False)
    out = SD.apply(mesh, [st])
    assert out.is_watertight and out.body_count == 1, (out.is_watertight, out.body_count)

    hm2 = SD.heightmap(out, face, grid)
    after = {w["bar"]: w for w in SD.wall_width(hm2, labels, base, grid.pitch)}
    print("walls after", after)
    assert after[kH]["wall_mm"] <= 0.2, after
    assert abs(after[kH]["height_mm"] - walls[kH]["height_mm"]) <= 0.1, (walls, after)
    assert abs(after[kI]["height_mm"] - walls[kI]["height_mm"]) <= 0.03, (walls, after)

    # the field: in the halo round the H it follows the analytic curve; away from the H nothing moved
    field = TOP + K * (X ** 2 + Z ** 2)
    surf = face.to3d(U, V, SD._fill_nan(hm2))[..., 1]
    Hd = ndi.distance_transform_edt(labels != kH) * grid.pitch
    halo = (Hd > 0.1) & (Hd < 0.6) & valid & (labels == 0)
    err = np.abs(surf - field)[halo]
    print("halo field error p50/p95", np.percentile(err, [50, 95]).round(3))
    assert np.percentile(err, 95) <= 0.06, np.percentile(err, 95)
    away = (Hd > 1.0) & valid & ndi.binary_erosion(valid, iterations=8)
    diff = np.abs(SD._fill_nan(hm2) - SD._fill_nan(hm))[away]
    assert np.percentile(diff, 99) <= 0.03, np.percentile(diff, 99)
    print("ok")


if __name__ == "__main__":
    main()
