"""Panther (03.stl): shells in ring frame, shank vs sculpt split, stone channel geometry."""
import json, math
import numpy as np, trimesh
from pathlib import Path

OUT = Path(__file__).parent / 'out'
P = json.loads((OUT / 'panther_probe.json').read_text())
m = trimesh.load('C:/Users/Opera/jewelrycad-training-data/originals/03.stl', force='mesh')
ax = P['axis']; others = [i for i in range(3) if i != ax]; c = np.array(P['hole_centre'])
wmid = (m.bounds[0, ax] + m.bounds[1, ax]) / 2


def local(x):
    rel = x[:, others] - c
    r = np.hypot(rel[:, 0], rel[:, 1])
    return rel, r, x[:, ax] - wmid

parts = m.split(only_watertight=False)
parts = sorted(parts, key=lambda s: -len(s.faces))
res = {}
for name, s in zip(('sculpt', 'shank'), parts[:2]):
    pts, _ = trimesh.sample.sample_surface(s, 150000, seed=0)
    rel, r, w = local(pts)
    ang = np.degrees(np.arctan2(rel[:, 1], rel[:, 0]))
    prof = []
    for a0 in range(-180, 180, 15):
        k = (ang >= a0) & (ang < a0 + 15)
        if k.sum() > 50:
            prof.append((a0 + 7.5, round(float(np.percentile(r[k], 1)), 2), round(float(np.percentile(r[k], 99)), 2),
                         round(float(np.ptp(w[k])), 2)))
    res[name] = dict(faces=len(s.faces), extents=s.extents.round(2).tolist(), area=round(float(s.area), 1),
                     angle_span_deg=[round(float(ang.min()), 0), round(float(ang.max()), 0)], profile_ang_rin_rout_width=prof)
# small shells: prong tips and the disc
small = []
for s in parts[2:]:
    if len(s.faces) < 20:
        continue
    rel, r, w = local(s.vertices)
    cen = s.vertices.mean(0)
    rc, rr, wc = local(cen[None])
    small.append(dict(faces=len(s.faces), ext=s.extents.round(2).tolist(), vol=round(float(s.volume), 3),
                      r=round(float(rr[0]), 2), ang=round(math.degrees(math.atan2(rc[0, 1], rc[0, 0])), 1), w=round(float(wc[0]), 2)))
res['small_shells'] = small
# debris count
res['debris_single_tris'] = sum(len(s.faces) < 4 for s in parts)
# section of the shank at the stone channel angle and at bottom
(OUT / 'panther_detail.json').write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=0)[:6000])
