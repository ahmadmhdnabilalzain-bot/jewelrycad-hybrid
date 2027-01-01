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
VALLEY = .04                           # mm, how soft two forms meet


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
HORN = [(13.45, 3.3), (13.3, 4.0), (12.95, 4.75), (12.35, 5.25), (11.3, 5.45), (10.1, 5.22), (9.1, 4.85), (8.0, 4.5),
        (6.8, 4.32), (5.6, 4.35), (4.75, 4.62), (4.25, 5.0), (3.85, 5.6), (3.2, 6.1), (2.55, 6.0), (2.15, 5.45), (2.02, 4.75), (2.15, 4.15), (2.5, 3.7), (3.2, 3.22), (4.4, 2.8),
        (5.8, 2.4), (6.8, 2.0), (7.25, 1.78), (7.25, 1.78), (7.7, 2.07), (8.4, 2.24), (9.15, 2.26), (9.9, 2.1), (10.7, 1.84), (11.4, 1.62), (12.05, 1.48), (12.7, 1.47),
        (13.25, 1.66), (13.6, 2.05), (13.62, 2.5)]                # one full roll in an S; its tip is round, its tail hooks over into the curl
# the graver's V at its end, its point to the muzzle: the roll ends in it, and lies on the round tongue that runs on. (line, widths, depths)
LEAF_CUTS = [([(12.72, 3.0), (12.25, 3.2), (11.75, 3.6), (11.2, 4.12)], [.2, .22, .2, .12], [.3, .3, .2, .04]),
             ([(12.72, 3.0), (12.4, 2.55), (12.1, 2.1), (11.75, 1.83), (11.35, 1.72)], [.2, .24, .26, .26, .2], [.3, .34, .36, .34, .2]),
             ([(2.3, 5.1), (2.85, 4.88), (3.45, 4.95), (3.8, 5.3)], [.14, .2, .2, .14], [.05, .2, .2, .05])]      # and the small curl its tail ends in
# the same roll on view 1's flank, seen from below in view 2: a long leaf. Its V opens to the muzzle right at its pointed end, a line follows
# its rim, and a fold crosses its tail
LEAF_TIP = [(12.3, 1.75), (13.0, 1.56), (13.7, 1.62), (14.3, 1.9), (14.75, 2.3), (14.75, 2.3), (14.55, 2.95), (14.0, 3.6), (13.3, 4.0), (12.6, 3.9)]
LEAF_ON = {-1: 0, 1: .45}              # mm nearer the muzzle it ends on the left and on the right head
LEAF_LINES = [([(14.3, 2.12), (14.05, 2.5), (13.65, 2.85), (13.15, 3.1), (12.5, 3.25)], [.2, .26, .26, .22, .12], [.3, .36, .34, .24, .03]),
              ([(14.3, 2.12), (13.8, 1.92), (13.2, 1.82), (12.5, 1.84), (11.7, 2.0), (10.9, 2.25), (10.0, 2.5)], [.18, .22, .22, .22, .2, .18, .12], [.3, .28, .26, .24, .2, .14, .03])]
