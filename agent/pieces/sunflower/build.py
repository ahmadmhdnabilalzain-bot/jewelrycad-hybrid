"""Sunflower filigree ring, US 7, from one photo to an STL (METHOD steps 2-7).

    python agent/pieces/sunflower/build.py photo_cutout.png out/        # from the repository's root, engine environment

The photo is a render of a ring that is mirrored left-right and front-back, with a flower that repeats every 15 degrees.
Those two facts replace a second photo: read_photo.py finds the camera from the flower's 43 bead and leaf tips (all within
2.4 px) and the finger hole, and the depth of every wire from its own mirror image. Lengths are mm; X across the hand,
Y along the finger (front = -Y), Z up through the flower. "photo" in a comment: read there. "rule": a named trade rule.
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3
import numpy as np
from scipy.interpolate import CubicSpline

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import seats
from bench import checklist, look, wires
from bench.piece import Piece
from read_photo import CAMERA, CURVES, GALLERY, SHIFT

BORE = 17.35                       # US 7, the order
RB = BORE / 2
OVAL = 0.20                        # photo: 0.14; rule: the wall is the band under the head, 0.6 wide over both faces
WIRE, RAIL = 0.13, 0.18            # radii. photo: 0.11 and 0.15; rule: filigree at least 0.25 mm thick (CONVENTIONS 4)
ROPE = dict(rs=0.14, off=0.115, lead=0.80)          # photo: rope 0.47-0.50 across, a strand every 0.40
ONE = np.ones(3)
MIRRORS = [ONE, np.array([-1, 1, 1.]), np.array([1, -1, 1.]), np.array([-1, -1, 1.])]


# ---------------------------------------------------------------- closed solids from sections
def skin(rings: np.ndarray, closed: bool = False) -> m3.Manifold:
    """The solid through sections (n, k, 3) of k points each, with flat ends unless closed."""
    n, k, _ = rings.shape
    v = rings.reshape(-1, 3)
    i, j = np.meshgrid(np.arange(n if closed else n - 1), np.arange(k), indexing='ij')
    a, b = i * k + j, i * k + (j + 1) % k
    c, d = ((i + 1) % n) * k + j, ((i + 1) % n) * k + (j + 1) % k
    f = np.concatenate([np.stack([a, b, d], -1).reshape(-1, 3), np.stack([a, d, c], -1).reshape(-1, 3)])
    if not closed:
        v = np.vstack([v, rings[0].mean(0), rings[-1].mean(0)])
        s = np.arange(k)
        f = np.concatenate([f, np.stack([(s + 1) % k, s, np.full(k, n * k)], 1),
                            np.stack([(n - 1) * k + s, (n - 1) * k + (s + 1) % k, np.full(k, n * k + 1)], 1)])
    t = v[f]
    if np.einsum('ij,ij->', t[:, 0], np.cross(t[:, 1], t[:, 2])) < 0:
        f = f[:, ::-1]
    man = m3.Manifold(m3.Mesh(np.asarray(v, np.float32), np.asarray(f, np.uint32)))
    if man.status() != m3.Error.NoError:
        raise ValueError(f'section solid is not closed: {man.status()}')
    return man


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def frames(P: np.ndarray, closed: bool = False):
    """Tangent and two normals that do not twist along the path."""
    T = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0))
    a = np.cross(T[0], [0, 0, 1.] if abs(T[0][2]) < .9 else [1., 0, 0])
    A = [unit(a)]
    for t in T[1:]:
        a = A[-1] - t * (A[-1] @ t)
        A.append(unit(a))
    A = np.array(A)
    if closed:                                      # spread the leftover turn over the loop
        B = np.cross(T, A)
        e = A[-1] - T[0] * (A[-1] @ T[0])
        w = np.arctan2(e @ B[0], e @ A[0]) * np.arange(len(P)) / len(P)
        A = np.cos(w)[:, None] * A - np.sin(w)[:, None] * B
    return T, A, np.cross(T, A)


def path(points, step: float = 0.15, closed: bool = False) -> np.ndarray:
    """Even points on the smooth curve through the given ones."""
    P = np.asarray(points, float)
    if closed:
        P = np.vstack([P, P[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    f = CubicSpline(s, P, bc_type='periodic' if closed else 'not-a-knot') if len(P) > 3 else \
        (lambda t: np.stack([np.interp(t, s, q) for q in P.T], -1))
    d = f(np.linspace(0, s[-1], 40 * len(P)))
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(d, axis=0), axis=1))]
    n = max(int(np.ceil(L[-1] / step)), 2)
    t = np.linspace(0, L[-1], n + 1)[:n if closed else None]
    return np.stack([np.interp(t, L, q) for q in d.T], -1)


def tube(P, r, sides: int = 10, closed: bool = False, step: float = 0.15, even: bool = True) -> m3.Manifold:
    """Round wire along the points; free ends are rounded. r: one radius or one per given point."""
    P = np.asarray(P, float)
    if even:
        q = path(P, step, closed)
        r = r if np.isscalar(r) else np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, len(P)), r)
        P = q
    r = np.broadcast_to(np.asarray(r, float), len(P)).copy()
    T, A, B = frames(P, closed)
    if not closed:
        e = np.radians([80, 50, 25])
        P = np.vstack([P[0] - T[0] * r[0] * np.sin(e)[:, None], P, P[-1] + T[-1] * r[-1] * np.sin(e[::-1])[:, None]])
        r = np.r_[r[0] * np.cos(e), r, r[-1] * np.cos(e[::-1])]
        A, B = (np.vstack([np.repeat(q[:1], 3, 0), q, np.repeat(q[-1:], 3, 0)]) for q in (A, B))
    t = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    return skin(P[:, None] + r[:, None, None] * (np.cos(t)[:, None] * A[:, None] + np.sin(t)[:, None] * B[:, None]), closed)


def rope(P, rs: float, off: float, lead: float, closed: bool = False, step: float = 0.10) -> list:
    """Two wires twisted round each other, as a jeweller makes them; closed ropes get a whole number of turns."""
    P = path(P, step, closed)
    L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
    turns = L / lead if not closed else max(round(2 * L / lead), 1) / 2
    _, A, B = frames(P, closed)
    w = 2 * np.pi * turns * np.arange(len(P)) / (len(P) - (0 if closed else 1))
    out = []
    for ph in (0, np.pi):
        Q = P + off * (np.cos(w + ph)[:, None] * A + np.sin(w + ph)[:, None] * B)
        out.append(tube(Q, rs, 8, closed and float(turns).is_integer(), even=False))
    return out


def ball(c, r: float, n: int = 20) -> m3.Manifold:
    return m3.Manifold.sphere(r, n).translate(tuple(np.asarray(c, float)))


def bean(c, axes, half, n: int = 24) -> m3.Manifold:
    """An ellipsoid; axes: rows are its directions."""
    M = np.asarray(axes, float).T * np.asarray(half, float)
    return m3.Manifold.sphere(1.0, n).transform(np.column_stack([M, c]))


def plate(top: np.ndarray, down) -> m3.Manifold:
    """A sheet from its top surface (n, m, 3) and the vector(s) to its underside."""
    bot = top + down
    return skin(np.concatenate([top, bot[:, ::-1]], 1))


def mirrored(parts: list, which) -> list:
    return [q for s in which for q in ([p.mirror(tuple(float(v < 0) for v in s)) if (s < 0).sum() == 1 else
                                        p.scale(tuple(s)) if (s < 0).any() else p for p in parts])]


# ---------------------------------------------------------------- the band: rails, ovals, ropes, skin, lattice
def deg(P):
    return np.degrees(np.arctan2(P[..., 0], P[..., 2]))


def shank_half_width(t):           # photo: traced rims at both sides
    return 2.19 + 0.156 * np.cos(t) - 0.53 * np.cos(2 * t)


def shank_rail(t):                 # photo; rule: shank at least 1.0 thick (castability), so the last 60 degrees gain 0.70
    c = np.cos(t)
    k = np.clip((-c - .5) / .5, 0, 1)
    return 9.793 + 0.681 * c - 0.133 * np.cos(2 * t) + 0.70 * k ** 2 * (3 - 2 * k)


class Gallery:
    """The front side wall for x >= 0: middle line, outer rail, inner rail, by arc length from the head to the bottom."""

    def __init__(self):
        C, O, I = (np.array(GALLERY[k]) for k in ('centre', 'outer', 'inner'))
        for q in (C, O, I):                             # traced to about 2 px: one even curve, not a wobble
            for _ in range(2):
                q[1:11] = (q[:10] + 2 * q[1:11] + q[2:12]) / 4
        t = np.radians(np.arange(70, 181, 10.))
        s, c, y = np.sin(t), np.cos(t), -shank_half_width(t)
        ro, ri = shank_rail(t), np.full(len(t), RB + RAIL)
        k = (RB + RAIL) / np.hypot(I[:, 0], I[:, 2])                # photo: 8.56-8.86; the finger hole is exact
        I = I * np.stack([k, 1 + 0 * k, k], 1)
        ring = [np.stack([r * s, y, r * c], 1) for r in ((ro + ri) / 2, ro, ri)]
        C, O, I = (np.vstack([a, b]) for a, b in zip((C, O, I), ring))
        C[:, [0, 2]] = (O[:, [0, 2]] + I[:, [0, 2]]) / 2
        self.s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        both = lambda P: CubicSpline(np.r_[-self.s[:0:-1], self.s], np.vstack([P[:0:-1] * [-1, 1, 1], P]))
        self.C, self.O, self.I = both(C), both(O), both(I)
        self.L = self.s[-1]

    def loop(self, f, n=260):
        """A whole closed line round the finger."""
        return f(np.linspace(-self.L, self.L, n, endpoint=False))


def oval(g: Gallery, s: float, half: float) -> m3.Manifold:
    t = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    u = s + half * np.sin(t)
    mid = (g.O(u) + g.I(u)) / 2
    return tube(mid + (g.O(u) - g.I(u)) / 2 * np.cos(t)[:, None], OVAL, 10, True, even=False)


def side_wall(g: Gallery) -> list:
    """photo: 21 ovals over the head, 20 more on each side down to the bottom; adjoining ones touch."""
    head = g.s[11]
    p2 = (g.L - head) / 20
    at = [(np.sign(k) * g.s[abs(k)], np.diff(g.s)[max(abs(k) - 1, 0):abs(k) + 1].mean()) for k in range(-10, 11)]
    at += [(sg * (head + (k + .5) * p2), p2) for k in range(20) for sg in (1, -1)]
    parts = [oval(g, s, p / 2 - 0.07) for s, p in at]
    parts.append(tube(g.loop(g.O), RAIL, 10, True, even=False))
    # rule: under the head the band is at least 0.6 deep, beside it 0.8 deep and wide (CONVENTIONS 2). photo: 0.30, so the
    # inner rail grows away from the finger
    I = g.loop(g.I)
    a, out = np.abs(deg(I)), unit(I * [1, 0, 1])
    deep = np.interp(a, [0, 26, 33, 46, 58], [.66, .66, .90, .90, .36])
    rad = np.interp(a, [0, 26, 33, 46, 58], [.21, .21, .24, .24, .18])
    side = unit(np.cross(np.roll(I, -1, 0) - np.roll(I, 1, 0), out))
    t = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    p, q = (np.sign(v) * np.abs(v) ** .7 for v in (np.cos(t), np.sin(t)))         # a flat wire with round edges
    parts.append(skin((I + (deep / 2 - RAIL)[:, None] * out)[:, None] + (deep / 2)[:, None, None] * p[:, None] * out[:, None]
                      + rad[:, None, None] * q[:, None] * side[:, None], True))
    return parts + rope(rope_line(g, g.loop(lambda u: u, 260)), closed=True, **ROPE)


def rope_line(g: Gallery, u):
    """photo: the rope lies on the outer rail, a rope's half width further out and a little inwards."""
    O = g.O(u)
    out = unit(O * [1, 0, 1])
    return O + 0.20 * out + np.array([0, 0.26, 0])


