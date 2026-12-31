"""The beast's head of the met446732 kada as one relief over its rough form.

The head's skin is unrolled: x mm from the collar to the muzzle along the head's axis, h mm round it from the middle of the face
(h = 0) to the middle of the wrist side (h = HALF). Both museum views were laid on that map (unroll.py draws it): view 2
shows one half, view 1 the other, and their folds lie on each other. Every form is one closed outline read there; it swells from
its outline like a skin under pressure, so its edge is where the photo has it and its crown follows its own width. Where forms
meet the higher one wins and the valley between is soft. The cuts come last.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import trimesh
from matplotlib.path import Path as Outline
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

ROUND = 5.2                            # mm, the head's middle radius: h = ROUND * angle
HALF = 15.54                           # mm from the middle of the face to the middle of the wrist side
MIDDLE = -.8                           # mm, the face's middle against the hoop's plane, on the map
# the half of view 1 is a little wider at the horn than the half of view 2: h there, and where it lies round the head
OTHER = ([-9, 0, 2.2, 4.9, 6.4, HALF], [-9.8, MIDDLE, 1.45, 6.0, 7.9, HALF - MIDDLE])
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
CROWN = twin([(7.55, 0), (7.75, .7), (8.3, 1.5), (9.3, 2.2), (11, 2.3), (12.6, 2.0), (13.4, 1.5), (13.6, .8), (13.65, 0)])
CURL = (8.12, 1.22)                    # the ball beside the fan, end of the horn's tendril
TENDRIL = [(6.9, 2.35), (7.2, 1.75), (7.42, 1.2), (7.75, .72), (8.2, .52), (8.65, .7), (8.86, 1.15), (8.75, 1.65)]
HORN = [(2.12, 5.0), (2.12, 4.4), (2.45, 3.8), (3.2, 3.25), (4.4, 2.8), (5.8, 2.4), (7.1, 2.02), (8.1, 2.2), (9.1, 2.28), (10.1, 2.1),
        (11.1, 1.82), (12.1, 1.62), (13.0, 1.72), (13.65, 2.15), (13.85, 2.7), (13.72, 3.5), (13.65, 4.3), (13.2, 5.0), (12.3, 5.42),
        (11.2, 5.45), (10.1, 5.2), (9.1, 4.82), (8.0, 4.42), (6.8, 4.2), (5.6, 4.28), (4.7, 4.5), (4.1, 4.42), (3.5, 4.2), (2.9, 4.28),
        (2.5, 4.7), (2.35, 5.2)]
LEAF_CUTS = [[(13.3, 2.95), (12.9, 2.6), (12.5, 2.3), (12.15, 2.02)]]          # one short cut
HORN_BEAD = (14.0, 3.45)
BEAD_RING = [(13.95, 2.35), (14.4, 2.75), (14.55, 3.45), (14.4, 4.2), (13.95, 4.75)]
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
SNOUT = twin([(14.95, 0), (15.2, .5), (15.75, .85), (15.85, 1.6), (15.95, 2.5), (16.1, 3.4), (16.8, 4.0), (17.7, 3.6),
              (18.5, 2.6), (19.0, 1.4), (19.2, .7), (19.25, 0)])
# the nostrils are not a pair, view 2 has them side by side: a full curl on its own half, one hooked notch on view 1's
CURLED = [(15.75, 3.85), (15.9, 3.05), (16.55, 2.45), (17.35, 2.1), (18.1, 2.3), (18.35, 3.05), (18.1, 3.95), (17.5, 4.65), (16.7, 4.85), (16.05, 4.55)]
CURL_LINE = [(16.75, 3.35), (16.45, 2.75), (17.1, 2.2), (17.95, 2.1), (18.45, 2.75), (18.35, 3.7), (17.8, 4.5), (17.0, 4.95), (16.15, 4.8)]
NOTCHED = [(18.75, 2.75), (18.2, 2.75), (17.65, 2.4), (17.35, 1.75), (17.5, 1.1), (18.05, .9), (17.95, 1.5), (18.25, 2.1)]
CROWN_EYE = (14.2, 0)
BROW_CORD = [(13.35, .75), (13.75, 1.1), (14.3, 1.28), (14.9, 1.22), (15.45, 1.2), (15.75, 1.55), (15.8, 2.2), (15.82, 3.0)]


SADDLE = np.array(twin([(13.0, 0), (13.0, 5.6), (14.5, 5.6), (16.6, 4.6), (18.9, 3), (18.9, 0)]))


def grown(points, by: float) -> np.ndarray:
    from shapely.geometry import Polygon
    return np.array(Polygon(curve(points)).buffer(0).buffer(by).exterior.coords)


def rope(m: Map, line, half, top: float, foot: float = GROUND) -> None:
    """A round cord along a line; its half width may change along it."""
    near, share = m.from_line(curve(line, closed=False))
    w = np.interp(share, np.linspace(0, 1, len(np.atleast_1d(half))), np.atleast_1d(half))
    m.z = np.maximum(m.z, np.where(near < w, foot + (top - foot) * np.sqrt(np.clip(1 - (near / w) ** 2, 0, 1)), -9))


@lru_cache(maxsize=1)
def halves(long: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(x, h, the heights of view 2's half, of view 1's half)."""
    m = Map(long)
    for at, half, top in RINGS:
        m.z = np.maximum(m.z, np.where(abs(m.X - at) < half, GROUND + (top - GROUND) * np.sqrt(np.clip(1 - ((m.X - at) / half) ** 2, 0, 1)), -9))
    m.lay(SADDLE, -.16, .8)
    m.ball((16.0, 1.9), (1.0, 1.7), .0)
    m.lay(grown(THROAT, .08), .2, .85)
    m.lay(curve(FRILL), -.12, 1.3)
    m.lay(curve(CROWN), .3, .9)
    m.lay(grown(JAW, .06), .2, .7)
    m.lay(grown(LIP, .08), .28, .8)
    for line, top, full in WAVES:
        m.lay(grown(line, .1), top, full)
    m.lay(curve(SNOUT), .38, .6)
    rope(m, [(14.6, 0), (15.6, 0), (16.8, 0), (18.0, 0), (18.9, 0)], [.5, .7, .9, .8, .6], .2)       # the snout's bridge, from the small eye to the tip
    m.lay(grown(HORN, .32), -.38, 2.0)                                          # the ledge the horn lies on
    m.lay(grown(EYE_CELL, .08), .3, .75)
    m.lay(grown(HOOK_BALL, .15), .4, .95)
    m.ball(CURL, (.95, .95), .0)
    rope(m, TENDRIL, [.42, .36, .3, .26, .2], .16)
    m.lay(grown(HORN, .05), .85, 1.05)
    rise = np.clip((m.H - 9.5) / 3.5, 0, 1)                                       # the folds run out shallow towards the wrist
    m.z = np.maximum(m.z, GROUND + .4 * rise * rise * (3 - 2 * rise))
    m.soften(VALLEY)
    m.hollow(curve(MOUTH), .55)
    m.ball(CURL, (.5, .5), .22)
    m.ball(HORN_BEAD, (.32, .62), .12)
    m.ball(HORN_BEAD, (1.0, 1.75), -.06)
    rope(m, BEAD_RING, [.12, .22, .26, .22, .12], -.05)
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
    rope(m, BROW_CORD, [.12, .24, .28, .26, .22, .16], -.12)
    m.soften(.045)
    for line in LEAF_CUTS:
        m.cut(line, [.3, .32, .3, .22], [.12, .3, .26, .06])
    rng = np.random.default_rng(7)
    for a in np.linspace(104, 176, 7):
        w = np.radians(a + rng.uniform(-2, 2))
        for sign in (1, -1):
            way = np.array([np.cos(w), sign * np.sin(w)])
            m.cut([np.array(FRILL_BEAD) + .75 * way, np.array(FRILL_BEAD) + rng.uniform(1.5, 2.2) * way], [.18, .15, .1], [.12, .1, .02])
    common = m.z.copy()
    m.lay(curve(CURLED), .62, 1.1)
    m.soften(.07)
    m.cut(CURL_LINE, [.26, .34, .38, .34, .24], [.05, .22, .3, .26, .06])
    m.soften(.03)
    curled, m.z = m.folded(), common
    m.hollow(curve(NOTCHED), .42, 1.5)
    m.soften(.06)
    notched = m.folded()
    # they are one skin along the middle
    share = ease((np.arange(curled.shape[1]) * GRID - .3) / .6)
    middle = np.minimum(curled, notched)
    curled, notched = middle + share * (curled - middle), middle + share * (notched - middle)
    h = np.arange(curled.shape[1]) * GRID
    X, H = np.meshgrid(m.x, h, indexing='ij')
    return m.x, h, curled - scales(X, H), notched - pits(X, H)


