"""One way to measure the designers' practice files for the knowledge pages (training set only, never the holdout).

    cd engine && uv run python ../tools/measure_practice.py <folder of unzipped training STLs>

Per file, when it reads as a ring (a clear finger hole): inside diameter, thickness and width at the palm, and the plain
arc: the unbroken angle round the bottom where both stay within 10 % of the palm value. Also the number of sealed voids
(closed shells turned inside out). Names are printed for the person measuring; pages quote ranges and counts only.
A file that does not read as a ring is listed as such, never guessed.
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.optimize import minimize

STEP = 5                        # degrees per bin round the finger
SAME = .10                      # how far width and thickness may wander and still count as plain


def bore(points):
    """(axis, centre, radius) of the finger hole: the widest empty cylinder through the middle, or None."""
    best = None
    for axis in range(3):
        xy = points[:, [k for k in range(3) if k != axis]]
        lo, hi = xy.min(0), xy.max(0)
        r = lambda c: -np.sqrt(((xy - c) ** 2).sum(1).min())
        for start in ((lo + hi) / 2, lo * .6 + hi * .4, lo * .4 + hi * .6):
            res = minimize(r, start, method='Nelder-Mead', options={'xatol': .01, 'fatol': .005})
            if (res.x > lo).all() and (res.x < hi).all() and (best is None or -res.fun > best[2]):
                best = (axis, res.x, -res.fun)
    return best if best and 6 <= best[2] <= 12 else None


def ring(points):
    found = bore(points)
    if not found:
        return None
    axis, centre, radius = found
    xy = points[:, [k for k in range(3) if k != axis]] - centre
    rr, ang = np.hypot(*xy.T), np.degrees(np.arctan2(xy[:, 1], xy[:, 0])) % 360
    bins = (ang // STEP).astype(int)
    n = 360 // STEP
    if len(set(bins)) < n:                       # an open shank or too coarse a mesh: no honest arc
        return None
    thick = np.array([rr[bins == i].max() - radius for i in range(n)])
    width = np.array([np.ptp(points[bins == i, axis]) for i in range(n)])
    top = int(np.argmax(thick))
    palm = (top + n // 2) % n
    plain = [abs(thick[i] - thick[palm]) <= SAME * thick[palm] and abs(width[i] - width[palm]) <= SAME * width[palm]
             for i in range(n)]
    arc = 0
    for step in (1, -1):
        i = 1
        while i <= n // 2 and plain[(palm + step * i) % n]:
            arc += STEP
            i += 1
    return {'inside': 2 * radius, 'thick': thick[palm], 'width': width[palm], 'arc': min(arc + STEP, 360)}


def main(folder):
    for path in sorted(Path(folder).rglob('*.[sS][tT][lL]')):
        mesh = trimesh.load(path, force='mesh')
        size = mesh.extents.max()
        if size < 8:                             # a file drawn in centimetres
            mesh.apply_scale(10)
        parts = mesh.split(only_watertight=False)
        voids = sum(1 for p in parts if p.is_watertight and p.volume < 0)
        points = mesh.sample(200000)
        got = ring(np.vstack([points, mesh.vertices]) if len(mesh.vertices) < 400000 else points)
        line = 'not read as one ring' if not got else (
            f"inside {got['inside']:.2f}  palm {got['thick']:.2f} thick x {got['width']:.2f} wide  plain arc {got['arc']}")
        print(f'{path.name[:40]:42} parts {len(parts):4}  sealed voids {voids:3}  {line}', flush=True)


if __name__ == '__main__':
    main(sys.argv[1])
