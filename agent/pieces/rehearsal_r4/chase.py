"""The repeating beast head of rehearsal_r4, chased as the goldsmith did: heights (mm) over the tube's unrolled skin.

x runs along the ring towards the beak (0 to PITCH), y round the tube from the crest's middle line; the two flanks mirror.
Each form is laid over what is there, with its own edge and a chaser's line round it, so that overlaps stay crisp.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

PITCH, HALF = 13.0, 20.4          # eye to eye (view 3), and half way round the tube
STEP = .05
BACK, FRONT = -2.5, 1.5           # room beyond the unit: its collar and lashes lie on the neighbours


class Sheet:
    def __init__(self, step=STEP):
        self.step = step
        self.x = np.arange(BACK, PITCH + FRONT, step)
        self.y = np.arange(-1.5, HALF, step)
        self.X, self.Y = np.meshgrid(self.x, self.y, indexing='ij')
        self.h = np.zeros(self.X.shape)

    def _turned(self, at, deg):
        t = np.radians(deg)
        dx, dy = self.X - at[0], self.Y - at[1]
        return dx * np.cos(t) + dy * np.sin(t), -dx * np.sin(t) + dy * np.cos(t)

    def lay(self, inside, height, line=.16, deep=.14):
        """inside: mm within the form's edge (negative outside); height: its own, from the tube's skin."""
        here = inside > 0
        edge = np.clip(1 - np.abs(inside + line / 2) / (line / 2), 0, 1) * (~here)
        self.h = np.where(here, np.maximum(height, self.h * (height < .0)), self.h - deep * edge)

    def over(self, inside, rise, line=.16, deep=.14, soft=.0):
        """A form `rise` high on what is there already (taken smooth under it)."""
        under = gaussian_filter(self.h, .8 / self.step) if soft else self.h
        self.lay(inside, under + rise, line, deep)

    def oval(self, at, radii, deg=0, base=0., rise=1., full=.5, line=.16, deep=.14, egg=0.):
        """A cushion: full .5 is half a ball's section, 1 a cone. egg: narrower towards its front."""
        u, v = self._turned(at, deg)
        v = v / (1 - egg * np.clip(u / radii[0], -1, 1))
        r = np.hypot(u / radii[0], v / radii[1])
        self.lay((1 - r) * min(radii), base + rise * np.clip(1 - r ** 2, 0, 1) ** full, line, deep)
        return r, u, v

    def line(self, guide, n=400):
        g = np.array(guide, float)
        at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=1))]
        return CubicSpline(at, g)(np.linspace(0, at[-1], n))

    def near(self, pts):
        d, i = cKDTree(pts).query(np.stack([self.X, self.Y], -1).reshape(-1, 2), distance_upper_bound=4.)
        i = np.minimum(i, len(pts) - 1)
        return d.reshape(self.X.shape), i.reshape(self.X.shape)

    def cord(self, guide, width, base=0., rise=.6, line=.14, deep=.12, hollow=0.):
        """A band along a line: width (half) given at even places along it; hollow: a channel along its middle."""
        pts = self.line(guide)
        w = np.interp(np.linspace(0, 1, len(pts)), np.linspace(0, 1, len(np.atleast_1d(width))), np.atleast_1d(width))
        b = np.interp(np.linspace(0, 1, len(pts)), np.linspace(0, 1, len(np.atleast_1d(base))), np.atleast_1d(base))
        d, i = self.near(pts)
        r = np.clip(d / w[i], 0, 1)
        top = b[i] + rise * (w[i] / w.max()) ** .5 * (np.sqrt(1 - r ** 2) - hollow * np.clip(1 - (r / .6) ** 2, 0, 1))
        self.lay(w[i] - np.minimum(d, 4), top, line, deep)

    def groove(self, guide, width=.11, deep=.12):
        d, _ = self.near(self.line(guide))
        self.h -= deep * np.clip(1 - (d / width) ** 2, 0, 1)

    def plumes(self, guide_in, guide_out, pitch=.42, base=.2, rise=.35, lean=0.):
        """A band of small feathers between two lines, each rounded at the outer end."""
        a, b = self.line(guide_in), self.line(guide_out)
        n = int(np.linalg.norm(np.diff((a + b) / 2, axis=0), axis=1).sum() / pitch)
        for t in np.linspace(.02, .98, n):
            p, q = (np.array([np.interp(v, np.linspace(0, 1, len(c)), c[:, k]) for k in (0, 1)]) for c, v in
                    ((a, t), (b, np.clip(t + lean, 0, 1))))
            pts = p + np.linspace(0, 1, 30)[:, None] * (q - p)
            d = cKDTree(pts).query(np.stack([self.X, self.Y], -1).reshape(-1, 2), distance_upper_bound=1.)[0].reshape(self.X.shape)
            w = pitch * .52
            self.lay(w - np.minimum(d, 1.), base + rise * np.sqrt(np.clip(1 - (d / w) ** 2, 0, 1)), .07, .05)

    def bead(self, at, r, base=.1, rings=()):
        rr, *_ = self.oval(at, (r, r), 0, base, r * .95, .5)
        for q in rings:
            self.h -= .09 * np.clip(1 - ((rr * r - q) / .08) ** 2, 0, 1)


