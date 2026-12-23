"""A sculpted form taken from clay as a few numbers, then carved: smooth, mirrored, and with no mesh file behind it.

    form = Form.fit(points, centre=(0, 0, 0), degree=12)          # points of the clay that are the plain volume
    form.coefficients                                              # a few numbers: the build then needs no clay file
    d = form.distance(p)                                           # mm outside (+) or inside (-) the form
    d = raised(d, away, height=.35, width=.5)                      # a ridge along a traced line, `away` mm from it
    d = carved(d, away, depth=.8, width=.45)                       # a groove
    stones = pack(points, room, sizes, first=[(xyz, 1.8)], gap=.12)    # melee of falling sizes, tight, mirrored
    at, up, arc = grains(places, normals, sizes, .42)                  # the beads that hold it

A generated clay head is lumpy where the photo is crisp, so only its broad volume is kept: a radius in every direction
from a centre, as a sum of harmonics that are even in x (left = right by construction). Whatever sticks out of that
volume (ears, a nose, a collar) is left out of `points` and built by its own shape.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

STEP_DEG = 0.25               # the radius is tabulated this finely, then read between the rows
OFF = .08                     # of the middle radius: further off than this the clay is not this kind of form
STIFF = 2e-4                  # weight that keeps the form calm where the clay was left out


def _terms(degree: int) -> list[tuple[int, int]]:
    return [(n, m) for n in range(degree + 1) for m in range(n + 1)]


def _basis(directions: np.ndarray, degree: int) -> np.ndarray:
    """Harmonics about the y axis, even in x, one column per term."""
    from scipy.special import lpmv, gammaln
    d = np.asarray(directions, float)
    turn = np.arctan2(d[..., 0], d[..., 2])                       # 0 = front (+z); x -> -x flips its sign
    out = []
    for n, m in _terms(degree):
        scale = np.exp(.5 * (np.log(2 * n + 1) + gammaln(n - m + 1) - gammaln(n + m + 1)))
        out.append(scale * lpmv(m, n, np.clip(d[..., 1], -1, 1)) * np.cos(m * turn))
    return np.stack(out, -1)


@dataclass(frozen=True)
class Form:
    centre: tuple[float, float, float]
    degree: int
    coefficients: tuple[float, ...]
    _table: list = field(default_factory=list, repr=False, compare=False)

    @classmethod
    def fit(cls, points, centre, degree: int = 12) -> Form:
        q = np.asarray(points, float) - centre
        r = np.linalg.norm(q, axis=1)
        b = _basis(q / r[:, None], degree)
        stiff = np.array([(n * (n + 1)) ** 2 for n, _ in _terms(degree)], float) * STIFF / (degree * (degree + 1))
        c = np.linalg.solve(b.T @ b / len(r) + np.diag(stiff), b.T @ r / len(r))
        miss = float(np.percentile(np.abs(b @ c - r), 95))
        if miss > OFF * np.median(r):
            raise ValueError(f'the form is {miss:.2f} mm off the clay at 1 point in 20 (limit {OFF * np.median(r):.2f} mm): a '
                             'Form is left-right mirrored and seen from one centre. Fit one mirrored, rounded part, or use bench.clay')
        return cls(tuple(float(v) for v in centre), degree, tuple(np.round(c, 4).tolist()))

    def radius(self, directions) -> np.ndarray:
        return _basis(directions, self.degree) @ np.asarray(self.coefficients)

    def _grid(self) -> tuple[np.ndarray, np.ndarray]:
        """(radius, slope length) over height angle x turn, with one row and column to spare."""
        if not self._table:
            up = np.radians(np.arange(0, 180 + STEP_DEG / 2, STEP_DEG))
            turn = np.radians(np.arange(0, 180 + STEP_DEG / 2, STEP_DEG))      # mirrored: half a turn is all
            u, t = np.meshgrid(up, turn, indexing='ij')
            r = self.radius(np.stack([np.sin(u) * np.sin(t), np.cos(u), np.sin(u) * np.cos(t)], -1))
            du, dt = np.gradient(r, np.radians(STEP_DEG))
            slope = np.sqrt(1 + (du ** 2 + (dt / np.maximum(np.sin(u), .05)) ** 2) / r ** 2)
            self._table.extend([r, slope])
        return self._table[0], self._table[1]

    def distance(self, points) -> np.ndarray:
        """First-order distance to the form's skin, mm; negative inside."""
        from scipy.ndimage import map_coordinates
        q = np.asarray(points, float) - self.centre
        rr = np.linalg.norm(q, axis=-1) + 1e-9
        up = np.degrees(np.arccos(np.clip(q[..., 1] / rr, -1, 1))) / STEP_DEG
        turn = np.degrees(np.abs(np.arctan2(q[..., 0], q[..., 2]))) / STEP_DEG
        r, slope = (map_coordinates(g, [up, turn], order=1, mode='nearest') for g in self._grid())
        return (rr - r) / slope


