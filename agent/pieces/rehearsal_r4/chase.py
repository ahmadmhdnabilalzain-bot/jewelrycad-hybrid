"""The repeating beast head of rehearsal_r4, chased as the goldsmith did: heights (mm) over the tube's unrolled skin.

x runs along the ring towards the ball (0 to PITCH), y round the tube from the crest's middle line; the two flanks mirror.
First the body swells (snout, horns, eye, scroll), then each form grows out of it with a rounded foot. Every place was read
off the museum's view 3 (flanks, outline) and views 0 and 2 (crest); the front head, beside the ball, has places of its own.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.spatial import cKDTree

PITCH, HALF = 13.0, 20.4          # eye to eye (view 3), and half way round the tube
STEP = .05
BACK, FRONT = -2.5, 2.5           # room beyond the unit: collar and snout pass under and over the neighbours
STEEP = 3.                        # how fast a form's side falls to the ground


def smax(a, b, k):
    """The higher of two, their meeting rounded over k mm."""
    t = np.clip(k - np.abs(a - b), 0, None) / k
    return np.maximum(a, b) + t * t * k / 4


def _run(x, at, v):
    return PchipInterpolator(at, v)(np.clip(x, at[0], at[-1]))


class Sheet:
    def __init__(self, step=STEP, x=(BACK, PITCH + FRONT), y=(-1.5, HALF)):
        self.step, self.x, self.y = step, np.arange(*x, step), np.arange(*y, step)
        self.X, self.Y = np.meshgrid(self.x, self.y, indexing='ij')
        self.pts = np.stack([self.X, self.Y], -1).reshape(-1, 2)
        self.body = np.zeros(self.X.shape)
        self.h = self.body.copy()

    def turned(self, at, deg):
        t = np.radians(deg)
        dx, dy = self.X - at[0], self.Y - at[1]
        return dx * np.cos(t) + dy * np.sin(t), -dx * np.sin(t) + dy * np.cos(t)

    def swell(self, at, radii, rise, deg=0):
        """The body itself: a soft hill, no edge."""
        u, v = self.turned(at, deg)
        r = np.clip(np.hypot(u / radii[0], v / radii[1]), 0, 1)
        self.body += rise * (1 + np.cos(np.pi * r)) / 2
        self.h = self.body.copy()

    def lay(self, inside, top, foot=.3, cut=0.):
        """inside: mm within the form's edge; top: its height over the body. foot: rounding at the ground; cut: a chaser's line."""
        self.h = smax(self.h, self.body + top - STEEP * np.clip(-inside, 0, None), foot)
        if cut:
            self.h -= cut * np.clip(1 - ((inside + .05) / .1) ** 2, 0, 1)

    def oval(self, at, radii, deg=0, base=0., rise=1., full=.5, foot=.3, cut=0., egg=0.):
        u, v = self.turned(at, deg)
        v = v / (1 - egg * np.clip(u / radii[0], -1, 1))
        r = np.hypot(u / radii[0], v / radii[1])
        self.lay((1 - r) * min(radii), base + rise * np.clip(1 - r ** 2, 0, 1) ** full, foot, cut)
        return r, u, v

    def line(self, guide, n=400):
        g = np.array(guide, float)
        at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=1))]
        return CubicSpline(at, g)(np.linspace(0, at[-1], n))

    def near(self, pts, reach=4.):
        d, i = cKDTree(pts).query(self.pts, distance_upper_bound=reach)
        return np.minimum(d, reach).reshape(self.X.shape), np.minimum(i, len(pts) - 1).reshape(self.X.shape)

    def cord(self, guide, width, base=0., rise=.6, foot=.25, cut=0., hollow=0.):
        """A rounded band along a line; width (half) and base at even places along it; hollow: a channel in its middle."""
        pts = self.line(guide)
        k = np.linspace(0, 1, len(pts))
        w, b = (_run(k, np.linspace(0, 1, len(v)), v) if len(v) > 1 else np.full(len(k), float(v[0]))
                for v in (np.atleast_1d(width), np.atleast_1d(base)))
        d, i = self.near(pts)
        r = np.clip(d / w[i], 0, 1)
        self.lay(w[i] - d, b[i] + rise * (w[i] / w.max()) ** .5 * (np.sqrt(1 - r ** 2) - hollow * np.clip(1 - (r / .6) ** 2, 0, 1)), foot, cut)

    def volute(self, at, r, start, turns, width, rise=.7, base=.0, hand=1, hollow=.3):
        """A scroll rolled up round `at`: from radius r inwards, ending in a small boss."""
        t = np.linspace(0, 1, 26)
        a = np.radians(start) + hand * 2 * np.pi * turns * t
        q = r * (1 - .74 * t)
        self.cord(np.stack([at[0] + q * np.cos(a), at[1] + q * np.sin(a)], -1), (width, width, width * .8, width * .6), base, rise, .15, .05, hollow)
        self.oval(at, (r * .3, r * .3), 0, base + .1, rise * .9, .5, .12)

    def groove(self, guide, width=.11, deep=.12):
        self.h -= deep * np.clip(1 - (self.near(self.line(guide), 1.)[0] / width) ** 2, 0, 1)

    def plumes(self, guide_in, guide_out, pitch=.42, base=.2, rise=.35, lean=0.):
        """A ribbed leaf's edge: one band between two lines, falling outwards, its ribs rounded and its outer edge scalloped."""
        a, b = self.line(guide_in), self.line(guide_out)
        n = max(3, round(float(np.linalg.norm(np.diff((a + b) / 2, axis=0), axis=1).sum()) / pitch))
        t, q = np.meshgrid(np.linspace(0, 1, 400), np.linspace(0, 1, 40), indexing='ij')
        at = np.linspace(0, 1, 400)
        end = lambda c, v: np.stack([np.interp(v, at, c[:, k]) for k in (0, 1)], -1)
        pts = end(a, t) + q[..., None] * (end(b, np.clip(t + lean * q, 0, 1)) - end(a, t))
        d, k = self.near(pts.reshape(-1, 2), 1.)
        t, q = t.ravel()[k], q.ravel()[k]
        rib = np.abs(np.sin(np.pi * n * t)) ** .7
        wide = np.linalg.norm(a - b, axis=1).mean()
        inside = np.where(d > .06, .06 - d, np.minimum((1 - .16 * (1 - rib) - q) * wide, .3))
        self.lay(inside, base + rise * (1 - .55 * q ** 2) - .2 * (1 - rib) * np.clip(q * 4, .25, 1), .1)

    def row(self, guide, pitch, r, base=.3):
        """Small beads along a line."""
        c = self.line(guide)
        n = int(np.linalg.norm(np.diff(c, axis=0), axis=1).sum() / pitch)
        d, _ = self.near(c[np.linspace(0, len(c) - 1, n).astype(int)], 1.)
        self.lay(r - d, base + np.sqrt(np.clip(r ** 2 - d ** 2, 0, None)), .08)

    def bead(self, at, r):
        self.oval(at, (r, r), 0, .0, r * .95, .5, .35)


