"""Unwrapped outer (max r) and inner (min r) radius maps, theta x w, from <label>_samples.npz.
usage: unwrap.py <label> [px_mm]. Saves <label>_unwrap.png and prints field/rim levels."""
import sys, json
import numpy as np
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = Path(__file__).parent / 'out'
label = sys.argv[1]
px = float(sys.argv[2]) if len(sys.argv) > 2 else 0.1
d = np.load(OUT / f'{label}_samples.npz')
u, v, w, ID = d['u'], d['v'], d['w'], float(d['ID'])
r = np.hypot(u, v)
th = np.degrees(np.arctan2(v, u))  # 0 = head
s = np.radians(th) * (ID / 2)  # arc length on the finger circle
xi = ((s - s.min()) / px).astype(int); yi = ((w - w.min()) / px).astype(int)
shape = (yi.max() + 1, xi.max() + 1)
Rout = np.full(shape, -np.inf); np.maximum.at(Rout, (yi, xi), r)
Rin = np.full(shape, np.inf); np.minimum.at(Rin, (yi, xi), r)
Rout[~np.isfinite(Rout)] = np.nan; Rin[~np.isfinite(Rin)] = np.nan
fig, a = plt.subplots(2, 1, figsize=(18, 8))
ext = (s.min(), s.max(), w.min(), w.max())
im = a[0].imshow(Rout - ID / 2, origin='lower', extent=ext, cmap='viridis', aspect='equal'); plt.colorbar(im, ax=a[0])
a[0].set_title(f'{label} outer height above finger surface (mm); x = arc length on ID circle, 0 = head')
im = a[1].imshow(Rin - ID / 2, origin='lower', extent=ext, cmap='magma', aspect='equal', vmax=1.0); plt.colorbar(im, ax=a[1])
a[1].set_title('inner surface: min r - ID/2 (0 = finger surface; bright = recess/hole/opening)')
fig.tight_layout(); fig.savefig(OUT / f'{label}_unwrap.png', dpi=75)
h = (Rout - ID / 2)[np.isfinite(Rout)]
print(json.dumps(dict(ID=ID, outer_height_pcts={q: round(float(np.percentile(h, q)), 2) for q in (5, 25, 50, 75, 95, 99)},
                      outer_hist=np.histogram(h, bins=np.arange(0, h.max() + 0.1, 0.1))[0].tolist())))
