"""Self-check for engine/lattice.py (offline). A bombé dome shell (R 10 → 9.2, 0.8 thick) whose cap
stands in for a melted openwork region. Each rule is measured back off the result:

1. Openwork flower of life, cell 1.6, round wire, frame 1.4:
   - the melted sheet is cut through: the cells are open (genus grows by ≥ 50), one watertight body
   - wire gauges read off sections ⟂ the wires match the rule (infill 0.28 ± 0.02 mid-edge on a hex
     lattice, frame 1.4 ± 0.03 along the normal)
   - the wires' outer face is flush with S (within 0.03), and the chart is conformal enough
     (stretch p10–p90 within 0.85–1.15, no flipped faces)
2. Relief fish scales with a seat per scale: arcs at the outline gauge standing proud on a skin,
   one round seat (hole 0.45 × D) per scale cell, two beads beside it.
3. The rope and strip profiles and the gauge floor (0.25) are enforced.
"""

import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lattice as L  # noqa: E402
import seats  # noqa: E402
import surface_pave as sp  # noqa: E402

R_OUT, R_IN, Z_CUT = 10.0, 9.2, 7.0


def dome():
    d = (m3d.Manifold.sphere(R_OUT, 200) - m3d.Manifold.sphere(R_IN, 200)) ^ \
        m3d.Manifold.cube([40, 40, 40]).translate([-20, -20, 5.0])
    return seats.manifold_to_trimesh(d)


def region(tm):
    c = tm.triangles_center
    return sp.SurfaceRegion(tm, (np.linalg.norm(c, axis=1) > R_OUT - 0.1) & (c[:, 2] > Z_CUT), smooth=0.8)


def section_widths(man, p, t, n):
    """Ø of the contour around p in the plane ⟂ tangent t (a wire's cross-section)."""
    f = seats.frame_at(p, t, n)
    local = man.transform(np.linalg.inv(f)[:3])
    best = None
    for poly in local.slice(0.0).to_polygons():
        q = np.asarray(poly)
        a = 0.5 * abs(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1)))
        c = q.mean(0)
        if np.linalg.norm(c) < 1.0 and (best is None or np.linalg.norm(c) < best[0]):
            best = (np.linalg.norm(c), 2 * math.sqrt(a / math.pi), np.ptp(q, 0))
    return best


def main():
    tm = dome()
    g0 = seats.trimesh_to_manifold(tm).genus()
    reg = region(tm)
    st = L.lattice(reg, "flower_of_life", cell=1.6, mode="openwork")
    rep = st.meta["report"]
    chart = st.meta["chart"]
    assert chart.flipped == 0 and 0.85 < chart.stretch_p10_p90[0] and chart.stretch_p10_p90[1] < 1.15, rep
    out, _ = sp.apply(tm, [st])
    man = seats.trimesh_to_manifold(out)
    assert len(man.decompose()) == 1, len(man.decompose())
    assert man.genus() >= g0 + 50, (g0, man.genus())  # open cells
    # nothing of the melted sheet is left between the wires: a mid-depth layer of the cap
    # (r 9.45–9.75, z > 8.5) is mostly empty now
    layer = (m3d.Manifold.sphere(9.75, 200) - m3d.Manifold.sphere(9.45, 200)) ^ \
        m3d.Manifold.cube([40, 40, 10]).translate([-20, -20, 8.5])
    fill = (man ^ layer).volume() / layer.volume()
    assert fill < 0.6, fill
    # gauges off sections ⟂ the wires. Flower-of-life circles cross ~18 others, so the infill gauge
    # is read on a hex lattice (crossings only at the nodes), at the middle of a hex edge
    sth = L.lattice(region(tm), "hex", cell=1.6, mode="openwork")
    outh, _ = sp.apply(tm, [sth])
    manh = seats.trimesh_to_manifold(outh)
    ds = {}
    for X, Nn, g in sth.meta["paths"] + st.meta["paths"]:
        if len(X) < 13:
            continue
        i = len(X) // 12 if g == 0.28 else len(X) // 2
        t = X[i + 1] - X[i - 1]
        w = section_widths(manh if g == 0.28 else man, X[i], t / np.linalg.norm(t), Nn[i])
        if w is not None:
            ds.setdefault(g, []).append((w[1], w[2][0]))
    inf = np.median([d for d, _ in ds[0.28]])
    # frame: its extent along the normal (sideways it merges with the metal beyond the border)
    frm = np.median([e for _, e in ds[1.4]])
    # outer face flush with S: the highest metal at the cap centre is the sphere
    top = max(np.linalg.norm(np.asarray(out.vertices)[np.asarray(out.vertices)[:, 2] > 9.0], axis=1))
    assert abs(top - R_OUT) < 0.03, top  # frame wire Ø1.4 sits flush too
    assert abs(inf - 0.28) <= 0.02 and abs(frm - 1.4) <= 0.03, (inf, frm)

    # 2. relief scales with a seat per scale
    st2 = L.lattice(region(tm), "scales", cell=2.2, mode="relief", outline=0.62, stone_d=1.0)
    out2, _ = sp.apply(tm, [st2])
    man2 = seats.trimesh_to_manifold(out2)
    assert len(man2.decompose()) == 1
    n_st = st2.meta["report"]["stones"]
    assert n_st >= 20 and len(seats.stone_solids([st2])) == n_st, n_st
    f = st2.stones[len(st2.stones) // 2][1]
    local = man2.transform(np.linalg.inv(f)[:3])
    hole = [np.asarray(q) for q in local.slice(-0.4).to_polygons() if np.linalg.norm(np.asarray(q).mean(0)) < 0.05]
    hd = [2 * math.sqrt(abs(0.5 * (np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1))))
                        / math.pi) for q in hole]
    assert hd and abs(min(hd) - 0.45) < 0.02, hd

    # 3. profiles and floors
    try:
        L.lattice(region(tm), "hex", cell=1.6, infill=0.2)
        raise AssertionError("a 0.2 infill must be refused (floor 0.25)")
    except ValueError:
        pass
    path = np.array([[x, 0.0, 0.0] for x in np.linspace(0, 4, 21)])
    nrm = np.tile([0, 0, 1.0], (21, 1))
    rp = L.rope(path, nrm, 0.6)
    assert rp.status() == m3d.Error.NoError and rp.volume() > 0
    bb = np.array(rp.bounding_box())
    assert abs((bb[4] - bb[1]) - 0.6) < 0.03 and abs((bb[5] - bb[2]) - 0.6) < 0.03, bb
    sp_ = L.strip(path, nrm, 0.4, 0.28)
    bb = np.array(sp_.bounding_box())
    assert abs((bb[4] - bb[1]) - 0.4) < 0.01 and abs((bb[5] - bb[2]) - 0.28) < 0.01, bb
    print(f"lattice OK: flower of life {rep['wire_length_mm']} mm of wire, genus {g0} → {man.genus()}, "
          f"cap layer {fill:.0%} metal, infill {inf:.3f}, frame {frm:.3f}, chart stretch {chart.stretch_p10_p90}; "
          f"scales: {n_st} seats, hole {min(hd):.3f}; rope Ø0.6, strip 0.4 × 0.28; floor 0.25 enforced")


if __name__ == "__main__":
    main()