def _arc(at, r, a, b, n=9):
    t = np.radians(np.linspace(a, b, n))
    return np.stack([at[0] + r * np.cos(t), at[1] + r * np.sin(t)], -1)


#            every head but the first                                the head beside the ball
PLACES = {False: dict(eye=(9.65, 8.25), eye_r=(3.3, 1.95), turn=116, leaf=(3.9, 11.1), scroll=(9.15, 13.3), c=(3.1, 14.2), fan=(2.5, 9.0),
                      horn=(4.45, 3.75), beads=((12.1, 12.6, 1.0), (6.85, 8.9, .6), (6.3, 12.9, .75), (6.5, 15.5, 1.05), (0., 12.9, .7))),
          True: dict(eye=(8.2, 10.0), eye_r=(3.6, 2.2), turn=112, leaf=(2.9, 11.5), scroll=(6.9, 15.0), c=(1.3, 14.9), fan=(1.2, 9.6),
                     horn=(4.3, 3.7), beads=((5.2, 13.0, .9), (5.3, 9.5, .6), (4.4, 15.7, .9)))}


def _eye(s: Sheet, at, radii, turn, front):
    """A cross-hatched almond standing nearly across the band: lid, beaded rim, and lashes on the ball's side."""
    t = np.radians(turn)
    ring = lambda a, b, lo, hi: [(at[0] + a * np.cos(q) * np.cos(t) - b * np.sin(q) * np.sin(t), at[1] + a * np.cos(q) * np.sin(t) + b * np.sin(q) * np.cos(t))
                                 for q in np.radians(np.linspace(lo, hi, 11))]
    a, b = radii
    u, v = s.turned(at, turn)
    lens = lambda a, b: (1 - np.hypot(u / a, v / b * (1 + .3 * np.clip(np.abs(u / a), 0, 1) ** 3))) * b
    out = 1.35 if front else 1.1
    s.plumes(ring(a + .5, b + .6, -172, -8), ring(a + .7 + out, b + .7 + out, -168, -12), .44 if front else .4, .45, .4, .02)
    s.lay(lens(a + .35, b + .35), .35 + .4 * np.sqrt(np.clip(lens(a + .35, b + .35) / .4, 0, 1)), .2)
    s.row(ring(a + .42, b + .5, -170, -10), .38, .17, .5)
    q = lens(a, b)
    s.h = np.where(q > 0, s.body + .55 + (1.5 if front else 1.15) * np.sqrt(np.clip(1 - (1 - q / b) ** 2, 0, 1)), s.h)
    s.h -= .13 * np.clip(1 - (q / .11) ** 2, 0, 1)
    d1, d2 = (u + v * .25) / .52, (v - u * .12) / .46
    wire = lambda d, p: np.clip(1 - (np.abs(d - np.round(d)) * p / .1) ** 2, 0, 1)
    s.h -= .12 * np.maximum(wire(d1, .52), wire(d2, .46)) * np.clip((q - .2) / .1, 0, 1)


