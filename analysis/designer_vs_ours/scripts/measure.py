"""The same measurements on a designer STL and on our output.
usage: measure.py STL OUT.json --kind ring|pendant [--scale 10] [--designer STL] [--frame centre_z]
Ring frame (ours and the designer files used here): finger axis Y, head +Z."""
import argparse, gc, json, math, os, sys, time
from pathlib import Path
ROOT = Path('/home/user/jewelrycad-hybrid')
sys.path[:0] = [str(ROOT / 'engine')]
import numpy as np
import trimesh


def wpct(x, w, qs):
    o = np.argsort(x); x, w = x[o], w[o]; c = np.cumsum(w) / w.sum()
    return [float(np.interp(q / 100, c, x)) for q in qs]


def ring_numbers(m):
    """ID from 360 rays in the section y = 0 (A1 ring.py method: rays start 2.5 mm out, median of first hits,
    re-centred), and the band section at the bottom (x = 0 plane: width along Y, thickness along Z)."""
    out = {}
    sec = m.section(plane_origin=[0, 0, 0], plane_normal=[0, 1, 0])
    if sec is None:
        return out
    from shapely.geometry import Polygon, LineString
    rings = [Polygon(d[:, [0, 2]]).buffer(0) for d in sec.discrete if len(d) >= 4]
    U = None  # even-odd: XOR of the loops
    for r in rings:
        U = r if U is None else U.symmetric_difference(r)
    c = np.array([0.0, float(np.median(m.vertices[:, 2]))])
    zs = m.vertices[:, 2]
    c[1] = 0.0 if (zs.min() < -5 and zs.max() > 5) else c[1]
    angs = np.radians(np.arange(0, 360, 1.0))
    for _ in range(4):
        hits = []
        for a in angs:
            d = np.array([math.cos(a), math.sin(a)])
            L = LineString([c + 2.5 * d, c + 25 * d])
            I = L.intersection(U)
            if I.is_empty:
                hits.append(np.nan); continue
            geoms = getattr(I, 'geoms', [I])
            r = min(float(np.linalg.norm(np.asarray(g.coords[0]) - c)) for g in geoms)
            hits.append(r)
        h = np.array(hits)
        ok = ~np.isnan(h)
        med = np.nanmedian(h)
        good = ok & (np.abs(h - med) < 1.0)
        pts = c + h[good, None] * np.c_[np.cos(angs[good]), np.sin(angs[good])]
        # least-squares circle
        A = np.c_[2 * pts, np.ones(len(pts))]; b = (pts ** 2).sum(1)
        sol = np.linalg.lstsq(A, b, rcond=None)[0]
        c = sol[:2]
    out['id_mm'] = round(2 * float(np.nanmedian(h)), 2)
    out['id_rays_ok'] = int(good.sum())
    out['ring_centre_xz'] = np.round(c, 2).tolist()
    # band section at the bottom: plane x = c0, keep material within 3 mm under the inner circle bottom
    sec2 = m.section(plane_origin=[c[0], 0, 0], plane_normal=[1, 0, 0])
    if sec2 is not None:
        V = np.vstack([e for e in sec2.discrete])
        r_in = float(np.nanmedian(h))
        bot = V[V[:, 2] < c[1] - r_in + 0.3]
        if len(bot):
            out['band_bottom_w_mm'] = round(float(np.ptp(bot[:, 1])), 2)
            out['band_bottom_t_mm'] = round(float(c[1] - r_in - bot[:, 2].min()), 2)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('stl'); ap.add_argument('out')
    ap.add_argument('--kind', default='ring'); ap.add_argument('--scale', type=float)
    ap.add_argument('--designer'); ap.add_argument('--skip', default='')
    a = ap.parse_args()
    t0 = time.time()
    res = {'file': Path(a.stl).name, 'file_mb': round(os.path.getsize(a.stl) / 1e6, 1)}
    m = trimesh.load(a.stl, force='mesh', process=False)
    if a.scale:
        m.apply_scale(a.scale)
    res['triangles'] = len(m.faces)
    res['extents_mm'] = np.round(m.extents, 2).tolist()
    mp = m.copy(); mp.merge_vertices(); mp.remove_unreferenced_vertices()
    res['watertight_trimesh'] = bool(mp.is_watertight)
    from trimesh.grouping import group_rows
    E = np.sort(mp.edges, axis=1)
    _, cnt = np.unique(E, axis=0, return_counts=True)
    res['boundary_edges'] = int((cnt == 1).sum()); res['nonmanifold_edges'] = int((cnt > 2).sum())
    res['degenerate_faces'] = int((mp.area_faces < 1e-12).sum())
    el = mp.edges_unique_length
    res['edge_len_mm'] = {k: round(float(np.percentile(el, q)), 4) for k, q in (('p5', 5), ('p50', 50), ('p95', 95))} | {'max': round(float(el.max()), 3)}
    print('topology', round(time.time() - t0), flush=True)
    import detail_metrics as DM
    dm = DM.measure(mp)
    res['detail'] = {k: dm.get(k) for k in ('faces_per_mm2', 'chord_um', 'turn_deg', 'turn_wide_deg', 'turn_surface_deg',
                                            'detail_edge_mm', 'resolvable_mm', 'area_mm2')}
    res['detail']['printer_ready'] = DM.printer_ready(dm)
    res['detail']['floor_check'] = DM.floor_check(dm)
    if a.designer:
        dd = json.loads(Path(a.designer).read_text())['detail_raw']
        res['detail']['not_worse_than_designer'] = DM.not_worse(dm, dd)
    res['detail_raw'] = dm
    print('detail', round(time.time() - t0), flush=True)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    if a.kind == 'ring':
        try:
            res['ring'] = ring_numbers(mp)
        except Exception as ex:
            res['ring'] = {'error': repr(ex)}
        print('ring', res['ring'], flush=True)
    del mp; gc.collect()
    import castability as C
    rep, F = C.analyse(a.stl, kind=a.kind, scale=a.scale, karat=18)
    res['castability'] = {'verdict': rep['verdict'], 'checks': {k: v.get('verdict') for k, v in rep.get('checks', {}).items()},
                          'reasons': {k: v.get('reasons', [])[:4] for k, v in rep.get('checks', {}).items()},
                          'bodies': rep.get('repair', {}).get('bodies'), 'repair': rep.get('repair')}
    if F is not None:
        T, A = np.asarray(F['T']), np.asarray(F['A'])
        res['thickness_mm'] = {'area_weighted_p10_p50_p90': [round(x, 3) for x in wpct(T, A, (10, 50, 90))],
                               'p1': round(float(np.percentile(T, 1)), 3), 'min': round(float(T.min()), 3)}
        th = rep['checks']['thickness']
        res['thickness_mm']['castability'] = th.get('thickness_mm')
        res['thickness_mm']['class_p5_p50'] = th.get('class_thickness_p5_p50')
        res['thickness_mm']['shank'] = th.get('shank')
        wt = rep['checks']['weight']
        res['weight'] = {'volume_mm3': wt['volume_mm3'], 'grams_18k': {k: v for k, v in wt['grams'].items() if '18' in k},
                         'surface_mm2': wt['surface_mm2']}
        res['print'] = {k: v for k, v in rep['checks']['print'].items() if not isinstance(v, (list, dict))}
        res['extremes'] = rep.get('extremes')
    print('castability', rep['verdict'], round(time.time() - t0), flush=True)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    if 'gate' not in a.skip and F is not None:
        from cad import quality as Q
        mq = trimesh.load(a.stl, force='mesh')
        if a.scale:
            mq.apply_scale(a.scale)
        g = Q.gate(mq, (), kind=a.kind, karat=18, castability=rep, checks=('gauges', 'surface'))
        res['quality_gate'] = {'verdict': g['verdict'], 'failing': g['failing'], 'checks': Q._brief(g['checks']),
                               'surface': {k: v for k, v in g['checks'].get('surface', {}).items()
                                           if k in ('pass', 'polish', 'house', 'problems', 'measured')},
                               'rejects': [Q.reject_text(r) for r in g['rejects'][:6]]}
        print('gate', g['verdict'], round(time.time() - t0), flush=True)
    res['seconds'] = round(time.time() - t0)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))


if __name__ == '__main__':
    main()
