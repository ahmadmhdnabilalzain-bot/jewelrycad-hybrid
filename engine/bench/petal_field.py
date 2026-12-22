"""Petals, leaves and flowers laid over a relief one by one, like shingles: every one a clean form with a point, a centre crease
and an edge that lies on the next. Companion of `bench.heightmap`; all places are pixels of the map.

    field = Petals(shape)
    field.rows(line, region)                                   # a curl: rows of petals along its traced middle, root to tip
    field.flower((788, 862), 52, [-88, 8, 92, 176, 45], region)   # one flower: heart, petal length, the way each petal points
    field.ground(region, spacing=20)                           # small leaves under the rest: no bare place
    top = skin + .5 * field.z                                  # mm: about 0 (ground) to 1.3 (top petal), times your scale
    colour = pale * field.tone + deep * (1 - field.tone)       # tone: 1 on a petal's back, 0 in the gaps, at base and heart

Heights come from the form alone, never from the photo's brightness. A petal wins where it stands higher than what lies there, so
order does not matter: `lift` says which layer it belongs to. Angles in degrees on the photo: 0 to the right, 90 down.
"""
from __future__ import annotations

import numpy as np

LEAF, OVAL, BROAD = (.72, .80), (.85, .62), (.80, .44)    # how the width grows from the base and closes at the point


def _soft(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


class Petals:
    def __init__(self, shape: tuple[int, int], seed: int = 1):
        self.z, self.tone = np.zeros(shape), np.zeros(shape)
        self.count, self._dice = 0, np.random.default_rng(seed)

    def petal(self, base, angle: float, length: float, half: float, lift: float = 0.0, crease: float = .10, twist: float = 0.0,
              outline=LEAF, where=None, pale: float = 1.0) -> None:
        """One petal from `base` towards `angle`. half: half its width. lift: its layer. twist: one long side up, one down.
        pale: its tone at best, for layers that lie in the shade."""
        ny, nx = self.z.shape
        reach = length + half + 2
        x0, x1 = max(int(base[0] - reach), 0), min(int(base[0] + reach) + 1, nx)
        y0, y1 = max(int(base[1] - reach), 0), min(int(base[1] + reach) + 1, ny)
        if x0 >= x1 or y0 >= y1:
            return
        s = np.s_[y0:y1, x0:x1]
        dy, dx = np.mgrid[y0:y1, x0:x1].astype(float)
        dx, dy, a = dx - base[0], dy - base[1], np.radians(angle)
        u, v = (dx * np.cos(a) + dy * np.sin(a)) / length, (dy * np.cos(a) - dx * np.sin(a)) / half
        p, q = outline
        t = np.clip(u, 1e-6, 1 - 1e-6)
        widest = (p / (p + q)) ** p * (q / (p + q)) ** q
        e = np.abs(v) / (t ** p * (1 - t) ** q / widest)
        on = (u > 0) & (u < 1) & (e < 1)
        if where is not None:
            on &= where[s]
        rise = .22 + .58 * _soft(u / .75) - .14 * _soft((u - .75) / .25)
        fold = np.exp(-(v / .17) ** 2) * _soft(u / .2) * _soft((.95 - u) / .3)
        h = lift + rise + .30 * np.sqrt(np.clip(1 - e ** 2.4, 0, 1)) - .30 + twist * v - crease * fold
        shade = np.clip(.15 + .85 * _soft(u / .55), 0, 1) * (1 - .38 * np.clip(e, 0, 1) ** 4) - .14 * fold
        shade = shade * pale
        on &= h > self.z[s]
        self.z[s] = np.where(on, h, self.z[s])
        self.tone[s] = np.where(on, shade, self.tone[s])
        self.count += 1

    def flower(self, heart, length: float, angles, where=None, lift: float = .35, eye: float = 5.0, plump: float = .30,
               pale: float = 1.0, outline=OVAL) -> None:
        """A cupped flower: petals (angle, or (angle, share of `length`)) that rise from a small deep eye and overlap one way."""
        for a in angles:
            a, share = a if np.ndim(a) else (a, 1.0)
            r = length * share
            way = np.radians(a)
            self.petal((heart[0] + .5 * eye * np.cos(way), heart[1] + .5 * eye * np.sin(way)), a, r, plump * r, lift,
                       crease=.07, twist=.07, outline=outline, where=where, pale=pale)
        y, x = np.indices(self.z.shape)
        near = np.hypot(x - heart[0], y - heart[1]) / eye
        pit = np.clip(1.5 - near, 0, 1)
        if where is not None:
            pit = pit * where
        self.z -= pit * (self.z - .05)
        self.tone *= 1 - pit

    def rows(self, line, where, length=(30.0, 66.0), slim: float = .235, share: float = .95, start: float = 0.0, lift: float = .1,
             widest: float = 95.0) -> None:
        """Shingled rows along `line` (n x 2, root to tip) over the region `where`. A row is as wide as the region there, and its
        petals are `share` of that half width long, within `length`: they shrink with the curl. start: skip this part (0..1)."""
        line = np.asarray(line, float)
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        at, odd = start * run[-1], False
        way = np.gradient(line, run, axis=0)
        while at < run[-1]:
            p, d = (np.array([np.interp(at, run, q[:, k]) for k in (0, 1)]) for q in (line, way))
            d /= np.linalg.norm(d) + 1e-9
            n = np.array([-d[1], d[0]])
            low, high = (self._edge(p, side * n, where, widest) for side in (-1, 1))
            size = np.clip(share * (low + high) / 2, *length)
            half = slim * size
            for t in np.arange(-low - half * .3 + (half * .8 if odd else 0), high + half * .5, 1.75 * half):
                out = t / max(low if t < 0 else high, 1)
                tilt = 14 * out + self._dice.uniform(-7, 7)
                q = p + t * n + d * self._dice.uniform(-.12, .12) * size
                k = size * (1 - .18 * abs(out)) * self._dice.uniform(.9, 1.1)
                self.petal(q, np.degrees(np.arctan2(d[1], d[0])) + tilt, k, slim * k, lift + self._dice.uniform(-.04, .04),
                           twist=self._dice.uniform(-.05, .05), where=where)
            at, odd = at + .50 * size, not odd

    def _edge(self, p, n, where, widest) -> float:
        for r in np.arange(0, widest, 2.0):
            x, y = np.round(p + r * n).astype(int)
            if not (0 <= y < where.shape[0] and 0 <= x < where.shape[1]) or not where[y, x]:
                return r
        return widest

    def scatter(self, where, spacing: float, clear=(), away: float = 0.0) -> list[tuple[float, float]]:
        """Places at least `spacing` apart in the region and `away` from every point of `clear`."""
        y, x = np.nonzero(where)
        pick, clear = [], np.asarray(clear, float).reshape(-1, 2)
        for k in self._dice.permutation(len(x))[:40_000]:
            p = np.array([x[k], y[k]], float)
            if len(clear) and np.hypot(*(clear - p).T).min() < away:
                continue
            if pick and np.hypot(*(np.array(pick) - p).T).min() < spacing:
                continue
            pick.append(p)
        return [tuple(p) for p in pick]

    def ground(self, where, spacing: float = 20.0, length: float = 34.0, lift: float = -.05, pale: float = .5) -> None:
        """Small leaves in every direction, the lowest layer."""
        for p in self.scatter(where, spacing):
            a = self._dice.uniform(0, 360)
            q = np.radians(a)
            self.petal((p[0] - .5 * length * np.cos(q), p[1] - .5 * length * np.sin(q)), a, length, .28 * length, lift,
                       where=where, pale=pale)
