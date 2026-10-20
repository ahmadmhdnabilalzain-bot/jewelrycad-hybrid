"""Scroll band: cross profile (rim/field/groove), inner comfort crown, relief height, seats/prongs/holes."""
import json
import numpy as np
from pathlib import Path
OUT = Path(__file__).parent / 'out'
d = np.load(OUT / 'scrollband_samples.npz'); u, v, w, ID = d['u'], d['v'], d['w'], float(d['ID'])
r = np.hypot(u, v); s = np.arctan2(v, u) * ID / 2
res = {}
# cross profile: per w-bin, median of outer r (r > ID/2+0.6 to skip inner) and min inner
prof = []
for w0 in np.arange(-4.5, 4.51, 0.25):
    k = np.abs(w - w0) < 0.125
    outer = r[k & (r > ID / 2 + 0.5)]
    prof.append((round(float(w0), 2), round(float(np.percentile(outer, 20) - ID / 2), 2) if len(outer) else None,
                 round(float(np.percentile(outer, 98) - ID / 2), 2) if len(outer) else None,
                 round(float(r[k].min() - ID / 2), 2)))
res['w_outer20_outer98_inner'] = prof
# seats: positions from prong tops (height > 1.55)
hi = (r - ID / 2) > 1.55
pts = np.stack([s[hi], w[hi]], 1)
from scipy.cluster.vq import kmeans2
from scipy.cluster.hierarchy import fcluster, linkage
lab = fcluster(linkage(pts[np.random.default_rng(0).choice(len(pts), min(3000, len(pts)), replace=False)], 'single'), 0.5, 'distance')
sub = pts[np.random.default_rng(0).choice(len(pts), min(3000, len(pts)), replace=False)]
cl = [sub[lab == i].mean(0).round(2).tolist() + [int((lab == i).sum())] for i in np.unique(lab)]
res['prong_clusters_s_w_n'] = sorted([c for c in cl if c[2] > 10])
res['max_height_prong'] = round(float((r - ID / 2).max()), 2)
(OUT / 'scroll_detail.json').write_text(json.dumps(res, indent=0))
print(json.dumps(res))
