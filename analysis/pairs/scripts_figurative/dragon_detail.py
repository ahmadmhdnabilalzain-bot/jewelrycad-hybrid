"""Dragon signet: per-shell role, bore profile, signet face (oval, rim, sigil depth), scale pitch."""
import json, math, gc
import numpy as np, trimesh
from pathlib import Path

OUT = Path(__file__).parent / 'out'
P = json.loads((OUT / 'dragon_probe.json').read_text())
m = trimesh.load('C:/Users/Opera/jewelrycad-training-data/originals/dragon.stl', force='mesh')
ax = P['axis']; others = [i for i in range(3) if i != ax]; c = np.array(P['hole_centre'])
ha = math.radians(P['head_angle_deg']); hd = np.array([math.cos(ha), math.sin(ha)]); pd = np.array([-hd[1], hd[0]])
wmid = (m.bounds[0, ax] + m.bounds[1, ax]) / 2


def loc(x):
    rel = x[:, others] - c
    return rel @ hd, rel @ pd, x[:, ax] - wmid

parts = sorted(m.split(only_watertight=False), key=lambda s: -len(s.faces))
del m; gc.collect()
res = {'shells': []}
for s in parts[:14]:
    u, v, w = loc(s.vertices)
    res['shells'].append(dict(faces=len(s.faces), wt=bool(s.is_watertight), vol=round(float(s.volume), 2) if s.is_watertight else None,
                              ext=s.extents.round(2).tolist(), u=[round(float(u.min()), 1), round(float(u.max()), 1)],
                              v=[round(float(v.min()), 1), round(float(v.max()), 1)], w=[round(float(w.min()), 1), round(float(w.max()), 1)]))
skin, core = parts[0], parts[1]
for name, s in (('skin', skin), ('core', core)):
    pts, fi = trimesh.sample.sample_surface(s, 200000, seed=0)
    u, v, w = loc(pts)
    r = np.hypot(u, v)
    th = np.degrees(np.arctan2(v, u))
    bot = np.abs(np.abs(th) - 180) < 40  # bottom of shank
    bore = []
    for w0 in np.arange(-2.5, 2.6, 0.5):
        k = bot & (np.abs(w - w0) < 0.25)
        if k.sum() > 30:
            bore.append((round(float(w0), 1), round(float(np.percentile(r[k], 1)), 2), round(float(np.percentile(r[k], 99)), 2)))
    res[name + '_bottom_bore_w_rin_rout'] = bore
    # mid-plane inner radius all around
    k = np.abs(w) < 0.3
    res[name + '_mid_rin_min_max'] = [round(float(r[k].min()), 2), round(float(np.percentile(r[k], 5)), 2)]
    if name == 'core':
        # signet face: points with u > (top - 1.5) and normal mostly +u
        nu = s.face_normals[fi][:, others] @ hd
        top = u.max()
        k = (nu > 0.9) & (u > top - 3)
        res['core_top_u'] = round(float(top), 2)
        fu = u[k]
        res['face_height_hist'] = np.histogram(fu, bins=np.arange(top - 3, top + 0.05, 0.1))[0].tolist()
        res['face_height_bins_from'] = round(float(top - 3), 2)
        kk = k & (u > top - 0.3)
        res['face_top_plane_extent_v_w'] = [round(float(np.ptp(v[kk])), 2), round(float(np.ptp(w[kk])), 2)]
        kf = k & (u > top - 1.6)
        res['face_all_extent_v_w'] = [round(float(np.ptp(v[kf])), 2), round(float(np.ptp(w[kf])), 2)]
    else:
        # scale pitch along the arc at w~0 on the bottom 120 deg: radial residual FFT
        k = (np.abs(w) < 0.4) & (np.abs(np.abs(th) - 180) < 60)
        s_arc = np.radians(th[k] % 360) * 10.0
        rr = r[k]
        order = np.argsort(s_arc)
        s_arc, rr = s_arc[order], rr[order]
        grid = np.arange(s_arc.min(), s_arc.max(), 0.05)
        prof = np.array([rr[(s_arc >= g) & (s_arc < g + 0.05)].max(initial=-np.inf) for g in grid]); prof[~np.isfinite(prof)] = np.nan
        ok = np.isfinite(prof)
        prof = np.interp(grid, grid[ok], prof[ok])
        prof = prof - np.convolve(prof, np.ones(60) / 60, 'same')
        f = np.abs(np.fft.rfft(prof[60:-60]))
        fr = np.fft.rfftfreq(len(prof) - 120, 0.05)
        sel = (fr > 1 / 6) & (fr < 1 / 0.6)
        res['skin_scale_pitch_arc_mm_top3'] = [round(1 / float(x), 2) for x in fr[sel][np.argsort(f[sel])[-3:]]]
        res['skin_relief_amplitude_p5_p95'] = [round(float(np.percentile(prof, 5)), 2), round(float(np.percentile(prof, 95)), 2)]
(OUT / 'dragon_detail.json').write_text(json.dumps(res, indent=1))
print(json.dumps(res))
