"""Robust ring sizing + profile + section plots.
usage: uv run python ring_sections.py <file.stl> <out_dir> [scale]
Finger hole = MIC of (convex hull of axial projection) minus projection -> works for open shanks and
rings whose head overhangs the hole. Writes <stem>_ring.json and <stem>_sections.png.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
from shapely import maximum_inscribed_circle
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union


def load(p, scale=None):
    m = trimesh.load(p, force='mesh')
    if scale:
        m.apply_scale(scale)
    elif m.extents.max() < 8:
        m.apply_scale(10)
    return m


def free_region(m, ax):
    others = [i for i in range(3) if i != ax]
    tri = m.triangles[:, :, others]
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    a = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    proj = unary_union([Polygon(t) for t, ar in zip(tri, a) if ar > 1e-9]).buffer(0.002)
    free = proj.convex_hull.difference(proj)
    parts = list(getattr(free, 'geoms', [free]))
    big = max(parts, key=lambda g: g.area) if parts else None
    return big, others


def angdiff(a, b):
    return np.abs((a - b + math.pi) % (2 * math.pi) - math.pi)


def analyse(m):
    best = None
    # ponytail: tries the 3 world axes only; a ring tilted off-axis would need PCA alignment first
    for ax in range(3):
        hole, others = free_region(m, ax)
        if hole is None or hole.is_empty:
            continue
        mic = maximum_inscribed_circle(hole, tolerance=0.002)
        d = 2 * mic.length
        if 12 <= d <= 27 and (best is None or d > best[0]):
            best = (d, ax, others, np.array(mic.coords[0]))
    if best is None:
        return None
    d, ax, others, c = best
    V = m.vertices
    P = V[:, others] - c
    A = V[:, ax]
    rad, ang = np.hypot(P[:, 0], P[:, 1]), np.arctan2(P[:, 1], P[:, 0])
    top = rad > np.percentile(rad, 97)  # head = mean direction of the outermost 3% of vertices
    head_ang = math.atan2(np.sin(ang[top]).mean(), np.cos(ang[top]).mean())
    bot = head_ang + math.pi
    r_in = d / 2
    prof = {}
    for deg in range(0, 360, 15):
        w = angdiff(ang, bot + math.radians(deg)) < math.radians(2.5)
        if w.sum() < 3:
            prof[deg] = None
            continue
        prof[deg] = dict(inner_r=round(float(rad[w].min()), 3), outer_r=round(float(rad[w].max()), 3),
                         radial_extent=round(float(rad[w].max() - rad[w].min()), 3),
                         width=round(float(A[w].max() - A[w].min()), 3))
    origin = np.zeros(3)
    origin[others[0]], origin[others[1]] = c
    dh = angdiff(ang, head_ang) < math.radians(5)
    origin[ax] = (A[dh].min() + A[dh].max()) / 2 if dh.any() else (A.min() + A.max()) / 2
    nrm = np.zeros(3)
    nrm[ax] = 1
    sec = m.section(plane_origin=origin, plane_normal=nrm)
    segs = {}
    if sec is not None:
        polys = [Polygon(e[:, others] - c).buffer(0) for e in sec.discrete if len(e) > 3]
        region = None
        for pg in sorted(polys, key=lambda g: -g.area):
            region = pg if region is None else region.symmetric_difference(pg)
        for deg in (0, 45, 90, 135, 180, 225, 270, 315):
            a = bot + math.radians(deg)
            inter = LineString([(0, 0), (40 * math.cos(a), 40 * math.sin(a))]).intersection(region)
            gs = sorted((g for g in getattr(inter, 'geoms', [inter]) if g.length > 0),
                        key=lambda g: Point(0, 0).distance(g))
            segs[deg] = [(round(Point(0, 0).distance(g), 3), round(Point(0, 0).distance(g) + g.length, 3)) for g in gs]
    wb = (angdiff(ang, bot) < math.radians(3)) & (rad < r_in + 0.6)
    cf = None
    if wb.sum() > 20:
        b = np.linspace(A[wb].min(), A[wb].max(), 9)
        k = np.digitize(A[wb], b)
        cf = [round(float(rad[wb][k == i].min()), 3) for i in range(1, 9) if (k == i).any()]
    res = dict(axis='xyz'[ax], inner_diameter_mm=round(d, 3), us_size=round((d - 11.63) / 0.8128, 2),
               hole_center=c.round(3).tolist(), head_angle_deg=round(math.degrees(head_ang), 1),
               head_top_above_finger_mm=round(float(rad.max() - r_in), 3),
               profile_deg_from_bottom=prof, slice_axial_pos=round(float(origin[ax]), 3),
               slice_ray_segments_radial=segs, comfort_inner_r_across_width=cf,
               comfort_dome_mm=None if not cf else round(max(cf[0], cf[-1]) - min(cf), 3))
    return res, (ax, others, c, head_ang, float(origin[ax]))


def plot(m, geo, path, title):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    ax, others, c, head_ang, apos = geo
    hd = np.zeros(3)
    hd[others[0]], hd[others[1]] = math.cos(head_ang), math.sin(head_ang)
    axv = np.zeros(3)
    axv[ax] = 1
    o = np.zeros(3)
    o[others[0]], o[others[1]] = c
    o[ax] = apos
    side = np.cross(axv, hd)
    V = m.vertices
    rmax = float(((V - o) @ hd).max())
    fig, axs = plt.subplots(1, 3, figsize=(20, 7))
    sec = m.section(plane_origin=o, plane_normal=axv)
    if sec is not None:
        for e in sec.discrete:
            q = e - o
            axs[0].plot(q @ side, q @ hd, lw=0.6, color='k')
    axs[0].add_patch(plt.Circle((0, 0), 0.5 * 0, fill=False))
    axs[0].set_title('ring plane through head centre (y = toward head)', fontsize=8)
    sec = m.section(plane_origin=o, plane_normal=side)
    for a in axs[1:]:
        if sec is not None:
            for e in sec.discrete:
                q = e - o
                a.plot(q @ axv, q @ hd, lw=0.7, color='k')
    axs[1].set_title('cut plane(finger axis, head dir) through hole centre: x=finger axis, y=radial', fontsize=8)
    axs[2].set_ylim(rmax - 9, rmax + 0.5)
    axs[2].set_title('zoom of head in that cut (y = distance from finger centre, mm)', fontsize=8)
    for a in axs:
        a.set_aspect('equal', adjustable='datalim')
        a.minorticks_on()
        a.grid(True, which='major', lw=0.4)
        a.grid(True, which='minor', lw=0.15)
    fig.suptitle(title, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


if __name__ == '__main__':
    p, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    m = load(p, float(sys.argv[3]) if len(sys.argv) > 3 else None)
    r = analyse(m)
    if r is None:
        print('no finger hole found')
        sys.exit()
    res, geo = r
    (out / f'{p.stem}_ring.json').write_text(json.dumps(res, indent=1))
    plot(m, geo, out / f'{p.stem}_sections.png', p.stem)
    print(json.dumps({k: v for k, v in res.items() if k != 'profile_deg_from_bottom'}))
    pr = res['profile_deg_from_bottom']
    print('radial_extent', {k: (v or {}).get('radial_extent') for k, v in pr.items()})
    print('inner_r', {k: (v or {}).get('inner_r') for k, v in pr.items()})
    print('width', {k: (v or {}).get('width') for k, v in pr.items()})