def bump(away, width: float) -> np.ndarray:
    """1 on a line, 0 from `width` mm on, with a soft foot and a round crest."""
    t = np.clip(np.asarray(away, float) / width, 0, 1)
    return (1 - t ** 2) ** 2


def raised(distance, away, height, width: float) -> np.ndarray:
    """The skin lifted `height` mm along a line; `away`: each point's distance to it."""
    return distance - height * bump(away, width)


def carved(distance, away, depth, width: float) -> np.ndarray:
    return distance + depth * bump(away, width)


def join(a, b, soft: float = 0.0) -> np.ndarray:
    """The union of two distances with a fillet of about `soft` mm (0: a crisp line)."""
    if soft <= 0:
        return np.minimum(a, b)
    return np.minimum(a, b) - np.maximum(soft - np.abs(a - b), 0) ** 2 / (4 * soft)


def cut(a, b, soft: float = 0.0) -> np.ndarray:
    """a without b, the edge rounded by about `soft` mm."""
    return -join(-a, b, soft)


def pack(points, room, sizes, first=(), gap: float = 0.12, mirror_gap: float | None = None) -> list[tuple[np.ndarray, float]]:
    """Melee over a surface, the way a setter lays it out: the stones seen on the photo first, then every hole filled with
    the largest size that fits, each new stone pushed against those already there. Mirrored about x = 0.

    points: candidate places on the skin (both sides or x >= 0 only), room: the largest diameter each place has free of
    borders, sizes: falling, first: (place, diameter) read on the photo, x >= 0. Returns (place, diameter) for both sides."""
    p = np.asarray(points, float)
    keep = p[:, 0] >= 0
    p, room = p[keep], np.asarray(room, float)[keep]
    near_middle = 1e-6
    placed: list[tuple[np.ndarray, float]] = []
    free = np.full((len(p), 2), np.inf)                         # the two smallest distances to a placed girdle

    def put(q, d):
        both = [q] if abs(q[0]) < near_middle else [q, q * [-1, 1, 1]]
        for c in both:
            placed.append((c, d))
            free[:] = np.sort(np.column_stack([free, np.linalg.norm(p - c, axis=1) - d / 2]), axis=1)[:, :2]

    for q, d in first:
        put(np.asarray(q, float), float(d))
    for d in sizes:
        while True:
            # clear of itself in the mirror: on the middle line, or half a stone and half a gap from it
            q = p.copy()
            q[q[:, 0] < d / 4, 0] = 0.0
            ok = (free[:, 0] >= d / 2 + gap) & (room >= d) & ((q[:, 0] == 0) | (q[:, 0] >= (d + (mirror_gap or gap)) / 2))
            moved = np.linalg.norm(q - p, axis=1) < .06          # a place is not pulled off the skin to reach the middle
            ok &= moved
            if not ok.any():
                break
            i = np.flatnonzero(ok)
            score = np.where(np.isfinite(free[i]), free[i], 50).sum(1)
            put(q[i[np.argmin(score)]], float(d))
    return placed


