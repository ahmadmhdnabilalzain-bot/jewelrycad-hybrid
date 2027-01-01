"""The repeating beast head of rehearsal_r4, chased as the goldsmith did: heights (mm) over the tube's unrolled skin.

x runs along the ring towards the ball (0 to PITCH), y round the tube from the crest's middle line; the two flanks mirror.
First the body swells (snout, horns, eye, scroll), then each form grows out of it with a rounded foot. Every place was read
off the museum's view 3 (flanks, outline) and views 0 and 2 (crest); the front head, beside the ball, has places of its own.

Floors: polishing takes up to 0.2 mm off (knowledge/decisions/finishes.yaml), a line wants about 0.3 mm of width
(knowledge/expert/cad_workflow/tools.yaml, Cooksons). So no stroke here is closer to the next than FINE mm nor shallower than
DEEP mm. The gold's hatching is finer (0.47 mm on the front eyes, 0.39 on the next): there the floor wins.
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
FINE, DEEP = .55, .2              # mm on the finished piece
NET = .42                         # the eyes' net as drawn; 0.30 to 0.35 is left once the surface is smoothed


def smax(a, b, k):
    """The higher of two, their meeting rounded over k mm."""
    t = np.clip(k - np.abs(a - b), 0, None) / k
    return np.maximum(a, b) + t * t * k / 4


def _run(x, at, v):
    return PchipInterpolator(at, v)(np.clip(x, at[0], at[-1]))


class Sheet:
    def __init__(self, step=STEP, x=(BACK, PITCH + FRONT), y=(-1.5, HALF), mm=1., up=1.):
        """mm, up: how long and how high one unit of the sheet is on the piece, for the floors."""
        self.fine, self.deep, self.up = FINE / mm, DEEP / up, up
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

    def feather(self, root, tip, pitch=0., base=.3, rise=.45, bend=.06, taper=.5):
        """One curved feather: long strokes from the line `root` to the line `tip`, bending along it, each tapering to a round end."""
        a, b = self.line(root), self.line(tip)
        n = max(3, int(np.linalg.norm(np.diff((a + 2 * b) / 3, axis=0), axis=1).sum() / max(pitch, self.fine)))
        t, q = np.meshgrid(np.linspace(0, 1, 500), np.linspace(0, 1, 50), indexing='ij')
        at = np.linspace(0, 1, len(a))
        end = lambda c, v: np.stack([np.interp(v, at, c[:, k]) for k in (0, 1)], -1)
        warp = np.clip(t + bend * q ** 1.7, 0, 1)
        pts = end(a, t) + q[..., None] * (end(b, warp) - end(a, t))
        d, k = self.near(pts.reshape(-1, 2), 1.)
        t, q = t.ravel()[k], q.ravel()[k]
        long_ = 1 - .14 * (.5 + .5 * np.sin(2.4 * np.floor(n * t)))                        # no two strokes end together
        off = np.abs(n * t - np.floor(n * t) - .5) * 2                                    # 0 on a stroke, 1 between two
        half = np.sqrt(np.clip(1 - (np.clip(q / long_ - taper, 0, None) / (1 - taper)) ** 2, 0, 1))
        wide = np.linalg.norm(a - b, axis=1).mean()
        inside = np.where(d > .06, .06 - d, np.minimum(np.minimum((long_ - q) * wide, (half - off) * self.fine / 2 + .12), .3))
        self.lay(inside, base + rise * (1 - .5 * q ** 2) - 1.25 * self.deep * off ** 2 * np.clip(q * 5, .2, 1), .08)

    def hair(self, flow, where, lean=.0):
        """Fine strokes over the bare ground, along the lines flow = constant (mm across them)."""
        g = self.fine * 1.1
        d = np.abs(flow / g - np.round(flow / g)) * 2                                     # 1 in the groove
        self.h -= 1.15 * self.deep * np.clip((d - .35) / .65, 0, 1) ** 1.3 * where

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
PLACES = {False: dict(eye=(9.65, 8.35), eye_r=(3.3, 2.0), turn=101, leaf=(3.6, 11.3), scroll=(9.0, 13.5), c=(3.0, 14.6), fan=(1.9, 9.3),
                      horn=(4.3, 4.15), beads=((12.0, 12.7, 1.05), (6.75, 9.2, .7), (6.55, 12.6, .8), (6.4, 15.7, 1.05), (-.1, 12.9, .85))),
          True: dict(eye=(7.5, 10.2), eye_r=(3.6, 2.15), turn=100, leaf=(2.6, 11.7), scroll=(6.4, 15.3), c=(.9, 15.0), fan=(.7, 9.9),
                     horn=(3.0, 3.9), beads=((5.0, 13.1, .95), (5.1, 9.9, .75), (4.2, 16.0, .95)))}


def _eye(s: Sheet, at, radii, turn, front):
    """A cross-hatched almond standing nearly across the band: lid, beaded rim, and one long feather of lashes towards the ball."""
    t = np.radians(turn)
    ring = lambda a, b, lo, hi: [(at[0] + a * np.cos(q) * np.cos(t) - b * np.sin(q) * np.sin(t), at[1] + a * np.cos(q) * np.sin(t) + b * np.sin(q) * np.cos(t))
                                 for q in np.radians(np.linspace(lo, hi, 11))]
    a, b = radii
    u, v = s.turned(at, turn)
    lens = lambda a, b: (1 - np.hypot(u / a, v / b * (1 + .3 * np.clip(np.abs(u / a), 0, 1) ** 3))) * b
    out = 1.7 if front else 1.35
    s.feather(ring(a + .35, b + .4, -185, 5), ring(a + .9 + out, b + .5 + out, -176, 14), base=.5, rise=.55, bend=.07)
    s.lay(lens(a + .5, b + .45), .4 + .6 * np.sqrt(np.clip(lens(a + .5, b + .45) / .45, 0, 1)), .2)
    s.row(ring(a + .5, b + .48, -172, -8), max(.5, s.fine), .22, .55)
    q = lens(a, b)
    s.h = np.where(q > 0, s.body + .55 + (1.28 if front else 1.2) * np.sqrt(np.clip(1 - (1 - q / b) ** 2, 0, 1)), s.h)
    s.h -= 1.1 * s.deep * np.clip(1 - (q / .15) ** 2, 0, 1)
    wire = lambda d: np.clip((np.abs(d / s.fine - np.round(d / s.fine)) * 2 - .42) / .58, 0, 1)
    c, d = np.cos(np.radians(40)), np.sin(np.radians(40))                                  # the net lies askew to the almond
    s.h -= NET / s.up * np.maximum(wire(u * c + v * d + .04 * v ** 2), wire(v * c - u * d + .03 * u ** 2)) * np.clip((q - .2) / .1, 0, 1)


def _horn(s: Sheet, at, front):
    """A turban: three full rolls of unequal width, each with a crisp undercut, and a round boss (front head: the ruby's collar on it)."""
    x, y = at
    size = .9 if front else 1.
    rings = [((x + dx * size, y + dy), (a * size, b * size), deg) for dx, dy, a, b, deg in
             (((-.05, .35, 3.95, 3.5, 4), (.8, -.35, 3.0, 2.75, -14), (1.3, .25, 2.3, 1.95, 18), (2.45, -.45, 1.35, 1.3, 0)) if front else
              ((-.05, .35, 3.95, 3.5, 4), (.85, .0, 3.0, 2.7, -6), (1.45, -.25, 2.25, 2.1, -12), (2.45, -.45, 1.35, 1.3, 0)))]
    q = []
    for c, (a, b), deg in rings:
        u, v = s.turned(c, deg)
        q.append((1 - np.hypot(u / a, v / b)) * min(a, b))
    for k, (base, rise) in enumerate(((.05, 1.25), (.75, 1.35), (1.45, 1.1))):
        t = np.clip(q[k] / np.maximum(q[k] - q[k + 1], .05), 0, 1)
        roll = np.sqrt(np.clip(1 - (2 * np.clip(.06 + .94 * t ** .85, 0, 1) - 1) ** 2, 0, 1))
        s.lay(q[k], base + rise * roll, .05)
        s.h -= .8 * s.deep * np.exp(-((q[k] + .08) / .12) ** 2)                           # the undercut at its foot
    s.oval(rings[3][0], rings[3][1], 0, 1.6, 1.5, .5, .06, .1)
    if not front:
        rr = np.hypot(s.X - x - 2.65, s.Y - y + .5)
        s.h -= 1.1 * s.deep * np.clip(1 - ((rr - .62) / .17) ** 2, 0, 1)


def _leaf(s: Sheet, at, radii, turn, base, rise, lobe=1.45):
    """A lobed leaf: cupped halves, a midrib's groove, veins that run to the lobes."""
    r, u, v = s.oval(at, radii, turn, base, rise, .5, .2, .05, egg=.15)
    vein = np.abs(((u + .9 * np.abs(v)) / lobe) % 1 - .5) * 2
    s.h -= (r < 1) * 1.2 * s.deep * np.maximum(.8 * np.clip((vein - .66) / .34, 0, 1) * np.clip(np.abs(v) / .6, 0, 1), np.clip(1 - (v / .17) ** 2, 0, 1))


def _flank(s: Sheet, at, fan, c):
    """Leaves, a pleated fan between two curls, and the big scroll towards the wrist, each tucked under the next."""
    _leaf(s, (c[0] - 2.6, c[1] - 1.6), (2.2, 1.1), 62, .0, .7)                            # behind the scroll, towards the next head
    _leaf(s, (c[0] + 2.6, c[1] - 2.1), (2.1, 1.0), -62, .0, .7)
    u, v = s.turned(fan, 184)
    d, a = np.hypot(u, v), np.degrees(np.arctan2(v, u))
    ribs = np.abs((a / 14) % 1 - .5) * 2
    s.lay(np.minimum(2.7 - .15 * ribs - d, (50 - np.abs(a)) / 57 * d), .35 + .14 * d - 1.2 * s.deep * np.clip((ribs - .4) / .6, 0, 1) * np.clip(d - .7, 0, 1), .12)
    _leaf(s, (at[0] + .3, at[1] - .95), (3.0, 1.35), 186, .15, .95)
    _leaf(s, (at[0] - .1, at[1] + 1.0), (2.9, 1.3), 168, .1, .9)
    s.volute((fan[0] + .35, fan[1] - .85), .75, 180, .9, .36, .6, .3, -1, 0)
    s.volute((fan[0] - 1.7, fan[1] + 1.7), .75, 90, .9, .36, .6, .3, 1, 0)
    s.volute(c, 2.75, 15, 1.2, 1.05, 1.25, .1, 1, .3)
    for k, (dx, dy) in enumerate(((3.2, 1.9), (3.7, .6), (-1.3, 2.9), (.6, 3.3))):
        _leaf(s, (c[0] + dx, c[1] + dy), (1.5, .75), (-50, -75, 200, 185)[k], .05, .6)


def _places(front, hand):
    """hand: 0 as read; else its own small differences, as no two heads of the gold are alike."""
    p = {k: np.array(v, float) for k, v in PLACES[front].items()}
    if hand:
        g = np.random.default_rng(hand)
        for k in ('eye', 'leaf', 'scroll', 'c', 'fan', 'horn'):
            p[k] = p[k] + g.uniform(-.16, .16, 2)
        p['eye_r'] = p['eye_r'] * g.uniform(.96, 1.04, 2)
        p['turn'] = p['turn'] + g.uniform(-4, 4)
        p['beads'] = p['beads'] * np.r_[1, 1, 1] + g.uniform(-.14, .14, p['beads'].shape)
    return p


@lru_cache(14)
def unit(front: bool = False, mm: float = 1., up: float = 1., hand: int = 0, step: float = STEP) -> Sheet:
    """front: the head at the ball: a ruby's collar sits on each horn, and its beak is a solid of its own (beak.py)."""
    s, p = Sheet(step, mm=mm, up=up), _places(front, hand)
    ex, ey = p['eye']
    s.body += .25 * np.clip((17.5 - s.Y) / 5, 0, 1)
    if not front:
        s.swell((11.9, 0), (3.9, 6.2), 2.5)                                     # the snout, out from under the next head's collar
    s.swell((8.0, 0), (2.4, 5.0), -1.4)                                         # the valley between snout and horns
    s.swell((p['horn'][0], p['horn'][1] + .3), (5., 4.6), .4 if front else .7)
    s.swell((ex, ey), (5.2, 4.2), 1.0 if front else .8, p['turn'])
    s.swell(p['c'], (4.4, 3.6), 1.0)
    s.swell((p['scroll'][0] - .5, p['scroll'][1] + .3), (3.6, 3.0), .7)
    s.swell(p['leaf'], (3.6, 2.6), .7)
    # the ground itself: fine strokes along the band, parting round the eye; the beak's neck stays smooth metal
    flow = s.Y + .8 * np.sin(s.X * 2 * np.pi / PITCH) + 1.2 * np.exp(-((s.X - ex) / 3) ** 2) * np.tanh((s.Y - ey) / 1.5)
    s.hair(flow, np.clip((s.Y - (6.5 if front else 2.5)) / .8, 0, 1) * np.clip((17.6 + .8 * np.sin(s.X * 2.1) - s.Y) / .8, 0, 1))
    # two feathers: under the ribbed leaf, and under each turban
    hx, hy = p['horn']
    s.feather(_arc((hx, hy + .3), 3.2, 232, 66), _arc((hx - .1, hy + .5), 5.5, 226, 84), base=.35, rise=.5, bend=.07)
    s.feather(_arc((2.3, 0), 1.7, 264, 96), _arc((2.3, 0), 3.3, 246, 114), base=.75, rise=.45, bend=.0)
    _flank(s, p['leaf'], p['fan'], p['c'])
    s.volute(p['scroll'], 1.85, 200, 1.2, .8, 1.1, .15, -1)
    for x, y, r in p['beads']:
        s.bead((x, y), r)
    # the ribbed leaf between the horns: wide and pointed behind, narrow in front
    w = _run(s.X, (.3, 1.7, 3.6, 6.2, 8.3), (-.4, 1.7, 1.4, .95, -.4))
    inside = w - np.abs(s.Y)
    s.lay(inside, .9 + .5 * np.clip(inside / .5, 0, 1) ** .6, .15, .06)
    lines = np.abs(s.Y / np.maximum(w, .3) * 2.6)
    s.h -= 1.1 * s.deep * (inside > .22) * np.clip((np.abs(lines - np.round(lines)) * -2 + 1 - .5) / .5, 0, 1) * (w > .7)
    _horn(s, p['horn'], front)
    if front:                                                                   # the pleated foot beside the ball
        s.feather([(13.6, 13.9), (12.2, 14.4), (10.6, 15.2)], [(13.6, 16.3), (12.0, 16.9), (10.4, 17.5)], base=.35, rise=.4, bend=.03)
    _eye(s, (ex, ey), p['eye_r'], p['turn'], front)
    if not front:                                                               # the snout: a smooth shield, two acanthus leaves that roll up
        w = _run(s.X, (8.9, 9.9, 11.2, 12.5, 13.8, 14.6), (-.4, 1.5, 2.25, 2.2, 1.3, -.4))
        s.lay(w - np.abs(s.Y), .35 + .8 * np.sqrt(np.clip(1 - (np.abs(s.Y) / np.maximum(w, .05)) ** 2, 0, 1)), .2, .06)
        _leaf(s, (13.0, 5.6), (1.7, 1.1), 78, .1, .9)
        s.cord([(14.1, .7), (13.1, 1.6), (11.9, 2.5), (11.1, 3.6), (11.3, 4.8), (12.3, 5.2), (12.9, 4.4), (12.3, 3.8)],
               (.35, .8, 1.0, 1.0, .85, .7, .65), (.75, .5, .35, .4, .5), 1.1, .12, .08, .3)
        s.cord([(13.2, .75), (12.0, 1.1), (10.9, 1.7), (9.9, 2.8), (9.3, 3.9)], (.25, .45, .55, .5, .3), (.95, .8, .5, .2), .6, .12, .05)
    return s


def whole(s: Sheet):
    """(x, y over both flanks, heights)."""
    keep = s.y >= -1e-9
    h = s.h[:, keep]
    return s.x, np.r_[-s.y[keep][:0:-1], s.y[keep]], np.concatenate([h[:, :0:-1], h], 1)
