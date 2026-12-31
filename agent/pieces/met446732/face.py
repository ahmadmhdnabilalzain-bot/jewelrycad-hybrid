"""The beast's head of the met446732 kada as one relief over its rough form.

The head's skin is unrolled: x mm from the collar to the muzzle along the head's axis, h mm round it from the middle of the face
(h = 0) to the middle of the wrist side (h = HALF). Both museum views were laid on that map (unroll.py draws it): view 2
shows one half, view 1 the other, and their folds lie on each other. Every form is one closed outline read there; it swells from
its outline like a skin under pressure, so its edge is where the photo has it and its crown follows its own width. Where forms
meet the higher one wins and the valley between is soft. The cuts come last.
"""
from __future__ import annotations

from copy import copy
from functools import lru_cache

import numpy as np
import trimesh
from matplotlib.path import Path as Outline
from scipy.interpolate import CubicSpline
from scipy.ndimage import grey_dilation, gaussian_filter, map_coordinates
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

ROUND = 5.2                            # mm, the head's middle radius: h = ROUND * angle
HALF = 15.54                           # mm from the middle of the face to the middle of the wrist side
MIDDLE = -.8                           # mm, the face's middle against the hoop's plane, on the map
# the half of view 1 is a little wider at the horn than the half of view 2: h there, and where it lies round the head
OTHER = ([-9, 0, 2.1, 3.5, 5.45, 6.4, HALF], [-9.8, MIDDLE, 2.0, 5.0, 7.0, 8.0, HALF - MIDDLE])
GRID = .05                             # mm
LOW, HIGH = -6.0, 17.0                 # h of the map's edges: past both middles, where a form runs on into its twin
GROUND = -.7                           # mm, the ground between the forms under the head's outline
VALLEY = .06                           # mm, how soft two forms meet


def curve(points, n: int = 14, closed: bool = True) -> np.ndarray:
    """A smooth line through the places read; a place given twice is a corner."""
    p = np.asarray(points, float)
    corner = [i for i in range(len(p)) if np.allclose(p[i], p[(i + 1) % len(p)])]
    if closed and corner:
        p = np.roll(p, -(corner[0] + 1), axis=0)
    keep, cuts = [p[0]], []
    for q in p[1:]:
        if np.allclose(q, keep[-1]):
            cuts.append(len(keep) - 1)
        else:
            keep.append(q)
    if closed and not corner:
        q = np.vstack([keep, keep[0]])
        s = np.append(0, np.cumsum(np.sqrt(np.linalg.norm(np.diff(q, axis=0), axis=1))))
        return CubicSpline(s, q, bc_type='periodic')(np.linspace(0, s[-1], n * len(q)))
    if closed and not np.allclose(keep[0], keep[-1]):
        keep.append(keep[0])
    keep, ends, out = np.array(keep), [0, *cuts, len(keep) - 1], []
    for a, b in zip(ends[:-1], ends[1:]):
        q = keep[a:b + 1]
        if len(q) < 2:
            continue
        s = np.append(0, np.cumsum(np.sqrt(np.linalg.norm(np.diff(q, axis=0), axis=1))))
        t = np.linspace(0, s[-1], n * len(q))
        out.append(CubicSpline(s, q, bc_type='natural')(t) if len(q) > 2 else np.stack([np.interp(t, s, q[:, k]) for k in (0, 1)], 1))
    return np.vstack(out)


