"""Find round features (pins, beads, prong tips) in a pair's top map.
usage: uv run python blobs.py <pair_id> <min_height_above_finger> [s_min s_max a_min a_max] [min_r]
Mask = top-map pixels higher than the threshold; local maxima of the distance transform = disc centres,
value = disc radius. Prints centres (s, a), radius, top height and nearest-neighbour pitch.
"""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

OUT = Path(__file__).parent / 'out'
pid, thr = sys.argv[1], float(sys.argv[2])
box = [float(x) for x in sys.argv[3:7]] if len(sys.argv) >= 7 else None
min_r = float(sys.argv[7]) if len(sys.argv) >= 8 else 0.15
d = np.load(OUT / f'{pid}_maps.npz')
top, ext = d['top'], d['ext']
px = (ext[1] - ext[0]) / top.shape[1]
S = ext[0] + (np.arange(top.shape[1]) + 0.5) * px
A = ext[2] + (np.arange(top.shape[0]) + 0.5) * px
mask = np.nan_to_num(top, nan=-99) > thr
if box:
    mask &= (S[None, :] >= box[0]) & (S[None, :] <= box[1]) & (A[:, None] >= box[2]) & (A[:, None] <= box[3])
dt = ndimage.distance_transform_edt(mask) * px
pk = (dt == ndimage.maximum_filter(dt, size=5)) & (dt >= min_r)
lab, n = ndimage.label(pk)
cs = ndimage.center_of_mass(pk, lab, range(1, n + 1))
rows = []
for cy, cx in cs:
    iy, ix = int(round(cy)), int(round(cx))
    win = top[max(iy - 3, 0):iy + 4, max(ix - 3, 0):ix + 4]
    rows.append((S[ix], A[iy], dt[iy, ix], np.nanmax(win)))
rows = np.array(rows)
print(f'{len(rows)} discs above {thr}')
if len(rows) > 1:
    nn = cKDTree(rows[:, :2]).query(rows[:, :2], k=2)[0][:, 1]
    print('radius p10/p50/p90', np.percentile(rows[:, 2], [10, 50, 90]).round(3),
          'nn pitch p10/p50/p90', np.percentile(nn, [10, 50, 90]).round(3),
          'top h p10/p50/p90', np.percentile(rows[:, 3], [10, 50, 90]).round(3))
for r in rows[np.lexsort((rows[:, 0], rows[:, 1]))]:
    print(' s=%6.2f a=%6.2f r=%.2f h=%.2f' % tuple(r))