def shank(strip) -> list:
    """photo: 11 wires side by side outside, some turning into rows of grains towards the bottom; a lattice inside."""
    parts = []
    # the skin starts under the shoulder strips, which close to a point on the middle line
    ys, ts = -strip[:, 1], np.radians(deg(strip))
    start = lambda f, w: np.interp(abs(f) * w, ys[::-1][:40], ts[::-1][:40]) - 0.02
    fr = np.linspace(-1, 1, 11)
    for k, f in enumerate(fr):
        a = start(f, 2.2)
        t = np.linspace(a, 2 * np.pi - a, 130)
        w, r = shank_half_width(t) - 0.28, shank_rail(t) - 0.05
        P = np.stack([r * np.sin(t), f * w, r * np.cos(t)], 1)
        rr = 0.5 * 2 * w / 10 + 0.02                      # wires touch: no groove down to nothing
        if k % 2 == 0:
            parts.append(tube(P, np.clip(rr, .17, .25), even=False))
        else:                                             # photo: grains from 115 degrees on
            b = np.radians(118)
            for q in (P[t < b], P[t > 2 * np.pi - b]):
                parts.append(tube(q, np.clip(np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, len(rr[t < b])), rr[t < b]), .17, .25), even=False))
            tb = np.arange(b, 2 * np.pi - b, 0.34 / 9.6)
            for x in tb:
                w1, r1 = shank_half_width(x) - 0.28, shank_rail(x) - 0.03
                parts.append(ball((r1 * np.sin(x), f * w1, r1 * np.cos(x)), 0.19, 12))
    t = np.linspace(np.radians(66), 2 * np.pi - np.radians(66), 220)
    w, r = shank_half_width(t) - 0.05, shank_rail(t) - 0.02   # the sheet that carries the wires, 0.26 thick
    J = np.linspace(-1, 1, 5)
    top = np.stack([r[:, None] * np.sin(t)[:, None] + 0 * J, w[:, None] * J, r[:, None] * np.cos(t)[:, None] + 0 * J], -1)
    parts.append(plate(top, -0.26 * np.stack([np.sin(t), 0 * t, np.cos(t)], 1)[:, None]))
    # inside: a flat band along each rim, flat wires between, a cross bar at every oval's edge
    t = np.linspace(np.radians(60), 2 * np.pi - np.radians(60), 220)
    rad = np.stack([np.sin(t), 0 * t, np.cos(t)], 1)

    def flat(y0, y1, sel=slice(None)):
        top = np.stack([rad[sel] * (RB + 0.32) + [0, 1, 0] * y[sel][:, None] for y in (y0, y1)], 1)
        return plate(top, -0.5 * rad[sel][:, None])
    w = shank_half_width(t)
    for sg in (1, -1):
        parts.append(flat(sg * (w + .02), sg * (w - .55)))
    far = np.abs(t - np.pi) < np.radians(52)              # the narrow bottom holds three wires with gaps, the sides five
    for f in np.linspace(-1, 1, 7)[1:-1]:
        y = f * (w - .5)
        if abs(abs(f) - 1 / 3) > .01:
            parts.append(flat(y - .14, y + .14))
        else:
            parts += [flat(y - .14, y + .14, s) for s in (np.nonzero(~far & (t < np.pi))[0], np.nonzero(~far & (t > np.pi))[0])]
    for x in np.r_[np.radians(60), np.arange(66, 300, 6.2) * np.pi / 180, np.radians(300)]:
        w1, e = shank_half_width(x) - .3, np.array([np.cos(x), 0, -np.sin(x)])
        c = np.array([np.sin(x), 0, np.cos(x)])
        top = np.array([[c * (RB + .30) + e * d + [0, y, 0] for d in (-.14, .14)] for y in (-w1, w1)])
        parts.append(plate(top, -0.5 * c))
    # rule: shank at least 1.0 thick (castability). The photo's two thin layers do not touch, so a spine joins them unseen
    # from 48 degrees down, and the bottom 70 degrees are solid, as a ring that will be sized needs
    for a0, half in ((48, lambda t: np.full(len(t), .55)), (145, lambda t: shank_half_width(t) - .10)):
        t = np.linspace(np.radians(a0), 2 * np.pi - np.radians(a0), 260)
        c = np.stack([np.sin(t), 0 * t, np.cos(t)], 1)
        top = (shank_rail(t) - .08)[:, None, None] * c[:, None] + (half(t)[:, None] * np.array([-1, 0, 1]))[..., None] * [0, 1, 0]
        parts.append(plate(top, -(shank_rail(t) - .08 - RB + .2)[:, None, None] * c[:, None]))
    # photo: one solid bar across the bottom; it is also where the ring is sized
    w1 = shank_half_width(np.pi)
    parts.append(m3.Manifold.cube((0.62, 2 * w1 + .1, shank_rail(np.pi) + .1 - RB + .3), True).translate((0, 0, -(RB - .3 + shank_rail(np.pi) + .1) / 2)))
    return parts