TAIL_FOLD = [(7.35, 2.0), (6.75, 2.5), (6.0, 2.85), (5.2, 3.05)]
TAIL_ON = {-1: .65, 1: -.3}
# its lower edge hangs over the forehead from the tail to the tip: both heads alike in view 2
EDGE = [(7.2, 1.76), (7.7, 2.07), (8.4, 2.24), (9.15, 2.26), (9.9, 2.1), (10.7, 1.84), (11.4, 1.62), (12.05, 1.48), (12.7, 1.47), (13.25, 1.66), (13.6, 2.05), (13.66, 2.35)]
EDGE_FOOT = -.34                       # mm: the gutter under it
HORN_BEAD = {-1: (13.66, 3.2), 1: (13.25, 3.82)}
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
# The snout from the front, traced line by line in view 2's pixels for either head (-1 left, 1 right) and laid on the map through its
# camera: ONE smooth body. Its foot is the nose plate, with a hooked notch in its cheek side and a slit at the tip; its stem goes up
# and rolls over into a round boss, whose end lies in it as a comma's head. h < 0 lies on view 1's flank
PLATE = {-1: [(15.0, -.1), (15.0, -.1), (15.4, .3), (15.6, 1.0), (15.58, 2.1), (15.53, 3.17), (15.75, 3.93), (16.43, 4.44), (17.38, 4.55), (18.2, 4.2), (18.72, 3.5), (18.95, 2.72),
              (19.02, 1.6), (19.15, .3), (19.2, -.9), (19.12, -1.8), (18.75, -2.3), (18.2, -2.3), (17.6, -1.8), (17.1, -1.32), (17.1, -1.32), (17.6, -1.08), (17.87, -.8), (17.65, -.42),
              (17.0, -.28), (15.9, -.24)],
         1: [(14.55, -.5), (14.55, -.5), (15.3, -.15), (15.85, .25), (16.05, .8), (15.85, 1.6), (15.3, 2.45), (15.18, 3.4), (15.73, 4.03), (16.53, 4.29), (17.3, 4.13), (17.82, 3.44),
             (18.07, 2.29), (18.38, 1.2), (18.68, .02), (18.95, -1.3), (19.0, -2.4), (18.6, -3.1), (18.0, -3.3), (17.55, -3.05), (17.2, -2.5), (16.8, -1.6), (16.4, -1.05),
             (15.86, -.8), (15.13, -.84)]}
BOSS = {-1: [(15.58, 2.3), (15.53, 3.17), (15.75, 3.93), (16.43, 4.44), (17.38, 4.55), (18.2, 4.2), (18.72, 3.5), (18.95, 2.72), (18.8, 2.05), (18.2, 1.7), (17.06, 1.55), (16.0, 1.68)],
        1: [(15.55, 1.95), (15.3, 2.45), (15.18, 3.4), (15.73, 4.03), (16.53, 4.29), (17.3, 4.13), (17.82, 3.44), (18.08, 2.29), (18.05, 1.6), (17.4, 1.25), (16.4, 1.35)]}
# the foot of the snout is a flat bright face; the notch cut into its upper rim: a hook on the left head, a steep V on the right
NOTCH = {-1: [(15.5, .98), (16.3, 1.3), (17.1, 1.28), (17.78, .85), (17.78, .85), (17.35, .6), (16.8, .58), (16.2, .58), (15.6, .48)],
         1: [(17.7, 1.5), (17.02, 1.5), (17.2, .6), (17.66, .02), (17.66, .02), (17.88, .6)]}
CURL_LINE = {-1: [(17.0, 3.45), (16.98, 3.0), (17.12, 2.55), (17.5, 2.24), (18.1, 2.1), (18.65, 2.24), (19.0, 2.6)],
             1: [(18.2, 2.0), (17.69, 1.75), (17.05, 1.83), (16.45, 2.16), (16.1, 2.76), (16.15, 3.4)]}