def scales(X: np.ndarray, H: np.ndarray) -> np.ndarray:
    """The crown's fine overlapping scales, view 2's side: mm to take away."""
    rng, out = np.random.default_rng(33), np.zeros(X.shape)
    for row, h in enumerate(np.arange(.1, 2.2, .24)):
        for x in np.arange(8.4, 13.5, .42) + (.21 if row % 2 else 0):
            u, v = X - x - rng.normal(0, .02), H - h - rng.normal(0, .02)
            r, a = np.hypot(u, v), np.arctan2(v, u)
            arc = np.exp(-((r - .22) / .055) ** 2) * (np.cos(a) > -.25)
            out = np.maximum(out, .026 * arc * np.clip((13.4 - X) / .5, 0, 1) * np.clip((X - 8.3) / .5, 0, 1))
    return out


def pits(X: np.ndarray, H: np.ndarray) -> np.ndarray:
    """Two loose rows of small three-cornered punch marks, view 1's side."""
    rng, out = np.random.default_rng(5), np.zeros(X.shape)
    for h, first in ((.85, 9.9), (1.3, 10.3)):
        for x in np.arange(first, 13.3, .58):
            u, v = X - x - rng.normal(0, .09), H - h - rng.normal(0, .08)
            a = rng.uniform(.09, .13)
            out = np.maximum(out, .11 * np.clip(1 - np.maximum(-u, .5 * u + .87 * abs(v)) / a, 0, 1))
    return out