def _horn(s: Sheet, at, front):
    """Shells rolled over one another towards the ball, each lip standing off the one before; a ringed knob on the last
    (front head: the ruby's collar stands on it)."""
    x, y = at
    for dx, dy, a, b, base, rise in ((-.5, .45, 3.3, 2.75, .0, 1.25), (.3, .25, 2.75, 2.25, .6, 1.3), (1.05, .05, 2.15, 1.85, 1.25, 1.15)):
        r, u, v = s.oval((x + dx, y + dy), (a, b), -6, base, rise, .42, .06)
        s.h -= .2 * np.exp(-((1 - r) * b / .16) ** 2) * (r > .9) + .16 * np.exp(-(((1 - r) * b - .55) / .2) ** 2) * (u < .3)      # a lip and its channel
    s.oval((x + 2.45, y - .15), (1.35, 1.25), 0, 1.35, 1.45, .5, .08, .12)
    if not front:
        rr = np.hypot(s.X - x - 2.65, s.Y - y + .2)
        for q in (.35, .72):
            s.h -= .10 * np.clip(1 - ((rr - q) / .09) ** 2, 0, 1)


def _leaves(s: Sheet, at, fan, c):
    """Two lobed leaves side by side, a pleated fan between two curls behind them, and the big scroll towards the wrist."""
    for dy, turn, lean in ((-.75, 184, 1), (.75, 170, -1)):
        r, u, v = s.oval((at[0] + .25 * lean, at[1] + dy), (2.6, 1.15), turn, .1, .8, .5, .2, .05, egg=.12)
        lobes = .5 * (1 + np.cos(2 * np.pi * (u + .9 * np.abs(v)) / .85))
        s.h -= (r < 1) * (.16 * lobes * np.clip(np.abs(v) / .8, 0, 1) + .16 * np.clip(1 - (v / .1) ** 2, 0, 1))
    u, v = s.turned(fan, 180)
    d, a = np.hypot(u, v), np.degrees(np.arctan2(v, u))
    s.lay(np.minimum(2.1 - d, (38 - np.abs(a)) / 57 * d), .25 + .12 * d - .1 * (.5 + .5 * np.cos(np.radians(a) * 2 * np.pi / np.radians(9))) * np.clip(d - .5, 0, 1), .12)
    s.volute((fan[0] + .15, fan[1] - .55), .5, 180, .9, .2, .4, .2, -1, 0)
    s.volute((fan[0] - 1.6, fan[1] + 1.5), .5, 90, .9, .2, .4, .2, 1, 0)
    s.volute(c, 2.35, 20, 1.3, .78, 1.0, .1, 1, .35)
    for k, (dx, dy) in enumerate(((2.9, 1.5), (3.1, .2))):
        s.oval((c[0] + dx, c[1] + dy), (1.4, .65), -60 - 20 * k, .1, .7, .5, .2, egg=.2)


