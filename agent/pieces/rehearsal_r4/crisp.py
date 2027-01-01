"""The ball's chasing sheet: heights laid over one another with crisp edges and a chaser's line round each form."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

STEP = .05


class Sheet:
    def __init__(self, step=STEP, x=(-2.5, 14.5), y=(-1.5, 20.4)):
        self.step = step
        self.x = np.arange(*x, step)
        self.y = np.arange(*y, step)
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
        k = np.linspace(0, 1, len(pts))
        w, b = (_run(k, np.linspace(0, 1, len(v)), v) if len(v) > 1 else np.full(len(k), v[0]) for v in (np.atleast_1d(width), np.atleast_1d(base)))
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

    def bead(self, at, r, base=.35, rings=()):
        rr, *_ = self.oval(at, (r, r), 0, base, r * .95, .5)
        for q in rings:
            self.h -= .09 * np.clip(1 - ((rr * r - q) / .08) ** 2, 0, 1)


def _run(x, at, v):
    return PchipInterpolator(at, v)(np.clip(x, at[0], at[-1]))


def _arc(at, r, a, b, n=7, flat=1.):
    return [(at[0] + r * np.cos(np.radians(t)), at[1] + flat * r * np.sin(np.radians(t))) for t in np.linspace(a, b, n)]
