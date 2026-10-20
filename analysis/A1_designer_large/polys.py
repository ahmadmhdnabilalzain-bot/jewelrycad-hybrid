"""List section polygons: centroid, area, eq. diameter, min-rect width x length, holes (with their eq. diameters).
usage: uv run python polys.py <file.stl> <axis> <offset> [umin,umax,vmin,vmax window] [--png out.png]
"""
import sys
import numpy as np
import trimesh
from shapely.geometry import box
from sect import section_poly, AX


def main(stl, axis, off, win=None, png=None):
    m = trimesh.load(stl, force='mesh')
    P, keep = section_poly(m, AX[axis], float(off))
    geoms = list(getattr(P, 'geoms', [P]))
    if win:
        W = box(*[float(x) for x in win.split(',')][::2], *[float(x) for x in win.split(',')][1::2])
        geoms = [g for g in geoms if g.intersects(W)]
    print(f'{len(geoms)} polygons; 2D axes = {"xyz"[keep[0]]},{"xyz"[keep[1]]}')
    rows = []
    for g in geoms:
        r = g.minimum_rotated_rectangle; xy = np.asarray(r.exterior.coords)
        e = sorted([np.linalg.norm(xy[1] - xy[0]), np.linalg.norm(xy[2] - xy[1])])
        holes = [round(2 * np.sqrt(trimesh.path.polygons.Polygon(h).area / np.pi), 3) for h in g.interiors]
        rows.append((g.centroid.x, g.centroid.y, g.area, 2 * np.sqrt(g.area / np.pi), e[0], e[1], holes))
    for c in sorted(rows, key=lambda r: (round(r[1], 0), r[0])):
        print(f'  c=({c[0]:7.2f},{c[1]:7.2f}) A={c[2]:7.3f} deq={c[3]:6.3f} rect {c[4]:6.3f} x {c[5]:6.3f} holes {c[6]}')
    if png:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(10, 10))
        for g in geoms:
            ax.fill(*g.exterior.xy, color='goldenrod')
            for h in g.interiors:
                ax.fill(*h.xy, color='white')
        ax.set_aspect('equal'); ax.grid(alpha=.3); ax.set_title(f'{stl} {axis}={off}', fontsize=8)
        if win:
            w = [float(x) for x in win.split(',')]; ax.set_xlim(w[0], w[1]); ax.set_ylim(w[2], w[3])
        fig.savefig(png, dpi=90); plt.close(fig)


if __name__ == '__main__':
    a = sys.argv[1:]; png = None
    if '--png' in a:
        i = a.index('--png'); png = a[i + 1]; a = a[:i] + a[i + 2:]
    main(*a, png=png)
