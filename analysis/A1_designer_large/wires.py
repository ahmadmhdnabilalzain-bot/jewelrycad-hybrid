"""Histogram of small section-polygon widths (min-rect short side) = wire/strand diameters.
usage: uv run python wires.py <file.stl> <axis> <offsets comma>   (only polys with area < 1 mm2)"""
import sys, numpy as np, trimesh
from sect import section_poly, AX
m = trimesh.load(sys.argv[1], force='mesh'); w = []; dq = []
for off in sys.argv[3].split(','):
    P, _ = section_poly(m, AX[sys.argv[2]], float(off))
    for g in getattr(P, 'geoms', [P]):
        if 0.005 < g.area < 1.0:
            xy = np.asarray(g.minimum_rotated_rectangle.exterior.coords)
            e = sorted([np.linalg.norm(xy[1] - xy[0]), np.linalg.norm(xy[2] - xy[1])])
            w.append(e[0]); dq.append(2 * np.sqrt(g.area / np.pi))
w = np.array(w); print(sys.argv[1].split('/')[-1], 'n', len(w), 'short-side pcts p10/25/50/75/90',
      np.round(np.percentile(w, [10, 25, 50, 75, 90]), 3), 'hist', np.histogram(w, bins=[0, .15, .2, .25, .3, .35, .4, .5, .6, .8, 1.2])[0])