def height(x: np.ndarray, turn: np.ndarray, long: float, forward: float = 0.0) -> np.ndarray:
    """mm over the head's outline at x mm along the axis and `turn` radians round it (0 away from the wrist, + to view 1).
    The face lies `forward` mm nearer the mouth than drawn, the collar where it was."""
    gx, gh, two, one = halves(long)
    y = (turn + np.pi) % (2 * np.pi) - np.pi
    y = y * ROUND
    lower = y < MIDDLE
    h = np.where(lower, MIDDLE - y, np.interp(y, OTHER[1], OTHER[0]))
    h = np.where(h > HALF, 2 * HALF - h, h)                                     # past the wrist side's middle: the other half
    crossed = lower & (MIDDLE - y > HALF)
    front = np.clip((x - long + 2.0) / 2.0, 0, .98)
    dome = .35 * (1 - np.sqrt(1 - front ** 2))                                 # the front is a dome, no cut barrel
    x = x - forward * ease((x - 2.2) / 5.8)
    at = [np.clip(x, 0, long) / GRID, np.abs(h) / GRID]
    return np.where(lower & ~crossed, map_coordinates(two, at, order=1, mode='nearest'), map_coordinates(one, at, order=1, mode='nearest')) - dome


def modelled(rings: np.ndarray, long: float, forward: float = 0.0) -> np.ndarray:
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
    return even + height(x, turn, long, forward)[..., None] * out
