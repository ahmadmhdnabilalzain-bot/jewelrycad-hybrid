"""Mermaid: centre-stone axis, claw tips, claw spacing -> stone diameter; pave hole census uses pave_rays.py."""
import json
import numpy as np
from pathlib import Path
from scipy.cluster.hierarchy import fcluster, linkage
OUT = Path(__file__).parent / 'out'
d = np.load(OUT / 'mermaid_samples.npz'); X = np.stack([d['u'], d['v'], d['w']], 1); ID = float(d['ID'])
r = np.hypot(X[:, 0], X[:, 1])
res = {}
for thr in (19.0, 18.0, 17.0, 16.0):
    top = X[r > thr]
    if len(top) < 50: continue
    sub = top[np.random.default_rng(0).choice(len(top), min(4000, len(top)), replace=False)]
    lab = fcluster(linkage(sub, 'single'), 0.6, 'distance')
    cl = [(sub[lab == i].mean(0).round(2).tolist(), int((lab == i).sum()), round(float(np.ptp(sub[lab == i], 0).max()), 2)) for i in np.unique(lab)]
    res[f'clusters_r_gt_{thr}'] = sorted([c for c in cl if c[1] > 15], key=lambda c: -c[1])[:10]
(OUT / 'mermaid_detail.json').write_text(json.dumps(res, indent=0))
print(json.dumps(res, indent=0))
