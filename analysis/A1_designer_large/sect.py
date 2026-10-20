"""Planar sections + raster wall-thickness (2 x EDT on the medial ridge).
usage: uv run python sect.py <file.stl> <out_png> <axis x|y|z> <offset1,offset2,...> [res_mm=0.01]
Prints per-section: area, polygon count, hole count, thickness percentiles (p5/p50/p95/max).
Section geometry is concatenated by even-odd fill, which handles overlapping/self-intersecting shells poorly
(overlaps cancel) -> we fill with union of polygons_full instead.
"""
import sys
from pathlib import Path
import numpy as np
import trimesh
from shapely.ops import unary_union
from shapely import affinity
from scipy import ndimage
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path as MPath

AX = {'x': 0, 'y': 1, 'z': 2}


def section_poly(m, ax, off):
    n = np.eye(3)[ax]; o = np.zeros(3); o[ax] = off
    s = m.section(plane_origin=o, plane_normal=n)
    if s is None:
        return None, None
    keep = [i for i in range(3) if i != ax]  # 2D coords = the two remaining world axes
    M = np.zeros((4, 4)); M[0, keep[0]] = M[1, keep[1]] = M[2, ax] = M[3, 3] = 1; M[2, 3] = -off
    s2, T = s.to_2D(to_2D=M)
    polys = s2.polygons_full
    # map back to world-ish coords: use 3D vertices directly for plotting instead
    P = unary_union([p.buffer(0) for p in polys]) if polys else None
    return P, keep


def thickness(P, res):
    minx, miny, maxx, maxy = P.bounds
    W, H = int((maxx - minx) / res) + 3, int((maxy - miny) / res) + 3
    xs = minx - res + (np.arange(W) + 0.5) * res; ys = miny - res + (np.arange(H) + 0.5) * res
    X, Y = np.meshgrid(xs, ys); pts = np.c_[X.ravel(), Y.ravel()]
    mask = np.zeros(len(pts), bool)
    geoms = getattr(P, 'geoms', [P])
    for g in geoms:
        inside = MPath(np.asarray(g.exterior.coords)).contains_points(pts)
        for h in g.interiors:
            inside &= ~MPath(np.asarray(h.coords)).contains_points(pts)
        mask |= inside
    mask = mask.reshape(H, W)
    edt = ndimage.distance_transform_edt(mask) * res
    ridge = (edt == ndimage.maximum_filter(edt, size=3)) & mask & (edt > res)
    t = 2 * edt[ridge]
    return t, mask, edt


def main(stl, out, axis, offs, res=0.01):
    m = trimesh.load(stl, force='mesh'); ax = AX[axis]
    offs = [float(o) for o in offs.split(',')]
    fig, axs = plt.subplots(1, len(offs), figsize=(7 * len(offs), 7), squeeze=False)
    for a, off in zip(axs[0], offs):
        P, info = section_poly(m, ax, off)
        if P is None or P.is_empty:
            print(axis, off, 'empty'); continue
        t, mask, edt = thickness(P, res)
        nh = sum(len(g.interiors) for g in getattr(P, 'geoms', [P]))
        print(f'{axis}={off:+.2f}: area {P.area:.2f} mm2, polys {len(getattr(P, "geoms", [P]))}, holes {nh}, '
              f'thick p5 {np.percentile(t, 5):.3f} p50 {np.percentile(t, 50):.3f} p95 {np.percentile(t, 95):.3f} max {t.max():.3f}  bounds {np.round(P.bounds, 2)}')
        a.imshow(edt, origin='lower', cmap='viridis', extent=[P.bounds[0] - res, P.bounds[0] - res + mask.shape[1] * res,
                                                             P.bounds[1] - res, P.bounds[1] - res + mask.shape[0] * res])
        a.set_title(f'{Path(stl).name} {axis}={off} (world coords of other axes; colour = half-thickness)', fontsize=8); a.set_aspect('equal')
        a.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(out, dpi=90); plt.close(fig)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], *(float(x) for x in sys.argv[5:6]))
