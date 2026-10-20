"""Height-level stats of a pair's top/under map.
usage: uv run python levels.py <pair_id> <top|under> [lo hi]
Prints a height histogram (0.1 mm bins) and, for pixels with lo <= h <= hi, their s/a extents and area.
"""
import sys
from pathlib import Path

import numpy as np

d = np.load(Path(__file__).parent / 'out' / f'{sys.argv[1]}_maps.npz')
m, ext = d[sys.argv[2]], d['ext']
px = (ext[1] - ext[0]) / m.shape[1]
S = ext[0] + (np.arange(m.shape[1]) + 0.5) * px
A = ext[2] + (np.arange(m.shape[0]) + 0.5) * px
v = m[~np.isnan(m)]
h, e = np.histogram(v, bins=np.arange(np.floor(v.min()), v.max() + 0.1, 0.1))
for c, lo in zip(h, e):
    if c * px * px > 0.3:
        print(f'{lo:6.1f} {c * px * px:7.2f} mm2')
if len(sys.argv) > 4:
    lo, hi = float(sys.argv[3]), float(sys.argv[4])
    iy, ix = np.where((m >= lo) & (m <= hi))
    print(f'level {lo}..{hi}: s {S[ix].min():.2f}..{S[ix].max():.2f}  a {A[iy].min():.2f}..{A[iy].max():.2f}  area {len(ix) * px * px:.1f} mm2')
    mid = np.abs(A[iy]) < 0.3
    if mid.any():
        print(f'   along a~0: s {S[ix[mid]].min():.2f}..{S[ix[mid]].max():.2f}')
    mid = np.abs(S[ix]) < 0.3
    if mid.any():
        print(f'   along s~0: a {A[iy[mid]].min():.2f}..{A[iy[mid]].max():.2f}')
