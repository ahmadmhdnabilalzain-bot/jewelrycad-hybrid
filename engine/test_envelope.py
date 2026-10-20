"""Self-check for engine/envelope.py (offline, synthetic). A ring band carrying a flat, tilted openwork-ish
plate stands in for CB11's AI head (a bombé that came back flat and leaning). Each rule is measured back:

1. The rhombus arithmetic: diamond_cell's (cell, cross_deg) give back the diagonals asked for, and the
   half-ellipse arc of a circle is π r.
2. fit_footprint recovers the plate's footprint (semi-axes within 3 %).
3. lattice_dome ('grid'; 'diamond' and bright-cut bars as one body): one watertight body, open cells (genus ≥ half the
   cells), the apex at the envelope's height, and the reading's "along" on the dome's length (the holes
   seen from above are longer in z than in x when the photo counts fewer along).
4. replace_head: the AI plate is gone (no metal above the base outside the new cap), the dome sits on the
   band in one body, and nothing of the tilted plate's low end is left hanging.
5. choose_height picks the best score, the lower height on a tie.
6. bore_frame recovers a ring turned 14° off every axis (axis within 0.5°, bore radius within 0.05 mm,
   y toward the head, the band's outer radius), and a clipped cap (clip_r) keeps out of the finger.
"""

import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import envelope as E  # noqa: E402
import seats  # noqa: E402

R_BORE, BAND_T, BAND_W = 8.5, 1.4, 4.0
A, C, Y0 = 7.0, 8.5, R_BORE + BAND_T - 0.3


def ai_ring(tilt_deg=10.0):
    """A band (bore 8.5, 1.4 thick, 4 wide along z) with two shoulders rising to the head's rim (CB11's split
    shank meets its dome at the sides) and a flat elliptic plate (7 × 8.5, 1.2 thick) leaning `tilt_deg`
    along z: the AI's flat, tilted head."""
    band = m3d.Manifold.cylinder(BAND_W, R_BORE + BAND_T, R_BORE + BAND_T, 128) - \
        m3d.Manifold.cylinder(BAND_W + 2, R_BORE, R_BORE, 128).translate([0, 0, -1])
    band = band.translate([0, 0, -BAND_W / 2])
    for sx in (-1, 1):
        x0 = A - 1.2 if sx > 0 else -A
        band = band + m3d.Manifold.cube([1.2, Y0 + 0.5 - 5.0, BAND_W]).translate([x0, 5.0, -BAND_W / 2])
    plate = m3d.Manifold.cylinder(1.2, 1.0, 1.0, 128).scale([A, C, 1.0]).rotate([-90, 0, 0])  # in xz, 1.2 up y
    plate = plate.rotate([tilt_deg, 0, 0]).translate([0, Y0 + 0.6, 0])
    return seats.manifold_to_trimesh(band + plate)


