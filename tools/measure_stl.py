"""Measure a jewelry STL and render views.

usage: python tools/measure_stl.py <file.stl> <out_dir> [--no-thickness]
writes <out_dir>/<stem>.json and <stem>_views.png
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import LineString, Point

DENSITY = {'gold_24k': 19.32, 'gold_18k_yellow': 15.5, 'gold_14k_yellow': 13.1,
           'gold_10k': 11.5, 'silver_925': 10.36, 'platinum_950': 20.7}  # g/cm3


def diam_to_sizes(d):
    return {'inner_diameter_mm': round(d, 2), 'us': round((d - 11.63) / 0.8128, 2),
            'eu_circumference_mm': round(math.pi * d, 1)}


def components(mesh):
    out = []
    for c in mesh.split(only_watertight=False):
        ext = c.extents
        hull_v = c.convex_hull.volume if len(c.vertices) >= 4 else 0
        vol = abs(c.volume) if c.is_watertight else None
        conv = (vol / hull_v) if vol and hull_v else None
        # gems: small, closed, convex, few facets
        stone = bool(c.is_watertight and conv and conv > 0.97 and len(c.faces) < 3000 and 0.8 <= ext.max() < 20)
        out.append({'faces': len(c.faces), 'watertight': bool(c.is_watertight),
                    'volume_mm3': None if vol is None else round(vol, 3),
                    'extents_mm': [round(float(e), 3) for e in ext],
                    'convexity': None if conv is None else round(conv, 3),
                    'genus': (int((2 - c.euler_number) // 2) if c.is_watertight else None),
                    'stone_like': stone, '_mesh': c})
    return out


def ring_analysis(mesh):
    """Find a finger hole along x/y/z; return sizing + shank profile, else None."""
    best = None
    for ax in range(3):
        sec = mesh.section(plane_origin=mesh.bounds.mean(0), plane_normal=np.eye(3)[ax])
        if sec is None:
            continue
        p2, T = sec.to_2D()
        for poly in p2.polygons_full:
            for hole in poly.interiors:
                hp = trimesh.path.polygons.Polygon(hole)
                d_eq = 2 * math.sqrt(hp.area / math.pi)
                if 12 <= d_eq <= 27 and (best is None or hp.area > best[3].area):
                    best = (ax, poly, T, hp)
    if best is None:
        return None
    ax, poly, T, hp = best
    c2 = np.array(hp.centroid.coords[0])
    r_hole = np.linalg.norm(np.array(hp.exterior.coords) - c2, axis=1)
    center3 = trimesh.transform_points([[c2[0], c2[1], 0]], T)[0]
    axis, u, v = np.eye(3)[ax], T[:3, 0], T[:3, 1]
    rel = mesh.vertices - center3
    pu, pv, pa = rel @ u, rel @ v, rel @ axis
    rad, ang = np.hypot(pu, pv), np.arctan2(pv, pu)
    far = np.argmax(rad)  # head = farthest material; bottom (6 o'clock) opposite
    bottom_ang = ang[far] + math.pi
    prof = {}
    for deg in range(0, 360, 15):
        a = bottom_ang + math.radians(deg)
        ray = LineString([tuple(c2), (c2[0] + 60 * math.cos(a), c2[1] + 60 * math.sin(a))])
        inter = ray.intersection(poly)
        segs = sorted((g for g in getattr(inter, 'geoms', [inter]) if g.length > 0),
                      key=lambda g: Point(c2).distance(g))
        prof[deg] = None if not segs else {'inner_r': round(Point(c2).distance(segs[0]), 3),
                                           'thickness': round(segs[0].length, 3)}
    from shapely import maximum_inscribed_circle  # ring-gauge size = largest circle that fits
    mic = maximum_inscribed_circle(hp, tolerance=0.005)
    res = {'axis': 'xyz'[ax], **diam_to_sizes(2 * mic.length),
           'hole_diameter_min_mm': round(2 * float(np.min(r_hole)), 2),
           'hole_diameter_median_mm': round(2 * float(np.median(r_hole)), 2),
           'hole_roundness_max_minus_min_mm': round(2 * float(r_hole.max() - r_hole.min()), 3),
           'head_height_above_hole_mm': round(float(rad[far] - np.min(r_hole)), 2),
           'mid_section_profile_deg_from_bottom': prof}
    bot = prof[0]
    if bot:
        r_in, t = bot['inner_r'], bot['thickness']
        res['bottom_thickness_mm'] = t
        dang = np.abs((ang - bottom_ang + math.pi) % (2 * math.pi) - math.pi)
        m = (dang < math.radians(4)) & (rad > r_in - 0.5) & (rad < r_in + t + 0.5)
        if m.sum() > 10:
            res['bottom_band_width_mm'] = round(float(pa[m].max() - pa[m].min()), 3)
            inner = m & (rad < r_in + 0.4 * t)  # comfort fit: inner radius across width
            if inner.sum() > 20:
                bins = np.linspace(pa[inner].min(), pa[inner].max(), 9)
                idx = np.digitize(pa[inner], bins)
                w = [float(rad[inner][idx == i].min()) for i in range(1, 9) if (idx == i).any()]
                res['inner_radius_across_width_mm'] = [round(x, 3) for x in w]
                res['comfort_dome_mm'] = round(max(w[0], w[-1]) - min(w), 3)
    return res


def wall_thickness(mesh, n=2500, seed=0):
    """Inward ray thickness at random surface points."""
    pts, fi = trimesh.sample.sample_surface(mesh, n, seed=seed)
    nrm = mesh.face_normals[fi]
    locs, ri, _ = mesh.ray.intersects_location(pts - nrm * 1e-3, -nrm, multiple_hits=False)
    d = np.linalg.norm(locs - pts[ri], axis=1)
    d = d[d > 0.01]
    if not len(d):
        return None
    return {'samples': int(len(d)), **{f'p{q}': round(float(np.percentile(d, q)), 3) for q in (1, 5, 10, 50, 90)},
            'frac_below_0.4mm': round(float((d < 0.4).mean()), 4),
            'frac_below_0.6mm': round(float((d < 0.6).mean()), 4)}


def render(mesh, path):
    import fast_simplification
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    m = mesh
    if len(m.faces) > 60000:
        v, f = fast_simplification.simplify(m.vertices, m.faces, 1 - 60000 / len(m.faces))
        m = trimesh.Trimesh(v, f, process=False)
    L = np.array([0.4, -0.5, 0.75]); L /= np.linalg.norm(L)
    fig = plt.figure(figsize=(16, 4.4))
    for i, (el, az, name) in enumerate([(0, -90, 'front (-Y)'), (0, 0, 'side (+X)'), (90, -90, 'top (+Z)'), (25, -55, 'iso')]):
        ax = fig.add_subplot(1, 4, i + 1, projection='3d')
        e, a = math.radians(el), math.radians(az)
        cam = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
        nn = m.face_normals
        shade = np.clip(0.25 + 0.45 * np.abs(nn @ L) + 0.4 * np.clip(nn @ cam, 0, 1), 0, 1)
        col = np.c_[shade * 0.95, shade * 0.8, shade * 0.45, np.ones_like(shade)]
        ax.add_collection3d(Poly3DCollection(m.vertices[m.faces], facecolors=col, linewidths=0))
        lo, hi = m.bounds; c = (lo + hi) / 2; r = (hi - lo).max() / 2
        ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
        ax.set_box_aspect((1, 1, 1)); ax.view_init(el, az); ax.set_axis_off(); ax.set_title(name, fontsize=9)
    fig.suptitle(f'{Path(path).stem}  extents {np.round(mesh.extents, 2)} mm', fontsize=9)
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)


def measure(stl, out_dir, thickness=True):
    stl, out_dir = Path(stl), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    mesh = trimesh.load(stl, force='mesh')
    scale_note = None
    # ponytail: unit guess from size; a real jewel is 8-400 mm. Tiny mm studs (<8 mm) would be misread as cm.
    if mesh.extents.max() < 0.3:
        mesh.apply_scale(1000); scale_note = 'scaled x1000 (file looked like metres)'
    elif mesh.extents.max() < 8:
        mesh.apply_scale(10); scale_note = 'scaled x10 (file looked like centimetres)'
    elif mesh.extents.max() > 400:
        scale_note = 'WARNING extents > 400 units; check units'
    comps = components(mesh)
    metal = [c for c in comps if not c['stone_like']]
    stones = [c for c in comps if c['stone_like']]
    metal_vol = sum(c['volume_mm3'] or 0 for c in metal)
    metal_mesh = trimesh.util.concatenate([c['_mesh'] for c in metal]) if metal else mesh
    rep = {'file': str(stl), 'triangles': len(mesh.faces), 'scale_note': scale_note,
           'extents_mm': [round(float(e), 3) for e in mesh.extents],
           'whole_watertight': bool(mesh.is_watertight),
           'component_count': len(comps), 'metal_components': len(metal), 'stone_like_components': len(stones),
           'metal_components_all_watertight': all(c['watertight'] for c in metal),
           'metal_volume_mm3_sum_of_closed_shells': round(metal_vol, 2),
           'metal_weight_g': {k: round(metal_vol * d / 1000, 3) for k, d in DENSITY.items()},
           'tiny_debris_shells_under_0.8mm': sum(1 for c in metal if max(c['extents_mm']) < 0.8),
           'stone_sizes_mm_max_extent': sorted(round(max(c['extents_mm']), 2) for c in stones),
           'largest_metal_components': [{k: v for k, v in c.items() if k != '_mesh'}
                                        for c in sorted(metal, key=lambda c: -c['faces'])[:8]]}
    try:
        rep['ring'] = ring_analysis(metal_mesh)
    except Exception as e:  # report, don't hide
        rep['ring'] = {'error': repr(e)}
    if thickness:
        biggest = max(metal, key=lambda c: c['faces'])['_mesh'] if metal else mesh
        try:
            rep['wall_thickness_largest_metal_component'] = wall_thickness(biggest)
        except Exception as e:
            rep['wall_thickness_largest_metal_component'] = {'error': repr(e)}
    render(mesh, out_dir / f'{stl.stem}_views.png')
    (out_dir / f'{stl.stem}.json').write_text(json.dumps(rep, indent=1))
    return rep


if __name__ == '__main__':
    r = measure(sys.argv[1], sys.argv[2], '--no-thickness' not in sys.argv)
    print(json.dumps({k: v for k, v in r.items() if k != 'largest_metal_components'}, indent=1))
