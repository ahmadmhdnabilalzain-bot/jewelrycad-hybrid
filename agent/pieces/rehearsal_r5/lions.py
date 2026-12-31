"""The lion heads of rehearsal_r5: relief on the skin of a block, one closed surface, no loose bodies.

A head is a block along the centre line from the beaded neck ring (a = 0) to the nose (a = LENGTH). `a` runs along the
block, `b` round its section, both in mm; b = 0 is the middle of the outer face, |b| about 4 its edges, then the side
faces down to the wrist. `relief(a, b)` is the height over the block. Read on the museum's views 19.111.2_5, _6 and _2.
"""
from __future__ import annotations

import math
from functools import lru_cache

import manifold3d as m3d
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter

LENGTH = 7.6                 # neck ring to end face (photo: as the old collars)
HALF_W, HALF_H, CORNER = 4.12, 3.75, 1.0
NOSE_OUT = 1.3                # the snout leans out over the hinge by this
STEP = .055                  # mm between points: under the printer's 0.1 mm detail bar
SOFT, FINE = .95, 4           # points the relief is smoothed by; how much finer it is drawn first: no saw teeth
PEAR = (3.6, 2.9)            # the diamond on the brow
PEAR_A = 1.75                # its middle, from the neck ring


def _smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def _dome(d, r, h):
    """A round-topped hill: h high at d = 0, gone at d = r."""
    return h * np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1))


def _resample(points, step):
    p = np.asarray(points, float)
    at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    fine = CubicSpline(at, p)(np.linspace(0, at[-1], 400))
    at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]
    s = np.linspace(0, at[-1], max(2, round(at[-1] / step) + 1))
    return np.c_[np.interp(s, at, fine[:, 0]), np.interp(s, at, fine[:, 1])]


def _laid(h, over):
    """A form laid on the ground: it rises from sunken ground too, without a step at its foot."""
    return np.maximum(h, np.minimum(h, 0) + over)


def _near(a, b, points):
    d = np.full(a.shape, 9.0)
    for pa, pb in points:
        d = np.minimum(d, np.hypot(a - pa, b - pb))
    return d


def _beads(a, b, line, size, pitch=1.12):
    return _dome(_near(a, b, _resample(line, size * pitch)), size / 2, size * .68)


def _ridge(a, b, line, width, height):
    return height * np.clip(1 - (_near(a, b, _resample(line, .03)) / (width / 2)) ** 2, 0, 1) ** .7


BROW = ((4.0, .8), (3.45, 1.55), (3.3, 2.45), (3.55, 3.35), (4.3, 4.0), (5.1, 4.1))
JOWL = ((6.88, 1.85), (6.92, 2.6), (6.75, 3.5), (6.2, 4.5), (5.4, 5.5), (4.2, 6.2), (3.0, 6.5))
CREASE = ((6.12, 2.05), (6.24, 2.7), (6.05, 3.4), (5.6, 4.1))
MANE = (((1.75, 6.0), (2.3, 7.1), (3.4, 8.0), (4.6, 8.5), (5.8, 8.6)), ((1.2, 7.3), (1.7, 8.3), (2.5, 9.0)),
        ((3.2, 7.1), (4.4, 7.2), (5.6, 6.9), (6.8, 6.0)),
        ((2.9, 7.75), (4.2, 7.95), (5.6, 7.7)), ((1.15, 5.6), (1.5, 6.9), (2.3, 8.0)))
EYE = (4.75, 2.5)
FOLD = ((5.2, 1.55), (5.52, 2.2), (5.55, 3.0), (5.2, 3.75))
EAR = (1.8, 4.5)
SPOOL = (4.3, 12.0, 3.1)     # the scooped foot at the wrist: middle (a, b), radius


def _ground(a, b, plain):
    """The big masses: skull over the rail, a muzzle rounded in plan and at its front edge, the head over the neck."""
    g = .3 * _smooth(a, .9, 1.8) * (1 - _smooth(b, 3.6, 6.0))
    g = g - .8 * (1 - np.sqrt(1 - np.clip((a - 7.0) / .62, 0, 1) ** 2)) * (1 - _smooth(b, 4.2, 6.0))
    g = g + .5 * np.clip(1 - np.hypot((a - 6.2) / 1.25, (b - 2.5) / 1.6) ** 2, 0, 1) ** 1.5
    if not plain:
        line = _resample(JOWL, .1)[::-1]
        edge = np.interp(a[0] if a.ndim > 1 else a, line[:, 0], line[:, 1])
        g = g + .32 * (1 - _smooth(b - edge, -.25, .15)) * _smooth(b, 3.6, 4.8) * _smooth(a, 1.8, 3.0)
    return g