NOSTRIL = {-1: [(18.05, -1.84), (18.5, -1.74), (19.0, -1.72), (19.3, -1.74)], 1: [(19.0, -1.62), (18.5, -1.54), (18.08, -1.75), (17.95, -2.3), (18.0, -2.9)]}
CURLED_1 = [(15.55, 3.7), (15.7, 2.95), (16.2, 2.4), (17.0, 2.15), (17.9, 2.1), (18.55, 2.35), (18.9, 2.95), (18.75, 3.8), (18.2, 4.6), (17.3, 5.0), (16.4, 4.95), (15.8, 4.45)]
CURL_LINE_1 = [(18.75, 3.3), (18.45, 2.72), (17.8, 2.5), (17.15, 2.75), (16.95, 3.3), (17.15, 3.85), (17.6, 4.1)]
FLAT = {-1: -.6, 1: -1.1}            # h of the foot's middle
BED, PLATE_TOP, BOSS_TOP = -.22, .3, .74   # mm, the ground of the pockets round the snout's body, its plate's top, and its boss's
CROWN_EYE = {-1: (13.84, -.3), 1: (13.72, -.25)}                              # the ringed disc on the brow lies a little across
BROW_CORD = [(13.3, .55), (13.6, .9), (14.1, 1.08), (14.77, .98), (15.45, 1.0)]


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
    m.lay(grown(EYE_CELL, .08), .3, .75)
    m.ball(CURL, (.95, .95), .0)
    rise = np.clip((m.H - 9.5) / 3.5, 0, 1)                                       # the folds run out shallow towards the wrist
    m.z = np.maximum(m.z, GROUND + .4 * rise * rise * (3 - 2 * rise))
    m.soften(VALLEY)
    m.hollow(curve(MOUTH), .55)
    under(m)
    m.z = m.z - .45 * np.exp(-(np.hypot(m.X - CURL[0], m.H - CURL[1]) / .88) ** 6)        # room round the curl
    m.ball(CURL, (.62, .62), .5)
    rope(m, TENDRIL, [.42, .36, .3, .26, .2], .42)
    roll(m)
    # the eye on the flank: a drop cut free round its ball
    m.hollow(curve(LID), .3, 1.2)
    r = np.hypot(m.X - EYE[0], m.H - EYE[1])                                      # a raised disc, a little domed
    m.z = np.maximum(m.z, np.where(r < .8, np.minimum(.3 + .12 * (1 - (r / .8) ** 2), -.45 + 2.6 * (.8 - r)), -9))
    # the fan: a hollow round its bead, the bead
    r = np.hypot(m.X - FRILL_BEAD[0], m.H)
    m.z = m.z - .18 * np.exp(-(r / 1.0) ** 4)
    m.ball(FRILL_BEAD, (.62, .74), .16)
    m.soften(.03)
    seams(m)
    flanks = muzzle(m, side, 1), muzzle(m, side, -1)
    for f in flanks:
        crisp, front = gaussian_filter(sloped(f.z, 1.8), .045 / GRID), ease((f.X - 14.4) / .8)
        f.z = gaussian_filter(sloped(f.z, 1.8), .05 / GRID)
        f.z = f.z + front * (crisp - f.z)                                        # the snout's plate keeps its edge
        if f is flanks[0]:                                                       # the comma's outer wall stood too steep for the clay's grid
            near, _ = f.from_line(curve(CURL_LINE[side], closed=False))
            f.z = f.z + np.exp(-(near / .5) ** 4) * (gaussian_filter(sloped(f.z, 1.25, .6), .05 / GRID) - f.z)
    two, one = (f.folded() for f in flanks)
    h = np.arange(two.shape[1]) * GRID
    X, H = np.meshgrid(m.x, h, indexing='ij')
    return m.x, h, two - scales(X, H, 1, side), one - scales(X, H, -1, side)


def under(m: Map) -> None:
    """The gutter all round the roll: the head dips to its foot, deepest along the forehead, so the roll is undercut for the eye."""
    line = curve(HORN)
    out = m.swell(line) == 0
    near, _ = m.from_line(np.vstack([line, line[:1]]))
    low = EDGE_FOOT
    dip = low + 1.5 * np.clip(near - .12, 0, None) ** 1.15 + .25 * ease((m.H - 3.0) / 1.0)
    m.z = np.where(out & (near < 1.2), np.minimum(m.z, dip), m.z)


def seams(m: Map) -> None:
    """The graver's line at the foot of the forms: along the roll's lower and upper edge, the folds of the jaw and the flower's petals."""
    def beside(line, by):
        q = curve(line, closed=False)
        t = np.gradient(q, axis=0)
        return q + by * np.stack([-t[:, 1], t[:, 0]], 1) / np.linalg.norm(t, axis=1)[:, None]
    m.cut(beside(EDGE, -.1)[::6], [.14, .2, .22, .22, .2, .14], [.04, .16, .18, .18, .16, .04])
    m.cut(beside(HORN[:9], .1)[::6], [.14, .2, .2, .2, .14], [.03, .14, .15, .14, .03])
    m.cut(JAW[2:7], [.16, .22, .24, .22, .16], [.04, .16, .18, .16, .04])
    m.cut(FRILL[:11], [.14, .18, .2, .2, .2, .18, .14], [.04, .12, .14, .15, .14, .12, .04])