def grains(places, normals, sizes, grain: float, bite=0.08, widest: float = 125.0,
           clash: float = 0.10) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Where a setter raises the grains between melee of mixed sizes: each where it holds the most stones, until no stone
    has an open arc wider than `widest` degrees between two of its grains. Mirrored when the stones are.

    A grain of diameter `grain` stands `bite` mm (one number, or one per stone: a small stone takes less) over the edge of
    a stone it holds, and at most `clash` mm over any other.
    Returns (places, normals, open arc of every stone in degrees: 360 = one grain or none)."""
    p, n, r = np.asarray(places, float), np.asarray(normals, float), np.asarray(sizes, float) / 2
    turn = np.radians(np.arange(0, 360, 7.5))
    side = np.cross(n, np.where(np.abs(n[:, 1:2]) < .9, [[0, 1, 0]], [[1, 0, 0]]))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    fore = np.cross(n, side)
    ring = np.cos(turn)[None, :, None] * side[:, None] + np.sin(turn)[None, :, None] * fore[:, None]
    spot = (p[:, None] + (r + grain / 2 - np.asarray(bite, float))[:, None, None] * ring).reshape(-1, 3)
    v = spot[:, None] - p[None]                                        # grain x stone
    high = np.einsum('gsk,sk->gs', v, n)
    flat = np.sqrt(np.maximum((v ** 2).sum(2) - high ** 2, 0))
    over = r + grain / 2 - flat                                        # mm of each grain over each stone's edge
    near = np.abs(high) < 1.0
    fits = ~(near & (over > clash)).any(1)
    g, s = np.nonzero(near & (over > .02) & fits[:, None])
    angle = np.degrees(np.arctan2(np.einsum('ek,ek->e', v[g, s], fore[s]), np.einsum('ek,ek->e', v[g, s], side[s]))) % 360
    held: list[list[float]] = [[] for _ in p]
    chosen: list[int] = []
    open_ = fits.copy()

    def arc(j):
        a = np.sort(held[j])
        if len(a) < 2:
            return (a[0] if len(a) else 0.0), 360.0
        w = np.diff(np.append(a, a[0] + 360))
        return a[np.argmax(w)], w.max()
    arcs = np.array([arc(j) for j in range(len(p))])
    fresh = np.ones(len(p), bool)
    mirrored = np.linalg.norm(p[:, None] * [-1, 1, 1] - p[None], axis=2).min(1).max() < 1e-3

    def raise_grain(i):
        chosen.append(i)
        open_[np.linalg.norm(spot - spot[i], axis=1) < grain * .95] = False
        for e in np.flatnonzero(g == i):
            held[s[e]].append(angle[e])
            fresh[s[e]] = False
            arcs[s[e]] = arc(s[e])
    while True:
        into = (angle - arcs[s, 0]) % 360
        gain = np.minimum(into, arcs[s, 1] - into) / (arcs[s, 1] / 2)      # 1: the middle of the open arc
        gain = np.where(fresh[s], 1.0, np.where(arcs[s, 1] > widest, np.maximum(gain, 0), 0)) * open_[g]
        score = np.bincount(g, gain, len(spot))
        i = int(np.argmax(score))
        if score[i] < .25:
            break
        raise_grain(i)
        if mirrored:
            j = int(np.argmin(np.linalg.norm(spot - spot[i] * [-1, 1, 1], axis=1)))
            if open_[j] and np.linalg.norm(spot[j] - spot[i] * [-1, 1, 1]) < .12:
                raise_grain(j)
    up = np.stack([n[np.unique(s[g == i])].mean(0) for i in chosen]) if chosen else np.empty((0, 3))
    return spot[chosen], up / np.linalg.norm(up, axis=1, keepdims=True), arcs[:, 1]


def fillers(places, normals, stones, sizes, held, grain: float, diameters=(.46, .36), snug: float = .90) -> list:
    """Grains for the skin that is left bare between the stones and their own grains, shoulder to shoulder and of falling
    size, as a setter raises them: a paved field then shows no plain metal.

    places, normals: skin that may carry a grain; stones, sizes: what is set; held: places of the grains that hold it, of
    diameter `grain`. snug: distance of two grains in their mean diameters (under 1 they fuse: no crevice between them).
    Returns [(places, normals, diameter)]; none reaches more than 0.02 mm over a stone's edge."""
    from scipy.spatial import cKDTree
    p, n = np.asarray(places, float), np.asarray(normals, float)
    edge = np.min([np.linalg.norm(p - a, axis=1) - d / 2 for a, d in zip(np.asarray(stones, float), sizes)], 0)
    others = cKDTree(np.asarray(held, float)).query(p)[0] - snug * grain / 2
    out = []
    for d in diameters:
        room, chosen = np.minimum(edge - d / 2 + .02, others - snug * d / 2), []
        while room.max() > 0:
            i = int(np.argmin(np.where(room > 0, room, np.inf)))               # snug against what stands there
            chosen.append(i)
            far = np.linalg.norm(p - p[i], axis=1)
            room, others = np.minimum(room, far - snug * d), np.minimum(others, far - snug * d / 2)
            room[i] = -1
        out.append((p[chosen], n[chosen], d))
    return out
