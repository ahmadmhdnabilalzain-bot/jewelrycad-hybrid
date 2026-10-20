"""Hollowing / construction probe for figurative rings (low-memory).
usage: hollow.py <file.stl> <out_dir> [label]
Writes <label>_hollow.json and <label>_sections.png:
 - shells with signed volume (negative = inner void shell => hollowed)
 - finger hole (axis, inscribed diameter)
 - sections perpendicular to finger axis at 5 offsets + 1 plane through the top containing the axis;
   per section: material area, number/area of enclosed voids (interiors other than finger hole)
 - ray wall thickness percentiles (1500 samples)
"""
import gc
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import polylabel

src, out = sys.argv[1], Path(sys.argv[2])
label = sys.argv[3] if len(sys.argv) > 3 else Path(src).stem
m = trimesh.load(src, force='mesh')
raw_ext = m.extents.copy()
if m.extents.max() < 5:
    m.apply_scale(10 if m.extents.max() > 0.5 else 1000)
res = dict(file=src, raw_extents=raw_ext.round(4).tolist(), extents_mm=m.extents.round(3).tolist(), triangles=len(m.faces),
           watertight=bool(m.is_watertight), volume_mm3=round(float(m.volume), 2) if m.is_watertight else None)

# shells
shells = []
for c in m.split(only_watertight=False):
    v = float(c.volume) if c.is_watertight else None
    shells.append(dict(faces=len(c.faces), wt=bool(c.is_watertight), signed_vol=None if v is None else round(v, 3),
                       ext=c.extents.round(2).tolist()))
shells.sort(key=lambda s: -s['faces'])
res['n_shells'] = len(shells)
res['shells_top'] = shells[:12]
res['neg_volume_shells'] = [s for s in shells if s['signed_vol'] is not None and s['signed_vol'] < -0.01][:10]
res['open_shells'] = sum(not s['wt'] for s in shells)
res['tiny_shells_lt0.3mm'] = sum(max(s['ext']) < 0.3 for s in shells)

# finger hole
best = None
ctr = m.bounds.mean(0)
for ax in range(3):
    sec = m.section(plane_origin=ctr, plane_normal=np.eye(3)[ax])
    if sec is None:
        continue
    p2, T = sec.to_2D()
    for poly in p2.polygons_full:
        for h in poly.interiors:
            hp = Polygon(h)
            if not hp.is_valid:
                hp = hp.buffer(0)
            d = 2 * math.sqrt(hp.area / math.pi)
            if 12 <= d <= 27 and (best is None or hp.area > best[2].area):
                best = (ax, T, hp)
if best is None:  # fallback for open/split shells: hole = convex hull minus material, on the plane with largest such hole
    from shapely.ops import unary_union
    for ax in range(3):
        sec = m.section(plane_origin=ctr, plane_normal=np.eye(3)[ax])
        if sec is None:
            continue
        p2, T = sec.to_2D()
        mat = unary_union([p.buffer(0) for p in p2.polygons_full])
        gaps = mat.convex_hull.difference(mat.buffer(0.3))
        for g in getattr(gaps, 'geoms', [gaps]):
            d = 2 * math.sqrt(g.area / math.pi)
            if 12 <= d <= 30 and g.area > 0.6 * Polygon(g.exterior).convex_hull.area and (best is None or g.area > best[2].area):
                best = (ax, T, Polygon(g.exterior))
    if best:
        res['ring_note'] = 'finger hole from convex-hull gap (split/open shells)'
sections = []
if best:
    ax, T, hp = best
    pl = polylabel(hp, tolerance=0.01)
    r_in = hp.exterior.distance(pl)
    c3 = trimesh.transform_points([[pl.x, pl.y, 0]], T)[0]
    res['ring'] = dict(axis=int(ax), inscribed_d=round(2 * r_in, 2), area_eq_d=round(2 * math.sqrt(hp.area / math.pi), 2),
                       us_size=round((2 * r_in - 11.63) / 0.8128, 1), centre=c3.round(2).tolist())
    lo, hi = m.bounds[0][ax], m.bounds[1][ax]
    n = np.eye(3)[ax]
    # top direction: farthest vertex from axis
    rel = m.vertices - c3
    rel -= np.outer(rel @ n, n)
    far = rel[np.argmax(np.linalg.norm(rel, axis=1))]
    top = far / np.linalg.norm(far)
    res['ring']['head_height_above_axis_mm'] = round(float(np.linalg.norm(far)), 2)
    res['ring']['shank_bottom_thickness_mm'] = None
    planes = [(c3 + n * (lo + f * (hi - lo) - c3[ax]), n, f'perp@{f:.2f}') for f in (0.2, 0.35, 0.5, 0.65, 0.8)]
    side = np.cross(n, top)
    planes.append((c3, side, 'axial-through-top'))
    planes.append((c3 + top * 0.0, top, 'perp-to-top@centre'))