# ---------------------------------------------------------------- the sunflower, on the axis Z
def polar(R, az, h, side=0.0):
    """Azimuth 0 is the front (-Y), growing towards +X; side: mm to the right of the ray."""
    o, e = np.array([np.sin(az), -np.cos(az), 0]), np.array([np.cos(az), np.sin(az), 0])
    return np.asarray(R)[..., None] * o + np.asarray(side)[..., None] * e + np.asarray(h)[..., None] * np.array([0, 0, 1.])


def petal_frame(az):
    return np.array([[np.sin(az), -np.cos(az), 0], [np.cos(az), np.sin(az), 0], [0, 0, 1.]])


GRAIN_ROW = [(4.30, 12.60, .17), (4.66, 12.68, .20), (5.02, 12.75, .22), (5.45, 12.66, .245), (5.87, 12.45, .265), (6.29, 12.12, .29)]


def outer_petal(az) -> list:
    """photo: a loop of rope round a row of six grains that grow outwards; three small grains at its tip."""
    prof = CubicSpline([3.95, 4.3, 4.66, 5.02, 5.45, 5.87, 6.29, 6.62], [12.42, 12.50, 12.56, 12.60, 12.50, 12.32, 12.03, 11.82])
    R = np.array([4.0, 4.6, 5.2, 5.75, 6.2, 6.5, 6.62])
    S = np.array([.30, .36, .46, .57, .60, .42, 0.])
    R, S = np.r_[R, R[-2::-1]], np.r_[S, -S[-2::-1]]
    parts = rope(polar(R, az, prof(R), S), rs=.12, off=.095, lead=.76)
    parts += [ball(polar(np.float64(r), az, np.float64(h)), q) for r, h, q in GRAIN_ROW]
    x = np.linspace(3.95, 6.6, 14)                        # the strip that carries the grains
    J = np.array([-.15, .15])
    top = np.stack([polar(x, az, prof(x) - .04, np.full(14, j)) for j in J], 1)
    parts.append(plate(top, np.array([0, 0, -.30])))
    parts += [ball(polar(np.float64(6.70), az, np.float64(11.68), np.float64(s)), .16, 16) for s in (-.24, 0, .24)]
    return parts


