"""Claims: seat cup OD = stone, through-hole 0.4-0.7 x stone, prong Ø ~0.38 x stone, prong
rise 0.6-1.0, post tube Ø2.0/1.2. Own method: split into shells; classify tall thin shells
as prongs (Ø = 2 x inscribed radius of a mid-height section), cup-like shells by a
mid-height section with an interior ring (OD = 2*sqrt(outer area/pi), bore likewise)."""
import sys, numpy as np, shapely
from alib import OR, read_tris, tmesh

for name in sys.argv[1:]:
    m = tmesh(read_tris(OR + f"1 ({name}).stl"))
    print(f"== {name}")
    rows = []
    for c in m.split(only_watertight=False):
        if len(c.faces) < 40: continue
        e = c.extents
        # local axis = longest principal direction of the shell
        _, vec = np.linalg.eigh(np.cov(c.vertices.T))
        ax = vec[:, -1]
        proj = c.vertices @ ax
        L = np.ptp(proj)
        mid = c.vertices[np.argsort(np.abs(proj - (proj.min() + L / 2)))[0]]
        try:
            s = c.section(plane_origin=c.vertices.mean(0), plane_normal=ax)
            P, _ = s.to_2D()
            pf = P.polygons_full
        except Exception:
            pf = []
        if not pf: continue
        p = max(pf, key=lambda q: q.area)
        od = 2 * np.sqrt(p.exterior.convex_hull.area / np.pi)
        bores = [2 * np.sqrt(shapely.Polygon(h).area / np.pi) for h in p.interiors]
        mic = 2 * shapely.maximum_inscribed_circle(p, 0.002).length
        rows.append((L, od, max(bores) if bores else 0, mic, len(c.faces), c.vertices.mean(0)))
    for L, od, b, mic, nf, cen in sorted(rows, key=lambda r: -r[1]):
        if L > 15: continue  # shank shells
        kind = "cup/tube" if b > 0.2 else ("prong" if L > 2.5 * od else "other")
        print(f"  {kind:8s} len {L:5.2f}  OD {od:5.3f}  bore {b:5.3f}  ratio {b/od if od else 0:4.2f}  inscribedØ {mic:5.3f}  faces {nf}  at {cen.round(2)}")