def roll(m: Map) -> None:
    """The long roll over the brow: a full round body in an S, steep at both edges, highest along its middle."""
    top = .55 + .25 * ease((m.X - 3.0) / 4.0)
    t = m.swell(grown(HORN, .02))
    high = top - EDGE_FOOT
    m.z = np.maximum(m.z, np.where(t > 0, EDGE_FOOT + high * np.tanh(1.3 * t / high), -9))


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
    """The head's map with its snout, its ringed disc and its graver's work, as one flank has it."""
    m = copy(base)
    if flank > 0:
        for n, (line, width, depth) in enumerate(LEAF_CUTS):
            m.cut(np.array(line) - ((.5, 0) if side > 0 and n < 2 else (0, 0)), width, depth)     # the right head's V stands 0.5 back, clear of its bead
    else:
        on = np.array([LEAF_ON[side], 0])
        t = m.swell(curve(np.array(LEAF_TIP) + on))
        m.z = np.where(t > 0, np.maximum(m.z, EDGE_FOOT + 1.0 * np.tanh(1.3 * t)), m.z)
        m.soften(.05)
        for line, width, depth in LEAF_LINES:
            m.cut(np.array(line) + on, width, depth)
        m.cut(np.array(TAIL_FOLD) + (TAIL_ON[side], 0), [.14, .22, .22, .12], [.05, .24, .22, .03])
        m.cut(*LEAF_CUTS[2])
    if flank < 0:
        m.lay(curve(CURLED_1), .2, 1.5)
        m.z = m.z - .08 * np.exp(-(np.hypot(m.X - 17.75, m.H - 3.3) / .7) ** 4)     # the tongue lies lower than the band round it
        m.cut(CURL_LINE_1, [.24, .28, .3, .3, .28, .24, .2], [.1, .24, .28, .28, .24, .14, .03])
    front = ease((m.X - 14.6) / .8)                                              # the muzzle's grooves are worn round: no teeth where forms meet
    m.z = m.z + front * (gaussian_filter(m.z, .09 / GRID) - m.z)
    body = curve(on_flank(PLATE[side], flank))
    bed = ease((m.X - 14.9) / .5) * ease((19.3 - m.X) / .4) * ease((3.3 - np.abs(m.H)) / .6)
    if flank > 0:                                                                # and a groove round the boss, where the lip lies close
        near, _ = m.from_line(np.vstack([body, body[:1]]))
        bed = np.maximum(bed, np.exp(-(near / .4) ** 4) * (m.H > 0))
    m.z = m.z + bed * (np.minimum(m.z, BED) - m.z) * (m.swell(curve(CURLED_1)) == 0 if flank < 0 else 1)
    if flank > 0:
        q = np.hypot((m.X - HORN_BEAD[side][0]) / .42, (m.H - HORN_BEAD[side][1]) / .84)
        m.z = np.where(q < 1.55, np.minimum(m.z, -.15 + 1.6 * np.maximum(q - 1.2, 0)), m.z)     # the oval bead beside the roll's end, free all round
        m.ball(HORN_BEAD[side], (.42, .84), .5)
    m.soften(.05)
    m.lay(grown(on_flank(PLATE[side], flank), .05), PLATE_TOP, 2.4, foot=BED)
    foot = (m.swell(body) > 0) * ease((1.15 - flank * m.H) / (.4 if side < 0 else .9)) * ease((m.X - 14.8) / .8)     # the head's round taken out of it: one flat face
    m.z = m.z + foot * np.minimum(.8 * (flank * m.H - FLAT[side]) ** 2 / (2 * ROUND), .28)
    m.hollow(curve(on_flank(NOTCH[side], flank)), .36, 3.0)
    if flank > 0:
        t = m.swell(grown(BOSS[side], .02))                                      # the boss swells out of the same body: no step to its stem
        m.z = np.where(t > 0, np.maximum(m.z, PLATE_TOP - .5 + (BOSS_TOP - PLATE_TOP + .5) * np.tanh(1.15 * t)), m.z)
    disc(m, np.array(on_flank([CROWN_EYE[side]], flank)[0]), side < 0 < flank)
    m.soften(.04)
    if flank > 0:
        m.cut(CURL_LINE[side], [.18, .28, .36, .38, .38, .34, .24], [.04, .16, .25, .28, .28, .25, .15])
    m.cut(on_flank(NOSTRIL[side], flank), [.2, .28, .3, .26], [.2, .4, .42, .25])
    rays(m, flank)
    m.soften(.03)
    return m