else:
    res['ring'] = None
    n = np.eye(3)[int(np.argmin(m.extents))]
    planes = [(ctr + np.eye(3)[a] * 0, np.eye(3)[a], f'mid-axis{a}') for a in range(3)]

fig, axs = plt.subplots(1, len(planes), figsize=(4 * len(planes), 4.4))
for (o, nn, name), a in zip(planes, np.atleast_1d(axs)):
    sec = m.section(plane_origin=o, plane_normal=nn)
    row = dict(name=name)
    if sec is not None:
        p2, _ = sec.to_2D()
        polys = p2.polygons_full
        mat = sum(p.area for p in polys)
        voids = []
        for p in polys:
            for h in p.interiors:
                hp2 = Polygon(h)
                if best and hp2.area > 0.5 * best[2].area:
                    continue  # finger hole
                voids.append(round(hp2.area, 3))
        # max inscribed circle in largest polygon (proxy for max solid thickness)
        big = max(polys, key=lambda p: p.area) if polys else None
        mic = None
        if big is not None and big.is_valid:
            pp = polylabel(big, tolerance=0.02)
            mic = round(2 * big.exterior.distance(pp) if not big.interiors else 2 * min([big.exterior.distance(pp)] + [Polygon(i).exterior.distance(pp) for i in big.interiors]), 2)
        row.update(n_polys=len(polys), material_area=round(mat, 2), n_voids=len(voids), void_area=round(sum(voids), 3),
                   largest_voids=sorted(voids)[-5:], max_inscribed_d_largest=mic)
        for p in polys:
            x, y = p.exterior.xy
            a.fill(x, y, color='goldenrod', lw=0)
            for h in p.interiors:
                x, y = zip(*h.coords)
                a.fill(x, y, color='white', lw=0)
                a.plot(x, y, 'r-', lw=0.4)
        for d in p2.discrete:
            a.plot(d[:, 0], d[:, 1], 'k-', lw=0.3)
        a.set_aspect('equal')
    a.set_title(f"{name}\nvoids={row.get('n_voids')}", fontsize=8)
    sections.append(row)
res['sections'] = sections
fig.suptitle(f'{label} sections (red = interior boundaries)')
fig.tight_layout()
fig.savefig(out / f'{label}_sections.png', dpi=90)
plt.close(fig)
gc.collect()

# ray thickness (only meaningful if watertight-ish)
try:
    pts, fi = trimesh.sample.sample_surface(m, 1500, seed=0)
    nr = m.face_normals[fi]
    th = np.full(len(pts), np.nan)
    for i in range(0, len(pts), 250):
        o = pts[i:i + 250] - nr[i:i + 250] * 1e-3
        loc, ri, _ = m.ray.intersects_location(o, -nr[i:i + 250], multiple_hits=False)
        th[i + ri] = np.linalg.norm(loc - o[ri], axis=1)
    t = th[~np.isnan(th)]
    res['thickness'] = dict(n=int(len(t)), p5=round(float(np.percentile(t, 5)), 3), p10=round(float(np.percentile(t, 10)), 3),
                            p50=round(float(np.percentile(t, 50)), 3), p90=round(float(np.percentile(t, 90)), 3),
                            p99=round(float(np.percentile(t, 99)), 3), frac_lt_0p4=round(float((t < 0.4).mean()), 3),
                            frac_lt_0p6=round(float((t < 0.6).mean()), 3), frac_gt_2=round(float((t > 2).mean()), 3))
except Exception as e:  # noqa
    res['thickness'] = dict(error=repr(e))
json.dump(res, open(out / f'{label}_hollow.json', 'w'), indent=1)
print(json.dumps({k: res[k] for k in ('extents_mm', 'triangles', 'watertight', 'volume_mm3', 'n_shells', 'open_shells', 'ring', 'thickness')}))
print('neg shells', res['neg_volume_shells'])
for s in sections:
    print(s)