def _arc(at, r, a, b, n=7, flat=1.):
    return [(at[0] + r * np.cos(np.radians(t)), at[1] + flat * r * np.sin(np.radians(t))) for t in np.linspace(a, b, n)]


@lru_cache(4)
def unit(horn_stone: bool = False, step: float = STEP) -> Sheet:
    s = Sheet(step)
    # feathered collars: behind the ribbed leaf, behind each horn
    s.plumes(_arc((1.2, 0), 1.5, 90, 270)[::-1], _arc((1.3, 0), 2.9, 90, 270)[::-1], .36, .25, .35)
    s.plumes(_arc((3.3, 4.7), 3.3, 265, 95), _arc((3.3, 4.7), 4.5, 262, 98), .40, .2, .4, .0)
    # the flank: a lobed leaf, a C volute with fronds, beads
    for dy, turn in ((-1.05, 14), (1.05, -14)):
        r, u, v = s.oval((2.9, 10.2 + dy), (2.5, 1.15), turn, .15, 1.0, .5, egg=-.15)
        s.h -= .12 * (r < .8) * np.clip(1 - (v / .1) ** 2, 0, 1)
        for k in (-.9, 0, .9):
            s.h -= .10 * (r < .75) * np.clip(1 - ((u - k + .7 * np.abs(v)) / .09) ** 2, 0, 1)
    s.oval((3.7, 10.2), (2.2, .62), 0, .5, .8, .5, egg=.3)
    for dy in (-.25, 0, .25):
        s.groove([(2.0, 10.2 + dy * 1.3), (3.6, 10.2 + dy), (5.3, 10.2 + dy * .3)], .07, .1)
    s.cord([(6.6, 13.3), (4.3, 12.6), (1.9, 13.4), (1.3, 15.3), (2.6, 16.9), (4.5, 16.4), (4.8, 14.9), (3.7, 14.4)], (.45, .95, 1.0, .9, .75, .6, .75), (.1, .25, .5), .95, hollow=.35)
    s.bead((3.75, 14.9), .62, .5)
    for k, (x, y) in enumerate(((5.9, 16.5), (6.9, 15.2), (7.6, 13.7))):
        s.oval((x, y), (1.1, .62), -40 - 12 * k, .15, .75, .5, egg=.2)
    for at, r in (((6.1, 8.9), .62), ((6.4, 11.5), .72), ((8.6, 15.2), .85), ((.1, 9.1), .5), ((-.3, 12.1), .5)):
        s.bead(at, r)
    # the spiral beyond the eye
    s.cord([(8.3, 11.3), (9.7, 11.3), (11.3, 11.9), (11.6, 13.4), (10.3, 14.2), (9.2, 13.4), (9.8, 12.6)], (.35, .6, .75, .75, .6, .5), (.1, .4), .8, hollow=.3)
    s.bead((10.25, 13.1), .55, .45)
    # the eye: lashes on the beak's side, lid, a cross-hatched almond
    e, turn = (9.7, 7.9), 24
    rot = lambda p: (e[0] + p[0] * np.cos(np.radians(turn)) - p[1] * np.sin(np.radians(turn)), e[1] + p[0] * np.sin(np.radians(turn)) + p[1] * np.cos(np.radians(turn)))
    ring = lambda rx, ry, a, b: [rot((rx * np.cos(np.radians(t)), ry * np.sin(np.radians(t)))) for t in np.linspace(a, b, 9)]
    s.plumes(ring(3.3, 2.3, -125, 65), ring(4.3, 3.35, -120, 62), .38, .25, .4, .03)
    u, v = s._turned(e, turn)
    lens = lambda a, b: (1 - np.hypot(u / a, v / b * (1 + .35 * np.clip(np.abs(u / a), 0, 1) ** 3))) * b
    s.lay(lens(3.35, 2.35), .55 + .35 * np.clip(lens(3.35, 2.35) / .3, 0, 1) ** .5)
    q = lens(2.9, 1.95)
    s.lay(q, .6 + 1.25 * np.sqrt(np.clip(1 - (1 - q / 1.95) ** 2, 0, 1)), .18, .2)
    d1, d2 = (u + v * .25) / .62, (v - u * .12) / .55
    net = np.maximum(np.clip(1 - (np.abs(d1 - np.round(d1)) * .62 / .1) ** 2, 0, 1), np.clip(1 - (np.abs(d2 - np.round(d2)) * .55 / .1) ** 2, 0, 1))
    s.h -= .13 * net * np.clip((q - .12) / .1, 0, 1)
    # ribbed leaf between the horns: wide and pointed behind, narrow in front
    w = np.interp(s.X, (.0, 1.4, 3.5, 6.2, 7.4), (0, 1.75, 1.5, .85, .45))
    s.lay(w - np.abs(s.Y), .75 + .55 * np.clip((w - np.abs(s.Y)) / .5, 0, 1) ** .6 + .05 * s.X)
    part = s.Y / np.maximum(w, .3) * 5
    s.h -= .12 * ((w - np.abs(s.Y)) > .28) * np.clip(1 - (np.abs(part - np.round(part)) / .28) ** 2, 0, 1)
    # the horn: shells rolled over one another towards the front, a ringed knob on the last
    for k, (x, y, a, b, base, rise) in enumerate(((3.1, 4.7, 3.2, 2.75, .5, 1.5), (3.6, 4.6, 2.75, 2.4, 1.1, 1.5), (4.0, 4.5, 2.4, 2.1, 1.65, 1.4),
                                                 (4.45, 4.4, 2.0, 1.8, 2.1, 1.3), (4.9, 4.3, 1.65, 1.5, 2.5, 1.1))):
        s.oval((x, y), (a, b), -6, base, rise, .5, .15, .16)
    s.oval((5.9, 4.15), (1.45, 1.4), 0, 2.6, 1.5, .5, .2, .2)
    if not horn_stone:
        rr = np.hypot(s.X - 6.1, s.Y - 4.1)
        for q in (.35, .75):
            s.h -= .1 * np.clip(1 - ((rr - q) / .09) ** 2, 0, 1)
    # the crest: a hooked beak, a flame each side that rolls up over the brow
    w = np.interp(s.X, (7.0, 8.2, 9.6, 11.0, 12.2, 13.2, 13.6), (0, 1.9, 2.3, 1.8, 1.0, .45, 0))
    r = np.clip(np.abs(s.Y) / np.maximum(w, .05), 0, 1)
    top = np.interp(s.X, (7., 8.2, 9.8, 11.5, 13.6), (.8, 1.8, 2.7, 2.9, 2.2))
    s.lay(w - np.abs(s.Y), .5 + (top - .5) * np.sqrt(1 - r ** 2))
    flame = lambda pts, wd, b, rise: s.cord(pts, wd, b, rise, hollow=.25)
    flame([(13.0, .55), (11.7, 1.9), (10.2, 2.9), (8.9, 3.9), (8.5, 4.9), (9.2, 5.35), (9.75, 4.9)], (.3, .55, .8, .85, .7, .6, .6), (2.0, 1.7, 1.2, 1.3, 1.5), 1.0)
    flame([(12.3, .5), (10.9, 1.2), (9.4, 1.9), (8.3, 2.7), (7.7, 3.3)], (.25, .45, .6, .5, .3), (2.5, 2.3, 1.6, 1.1), .7)
    return s


def whole(s: Sheet):
    """(x, y over both flanks, heights)."""
    keep = s.y >= -1e-9
    h = s.h[:, keep]
    return s.x, np.r_[-s.y[keep][:0:-1], s.y[keep]], np.concatenate([h[:, :0:-1], h], 1)


if __name__ == '__main__':
    import sys
    from PIL import Image
    s = unit()
    x, y, h = whole(s)
    h = gaussian_filter(h, .04 / s.step)
    gx, gy = np.gradient(h, s.step)
    n = np.stack([-gx, -gy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    l = np.array([.45, -.5, .75]); l /= np.linalg.norm(l)
    half = l + (0, 0, 1); half /= np.linalg.norm(half)
    shade = .12 + .6 * np.clip(n @ l, 0, 1) + .5 * np.clip(n @ half, 0, 1) ** 30
    im = np.clip(shade[..., None] * np.array([255, 190, 80]), 0, 255).astype(np.uint8)
    Image.fromarray(im[::-1]).resize((im.shape[1] * 2, im.shape[0] * 2), 3).save(sys.argv[1])
    print('heights', h.min().round(2), h.max().round(2), im.shape)