def disc(m: Map, at: np.ndarray, cord: bool) -> None:
    """The ringed disc beside the forehead: raised in its socket, a ring with a hole."""
    r = np.hypot((m.X - at[0]) / .92, m.H - at[1])
    m.z = np.where(r < .98, np.minimum(m.z, -.34 + 2.2 * np.maximum(r - .8, 0)), m.z)
    m.z = np.maximum(m.z, np.where(r < .72, np.minimum(.2, -.34 + 3.2 * (.72 - r)) - .3 * np.exp(-(r / .25) ** 6), -9))
    if cord:                                                                     # the brow's fold runs from it to the snout: on the left head only
        rope(m, BROW_CORD, [.12, .24, .27, .24, .12], -.05)


RAYS = np.linspace(100, 258, 13)       # degrees round the fan's bead: the graver's lines between it and the fan's scalloped edge


def rays(m: Map, flank: int) -> None:
    rng = np.random.default_rng(7)
    for a in RAYS:
        w, near, far = np.radians(a + rng.uniform(-3, 3)), rng.uniform(.72, .8), rng.uniform(1.6, 2.35)
        way = np.array([np.cos(w), flank * np.sin(w)])
        m.cut([np.array(FRILL_BEAD) + r * way for r in (near, .5 * (near + far), far)], [.17, .15, .1], [.18, .17, .05])


SCALE, SCALE_WIDE, SCALE_ROW = .085, .56, .3     # mm: how deep a scale's edge is cut (polishing takes about .03), and their places
# single punch marks low on the forehead, h below the face's middle: the place on the map in view 2
MARKS = {-1: [(10.1, -1.4), (10.65, -1.2), (11.2, -1.3), (11.6, -1.22), (12.0, -1.45), (12.35, -1.2), (13.0, -1.25)],
         1: [(9.0, -1.15), (9.8, -1.62), (10.3, -1.47), (9.98, -1.05), (10.48, -.95), (11.0, -1.05), (11.42, -1.4), (11.85, -1.2), (12.25, -1.2), (10.1, -.48), (10.75, -.45), (9.7, -.15)]}


def scales(X: np.ndarray, H: np.ndarray, flank: int, side: int) -> np.ndarray:
    """The forehead's fine flat scales, cut only in the hollow under the roll, and the punch marks below: mm to take away."""
    rng, out = np.random.default_rng(33), np.zeros(X.shape)
    if flank > 0:
        for row, h in enumerate(np.arange(.1, 2.1, SCALE_ROW)):
            for x in np.arange(8.9, 13.2, SCALE_WIDE) + (SCALE_WIDE / 2 if row % 2 else 0):
                u, v = X - x - rng.normal(0, .03), (H - h - rng.normal(0, .025)) * .9
                r, a = np.hypot(u, v), np.arctan2(v, u)
                out = np.maximum(out, SCALE * np.exp(-((r - .27) / .055) ** 2) * ease((np.cos(a) + .3) / .4))
        out *= np.clip((13.0 - X) / .5, 0, 1) * np.clip((X - 8.7) / .5, 0, 1) * ease((H - .0) / .5)
        out *= ease((np.interp(X, *np.array(EDGE).T) - .2 - H) / .25)
    for x, h in on_flank(MARKS[side], flank):
        out = np.maximum(out, .11 * ease((.2 - np.abs(X - x) * .8 - np.abs(H - h)) / .1))
    return out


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
