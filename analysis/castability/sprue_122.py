"""Cross-check the sprue suggestion against the designer's real sprue tree (122 with casting supports).

usage: uv run python analysis/castability/sprue_122.py "<path>/122 with casting supports, printing supports.stl"
Model shells = the two largest-genus shells; casting feeders = support shells that touch the model and start
on the sprue button (E notes: one hub Ø3.05 → 2.18, 2.79 tall; every feeder leaves it at z ≈ 1.58). Print
supports start on the raft instead. Runs engine/castability.py on the model shells alone, in the printed orientation."""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
import castability as C  # noqa: E402

tris = C.read_triangles(sys.argv[1])
m = trimesh.Trimesh(tris.reshape(-1, 3), np.arange(len(tris) * 3).reshape(-1, 3), process=False)
m.merge_vertices(digits_vertex=5)
shells = m.split(only_watertight=False)
genus = [(2 - s.euler_number) // 2 for s in shells]
order = np.argsort(genus)[::-1]
model = [shells[i] for i in order[:2]]
supports = [shells[i] for i in order[2:]]
ms = np.concatenate([s.sample(200000) for s in model])
mt = cKDTree(ms)
# hub: the support shell of ≈ 14 mm3 whose height is ≈ 2.8 and diameter ≈ 3
hub = min(supports, key=lambda s: abs(abs(s.volume) - 14.2) + abs(np.ptp(s.vertices[:, 2]) - 2.79))
hc, htop = hub.vertices.mean(0), hub.vertices[:, 2].max()
feeders = []
for s in supports:
    if s is hub:
        continue
    v = abs(s.volume)
    d, _ = mt.query(s.vertices)
    low = s.vertices[np.argmin(s.vertices[:, 2])]
    on_hub = abs(low[2] - (htop - 1.2)) < 1.0 and np.linalg.norm(low[:2] - hc[:2]) < 2.0
    if on_hub and d.min() < 0.1:
        c = s.vertices[d < 0.3]
        feeders.append({'contact': np.round(c.mean(0), 2).tolist(), 'volume_mm3': round(v, 1),
                        'contact_extent_mm': round(float(np.ptp(c, 0).max()), 2)})
print('designer feeders:', len(feeders))
rep, F = C.analyse(np.concatenate([s.triangles for s in model]), kind='earring', scale=1.0)
sp = rep['checks']['flow']['suggested_sprues']
T = F['T']
tt = F['tree']
res = []
for f in feeders:
    _, i = tt.query(f['contact'])
    near = tt.query_ball_point(f['contact'], 1.0)
    f['local_T_p50_mm'] = round(float(np.median(T[near])), 3)
    f['T_percentile'] = round(float((T < f['local_T_p50_mm']).mean() * 100), 0)
    f['nearest_suggested_mm'] = round(float(min(np.linalg.norm(np.array(s['point']) - f['contact']) for s in sp)), 2)
    res.append(f)
out = {'designer_feeders': res, 'suggested': sp, 'n_suggested': len(sp), 'model_T_p50': round(float(np.median(T)), 3),
       'suggested_T_percentile': [round(float((T < s['thickness_mm']).mean() * 100), 0) for s in sp]}
json.dump(out, open(Path(__file__).with_name('sprue_122.json'), 'w'), indent=1, default=C._json_default)
for f in res:
    print(f)
print('suggested', len(sp), [(s['reason'][0], s['thickness_mm'], s['body']) for s in sp])
print('suggested T percentile', out['suggested_T_percentile'])