def relief(a: np.ndarray, b: np.ndarray, inner_side: bool = False) -> np.ndarray:
    """Height (mm) over the block at (a, |b|). inner_side: the flank that meets the other head stays plain."""
    b = np.abs(b)
    g = _ground(a, b, inner_side)
    da, db = a - EYE[0], b - EYE[1]
    g = g - .62 * np.clip(1 - np.hypot(da / 1.35, db / 1.45) ** 2, 0, 1) ** .7                 # socket
    up = np.zeros_like(g)
    ball = np.hypot((da + .1 * db) / .62, db / 1.0)
    up = np.maximum(up, _dome(ball, 1, .8))                                                 # the eye bulges
    ring = np.hypot(da - .12, db + .05)
    up = up - .34 * np.clip(1 - ((ring - .38) / .17) ** 2, 0, 1)
    up = np.maximum(up, .95 * np.clip(1 - ((ball - 1.12) / .26) ** 2, 0, 1) ** .6 * _smooth(-da + .15 * db, -.1, .45))   # heavy lid
    rise = _smooth(a, 3.8, 6.7) * (1 - .8 * _smooth(a, 6.75, 7.6))
    half = .7 + .55 * _smooth(a, 3.7, 6.5) - .35 * _smooth(a, 6.8, 7.6)
    up = np.maximum(up, (.5 + 1.3 * rise) * np.clip(1.06 - np.hypot(b, .16) / half, 0, 1) ** .72 * _smooth(a, 3.45, 4.0))   # the wedge of the nose
    up = np.maximum(up, _dome(np.hypot(a - 6.55, b - 1.4), .48, .95))
    up = np.maximum(up, _beads(a, b, CREASE, .42))
    up = np.maximum(up, _ridge(a, b, FOLD, .5, .3))
    up = np.maximum(up, _beads(a, b, BROW, .46))
    up = np.maximum(up, 1.15 * _beads(a, b, JOWL, .5))
    da, db = a - EAR[0], b - EAR[1]                                                          # ears: shells, striped behind
    shape = np.hypot((da + .16 * db) / np.where(da < 0, 1.05, .7), db / np.where(db < 0, 1.35, 2.0))
    stripes = 1 - .3 * (.5 + .5 * np.cos(2 * math.pi * (db - .35 * da) / .56)) * (da < .1)
    cup = .75 * np.clip(1 - np.hypot((da - .6) / .5, db / .85) ** 2, 0, 1)
    up = np.maximum(up, 1.5 * np.clip(1 - shape ** 2, 0, 1) ** .55 * stripes - cup)
    h = g + up
    if not inner_side:
        for line in MANE:
            h = _laid(h, _ridge(a, b, line, .55, .45))
        spool = np.hypot(a - SPOOL[0], b - SPOOL[1])
        h = np.where(spool < SPOOL[2], np.minimum(h, -.55 * np.clip(1 - (spool / SPOOL[2]) ** 2, 0, 1) ** .5), h)
        h = _laid(h, .42 * np.clip(1 - ((spool - SPOOL[2]) / .3) ** 2, 0, 1) ** .6)
        bead = np.round(b / .72) * .72
        h = _laid(h, _dome(np.hypot(a - .45, b - bead), .37, .42) * (b > 2.2))
    return np.maximum(h, -.8) * _smooth(a, -.05, .12)                # never as deep as the block's corner is round: no folds


def block() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(outline (n, 2) of (u, w), outward normals, b) of the plain head, evenly spaced, counter-clockwise."""
    corners = [(-HALF_H + CORNER, -HALF_W + CORNER, 180, 270), (HALF_H - CORNER, -HALF_W + CORNER, 270, 360),
               (HALF_H - CORNER, HALF_W - CORNER, 0, 90), (-HALF_H + CORNER, HALF_W - CORNER, 90, 180)]
    pts, nor = [], []
    for u, w, d0, d1 in corners:
        t = np.radians(np.linspace(d0, d1, 60))
        nor.append(np.c_[np.cos(t), np.sin(t)])
        pts.append(np.array([u, w]) + CORNER * nor[-1])
    p, n = np.concatenate(pts), np.concatenate(nor)
    q = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[p, p[:1]], axis=0), axis=1))]
    s = np.linspace(0, q[-1], round(q[-1] / STEP), endpoint=False)
    at = lambda v: np.c_[tuple(np.interp(s, q, np.r_[v[:, i], v[:1, i]]) for i in (0, 1))]
    outline, normal = at(p), at(n)
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    top = np.interp(0, [-1, 1], [np.interp(0, p[60:180, 1], q[60:180])] * 2)
    return outline, normal, (s - top + q[-1] / 2) % q[-1] - q[-1] / 2


@lru_cache(1)
def _drawn() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(a, b, heights (a, b)) of the head whose outer flank is at b > 0, drawn fine, then smoothed down to the skin's points."""
    n, rows = len(block()[2]), round(LENGTH / STEP) + 1
    round_ = 4 * (HALF_H + HALF_W) - (8 - 2 * math.pi) * CORNER
    a, b = np.linspace(0, LENGTH, (rows - 1) * FINE + 1), round_ * (np.arange(n * FINE) / (n * FINE) - .5)
    fine = np.stack([np.where(b > 0, relief(np.full(len(b), v), b), relief(np.full(len(b), v), b, inner_side=True)) for v in a])
    fine = gaussian_filter(fine, SOFT * FINE, mode=('nearest', 'wrap'))
    return a[::FINE], b[::FINE], fine[::FINE, ::FINE]


def rings(place, side: int):
    """The skin's rings for body.skin. place(a, uw) -> (n, 3) points; side: +1 or -1, the head on that side of the
    middle; its flank towards the other head stays plain."""
    outline, normal, b = block()
    along, across, drawn = _drawn()
    high = [np.interp(b * side, across, row, period=len(b) * (across[1] - across[0])) for row in drawn]
    out = []
    for a, h in zip(along, high):
        lean = NOSE_OUT * _smooth(a, 3.2, LENGTH) * _smooth(outline[:, 0], -1.2, 3.4)
        out.append(place(a + lean, outline + normal * h[:, None] + (0, side * (HALF_W - .08))))
    return out