def crown_leaf(az) -> list:
    """photo: two ridges that run to a point over a flat leaf, on a post."""
    B, tip = 3.62, (4.66, 13.30)
    r = np.array([B, 4.0, 4.4, tip[0]])
    h = np.array([13.32, 13.56, 13.50, tip[1]])
    parts = [tube(polar(r, az, h, sg * np.array([.46, .40, .20, 0.])), [.15, .16, .15, .13]) for sg in (1, -1)]
    J = np.linspace(-1, 1, 3)
    top = np.stack([polar(r, az, h - .06, j * np.array([.46, .40, .20, .03])) for j in J], 1)
    parts.append(plate(top, np.array([0, 0, -.27])))
    parts.append(tube(polar(np.array([4.02, 4.02]), az, np.array([12.45, 13.35])), .19))
    return parts


def inner_petal(az, low: bool) -> list:
    """photo: two arched wires that meet in a point, a long grain and a round one between them; 12 high, 12 low."""
    dR, dh = (.12, -.42) if low else (0, 0)
    r = np.array([1.62, 2.05, 2.55, 2.95, 3.21]) + dR * np.array([0, .5, 1, 1, 1])
    h = np.array([14.10, 14.34, 14.28, 14.02, 13.68]) + dh * np.array([.6, .8, 1, 1, 1.2])
    s = np.array([.22, .40, .38, .20, .03]) * (0.9 if low else 1)
    parts = [tube(polar(r, az, h, sg * s), [.14, .14, .14, .14, .13]) for sg in (1, -1)]
    top = np.stack([polar(r, az, h - .10, j * s) for j in (-1, 0, 1)], 1)
    parts.append(plate(top, np.array([0, 0, -.27])))
    R = petal_frame(az)
    slope = unit([.93, 0, -.36]) @ R
    ax = np.stack([slope, R[1], np.cross(slope, R[1])])
    c = polar(np.float64(2.47 + dR), az, np.float64(14.41 + dh - .06))
    parts.append(bean(c, ax, (.36, .23, .23)))
    parts.append(ball(polar(np.float64(1.97 + dR / 2), az, np.float64(14.50 + .8 * dh)), .19, 16))
    foot = np.array([13.05, h[-1] + .02])
    parts.append(tube(polar(np.array([3.35, r[-1]]), az, foot), .17))      # photo: dark posts under the points
    return parts


