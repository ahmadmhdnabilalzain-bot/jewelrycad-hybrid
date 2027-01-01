"""How deep the ruff's outline is scalloped, photo against clay: each feather's crest over the valleys beside it, square to the outline, mm.    scallop.py <work with outlines' masks> <clay.npz>"""
import sys, numpy as np
from scipy.signal import find_peaks, peak_prominences
from places import C
from see import cast
from sculpt import load
SPAN = {'front, picture left': ('F', -1, 1370, 1900, (1090, 1700)), 'front, picture right': ('F', 1, 1330, 1800, (2400, 3000)), 'back, picture left': ('B', -1, 1150, 2000, (990, 1500)), 'back, picture right': ('B', 1, 1150, 2000, (2500, 3030))}      # view, side, rows, columns of the photo
def crests(edge, side, rows, mm):
    x = side*edge; k = 15; y = np.arange(len(x)); t = np.polyval(np.polyfit(y, x, 3), y); d = x-t; p, _ = find_peaks(d, prominence=.04*mm); return [(int(rows[i]), round(float(q)/mm, 2)) for i, q in zip(p, peak_prominences(d, p)[0])]
if __name__ == '__main__':
    M = np.load(f'{sys.argv[1]}/masks.npz'); F = load(sys.argv[2])
    for n, (v, side, a, b, (l, r)) in SPAN.items():
        m = M[v]; rows = np.arange(a, b); T = cast(F, C[v], (l, a, r, b), 1.)[0]; out = lambda q: np.array([(np.flatnonzero(u).max() if side > 0 else np.flatnonzero(u).min()) if u.any() else np.nan for u in q], float)
        for w, e in (('gold', out(m[a:b, l:r])), ('clay', out(np.isfinite(T)))): ok = np.isfinite(e); c = crests(e[ok], side, rows[ok], C[v].px_mm); print(f'{n:22s} {w}  median {np.median([q for _, q in c]) if c else 0:.2f}  ', c)