@lru_cache(4)
def unit(front: bool = False, step: float = STEP) -> Sheet:
    """front: the head at the ball: a ruby's collar sits on each horn, and its beak is a solid of its own (beak.py)."""
    s, p = Sheet(step), PLACES[front]
    ex, ey = p['eye']
    s.body += .25 * np.clip((16.5 - s.Y) / 5, 0, 1)
    if not front:
        s.swell((12.5, 0), (4.0, 6.2), 2.2)                                     # the snout, out from under the next head's collar
    s.swell((9.0, 0), (2.4, 5.0), -1.1)                                          # the valley between snout and horns
    s.swell((p['horn'][0], p['horn'][1] + .6), (5., 4.6), .4 if front else .8)
    s.swell((ex, ey), (5.2, 4.2), 1.0 if front else .8, p['turn'])
    s.swell(p['c'], (4.2, 3.4), 1.0)
    s.swell((p['scroll'][0] - .5, p['scroll'][1] + .3), (3.6, 3.0), .7)
    s.swell(p['leaf'], (3.6, 2.6), .7)
    # two feathered collars: behind the ribbed leaf, and behind each horn
    hx, hy = p['horn']
    s.plumes(_arc((hx - .5, hy + .5), 3.0, 240, 78), _arc((hx - .5, hy + .7), 4.5, 236, 88), .38, .5, .4)
    s.plumes(_arc((2.2, 0), 1.75, 262, 98), _arc((2.2, 0), 3.0, 250, 110), .36, .7, .4)
    _leaves(s, p['leaf'], p['fan'], p['c'])
    s.volute(p['scroll'], 1.6, 200, 1.25, .62, 1.0, .15, -1)
    for x, y, r in p['beads']:
        s.bead((x, y), r)
    # the ribbed leaf between the horns: wide and pointed behind, narrow in front
    w = _run(s.X, (.4, 1.7, 3.6, 6.2, 8.3), (-.4, 1.55, 1.3, .9, -.4))
    inside = w - np.abs(s.Y)
    s.lay(inside, .8 + .5 * np.clip(inside / .5, 0, 1) ** .6, .15, .06)
    part = s.Y / np.maximum(w, .3) * 5
    s.h -= .11 * (inside > .25) * np.clip(1 - (np.abs(part - np.round(part)) / .28) ** 2, 0, 1)
    _horn(s, p['horn'], front)
    if front:                                                                   # the pleated foot beside the ball
        s.plumes([(13.3, 14.6), (12.0, 15.2), (10.6, 16.0)], [(13.3, 16.0), (12.0, 16.7), (10.8, 17.3)], .42, .3, .35)
    _eye(s, (ex, ey), p['eye_r'], p['turn'], front)
    if not front:                                                               # the snout: a smooth shield, a flame each side that rolls up
        w = _run(s.X, (8.9, 9.9, 11.2, 12.5, 13.8, 14.6), (-.4, 1.5, 2.25, 2.2, 1.3, -.4))
        s.lay(w - np.abs(s.Y), .35 + .8 * np.sqrt(np.clip(1 - (np.abs(s.Y) / np.maximum(w, .05)) ** 2, 0, 1)), .2, .06)
        s.cord([(13.9, .6), (12.9, 1.6), (11.7, 2.5), (11.0, 3.6), (11.2, 4.75), (12.1, 5.05), (12.6, 4.3), (12.1, 3.85)],
               (.3, .6, .75, .75, .65, .55, .5), (.75, .5, .35, .4, .5), .85, .15, .06, .3)
        s.cord([(13.0, .75), (12.0, 1.1), (10.9, 1.7), (10.0, 2.6)], (.2, .35, .4, .2), (.95, .8, .5, .2), .5, .12, .05)
    return s


def whole(s: Sheet):
    """(x, y over both flanks, heights)."""
    keep = s.y >= -1e-9
    h = s.h[:, keep]
    return s.x, np.r_[-s.y[keep][:0:-1], s.y[keep]], np.concatenate([h[:, :0:-1], h], 1)
