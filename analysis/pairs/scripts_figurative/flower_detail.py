"""Sunflower head: centre location, granule pitch (local maxima spacing), petal count by angular FFT at several radii."""
import json, math
import numpy as np
from pathlib import Path
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
OUT = Path(__file__).parent / 'out'
d = np.load(OUT / 'sunflower_samples.npz'); u, v, w = d['u'], d['v'], d['w']
k = u > u.max() - 6
px = 0.06
v0, w0 = v[k].min(), w[k].min()
xi = ((v[k] - v0) / px).astype(int); yi = ((w[k] - w0) / px).astype(int)
H = np.full((yi.max() + 1, xi.max() + 1), -np.inf); np.maximum.at(H, (yi, xi), u[k])
H[~np.isfinite(H)] = np.nan
Hf = np.where(np.isnan(H), ndi.maximum_filter(np.nan_to_num(H, nan=-99), 3), H)
# flower centre = argmax of smoothed height
sm = ndi.gaussian_filter(np.nan_to_num(Hf, nan=np.nanmin(Hf)), 8)
cy, cx = np.unravel_index(np.argmax(sm), sm.shape)
res = dict(centre_v=round(v0 + cx * px, 2), centre_w=round(w0 + cy * px, 2), top_u=round(float(np.nanmax(Hf)), 2))
# granules in the centre disc (r < 2.5): local maxima of height
Y, X = np.mgrid[:Hf.shape[0], :Hf.shape[1]]
rr = np.hypot((X - cx) * px, (Y - cy) * px)
Hn = np.nan_to_num(Hf, nan=-99)
pk = (Hn == ndi.maximum_filter(Hn, 7)) & (rr < 2.5) & (Hn > -50)
Hs = ndi.gaussian_filter(Hn, 1.5); pk = (Hs == ndi.maximum_filter(Hs, 5)) & (rr < 2.5) & (Hn > -50)
lb, nl = ndi.label(pk); P = np.array(ndi.center_of_mass(pk, lb, range(1, nl + 1))) * px
if len(P) > 4:
    dd, _ = cKDTree(P).query(P, 2)
    res['centre_granules_n'] = int(len(P)); res['granule_pitch_p25_p50_p75'] = np.percentile(dd[:, 1], [25, 50, 75]).round(2).tolist()
# radial height profile & petal count
prof = []
for r0 in np.arange(0.5, 7.5, 0.5):
    ring = (np.abs(rr - r0) < px) & (Hn > -50)
    if ring.sum() < 30: continue
    ang = np.arctan2(Y[ring] - cy, X[ring] - cx); h = Hn[ring]
    o = np.argsort(ang); grid = np.linspace(-np.pi, np.pi, 256, endpoint=False)
    hh = np.interp(grid, ang[o], h[o], period=2 * np.pi); hh -= hh.mean()
    F = np.abs(np.fft.rfft(hh)); nmax = int(np.argmax(F[6:60]) + 6)
    prof.append(dict(r=float(r0), h_med=round(float(np.median(h)), 2), petal_count_fft=nmax, amp=round(float(F[nmax] / 128), 2)))
res['radial'] = prof
(OUT / 'sunflower_flower.json').write_text(json.dumps(res, indent=0))
print(json.dumps(res))