class Map:
    """Heights over the head's outline, mm, on the unrolled skin."""

    def __init__(self, long: float):
        self.x, self.h = np.arange(0, long + GRID, GRID), np.arange(LOW, HIGH, GRID)
        self.X, self.H = np.meshgrid(self.x, self.h, indexing='ij')
        self.z = np.full(self.X.shape, GROUND)

    def inside(self, line: np.ndarray) -> np.ndarray:
        return Outline(line).contains_points(np.stack([self.X.ravel(), self.H.ravel()], 1)).reshape(self.X.shape)

    def swell(self, line: np.ndarray) -> np.ndarray:
        """How far a skin under pressure rises within the outline: half its width in the middle of a strip, round at its edge."""
        within = self.inside(line)
        at = np.nonzero(within)
        n = len(at[0])
        number = np.full(within.shape, -1)
        number[at] = np.arange(n)
        row, col = [np.arange(n)], [np.arange(n)]
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            i, j = np.clip(at[0] + di, 0, within.shape[0] - 1), np.clip(at[1] + dj, 0, within.shape[1] - 1)
            other = number[i, j]
            row.append(np.arange(n)[other >= 0])
            col.append(other[other >= 0])
        value = np.concatenate([np.full(n, 4.0)] + [np.full(len(r), -1.0) for r in row[1:]])
        u = spsolve(coo_matrix((value, (np.concatenate(row), np.concatenate(col))), shape=(n, n)).tocsc(), np.full(n, GRID ** 2))
        out = np.zeros(within.shape)
        out[at] = np.sqrt(2 * np.maximum(u, 0))
        return out

    def lay(self, line: np.ndarray, top: float, full: float = 1.1, foot: float = GROUND) -> None:
        """Lays one form on: its crown at `top` where it is wide; `full`: how soon it gets there."""
        t = self.swell(line)
        high = top - foot
        self.z = np.maximum(self.z, np.where(t > 0, foot + high * np.tanh(full * t / high), -9))

    def ball(self, at, size, top: float, turn: float = 0.0, foot: float = GROUND) -> None:
        a = np.radians(turn)
        dx, dh = self.X - at[0], self.H - at[1]
        q = ((dx * np.cos(a) + dh * np.sin(a)) / size[0]) ** 2 + ((dh * np.cos(a) - dx * np.sin(a)) / size[1]) ** 2
        self.z = np.maximum(self.z, np.where(q < 1, foot + (top - foot) * np.sqrt(np.clip(1 - q, 0, 1)), -9))

    def soften(self, r: float) -> None:
        self.z = gaussian_filter(self.z, r / GRID)

    def from_line(self, line: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(distance to the line, share of its length) for every place within 1.5 mm; far places hold inf."""
        s = np.append(0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1)))
        even = np.linspace(0, s[-1], max(int(s[-1] / .02), 4))
        p = np.stack([np.interp(even, s, line[:, k]) for k in (0, 1)], 1)
        near, i = cKDTree(p).query(np.stack([self.X.ravel(), self.H.ravel()], 1), distance_upper_bound=1.5, workers=-1)
        return near.reshape(self.X.shape), (np.minimum(i, len(p) - 1) / (len(p) - 1)).reshape(self.X.shape)

    def cut(self, line, width, depth, sides=(1.0, 1.0)) -> None:
        """A graver's line; width and depth may change along it, at even shares."""
        near, share = self.from_line(curve(line, closed=False))
        w, d = (np.interp(share, np.linspace(0, 1, len(np.atleast_1d(v))), np.atleast_1d(v)) for v in (width, depth))
        self.z = self.z - d * np.exp(-(near / (.5 * np.maximum(w, 1e-3))) ** 2)

    def hollow(self, line: np.ndarray, floor: float, full: float = 1.6) -> None:
        """Presses a dent with the outline of `line` down to `floor` under the skin round it."""
        t = self.swell(line)
        self.z = self.z - floor * np.tanh(full * t / floor)

    def folded(self) -> np.ndarray:
        """The half face, h 0 to HALF: what crosses a middle was drawn past it, square to it."""
        h = np.arange(0, HALF + GRID / 2, GRID)

        def at(v):
            return np.stack([np.interp(v, self.h, row, left=-9, right=-9) for row in self.z])
        return at(h)


def ease(v):
    v = np.clip(v, 0, 1)
    return v * v * (3 - 2 * v)


def twin(points) -> list:
    """An outline across the middle of the face: its half h >= 0, from the collar's side to the muzzle's, and the half's twin."""
    return [*points, *[(x, -h) for x, h in reversed(points)]]


# ---------------------------------------------------------------- the forms, (x, h) in mm on the map

RINGS = [(.62, .74, .02), (1.86, .62, -.05)]                                   # middle, half width, top
FRILL = twin([(4.15, 0), (4.25, .5), (4.62, .82), (5.0, .92), (5.0, .92), (5.08, 1.45), (5.45, 1.95), (6.0, 2.2), (6.6, 2.1), (7.0, 1.7),
              (7.2, 1.1), (7.6, .4)])
FRILL_BEAD = (7.25, 0)
CROWN = twin([(7.55, 0), (7.75, .8), (8.3, 1.7), (9.3, 2.5), (11, 2.6), (12.4, 2.3), (13.2, 1.7), (13.45, .9), (13.5, 0)])
CURL = (8.12, 1.22)                    # the ball beside the fan, end of the horn's tendril
TENDRIL = [(6.9, 2.35), (7.2, 1.75), (7.42, 1.2), (7.75, .72), (8.2, .52), (8.65, .7), (8.86, 1.15), (8.75, 1.65)]
HORN = [(13.95, 1.95), (13.95, 1.95), (13.2, 2.2), (12.98, 2.6), (13.08, 3.2), (13.1, 4.0), (12.9, 4.75), (12.35, 5.25), (11.3, 5.45), (10.1, 5.22), (9.1, 4.85), (8.0, 4.5),
        (6.8, 4.32), (5.6, 4.35), (4.7, 4.52), (4.1, 4.42), (3.5, 4.2), (2.9, 4.28), (2.5, 4.7), (2.35, 5.2), (2.12, 5.0), (2.12, 4.4), (2.45, 3.8), (3.2, 3.25), (4.4, 2.8),
        (5.8, 2.4), (7.1, 2.08), (8.1, 2.2), (9.1, 2.28), (10.1, 2.08), (11.1, 1.76), (12.1, 1.5), (13.1, 1.5)]          # its tip curls free of the body
# the graver's clean cuts at its end, and the line that sets off its rim: (line, widths, depths)
LEAF_CUTS = [([(11.0, 4.1), (11.55, 3.65), (12.0, 3.32), (12.62, 3.0)], [.16, .24, .24, .2], [.05, .24, .3, .26]),
             ([(11.75, 4.75), (12.2, 4.35), (12.6, 4.1)], [.14, .2, .16], [.03, .13, .05]),
             ([(12.15, 4.95), (12.5, 4.6), (12.8, 4.4)], [.14, .2, .16], [.03, .12, .04]),
             ([(6.6, 2.75), (8.4, 2.8), (10.0, 2.62), (11.4, 2.25), (12.1, 2.15)], [.2, .3, .3, .3, .24], [.02, .09, .1, .1, .02])]
# its lower edge hangs over the forehead from the tendril to the tip, where the leaf splits in two: both heads alike in view 2
EDGE = [(7.2, 1.9), (7.7, 2.07), (8.4, 2.22), (9.15, 2.24), (9.9, 2.08), (10.7, 1.83), (11.4, 1.62), (11.9, 1.52), (12.35, 1.48), (12.8, 1.53), (13.15, 1.7), (13.4, 2.05)]
EDGE_TOP, EDGE_FOOT = .42, -.32        # mm: the rim, and the gutter under it
SPLIT_LEAF = [(11.4, 1.72), (11.78, 1.95), (12.0, 2.3), (12.15, 2.62), (12.62, 2.97)]
LEAF_NOTCH = [(12.1, 3.3), (12.6, 2.85), (13.15, 2.35), (13.8, 1.85)]
HORN_BEAD = (13.42, 3.45)
HOOK_BALL = [(2.55, 5.3), (2.85, 4.75), (3.4, 4.5), (4.0, 4.7), (4.25, 5.1), (3.9, 5.7), (3.2, 6.15), (2.65, 5.95)]
EYE_CELL = [(4.35, 5.55), (5.2, 4.98), (6.5, 4.78), (7.9, 5.0), (8.9, 5.45), (9.75, 6.0), (9.75, 6.0), (8.6, 6.6), (7.4, 7.15), (6.4, 7.75),
            (5.6, 8.4), (4.8, 8.75), (3.9, 8.55), (3.2, 7.9), (3.0, 7.2), (3.5, 6.35)]
EYE = (6.12, 6.42)
LID = [(7.55, 6.15), (6.9, 5.72), (6.1, 5.5), (5.35, 5.8), (5.02, 6.5), (5.35, 7.15), (6.0, 7.38), (6.7, 7.05), (7.15, 6.6)]
WAVES = [
    # one S from under the jaw to the muzzle, split in two behind the cheek; then the lip, round the front into its twin
    ([(4.9, 18), (4.75, 15.5), (4.75, 12), (4.85, 10), (5.35, 8.95), (6.4, 8.15), (7.5, 7.4), (8.7, 6.8), (9.9, 6.3), (11.2, 6.2), (12.6, 6.1),
      (13.7, 5.6), (14.5, 4.9), (15.3, 4.6), (16.2, 4.75), (16.75, 5.2), (16.75, 6.2), (16.1, 7.3), (15.1, 8.05), (14.0, 8.3), (12.7, 8.2),
      (11.2, 8.2), (10, 8.4), (9, 8.85), (8.3, 9.6), (8.0, 10.6), (8.05, 12), (8.3, 15.5), (8.3, 18)], .35, .85),
    ([(8.45, 18), (8.45, 15.5), (8.2, 12), (8.15, 10.6), (8.45, 9.7), (9.1, 9.0), (10, 8.55), (11.2, 8.35), (12.7, 8.35), (14.0, 8.45),
      (15.6, 8.1), (15.6, 8.1), (14.6, 8.85), (13.4, 9.15), (12.3, 9.55), (11.55, 10.2), (11.2, 11.2), (11.25, 12.6), (11.6, 15.5), (11.6, 18)], .35, .9),
]
LIP = [(11.75, 18), (11.75, 15.5), (11.4, 12.6), (11.4, 11.3), (11.7, 10.4), (12.4, 9.7), (13.5, 9.3), (14.8, 9.0), (16.1, 8.2), (16.9, 7.1), (17.25, 6.0),
       (17.7, 4.9), (18.35, 3.6), (18.95, 2.2), (19.25, 1.0), (19.3, 0), (19.25, -1.0), (18.95, -2.2), (18.35, -3.6), (18.35, -3.6), (21.3, -3.6), (21.3, -3.6), (21.3, 5.5), (21.3, 5.5), (20.4, 6.9), (19.4, 8.4),
       (18.2, 9.7), (16.8, 10.5), (15.3, 10.9), (14.5, 11.7), (14.3, 13), (14.4, 15.5), (14.4, 18)]
JAW = [(14.55, 18), (14.55, 15.5), (14.6, 12.2), (15.4, 11.1), (16.9, 10.65), (18.3, 9.9), (19.6, 8.5), (20.7, 7.0), (21.3, 6.0), (21.3, 6.0), (21.3, 18), (21.3, 18)]
MOUTH = [(14.95, 11.9), (15.6, 11.2), (16.9, 11.0), (18.45, 10.6), (18.45, 10.6), (18.35, 11.6), (17.7, 12.4), (16.6, 12.85), (15.5, 12.6)]
THROAT = [(2.6, 18), (2.6, 15.5), (2.45, 11), (2.4, 9), (2.5, 7.6), (3.1, 8.35), (3.9, 8.95), (4.95, 9.1), (4.65, 10.2), (4.55, 12), (4.6, 15.5), (4.75, 18)]
# The snout from the front, read in view 2's pixels for either head (-1 left, 1 right) and laid on the map through its camera: one flat plate
# with a crisp edge, a beak with one deep notch, its tip slit into two leaves. h < 0 lies on view 1's flank
PLATES = {-1: [[(15.81, 2.66), (15.81, 2.66), (16.35, 2.34), (16.76, 1.96), (17.29, 1.64), (18.04, 1.41), (18.56, 1.26), (18.95, .68), (19.11, .1), (19.01, -.41),
                (18.78, -.77), (18.38, -1.11), (17.98, -1.4), (17.65, -1.71), (17.65, -1.71), (17.26, -1.3), (17.09, -1.01), (17.09, -1.01), (17.49, -.83), (17.68, -.6),
                (17.62, -.3), (17.28, -.15), (16.36, -.15), (15.84, -.07), (15.32, .06), (15.01, .29), (15.01, .29), (15.4, .52), (15.84, .66), (16.5, .72),
                (17.03, .68), (17.43, .72), (17.63, .93), (17.43, 1.18), (17.1, 1.28), (16.63, 1.28), (16.09, 1.24), (16.09, 1.24), (15.93, 1.5), (15.82, 1.95)],
               [(17.8, -1.95), (17.8, -1.95), (18.3, -1.55), (18.75, -1.18), (19.1, -.95), (19.1, -.95), (19.2, -1.6), (18.95, -2.3), (18.35, -2.45)]],
          1: [[(17.97, .97), (17.97, .97), (17.74, .75), (17.69, .36), (17.57, -.03), (17.44, .27), (17.23, .5), (17.0, .59), (16.81, .5), (16.6, .29), (16.33, .16), (15.97, .1), (15.07, -.13),
               (14.61, -.33), (14.61, -.33), (15.1, -.48), (15.75, -.45), (16.19, -.52), (16.46, -.75), (16.5, -1.11), (16.61, -1.72), (16.81, -2.23), (17.18, -2.7),
               (17.6, -3.15), (18.1, -3.3), (18.55, -3.0), (18.8, -2.4), (18.85, -1.72), (18.72, -1.19), (18.49, -.59), (18.35, -.01), (18.22, .51)]]}
NOSTRIL = {-1: [(17.72, -1.8), (18.1, -1.52), (18.5, -1.22), (18.95, -.88)], 1: [(18.85, -1.62), (18.25, -1.41), (17.85, -1.55), (17.72, -2.0), (17.85, -2.6)]}
# the end of the forehead's roll on view 2's flank: a smooth comma, bent over; a J-shaped line parts its round tongue from its stem. No bead, no ring
CURLED = {-1: [(15.74, 3.5), (15.8, 3.87), (16.12, 4.17), (16.64, 4.31), (17.22, 4.22), (17.83, 3.98), (18.29, 3.61), (18.54, 3.08), (18.64, 2.61), (18.41, 2.22), (17.94, 2.08),
               (17.45, 2.16), (17.11, 2.4), (16.96, 2.71), (16.77, 2.88), (16.52, 3.08), (16.22, 3.22), (15.87, 3.29)],
          1: [(17.94, 2.08), (17.85, 2.69), (17.68, 3.24), (17.34, 3.74), (16.78, 4.03), (16.2, 4.08), (15.66, 3.89), (15.31, 3.43), (15.33, 2.84), (15.55, 2.2),
              (15.95, 1.55), (16.45, 1.35), (16.9, 1.5), (17.35, 1.68), (17.75, 1.8)]}
CURL_LINE = {-1: [(17.4, 3.64), (17.06, 3.39), (16.92, 2.97), (17.03, 2.59), (17.36, 2.28), (17.85, 2.14), (18.3, 2.25), (18.52, 2.56)],          # wound round the tongue's end
             1: [(16.78, 2.87), (16.46, 2.88), (16.24, 2.72), (16.28, 2.38), (16.57, 2.03), (17.03, 1.82), (17.5, 1.77), (17.91, 1.93)]}
CURLED_1 = [(15.55, 3.7), (15.7, 2.95), (16.2, 2.4), (17.0, 2.15), (17.9, 2.1), (18.55, 2.35), (18.9, 2.95), (18.75, 3.8), (18.2, 4.6), (17.3, 5.0), (16.4, 4.95), (15.8, 4.45)]
CURL_LINE_1 = [(18.75, 3.3), (18.45, 2.72), (17.8, 2.5), (17.15, 2.75), (16.95, 3.3), (17.15, 3.85), (17.6, 4.1)]
BED, PLATE = -.2, .26                   # mm, the ground of the pockets round the plate, and its top
CROWN_EYE = (14.2, 0)
BROW_CORD = [(13.35, .75), (13.75, 1.05), (14.3, 1.2), (14.9, 1.14), (15.45, .85)]


SADDLE = np.array(twin([(13.0, 0), (13.0, 5.6), (14.5, 5.6), (16.6, 4.6), (18.9, 3), (18.9, 0)]))


def grown(points, by: float) -> np.ndarray:
    from shapely.geometry import Polygon
    return np.array(Polygon(curve(points)).buffer(0).buffer(by).exterior.coords)


def rope(m: Map, line, half, top: float, foot: float = GROUND) -> None:
    """A round cord along a line; its half width may change along it."""
    near, share = m.from_line(curve(line, closed=False))
    w = np.interp(share, np.linspace(0, 1, len(np.atleast_1d(half))), np.atleast_1d(half))
    m.z = np.maximum(m.z, np.where(near < w, foot + (top - foot) * np.sqrt(np.clip(1 - (near / w) ** 2, 0, 1)), -9))


@lru_cache(maxsize=2)
def halves(long: float, side: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(x, h, the heights of view 2's half, of view 1's half) of the head `side`."""
    m = Map(long)
    for at, half, top in RINGS:
        m.z = np.maximum(m.z, np.where(abs(m.X - at) < half, GROUND + (top - GROUND) * np.sqrt(np.clip(1 - ((m.X - at) / half) ** 2, 0, 1)), -9))
    m.lay(SADDLE, -.16, .8)
    m.lay(grown(THROAT, .08), .2, .85)
    m.lay(curve(FRILL), .05, 1.0)
    dome = -.15 + 1.1 * np.sqrt(np.clip(1 - np.abs((m.X - 10.65) / 2.95) ** 3, 0, 1)) - .3 * m.H ** 2  # the crown: a gentle dome, the leaves' rims lie over its flanks
    m.z = np.maximum(m.z, np.where((t := m.swell(curve(CROWN))) > 0, np.minimum(dome, GROUND + 1.9 * np.sqrt(t)), -9))
    m.lay(grown(JAW, .06), .2, .7)
    m.lay(grown(LIP, .08), .28, .8)
    for line, top, full in WAVES:
        m.lay(grown(line, .1), top, full)
    m.lay(grown(HORN, .32), -.45, 2.0)                                          # the ledge the horn lies on
    m.lay(grown(EYE_CELL, .08), .3, .75)
    m.lay(grown(HOOK_BALL, .15), .4, .95)
    m.ball(CURL, (.95, .95), .0)
    rope(m, TENDRIL, [.42, .36, .3, .26, .2], .16)
    m.lay(grown(HORN, .03), .12 + .5 * ease((m.H - 1.9) / 2.4), 1.3)       # it leans against the crown, which stands over it in view 1
    rise = np.clip((m.H - 9.5) / 3.5, 0, 1)                                       # the folds run out shallow towards the wrist
    m.z = np.maximum(m.z, GROUND + .4 * rise * rise * (3 - 2 * rise))
    m.soften(VALLEY)
    m.hollow(curve(MOUTH), .55)
    hang(m)
    m.z = m.z - .45 * np.exp(-(np.hypot(m.X - CURL[0], m.H - CURL[1]) / .88) ** 6)        # room round the curl
    m.ball(CURL, (.62, .62), .5)
    rope(m, TENDRIL, [.42, .36, .3, .26, .2], .42)
    m.ball(HORN_BEAD, (.36, .7), .2)
    # the eye on the flank: a drop cut free round its ball
    m.hollow(curve(LID), .3, 1.2)
    m.ball(EYE, (.74, .72), .34)
    # the fan: a hollow round its bead, the bead
    r = np.hypot(m.X - FRILL_BEAD[0], m.H)
    m.z = m.z - .18 * np.exp(-(r / 1.0) ** 4)
    m.ball(FRILL_BEAD, (.62, .74), .16)
    # the small ringed eye on the brow
    r = np.hypot(m.X - CROWN_EYE[0], m.H)
    m.z = np.where(r < .76, np.minimum(m.z, -.36 + 3 * np.maximum(r - .6, 0)), m.z)
    m.z = np.maximum(m.z, np.where(r < .52, np.minimum(.03, -.36 + 3 * (.52 - r)) - .2 * np.exp(-(r / .2) ** 8), -9))
    rope(m, BROW_CORD, [.12, .24, .27, .24, .12], -.12)
    m.soften(.045)
    for line, width, depth in LEAF_CUTS:
        m.cut(line, width, depth)
    m.cut(SPLIT_LEAF, [.2, .26, .28, .26, .2], [.3, .34, .34, .3, .22])
    rng = np.random.default_rng(7)
    for a in np.linspace(104, 176, 7):
        w = np.radians(a + rng.uniform(-2, 2))
        for sign in (1, -1):
            way = np.array([np.cos(w), sign * np.sin(w)])
            m.cut([np.array(FRILL_BEAD) + .75 * way, np.array(FRILL_BEAD) + rng.uniform(1.5, 2.2) * way], [.18, .15, .1], [.12, .1, .02])
    flanks = muzzle(m, side, 1), muzzle(m, side, -1)
    flanks[1].cut(LEAF_NOTCH, [.25, .42, .5, .4], [.05, .4, .55, .4])             # on view 1's flank the leaf's tip is notched deep
    flanks[1].soften(.04)
    for f in flanks:
        crisp, front = gaussian_filter(sloped(f.z, 1.5), .05 / GRID), ease((f.X - 14.4) / .8)
        f.z = gaussian_filter(sloped(f.z), .05 / GRID)
        f.z = f.z + front * (crisp - f.z)                                        # the snout's plate keeps its edge
    two, one = (f.folded() for f in flanks)
    h = np.arange(two.shape[1]) * GRID
    X, H = np.meshgrid(m.x, h, indexing='ij')
    return m.x, h, two - scales(X, H), one - scales(X, H) * ease((1.9 - H) / .5)


def hang(m: Map) -> None:
    """The leaf's lower edge: a rim that stands over a gutter along its whole length; the forehead dips to it."""
    near, share = m.from_line(curve(EDGE, closed=False))
    over = m.H > np.interp(m.X, *np.array(EDGE).T)                              # the leaf's side of the line
    ends = np.clip(np.minimum(share / .06, (1 - share) / .05), 0, 1)
    dip = EDGE_FOOT + 1.3 * near ** 1.2 + 1.2 * (1 - ends)
    rim = EDGE_TOP - 1.1 * np.clip(near - .3, 0, None) - .35 * np.clip(1 - near / .16, 0, 1) ** 2 - .9 * (1 - ends)
    m.z = np.where(over, np.maximum(m.z, np.where(near < .8, rim, -9)), np.minimum(m.z, np.where(near < 1.3, dip, 9)))


def sloped(z: np.ndarray, steep: float = 1.7, reach: float = .45) -> np.ndarray:
    """No wall steeper than `steep`: the foot of a steeper one is filled. A sheer wall comes out of the clay with saw teeth."""
    n = int(reach / GRID)
    a, b = np.meshgrid(*[np.arange(-n, n + 1) * GRID] * 2, indexing='ij')
    return grey_dilation(z, structure=-steep * np.hypot(a, b))


def on_flank(points, flank: int) -> list:
    """Places read across the face on view 2, h > 0 on its own flank, as the map of one flank (1 view 2's, -1 view 1's) has them."""
    def h_1(h):                                                                  # h < 0 was read by the angle; the map of view 1 is wider there
        return h if h >= 0 else -float(np.interp(MIDDLE - h, OTHER[1], OTHER[0]))
    return [(x, flank * h_1(h)) for x, h in points]


def muzzle(base: Map, side: int, flank: int) -> Map:
    """The head's map with its snout, as one flank has it."""
    m = copy(base)
    if flank > 0:
        m.lay(grown(CURLED[side], .2), .66, 2.2)
    else:
        m.lay(curve(CURLED_1), .2, 1.5)
        m.z = m.z - .08 * np.exp(-(np.hypot(m.X - 17.75, m.H - 3.3) / .7) ** 4)     # the tongue lies lower than the band round it
        m.cut(CURL_LINE_1, [.24, .28, .3, .3, .28, .24, .2], [.1, .24, .28, .28, .24, .14, .03])
    front = ease((m.X - 14.6) / .8)                                              # the muzzle's grooves are worn round: no teeth where forms meet
    m.z = m.z + front * (gaussian_filter(m.z, .09 / GRID) - m.z)
    bed = ease((m.X - 15.0) / .5) * ease((19.25 - m.X) / .4) * ease((2.7 - np.abs(m.H)) / .5)
    m.z = m.z + bed * (np.minimum(m.z, BED) - m.z) * (m.swell(curve(CURLED[side] if flank > 0 else CURLED_1)) == 0)
    m.soften(.05)
    for line in PLATES[side]:
        m.lay(grown(on_flank(line, flank), .07), PLATE, 3.0, foot=BED)
    if flank > 0:
        m.cut(CURL_LINE[side], [.2, .27, .32, .34, .34, .33, .3, .22], [.04, .22, .38, .44, .46, .44, .32, .08])         # last, or the wear above fills it
    m.cut(on_flank(NOSTRIL[side], flank), [.2, .28, .3, .26], [.2, .45, .45, .25])
    m.soften(.045)
    return m


SCALE = .11                            # mm, how deep a scale's edge is chased: polishing takes about .03


def scales(X: np.ndarray, H: np.ndarray) -> np.ndarray:
    """The forehead's fine overlapping scales: mm to take away."""
    rng, out = np.random.default_rng(33), np.zeros(X.shape)
    for row, h in enumerate(np.arange(.15, 2.1, .33)):
        for x in np.arange(8.7, 13.2, .56) + (.28 if row % 2 else 0):
            u, v = X - x - rng.normal(0, .04), H - h - rng.normal(0, .03)
            r, a = np.hypot(u, v), np.arctan2(v, u)
            arc = np.exp(-((r - .29) / .075) ** 2) * ease((np.cos(a) + .35) / .4)
            out = np.maximum(out, SCALE * arc * np.clip((13.1 - X) / .5, 0, 1) * np.clip((X - 8.6) / .5, 0, 1))
    return out * ease((np.interp(X, *np.array(EDGE).T) - .3 - H) / .3)              # none on the leaf's rim, nor in the gutter under it


# Where a head has the places of the map, mm nearer the muzzle: (places on the map, shifts). The two heads were chased by hand and neither
# has its two flanks alike. `wrist`: view 1's flank; `middle` and `front`: view 2's, at the face's middle and from h = 3.5 on
PLACES = {-1: dict(wrist=([0, 22], [0, 0]),
                   middle=([0, 2, 7.2, 8.1, 14.2, 19.2, 22], [0, 0, -.1, .15, 1.1, .6, .6]),
                   front=([0, 2, 2.6, 6.1, 14, 17.2, 19.2, 22], [0, 0, -.2, .2, 1.2, .9, .6, .6])),
          1: dict(wrist=([0, 2, 3.0, 6.1, 14, 22], [0, 0, 1.3, 1.0, 0, 0]),
                  middle=([0, 2, 4.2, 7.2, 14.2, 19.2, 22], [0, .2, .7, .75, .95, .6, .6]),
                  front=([0, 2, 3.0, 6.1, 14, 17.2, 19.2, 22], [0, .3, 1.8, 2.2, 2.4, 1.6, .8, .6]))}


def on_map(x: np.ndarray, h: np.ndarray, lower: np.ndarray, side: int) -> np.ndarray:
    """The map's x for places x mm along the head `side`, h mm from the middle of the face, on view 2's flank where `lower`."""
    wrist, middle, front = (np.interp(x, np.add(*PLACES[side][k]), PLACES[side][k][0]) for k in ('wrist', 'middle', 'front'))
    seen_2 = middle + ease(h / 3.5) * (front - middle)
    seen_1 = middle + ease(h / 3.0) * (wrist - middle)
    # the two flanks meet again on the wrist side, over the last 4 mm
    both, back = .5 * (seen_1 + seen_2), .5 * ease((h - HALF + 4) / 4)
    return np.where(lower, seen_2 + 2 * back * (both - seen_2), seen_1 + 2 * back * (both - seen_1))


def height(x: np.ndarray, turn: np.ndarray, long: float, side: int = -1) -> np.ndarray:
    """mm over the head's outline at x mm along the axis and `turn` radians round it (0 away from the wrist, + to view 1)."""
    gx, gh, two, one = halves(long, side)
    y = (turn + np.pi) % (2 * np.pi) - np.pi
    y = y * ROUND
    lower = y < MIDDLE
    h = np.where(lower, MIDDLE - y, np.interp(y, OTHER[1], OTHER[0]))
    h = np.where(h > HALF, 2 * HALF - h, h)                                     # past the wrist side's middle: the other half
    crossed = lower & (MIDDLE - y > HALF)
    front = np.clip((x - long + 2.0) / 2.0, 0, .98)
    dome = .35 * (1 - np.sqrt(1 - front ** 2))                                 # the front is a dome, no cut barrel
    x = on_map(x, np.abs(h), lower & ~crossed, side)
    at = [np.clip(x, 0, long) / GRID, np.abs(h) / GRID]
    return np.where(lower & ~crossed, map_coordinates(two, at, order=3, mode='nearest'), map_coordinates(one, at, order=3, mode='nearest')) - dome


def modelled(rings: np.ndarray, long: float, side: int = -1) -> np.ndarray:
    """The rough head's rings (n, m, 3), moved out along its skin by the relief."""
    n, m, _ = rings.shape
    even = gaussian_filter(rings, (n / long * .35, m / 33 * .5, 0), mode=('nearest', 'wrap', 'nearest'))
    along = np.gradient(even, axis=0)
    round_ = np.roll(even, -1, 1) - np.roll(even, 1, 1)
    out = np.cross(round_, along)
    out /= np.linalg.norm(out, axis=-1, keepdims=True)
    if ((even[n // 2] - even[n // 2].mean(0)) * out[n // 2]).sum() < 0:
        out = -out
    x, turn = np.meshgrid(np.linspace(0, long, n), np.arange(m) * 2 * np.pi / m, indexing='ij')
    return even + height(x, turn, long, side)[..., None] * out