def main():
    # 1. arithmetic
    for da, dc in ((2.3, 2.0), (3.0, 1.5), (2.0, 2.0)):
        cell, cross = E.diamond_cell(da, dc)
        th = math.radians(cross / 2)
        s = cell / math.sin(math.radians(cross))
        assert abs(s / math.sin(th) - da) < 1e-9 and abs(s / math.cos(th) - dc) < 1e-9, (da, dc, cell, cross)
    assert abs(E.ellipse_arc(5.0, 5.0) - math.pi * 5.0) < 1e-3
    env0 = E.CapEnvelope(9.0, 11.2, 7.0)
    d_al, d_ac = E.cell_sizes(env0, 12, 12)
    assert abs(d_al * 12 - E.ellipse_arc(11.2, 7.0)) < 1e-9 and d_al > d_ac

    # bright-cut roll: a triangle wave of ±facet_deg, one period per pitch along the bar
    import lattice as L
    xs = np.stack([np.linspace(0, 10, 501), np.zeros(501), np.zeros(501)], 1)
    roll = np.degrees(L.brightcut_roll(xs, 2.5, 30.0))
    assert abs(roll.max() - 30) < 0.5 and abs(roll.min() + 30) < 0.5 and abs(roll[0] - roll[125]) < 1e-9

    # 2. footprint
    ai = ai_ring()
    env = E.fit_footprint(ai, Y0)
    assert abs(env.a - A) / A < 0.03 and abs(env.c - C) / C < 0.03, env
    assert abs(env.x0) < 0.1 and abs(env.z0) < 0.2, env

    # 3. the dome: fewer holes along than across → holes longer along z, for both nets
    cap = E.CapEnvelope(A, C, 4.5)
    dg, rg = E.lattice_dome(cap, along=6, across=9, pattern="diamond", segs=96)
    assert rg["cross_deg"] < 90 and len(seats.trimesh_to_manifold(dg).decompose()) == 1, rg
    dome, rep = E.lattice_dome(cap, along=6, across=9, segs=96)
    db, _ = E.lattice_dome(cap, along=6, across=9, profile="brightcut", segs=96)
    assert db.is_watertight and len(seats.trimesh_to_manifold(db).decompose()) == 1
    man = seats.trimesh_to_manifold(dome)
    assert dome.is_watertight and len(man.decompose()) == 1, (dome.is_watertight, len(man.decompose()))
    assert man.genus() >= 0.5 * 6 * 9 / 2, man.genus()  # the cells are open
    top = dome.vertices[:, 1].max()
    assert abs(top - cap.h) < 0.12, top  # the bars' outer faces are flush with the cap
    assert rep["pattern"] == "grid" and rep["chart_flipped_faces"] == 0, rep
    # the openings seen from above near the apex: a top-down occupancy grid of the upper cap, holes' extents
    pts = np.asarray(dome.sample(400_000))
    up = pts[pts[:, 1] > 0.6 * cap.h]
    px = 0.05
    ij = np.floor((up[:, [0, 2]] - up[:, [0, 2]].min(0)) / px).astype(int)
    occ = np.zeros(ij.max(0) + 1, bool)
    occ[ij[:, 0], ij[:, 1]] = True
    from scipy import ndimage
    occ = ndimage.binary_closing(occ, iterations=2)
    lab, n = ndimage.label(~occ)
    ext = [(np.ptp(np.nonzero(lab == k)[0]), np.ptp(np.nonzero(lab == k)[1])) for k in range(1, n + 1)
           if 40 < (lab == k).sum() < 5000]
    assert len(ext) >= 4, len(ext)
    ratio = np.median([z / max(x, 1) for x, z in ext])
    assert ratio > 1.15, ratio  # cells longer along z (6 along vs 9 across → ≈ 1.4 near the apex)

    # 4. replace the AI head
    cap = E.CapEnvelope(A, C, 4.5, y0=Y0)
    ring, frep = E.replace_head(ai, dome, cap)
    rman = seats.trimesh_to_manifold(ring)
    assert ring.is_watertight and frep["bodies"] == 1, frep
    v = ring.vertices
    assert abs(v[:, 1].max() - (Y0 + cap.h)) < 0.15, v[:, 1].max()
    # no AI plate left outside the cap: every vertex above the base lies inside the (slightly grown) ellipsoid
    hi = v[v[:, 1] > Y0 + 0.2]
    e = (hi[:, 0] / A) ** 2 + ((hi[:, 1] - Y0) / cap.h) ** 2 + (hi[:, 2] / C) ** 2
    assert e.max() < 1.08, e.max()
    # the tilted plate's low end (Y0 − 1.5 … Y0 − 0.3 at the far end of z) is gone outside the band; the
    # rim wire reaches Y0 − 0.45 (its 1.2 Ø centred on the cap border), so the window stops at Y0 − 0.55
    low = v[(v[:, 1] > Y0 - 1.2) & (v[:, 1] < Y0 - 0.55) & (np.abs(v[:, 2]) > BAND_W / 2 + 0.6)]
    assert len(low) == 0, len(low)
    assert rman.volume() < seats.trimesh_to_manifold(ai).volume() + seats.trimesh_to_manifold(dome).volume()

    # 5. choose_height
    h, rows = E.choose_height(lambda h: {5.0: 0.70, 6.0: 0.74, 7.0: 0.74, 8.0: 0.71}[h], [5.0, 6.0, 7.0, 8.0])
    assert h == 6.0 and len(rows) == 4, (h, rows)
    # 6. the bore frame of a turned ring, and the finger clip
    import trimesh
    turned = ai.copy()
    rot = trimesh.transformations.euler_matrix(*np.radians([14.0, -14.0, 14.0]))
    rot[:3, 3] = [3.0, -2.0, 1.0]
    turned.apply_transform(rot)
    T, info = E.bore_frame(turned)
    ax_true = rot[:3, :3] @ [0, 0, 1.0]
    off = math.degrees(math.acos(min(1.0, abs(float(np.dot(info["axis"], ax_true))))))
    assert off < 0.5 and abs(info["bore_radius_mm"] - R_BORE) < 0.05, (off, info)
    assert abs(info["band_outer_mm"] - (R_BORE + BAND_T)) < 0.1, info
    back = turned.copy()
    back.apply_transform(T)
    assert back.vertices[:, 1].max() > Y0 + 0.5 and abs(back.vertices[:, 1].min() + R_BORE + BAND_T) < 0.1
    clip = E.CapEnvelope(A, C, 4.5, y0=Y0 - 1.5, clip_r=R_BORE + BAND_T + 0.05)
    dc, _ = E.lattice_dome(clip, along=6, across=9, segs=96)
    w = dc.vertices + [0, clip.y0, 0]
    # the cap's ends ride over the finger: the rim wire (Ø1.2, offset along the cap normal) may sink into
    # the band's outer cylinder, never into the bore
    assert np.hypot(w[:, 0], w[:, 1]).min() > R_BORE + 0.3, np.hypot(w[:, 0], w[:, 1]).min()
    assert len(seats.trimesh_to_manifold(dc).decompose()) == 1

    print("test_envelope OK", {"bore_axis_off_deg": round(off, 3), "bore_radius": info["bore_radius_mm"]},
          {"genus": man.genus(), "cell_ratio": round(float(ratio), 2),
                               "fuse": frep, "dome": rep["cell_mm"], "diamond_cross_deg": rg["cross_deg"]})


if __name__ == "__main__":
    main()