def flat_ring(r0, r1, h0, h1) -> m3.Manifold:
    return m3.Manifold.cylinder(h1 - h0, r1, r1, 144) .translate((0, 0, h0)) - m3.Manifold.cylinder(h1 - h0 + 1, r0, r0, 144).translate((0, 0, h0 - .5))


SEED = 0.265                                              # photo: 22 px; 1 + 6 + 12 + 18 grains that touch
SEED_RINGS = [(0, 1, 15.27, 0), (.53, 6, 15.18, 0), (1.03, 12, 14.92, 15), (1.52, 18, 14.50, 0)]


def flower() -> list:
    d = np.radians(15)
    parts = [q for k in range(24) for q in outer_petal((k + .5) * d) + crown_leaf(k * d) + inner_petal(k * d, k % 2 == 0)]
    for R, n, h, ph in SEED_RINGS:
        parts += [ball(polar(np.float64(R), np.radians(ph) + 2 * np.pi * k / n, np.float64(h)), SEED) for k in range(n)]
    # hidden: the seed head is a hollow dome, 0.4 thick, open below for the casting investment and a brush
    x = np.array([0.02, .53, 1.03, 1.45, 1.70])
    y = np.array([15.06, 14.97, 14.70, 14.28, 13.98])
    t = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    prof = np.r_[np.stack([x, y], 1), np.stack([x[::-1], y[::-1] - .42], 1)]
    turn = np.stack([np.stack([a * np.cos(t), a * np.sin(t), np.full(72, b)], 1) for a, b in prof])
    parts.append(skin(turn))
    parts.append(flat_ring(3.26, 3.68, 12.96, 13.28))      # photo: the ring that carries both rows of leaves
    parts.append(tube(polar_ring(4.01, 12.44), .19, 10, True, even=False))        # photo: the ring under the posts
    return parts


