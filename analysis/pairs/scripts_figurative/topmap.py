"""Height map of the top (head) region in ring frame, seen from +u. usage: topmap.py <label> [shell_index|-1] [u_window]
Uses <label>_samples.npz from probe.py (all shells). Prints height stats on a grid of the face."""
import sys, json
import numpy as np
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = Path(__file__).parent / 'out'
label = sys.argv[1]
win = float(sys.argv[2]) if len(sys.argv) > 2 else 4.0
d = np.load(OUT / f'{label}_samples.npz')
u, v, w = d['u'], d['v'], d['w']
k = u > u.max() - win
res = 0.1
xi = ((v[k] - v[k].min()) / res).astype(int); yi = ((w[k] - w[k].min()) / res).astype(int)
H = np.full((yi.max() + 1, xi.max() + 1), np.nan)
o = np.argsort(u[k])
H[yi[o], xi[o]] = u[k][o]
fig, a = plt.subplots(1, 2, figsize=(14, 6))
im = a[0].imshow(H, origin='lower', cmap='viridis', extent=(v[k].min(), v[k].max(), w[k].min(), w[k].max()))
plt.colorbar(im, ax=a[0]); a[0].set_title(f'{label} top height u (mm), window {win}')
mid = H[H.shape[0] // 2]
a[1].plot(np.arange(len(mid)) * res + v[k].min(), mid); a[1].set_title('profile across v at mid w'); a[1].grid()
fig.savefig(OUT / f'{label}_topmap.png', dpi=70)
print(json.dumps(dict(u_top=float(u.max()), hist=np.histogram(u[k], 20)[0].tolist(), edges=np.histogram(u[k], 20)[1].round(2).tolist())))