def polar_ring(R, h, n=160):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([R * np.cos(t), R * np.sin(t), np.full(n, h)], 1)


# ---------------------------------------------------------------- one quarter of the shoulder (x > 0, front)
def strip_curve(n=160):
    P = np.array(CURVES['strip'])
    P = path(np.vstack([P[:-1], [10.05, -.05, 3.35]]), step=.01)
    return P[np.linspace(0, len(P) - 1, n).round().astype(int)]


def radial(P):
    return unit(P * [1, 0, 1])


def shoulder_strip(P) -> list:
    """photo: a bright edge on top of a flat strip, then two rows of grains on a plate, both sides closing to a point."""
    out, T = radial(P), unit(np.gradient(P, axis=0))
    inw = unit(np.cross(out, T))
    inw *= np.sign(inw[len(P) // 3, 1])
    parts = [plate(np.stack([P - .02 * inw, P + .26 * inw], 1), -.80 * out[:, None])]
    room = np.clip((-P[:, 1] + .1) / np.maximum(inw[:, 1], .2), .30, 1.08)
    parts.append(plate(np.stack([P + .1 * inw - .30 * out, P + room[:, None] * inw - .30 * out], 1), -.32 * out[:, None]))
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    for row, first in ((.47, .15), (.90, .37)):
        for x in np.arange(first, s[-1] - .1, .45):
            i = np.searchsorted(s, x)
            if room[i] > row + .1 and -P[i, 1] - row * inw[i, 1] > -.05:
                parts.append(ball(P[i] + row * inw[i] - .20 * out[i], .205, 16))
    self_edge = P + (room[:, None] - .06) * inw - .34 * out
    return parts + ribs(self_edge, s)


def ribs(E, s) -> list:
    """photo: ribbed leaves fall from the plate's inner edge towards the middle and the flower: round bars on a sheet."""
    d = unit([-.85, 1.0, -.26])
    keep = (E[:, 1] < -.35) & (s > .5)
    E, s = E[keep], s[keep]
    L = np.minimum(1.35, (-E[:, 1] - .05) / d[1])
    F = E + L[:, None] * d
    n = unit(np.cross(np.gradient(E, axis=0), d))
    n *= np.sign((n * radial(E)).sum(1))[:, None]
    parts = [plate(np.stack([E - .1 * d, F], 1), -.28 * n[:, None])]
    for x in np.arange(s[0] + .1, s[-1], .60):
        i = min(np.searchsorted(s, x), len(E) - 1)
        parts.append(tube(np.array([E[i], F[i]]) + .04 * n[i], .17))
    return parts


def leaf() -> list:
    """photo: a drop-shaped cushion of grains between two wires."""
    U, S, Lw = (np.array(CURVES[k]) for k in ('leafU', 'leafSide', 'leafL'))
    up = path(np.vstack([U[:-1], S[:3]]), .02)
    lo = path(np.vstack([Lw[:-1], S[:2:-1][:4]]), .02)
    q = np.linspace(0, 1, 40)
    a, b = (np.stack([np.interp(q, np.linspace(0, 1, len(c)), v) for v in c.T], -1) for c in (up, lo))
    n = unit(np.cross(a - b, np.gradient((a + b) / 2, axis=0)))
    n *= np.sign((n * radial(a)).sum(1))[:, None]
    J = np.linspace(0, 1, 13)
    chord = np.linalg.norm(a - b, axis=1)
    H = np.minimum(.30 * chord, .62)[:, None] * np.sqrt(np.clip(1 - (2 * J - 1) ** 2, 0, 1))
    H *= np.sqrt(np.clip(1 - np.clip((q - .8) / .2, 0, 1) ** 2 * .9, 0, 1))[:, None]
    top = a[:, None] * (1 - J)[None, :, None] + b[:, None] * J[None, :, None] + H[..., None] * n[:, None]
    parts = [plate(top[2:], -.36 * n[2:, None])]
    parts += [tube(up, .15), tube(lo, .15)]
    # grains: a honeycomb laid on the cushion, 0.44 apart (photo: 19-20 px)
    X = unit(a[-8] + b[-8] - a[0] - b[0])
    V = unit(np.cross(n[20], X))
    flat = np.stack([(top - a[0]) @ X, (top - a[0]) @ V], -1)
    from scipy.interpolate import LinearNDInterpolator
    lift = LinearNDInterpolator(flat.reshape(-1, 2), np.concatenate([top, np.broadcast_to(n[:, None], top.shape)], -1).reshape(-1, 6))
    inside = LinearNDInterpolator(flat.reshape(-1, 2), np.minimum(np.minimum(J, 1 - J) * chord[:, None], (1 - q)[:, None] * 4.2).ravel())
    pitch = .455
    for i in range(-3, 14):
        for j in range(-9, 10):
            u = np.array([.6 + i * pitch * .866, (j + .5 * (i % 2)) * pitch])
            if inside(u)[0] > .05:
                p = lift(u)[0]
                parts.append(ball(p[:3] + 0.05 * p[3:], .235, 16))
    return parts


def rosette() -> list:
    """photo: a ring, a big grain on its hub, 12 spokes with a small grain each and a larger one on every second."""
    c = np.array([7.99, -4.32, 8.17])
    th, ph = np.radians([45.2, -37.2])
    n = np.array([np.sin(th) * np.cos(ph), np.sin(ph), np.cos(th) * np.cos(ph)])
    a = unit(np.cross([0, 1, 0], n))
    b = np.cross(n, a)
    at = lambda r, w, h: c + r * (np.cos(w) * a + np.sin(w) * b) + h * n
    t = np.linspace(0, 2 * np.pi, 60, endpoint=False)
    parts = [tube(np.array([at(1.04, w, 0) for w in t]), .15, 10, True, even=False)]
    parts += [ball(c + .60 * n, .35, 40), m3.Manifold.sphere(.30, 20).translate(tuple(c + .20 * n))]
    for k in range(12):
        w = 2 * np.pi * (k + .3) / 12
        parts.append(tube(np.array([at(.1, w, .16), at(.55, w, .14), at(1.04, w, 0)]), .125))
        parts.append(ball(at(.56, w, .22), .14, 12))
        if k % 2 == 0:
            parts.append(ball(at(.82, w, .20), .21, 18))
    return parts


def scrolls() -> list:
    s1, s2, s3 = (np.array(CURVES[k]) for k in ('scroll1', 'scroll2', 'scroll3'))
    parts = [tube(s1, np.interp(np.arange(len(s1)), [0, 7, 10], [.17, .16, .15])), ball(s1[-1], .21, 18)]
    parts += [tube(s2, np.interp(np.arange(len(s2)), [0, 3, 6, 12], [.17, .19, .21, .17])), ball(s2[0], .22, 18)]
    parts += [tube(np.vstack([s2[8] * .995, s3]), .17)]
    return parts


def ties(g: Gallery) -> list:
    """Short posts where the photo shows or hides a soldered contact, so that nothing hangs free."""
    r = lambda s: rope_line(g, np.array([s]))[0]
    U, Lw, S = (np.array(CURVES[k]) for k in ('leafU', 'leafL', 'leafSide'))
    near = lambda p: r(min(np.linspace(0, g.s[11] * 1.15, 300), key=lambda s: np.linalg.norm(r(s) - p)))
    pts = [polar(np.float64(6.62), np.radians(7.5), np.float64(11.6)), Lw[6], np.array([7.7, -4.95, 7.6]), np.array(CURVES['scroll2'])[7]]
    parts = [tube(np.array([p, near(p)]), .17) for p in pts]
    parts.append(tube(np.array([U[0], np.array(CURVES['scroll1'])[5]]), .16))
    parts.append(tube(np.array([S[4], [7.35, -4.35, 8.75]]), .16))
    return parts


def bud() -> list:
    """photo: a round bud of grains on the middle line of the shoulder, six drops behind it in rows of 3, 2 and 1."""
    c, th = np.array([8.28, 0, 8.03]), np.radians(50)
    n, a, b = np.array([np.sin(th), 0, np.cos(th)]), np.array([np.cos(th), 0, -np.sin(th)]), np.array([0, 1., 0])
    w = np.radians([1, 20, 40, 60, 80, 90, 90])
    r, h = 1.24 * np.sin(w), 1.26 * np.cos(w) - np.r_[np.zeros(6), .7]
    t = np.linspace(0, 2 * np.pi, 60, endpoint=False)
    prof = np.r_[np.stack([r, h], 1), np.stack([r * .70, h - np.array([.38, .38, .36, .30, .12, 0, 0])], 1)[::-1]]
    at = lambda R, w, z: c + R * (np.cos(w)[..., None] * a + np.sin(w)[..., None] * b) + np.asarray(z)[..., None] * n
    parts = [skin(np.stack([at(R, t, np.full(60, z)) for R, z in prof]))]
    for q, k, p0 in ((0, 1, 0), (23, 6, 0), (46, 11, .2), (68, 14, 0), (89, 15, .1)):
        R, z = 1.36 * np.sin(np.radians(q)), 1.38 * np.cos(np.radians(q))
        parts += [ball(at(R, np.float64(p0 + 2 * np.pi * i / k), np.float64(z)), .28) for i in range(k)]
    ax = np.array([unit([.96, 0, -.28]), [0, 1, 0], unit([.28, 0, .96])])
    for x, z, ys in ((7.85, 10.12, (-1.08, 0, 1.08)), (7.18, 10.72, (-.56, .56)), (6.52, 11.20, (0,))):
        for y in ys:
            p = np.array([x, y, z])
            parts.append(bean(p, ax, (.74, .47, .42)))
            parts.append(tube(np.array([p - .3 * ax[0], p - .75 * ax[0] - [0, .25 * y, .45]]), .19))
        parts.append(tube(np.array([[x - .72, -1.6, z - .30], [x - .72, 0, z - .30], [x - .72, 1.6, z - .30]]), .18))
    parts.append(tube(np.array([[5.75, 0, 11.6], [6.4, 0, 10.75], [7.13, 0, 9.85], [7.9, 0, 9.35]]), .20))
    return parts


# ---------------------------------------------------------------- together
def castings(only=None):
    g, P = Gallery(), strip_curve()
    groups = {
        'wall': lambda: mirrored(side_wall(g), [MIRRORS[0], MIRRORS[2]]),
        'shank': lambda: shank(P),
        'flower': flower,
        'shoulder': lambda: mirrored(shoulder_strip(P), MIRRORS),
        'panel': lambda: mirrored(leaf() + rosette() + scrolls() + ties(g), MIRRORS),
        'bud': lambda: mirrored(bud(), MIRRORS[:2])}
    parts = {}
    for k, f in groups.items():
        if only is None or k in only:
            q = f()
            parts[k] = m3.Manifold.batch_boolean(q, m3.OpType.Add)
            print(f'{k}: {len(q)} parts, {parts[k].num_tri():,} faces', flush=True)
    man = m3.Manifold.batch_boolean(list(parts.values()), m3.OpType.Add) - wires.finger_hole(BORE)
    return man.simplify(0.010)


def one_body(man):
    """The casting. A piece that touches nothing stops the build, except dust of the finger-hole cut."""
    q = sorted(man.decompose(), key=lambda b: -b.volume())
    loose = [b for b in q[1:] if b.volume() > 0.003]
    for b in loose[:20]:
        lo, hi = np.array(b.bounding_box()).reshape(2, 3)
        print('  LOOSE', round(b.volume(), 3), ((lo + hi) / 2).round(2).tolist())
    return q[0], len(loose)


def build(photo) -> Piece:
    """The exam's contract: CAMERA was fitted to the photo, with the ring SHIFTed to where it stands there."""
    man, loose = one_body(castings())
    if loose:
        raise ValueError(f'sunflower build: {loose} loose pieces')
    pose = np.eye(4)
    pose[:3, 3] = SHIFT
    order = checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=BORE, design='sunflower')
    return Piece(seats.manifold_to_trimesh(man), [], order, CAMERA, [], poses=(pose,))

def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    man, loose = one_body(castings())
    if loose:
        raise SystemExit(f'{loose} loose pieces')
    metal = seats.manifold_to_trimesh(man)
    over = look.outline(photo, CAMERA, metal.copy().apply_translation(SHIFT))
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(metal, [], checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=BORE, design='sunflower'), out,
                             photo_stones=[])
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'], rep['grams'])
    views = look.render(metal.copy().apply_translation(SHIFT), [], CAMERA, out / 'views', 'yellow', size=1400, samples=48)
    look.sheet(photo, views, 1600).save(out / 'sheet.jpg', quality=50)
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
