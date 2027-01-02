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
import trimesh
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
from shapely.geometry import Point

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import export
import seats
from bench import checklist, facets, look, valleys, wires
from bench.piece import Piece
from read_photo import CAMERA, CURVES, GALLERY, LEAF_GRAINS, SHIFT

BORE = 17.35                       # US 7, the order
RB = BORE / 2
OVAL = 0.20                        # photo: 0.14; rule: a wax pattern's wall is 0.40 (casting_machines.yaml); where wires run together they count as one
TILT = 0.50                        # the grain plates of the shoulder fall this much per mm inwards
RIM = 0.42                            # the rims' depth over the finger: no more, or they fill the windows from below
SET_BACK = 0.20          # photo: the lattice lies back behind the two rims, which alone touch the finger
ROW = 0.70                         # from one row of the lattice to the next: 0.30 open between them
RAIL_LONG, RAIL_WIDE = 0.67, 0.30  # half sizes of the inner rail: deep along the photo's line of sight, slim across it (photo: 0.36)
# thickness of the three sheets that carry grains and are seen from outside only: (standard, light). The light weight takes
# its gold from their undersides, over the finger
LEAF_T, DOME_T, BUD_T = (0.70, 0.60), (0.62, 0.50), (0.60, 0.50)
BUD_AT, BUD_AXIS = np.array([8.28, 0, 8.03]), np.array([np.sin(np.radians(50)), 0, np.cos(np.radians(50))])
DUST = 1e-4                        # joins only points the STL cannot tell apart: they read as open edges there
FADE = (41, 7, 0.0)                 # the inner rail's depth: full under the head, then shallower
GAP = 0.15                         # no gap narrower than this stays open, and no bridge over one is thinner. rule: 0.13, twice a wax printer's pixel
SLURRY = 0.14                      # the ball that rounds the spaces between grains. rule: 0.13, twice a wax printer's pixel
VALLEY = 0.16                      # rule: every printer but one resolves a gap of 0.13 (machines.too_fine): narrower ones are closed to a round floor
WALL = 0.50                        # rule: a worn wall (casting_rules.csv cast.wall.abs_min). Every sheet that nobody sees is at least this
ROWS = SET_BACK + WALL + .04           # how far out the rows reach where they stand free: 0.5 through, as every worn wall
START = 51                         # degrees from the head where the lattice begins: the shoulder strips end at 54 to 60
FACET = 0.060                      # widest facet across a wire or grain
RAIL = 0.20                        # radius. photo: 0.15; rule: filigree at least 0.25 mm thick (CONVENTIONS 4)
ROPE = dict(rs=0.13, off=0.135, lead=0.78)          # photo: rope 0.47-0.50 across, a strand every 0.40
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
    u = np.linspace(0, s[-1], 40 * len(P))
    d = f(u)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(d, axis=0), axis=1))]
    n = max(int(np.ceil(L[-1] / step)), 2)
    t = np.linspace(0, L[-1], n + 1)[:n if closed else None]
    return f(np.interp(t, L, u))                    # on the curve itself: between the samples a plate's normals would jump


def sides_of(r: float) -> int:
    """Facets round a wire or grain: each narrower than FACET, so that polish shows no flats."""
    return max(16, 4 * int(np.ceil(2 * np.pi * r / FACET / 4)))


def tube(P, r, sides: int = 0, closed: bool = False, step: float = 0.05, even: bool = True) -> m3.Manifold:
    """Round wire along the points; free ends are rounded. r: one radius or one per given point."""
    P = np.asarray(P, float)
    if even:
        q = path(P, step, closed)
        r = r if np.isscalar(r) else np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, len(P)), r)
        P = q
    r = np.broadcast_to(np.asarray(r, float), len(P)).copy()
    sides = sides or sides_of(r.max())
    T, A, B = frames(P, closed)
    if not closed:
        e = np.radians([80, 65, 50, 35, 18])
        P = np.vstack([P[0] - T[0] * r[0] * np.sin(e)[:, None], P, P[-1] + T[-1] * r[-1] * np.sin(e[::-1])[:, None]])
        r = np.r_[r[0] * np.cos(e), r, r[-1] * np.cos(e[::-1])]
        A, B = (np.vstack([np.repeat(q[:1], len(e), 0), q, np.repeat(q[-1:], len(e), 0)]) for q in (A, B))
    # the facets run round the wire in a slow spiral: lying straight, the row on a bent wire's flank is one flat band
    spin = np.radians(0.5) * np.arange(len(P)) if not closed else 2 * np.pi * max(round(len(P) / 720), 1) * np.arange(len(P)) / len(P)
    t = spin[:, None] + np.linspace(0, 2 * np.pi, sides, endpoint=False)
    return skin(P[:, None] + r[:, None, None] * (np.cos(t)[..., None] * A[:, None] + np.sin(t)[..., None] * B[:, None]), closed)


def rope(P, rs: float, off: float, lead: float, closed: bool = False, step: float = 0.038) -> list:
    """Two wires twisted round each other, as a jeweller makes them; closed ropes get a whole number of turns."""
    P = path(P, step, closed)
    L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
    turns = L / lead if not closed else max(round(2 * L / lead), 1) / 2
    _, A, B = frames(P, closed)
    w = 2 * np.pi * turns * np.arange(len(P)) / (len(P) - (0 if closed else 1))
    out = []
    for ph in (0, np.pi):
        Q = P + off * (np.cos(w + ph)[:, None] * A + np.sin(w + ph)[:, None] * B)
        out.append(tube(Q, rs, 0, closed and float(turns).is_integer(), even=False))
    return out


def cord(P, rs: float, off: float, core: float, lead: float, step: float = 0.038, floor: float = .12, closed: bool = False) -> m3.Manifold:
    """A fine rope drawn as one wire: the outline of two strands on a core, twisted. Its grooves have a round floor of radius
    `floor`: two strands laid side by side leave a V there that no printer opens to its bottom."""
    outline = Point(off, 0).buffer(rs, 32).union(Point(-off, 0).buffer(rs, 32)).union(Point(0, 0).buffer(core, 32)).buffer(floor, 32).buffer(-floor, 32).exterior
    n = 4 * int(np.ceil(outline.length / FACET / 4))
    x, y = np.array([outline.interpolate(k / n, normalized=True).coords[0] for k in range(n)]).T
    P = path(P, step, closed)
    _, A, B = frames(P, closed)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))][:, None]
    if closed:                                     # a whole number of turns, and the last section one step before the first
        whole = run[-1] + np.linalg.norm(P[0] - P[-1])
        lead = whole / max(round(float(whole[0]) / lead), 1)
    w = 2 * np.pi * run / lead
    return skin(P[:, None] + (x * np.cos(w) - y * np.sin(w))[..., None] * A[:, None] + (x * np.sin(w) + y * np.cos(w))[..., None] * B[:, None], closed)


def ball(c, r: float) -> m3.Manifold:
    return m3.Manifold.sphere(r, sides_of(r) + (4 if r < .3 else 36)).translate(tuple(np.asarray(c, float)))


def neck(a, ra: float, b, rb: float):
    """What a ball of VALLEY across leaves unreached between two grains, as one solid of revolution: a waist, never under GAP
    thick, that runs into both without an edge. None where the gap is wide enough to stay open."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = np.linalg.norm(b - a)
    if not .02 < d < ra + rb + GAP:
        return None
    ra, rb = ra - .003, rb - .003                      # it dives under the grains' own skin
    for q in np.arange(VALLEY / 2, .3, .01):           # a wider ball where that one would leave a thread for a waist
        x = (d * d + (ra + q) ** 2 - (rb + q) ** 2) / (2 * d)
        y = np.sqrt(max((ra + q) ** 2 - x * x, 0))     # where the ball's middle runs round
        if y >= q + .5 * GAP:
            break
    if y < q + .5 * GAP or not 0 < x < d:
        return None
    t0, t1 = np.arctan2(-y, -x), np.arctan2(-y, d - x)               # from the ball's middle to each grain's
    t = np.linspace(t0, t1, 13)
    X, Y = x + q * np.cos(t), y + q * np.sin(t)
    X, Y = np.r_[.5 * X[0], X, X[-1] + .5 * (d - X[-1])], np.r_[.5 * Y[0], Y, .5 * Y[-1]]
    n = (b - a) / d
    u = unit(np.cross(n, [1, 0, 0] if abs(n[0]) < .9 else [0, 1, 0]))
    w = np.linspace(0, 2 * np.pi, 24, endpoint=False)[:, None]
    ring = np.cos(w) * u + np.sin(w) * np.cross(n, u)
    return skin(a + X[:, None, None] * n + Y[:, None, None] * ring)


def beads(centres, radii) -> list:
    """Grains and the necks between those that stand close: a crevice between two balls is what no printer resolves."""
    c = np.asarray(centres, float).reshape(-1, 3)
    q = np.broadcast_to(np.asarray(radii, float), len(c))
    near = sorted(cKDTree(c).query_pairs(2 * q.max() + GAP))
    return [ball(p, r) for p, r in zip(c, q)] + [k for k in (neck(c[i], q[i], c[j], q[j]) for i, j in near) if k is not None]


def packed(centres, radii, spots, sizes) -> tuple:
    """Grains added on `spots` until no more of these sizes find room, the largest first, each as close to the others as it can lie."""
    c, q = [np.asarray(p, float) for p in centres], list(radii)
    for r in sizes:
        room = np.full(len(spots), np.inf)
        for p, k in zip(c, q):
            room = np.minimum(room, np.linalg.norm(spots - p, axis=1) - k - r)
        while (free := np.flatnonzero(room >= -.01)).size:
            c.append(spots[free[np.argmin(room[free])]])
            q.append(r)
            room = np.minimum(room, np.linalg.norm(spots - c[-1], axis=1) - 2 * r)
    return np.array(c), np.array(q)


def slurry(parts: list, h: float = .015, across: float = SLURRY) -> m3.Manifold:
    """The parts as one body whose crevices are closed as ONE field: out by half `across` and back in by the same, over the whole form at
    once, as a caster's slurry rounds it. Balls stay drawn balls; between them lie soft even dimples. Plugs set one by one leave splinters."""
    man = m3.Manifold.batch_boolean(parts, m3.OpType.Add)
    mesh = seats.manifold_to_trimesh(man)
    reach = across / 2 + valleys.BAND * h
    lo = mesh.bounds[0] - reach - 3 * h
    shape = tuple(np.ceil((mesh.bounds[1] + reach + 3 * h - lo) / h).astype(int))
    f = valleys.field(mesh.triangles.view(np.ndarray), lo, h, shape, reach)
    f = valleys.gaussian_filter(valleys._offset_back(f, across / 2, lo, h), valleys.SOFT) + np.float32(.003)           # just under the drawn skin, where nothing was to close
    v, t = valleys._skin(f, 0., lo, h)
    return man + seats.trimesh_to_manifold(facets.even(trimesh.Trimesh(v, t, process=False), valleys.Form(f, lo, h), rounds=3))


def pushed(p: np.ndarray, pair: np.ndarray, pitch: float) -> np.ndarray:
    """Neighbours push and pull each other towards the pitch: one step."""
    v = p[pair[:, 1]] - p[pair[:, 0]]
    L = np.maximum(np.linalg.norm(v, axis=1), 1e-6)
    push = ((L - pitch) * np.where(L < pitch, .5, .12) / L)[:, None] * v
    move = np.zeros_like(p)
    np.add.at(move, pair[:, 0], push)
    np.add.at(move, pair[:, 1], -push)
    return p + .5 * move


def hexagonal(top: np.ndarray, pitch: float, angle: float, phase: float, inset: float, end: float) -> tuple:
    """Places for grains of one size on a curved sheet, each the same way from its six neighbours, and the sheet's normals there. Begun
    as a flat honeycomb; on the sheet they push and pull each other to the pitch, and one comes in wherever a whole one finds room."""
    S = top.reshape(-1, 3)
    M = unit(np.cross(np.gradient(top, axis=0), np.gradient(top, axis=1)))
    M = (M * np.sign((M * radial(top)).sum(-1))[..., None]).reshape(-1, 3)
    fine = cKDTree(S)
    rims = [(cKDTree(path(q, .02)), k) for q, k in ((top[:, 0], inset), (top[:, -1], inset), (top[-1], end))]
    room = lambda p: np.min([q.query(p)[0] - k for q, k in rims], 0)
    free = S[room(S) > 0]

    def on(p):
        i = fine.query(p)[1]
        return p - ((p - S[i]) * M[i]).sum(1)[:, None] * M[i], M[i]
    mid, w = S.mean(0), unit(M.mean(0))
    e = unit(np.cross(w, [0, 1, 0]))
    e = np.stack([np.cos(angle) * e + np.sin(angle) * np.cross(w, e), -np.sin(angle) * e + np.cos(angle) * np.cross(w, e)])
    i, j = (v.ravel() for v in np.meshgrid(np.arange(-12, 13), np.arange(-12, 13)))
    q = np.stack([i + .5 * (j % 2) + phase, (j + phase) * np.sqrt(3) / 2], 1) * pitch
    d, k = cKDTree((S - mid) @ e.T).query(q)
    p = S[k[d < .12]]
    for turn in range(500):
        tree = cKDTree(p)
        pair = tree.query_pairs(1.28 * pitch, output_type='ndarray')
        p, n = on(pushed(p, pair, pitch))
        if turn % 50 == 49:
            keep = room(p) > -.015
            for _, b in sorted(tree.query_pairs(.75 * pitch)):
                keep[b] = False
            p, n = p[keep], n[keep]
            while turn < 450 and (d := cKDTree(p).query(free)[0]).max() >= .80 * pitch:
                p, n = on(np.vstack([p, free[d.argmax()]]))
    return p, n


def bean(c, axes, half, n: int = 96) -> m3.Manifold:
    """An ellipsoid; axes: rows are its directions."""
    M = np.asarray(axes, float).T * np.asarray(half, float)
    return m3.Manifold.sphere(1.0, n).transform(np.column_stack([M, c]))


def plate(top: np.ndarray, down, rows: bool = False) -> m3.Manifold:
    """A sheet from its top surface (n, m, 3) and the vector(s) to its underside."""
    ring = np.concatenate([top, (top + down)[:, ::-1]], 1)
    if not rows:
        return skin(ring)
    ring = np.concatenate([ring, ring[:, :1]], 1)
    cols = []                                      # a twisted sheet: in rows no wider than FACET, over the faces and down the edges
    for a, b in zip(ring.swapaxes(0, 1)[:-1], ring.swapaxes(0, 1)[1:]):
        k = max(int(np.ceil(np.linalg.norm(b - a, axis=1).max() / FACET)), 1)
        cols += [a + (b - a) * i / k for i in range(k)]
    return skin(np.stack(cols, 1))


def smooth(top: np.ndarray, n: int = 48) -> np.ndarray:
    """The sheet's few rows as many, on the smooth curve through them."""
    k = np.arange(len(top))
    return CubicSpline(k, top)(np.linspace(0, k[-1], n))


def mirrored(parts: list, which) -> list:
    return [q for s in which for q in ([p.mirror(tuple(float(v < 0) for v in s)) if (s < 0).sum() == 1 else
                                        p.scale(tuple(s)) if (s < 0).any() else p for p in parts])]


# ---------------------------------------------------------------- the band: rails, ovals, ropes, skin, lattice
def deg(P):
    return np.degrees(np.arctan2(P[..., 0], P[..., 2]))


def shank_half_width(t):           # photo: traced rims at both sides
    return 2.19 + 0.156 * np.cos(t) - 0.53 * np.cos(2 * t)


LOW = 0.76                         # least height of the outer rail's middle over the inner one's: an open window of 0.3 stays between 0.40 wires


def shank_rail(t):                 # photo; there it closes to 0.3 over the finger at the bottom: it never comes lower than LOW
    c = np.cos(t)
    photo, least = 9.793 + 0.681 * c - 0.133 * np.cos(2 * t), RB + RAIL + LOW
    return (photo + least + np.sqrt((photo - least) ** 2 + .08 ** 2)) / 2          # one even line, without a dip or a corner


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

    def loop(self, f, n=640):
        """A whole closed line round the finger."""
        return f(np.linspace(-self.L, self.L, n, endpoint=False))


def under_head(P):
    """1 under the head, 0 on the shank."""
    k = np.clip((66 - np.abs(deg(P))) / 12, 0, 1)
    return k * k * (3 - 2 * k)


def oval(g: Gallery, s: float, half: float) -> m3.Manifold:
    t = np.linspace(0, 2 * np.pi, 144, endpoint=False)
    u = s + half * np.sin(t)
    O, I = g.O(u), g.I(u)
    up = unit(O - I)
    k = under_head((O + I) / 2)[:, None]                       # photo: under the head it stands on the rails, on the shank it runs into them
    O, I = O - k * (RAIL + OVAL - .12) * up, I + k * (RAIL_WIDE + OVAL - .10) * up
    return tube((O + I) / 2 + (O - I) / 2 * np.cos(t)[:, None], OVAL, 32, True, even=False)


def side_wall(g: Gallery) -> list:
    """photo: 21 ovals over the head, 20 more on each side down to the bottom; adjoining ones touch."""
    head = g.s[11]
    p2 = (g.L - head) / 20
    at = [(np.sign(k) * g.s[abs(k)], np.diff(g.s)[max(abs(k) - 1, 0):abs(k) + 1].mean()) for k in range(-10, 11)]
    at += [(sg * (head + (k + .5) * p2), p2) for k in range(20) for sg in (1, -1)]
    parts = [oval(g, s, p / 2) for s, p in at]         # two neighbours share one wire: a window of 0.4 stays in each
    parts.append(tube(g.loop(g.O, 1000), RAIL, 0, True, even=False))
    # rule: the rail of an openwork band is at least 0.6 deep and wide (CONVENTIONS 2); the photo's wire is 0.36. The rest lies
    # on the photo's line of sight, out and away from the middle: the picture keeps its slim wire and open ovals
    I = g.loop(g.I, 800)
    out = unit(I * [1, 0, 1])
    side = unit(np.cross(np.roll(I, -1, 0) - np.roll(I, 1, 0), out))
    side *= np.sign(-side[:, 1:2])
    long, wide = unit(out + side), unit(out - side)
    t = np.linspace(0, 2 * np.pi, 2001)
    sec = np.stack([np.sign(v) * np.abs(v) ** e for v, e in ((np.cos(t), .75), (np.sin(t), .85))], 1)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(sec * [RAIL_LONG, RAIL_WIDE], axis=0), axis=1))]
    p, q = (np.interp(np.linspace(0, run[-1], 110, endpoint=False), run, v) for v in sec.T)         # a flat wire with round edges
    k = under_head(I)[:, None]
    deep = np.maximum(np.clip((FADE[0] - np.abs(deg(I))) / FADE[1], 0, 1) ** 1.5, FADE[2] * np.clip((64 - np.abs(deg(I))) / 8, 0, 1))[:, None]        # shallower before the corner: there the far side shows it from its flank
    mid, half, thin = I + .16 * deep * long, (RAIL + deep * (RAIL_LONG - RAIL))[:, None], (RAIL + k * (RAIL_WIDE - RAIL))[:, None]
    parts.append(skin(mid[:, None] + half * p[:, None] * long[:, None] + thin * q[:, None] * wide[:, None], True))
    lie = rope_line(g, g.loop(lambda u: u, 900))
    parts.append(tube(lie - .17 * unit(lie * [1, 0, 1]), .20, 0, True, even=False))              # hidden: the rope lies on a wire
    return parts + [cord(lie, core=.14, floor=.095, closed=True, **ROPE)]


def rope_line(g: Gallery, u):
    """photo: the rope lies on the outer rail, a rope's half width further out and a little inwards."""
    O = g.O(u)
    out = unit(O * [1, 0, 1])
    return O + 0.29 * out + np.array([0, 0.22, 0])


def shank(strip) -> list:
    """photo: 11 wires side by side outside, some turning into rows of grains towards the bottom; a lattice inside."""
    parts = []
    # the skin starts under the shoulder strips, which close to a point on the middle line
    ys, ts = -strip[:, 1], np.radians(deg(strip))
    start = lambda f, w: np.interp(abs(f) * w, ys[::-1][:40], ts[::-1][:40]) - 0.02
    fr = np.linspace(-1, 1, 11)
    thick = lambda w: np.maximum(w / 10 + .02, .20)         # photo: the wires touch, all the way up to the wide shoulder
    for k, f in enumerate(fr):
        a = start(f, 2.2)
        t = np.linspace(a, 2 * np.pi - a, int((2 * np.pi - 2 * a) * 9.8 / .06))
        w = shank_half_width(t) - 0.28
        rr = thick(w)
        r = shank_rail(t) - 0.05 - np.maximum(rr - .25, 0)
        P = np.stack([r * np.sin(t), f * w, r * np.cos(t)], 1)
        parts.append(tube(P, rr, even=False))
        if k % 2:                                         # photo: from 115 degrees on every second wire carries grains
            tb = np.arange(np.radians(118), 2 * np.pi - np.radians(118), 0.45 / 9.6)
            w1, r1 = shank_half_width(tb) - 0.28, shank_rail(tb) + 0.05
            parts += [ball(q, 0.17) for q, x in zip(np.stack([r1 * np.sin(tb), f * w1, r1 * np.cos(tb)], 1), tb) if abs(x - np.pi) > .11]
    # the wires touch: the ball of VALLEY rolled along each groove gives it a round floor instead of a crevice
    for f0, f1 in zip(fr[:-1], fr[1:]):
        a = max(start(f0, 2.2), start(f1, 2.2)) + .02
        t = np.linspace(a, 2 * np.pi - a, 900)
        w, q = shank_half_width(t) - 0.28, VALLEY / 2
        rr, half = thick(w) - .003, w / 10
        y = np.sqrt((rr + q) ** 2 - half ** 2)
        k = np.linspace(-1, 1, 15) * np.arctan2(half, y)[:, None]
        Y, Z = q * np.sin(k), y[:, None] - q * np.cos(k)
        Y, Z = np.c_[-half, .5 * (Y[:, 0] - half), Y, .5 * (Y[:, -1] + half), half], np.c_[0 * t - .1, .5 * Z[:, 0], Z, .5 * Z[:, -1], 0 * t - .1]
        R, Y = (shank_rail(t) - .05 - np.maximum(thick(w) - .25, 0))[:, None] + Z, Y + ((f0 + f1) / 2 * w)[:, None]
        parts.append(skin(np.stack([R * np.sin(t)[:, None], Y, R * np.cos(t)[:, None]], -1)))
    t = np.linspace(np.radians(60), 2 * np.pi - np.radians(60), 232)
    early = np.clip((68 - np.degrees(np.minimum(t, 2 * np.pi - t))) / 6, 0, 1)                # there it stays below the strips' points
    w, r = shank_half_width(t) - 0.25 - .22 * (1 - early), shank_rail(t) - 0.05 - .08 * early   # its top at the wires' middles, under the grooves' floors
    J = np.linspace(-1, 1, 5)
    top = np.stack([r[:, None] * np.sin(t)[:, None] + 0 * J, w[:, None] * J, r[:, None] * np.cos(t)[:, None] + 0 * J], -1)
    deep = WALL - .11 + .12 * np.clip((82 - np.degrees(np.minimum(t, 2 * np.pi - t))) / 8, 0, 1)                  # with the floors over it 0.5; by the shoulder it lies bare
    parts.append(plate(top, -deep[:, None, None] * np.stack([np.sin(t), 0 * t, np.cos(t)], 1)[:, None]))
    # inside: a flat band along each rim, flat wires between, a cross bar at every oval's edge. On the sides they stand free; at the
    # bottom, where the ring is thin, they are raised bars on the sheet
    t = np.linspace(np.radians(START), 2 * np.pi - np.radians(START), 236)
    rad = np.stack([np.sin(t), 0 * t, np.cos(t)], 1)

    def flat(y0, y1, low, high, on=slice(None)):
        mid = rad[on] * (RB + (high + low) / 2)[on][:, None] + [0, 1, 0] * ((y0 + y1) / 2)[on][:, None]
        return flat_wire(mid, [0, 1, 0] * ((y1 - y0) / 2)[on][:, None], rad[on] * ((high - low) / 2)[on][:, None])
    w = shank_half_width(t)
    gap = lambda x: shank_rail(x) + .08 - WALL - RB                       # the sheet's underside over the finger

    def reach(x):                                                          # where a slot under 0.24 would stay between bar and sheet, it rises into the sheet
        k = np.maximum(np.clip((ROWS + .30 - gap(x)) / .16, 0, 1), np.clip((71 - np.degrees(np.minimum(x, 2 * np.pi - x))) / 4, 0, 1))         # and where the sheet begins: its end over free rows is a pocket
        return ROWS + k * k * (3 - 2 * k) * np.maximum(gap(x) + .16 - ROWS, 0)          # so deep that its straight flank meets the sheet, not its soft corner
    low, high = 0 * t + SET_BACK, reach(t)
    under = under_head(rad) + .25 * np.clip((78 - np.abs(deg(rad))) / 8, 0, 1)                               # there the rail grows wide: the rim stays round it
    k = np.clip((95 - np.abs(deg(rad))) / 10, 0, 1)                    # rule: 0.5 at its rounded edge too, where the sheet stands clear of it
    for sg in (1, -1):
        parts.append(flat(sg * (w + .21 + .50 * under), sg * (w - .34), 0 * t - .15, RIM + (WALL + .09 - RIM) * k * k * (3 - 2 * k), np.abs(t - np.pi) < np.radians(120)))
    for y in np.arange(-3, 4) * ROW:                     # photo: one even grid all the way round. Straight rows; where the ring narrows the outer ones run in under the rims
        on = np.abs(y) < w - .10
        for side_ in ((t < np.pi), (t > np.pi)) if not on.all() else (slice(None),):
            parts.append(flat(0 * t + y - .20, 0 * t + y + .20, low, high, side_ & on if not on.all() else side_))
    for x in np.linspace(START + .7, 359.3 - START, 37) * np.pi / 180:
        w1, e = shank_half_width(x) - .3, np.array([np.cos(x), 0, -np.sin(x)])
        c = np.array([np.sin(x), 0, np.cos(x)])
        lo_, hi = SET_BACK - .08, reach(x) - .07 * (reach(x) < ROWS + .01)          # photo: the cross bars stand a little over the rows
        y = np.linspace(-w1, w1, 2)[:, None]
        parts.append(flat_wire(c * (RB + (lo_ + hi) / 2) + y * [0, 1, 0], 0 * y + e * .20, 0 * y + c * (hi - lo_) / 2))
    # rule: the wires close the outside, so the band is 1.0 deep (final_check). Three webs join the two layers on the sides, and a
    # wall behind each rim does it at the bottom
    webs = [(0 * t + y, .20 + 0 * t, side, .45) for y in (-2 * ROW, 0, 2 * ROW) for side in ((gap(t) > .46) & (np.cos(t) > -.5) & (t < np.pi), (gap(t) > .46) & (np.cos(t) > -.5) & (t > np.pi))]       # behind every second row, as thick as it: not seen
    for y, half, on, foot in webs:
        out = shank_rail(t) - .06
        top = np.stack([rad * out[:, None] + [0, 1, 0] * (y + e * half)[:, None] for e in (-1, 1)], 1)
        parts.append(plate(top[on], (-(out - RB - foot)[:, None, None] * rad[:, None])[on]))
    # photo: one solid bar across the bottom; it is also where the ring is sized. Its outside covers the wires: with their grooves in it they read as cuts of 0.13
    w1 = shank_half_width(np.pi)
    parts.append(m3.Manifold.cube((0.62, 2 * w1 + .1, shank_rail(np.pi) + .15 - RB + .3), True).translate((0, 0, -(RB - .3 + shank_rail(np.pi) + .15) / 2)))
    return parts


# A single wire that stands free gets a second one behind it, away from the eye: 0.5 deep, as wide as the photo's


# ---------------------------------------------------------------- the sunflower, on the axis Z
def polar(R, az, h, side=0.0):
    """Azimuth 0 is the front (-Y), growing towards +X; side: mm to the right of the ray."""
    o, e = np.array([np.sin(az), -np.cos(az), 0]), np.array([np.cos(az), np.sin(az), 0])
    return np.asarray(R)[..., None] * o + np.asarray(side)[..., None] * e + np.asarray(h)[..., None] * np.array([0, 0, 1.])


def petal_frame(az):
    return np.array([[np.sin(az), -np.cos(az), 0], [np.cos(az), np.sin(az), 0], [0, 0, 1.]])


SINK, GRAIN = 0.04, 0.212
GRAIN_ROW = [(4.30, 12.63), (4.66, 12.72), (5.02, 12.80), (5.45, 12.72), (5.87, 12.51), (6.29, 12.18)]


def outer_petal(az) -> list:
    """photo: a loop of rope round a row of six grains that stands free between two long slots; a small grain at its tip.
    Rope and row are wires held at both ends. rule: a wax pattern's wire is 0.30 (casting_machines.yaml), its wall 0.40. Nearer the
    flower than 5.4 two ropes of 0.33, two slots of 0.20 and a grain of 0.42 are more than the room between two neighbours."""
    prof = CubicSpline([3.95, 4.3, 4.66, 5.02, 5.45, 5.87, 6.29, 6.62], np.array([12.42, 12.50, 12.56, 12.60, 12.50, 12.32, 12.03, 11.82]) - .07)          # .07: so the row of grains stands over the rope, as it shows in the photo
    R = np.array([4.0, 4.6, 5.2, 5.6, 5.95, 6.3, 6.52, 6.62])
    S = np.array([.28, .34, .42, .53, .605, .58, .39, 0.])        # photo: two loops touch where they are widest, and stand apart nearer the flower
    line = polar(np.r_[R, R[-2::-1]], az, prof(np.r_[R, R[-2::-1]]), np.r_[S, -S[-2::-1]])
    parts = [cord(line, rs=.085, off=.08, core=.12, lead=.62, floor=.145), tube(line - [0, 0, .15], .16)]                 # hidden: the rope lies on a wire of 0.32
    c = np.array([polar(np.float64(r), az, np.float64(h) - SINK) for r, h in GRAIN_ROW])
    way, apart = unit(np.gradient(c, axis=0)), np.linalg.norm(np.diff(c, axis=0), axis=1)
    apart = np.r_[apart[0], (apart[1:] + apart[:-1]) / 2, apart[-1]]
    side = petal_frame(az)[1]
    parts += [bean(p, np.stack([v, side, np.cross(v, side)]), (max(l / 2 + .005, GRAIN), GRAIN, GRAIN + .01)) for p, v, l in zip(c, way, apart)]         # photo: they touch, so each is as long as its share of the row
    x = np.linspace(3.95, 6.62, 40)
    parts.append(tube(polar(x, az, np.interp(x, [r for r, _ in GRAIN_ROW] + [6.62], [h for _, h in GRAIN_ROW] + [11.84]) - SINK - .08), .16))            # the row's wire, in the grains' shadow
    parts.append(ball(polar(np.float64(6.80), az, np.float64(11.66)), .20))
    x = np.linspace(3.95, 4.95, 24)                       # towards the crown no daylight fits between rope and grains: a sheet there, not a tangle of fillings
    bed = np.stack([polar(x, az, prof(x) - .10, j * np.interp(x, R, S)) for j in (-1, 0, 1)], 1)
    parts.append(plate(bed, np.array([0, 0, -WALL]), rows=True))
    return parts


def crown_leaf(az) -> list:
    """photo: two ridges that run to a point over a flat leaf, on a post."""
    B, tip = 3.62, (4.66, 13.30)
    r = np.array([B, 4.0, 4.4, tip[0]])
    h = np.array([13.32, 13.56, 13.50, tip[1]])
    parts = [tube(polar(r, az, h - d, sg * np.array([.46, .40, .20, 0.])), [.15, .16, .15, .15]) for sg in (1, -1) for d in (0, .22)]
    J = np.linspace(-1, 1, 3)
    top = np.stack([polar(r, az, h - .06, j * .9 * np.array([.46, .40, .20, .03])) for j in J], 1)
    parts.append(plate(smooth(top), np.array([0, 0, -.44]), rows=True))
    parts.append(tube(polar(np.array([4.02, 4.02]), az, np.array([12.45, 13.16])), .19))                  # its round top stays inside the leaf
    return parts


def inner_petal(az, low: bool) -> list:
    """photo: two arched wires that meet in a point, a long grain and a round one between them; 12 high, 12 low."""
    dR, dh = (.12, -.38) if low else (0, 0)
    r = np.array([1.63, 2.05, 2.55, 2.95, 3.21]) + dR * np.array([0, .5, 1, 1, 1])
    h = np.array([14.10, 14.34, 14.28, 14.02, 13.68]) + dh * np.array([.45, .8, 1, 1, 1.2])
    s = np.array([.22, .40, .38, .20, .03]) * (0.9 if low else 1)
    parts = [tube(polar(r, az, h - d, sg * s), .15) for sg in (1, -1) for d in (0, .22)]
    top = np.stack([polar(r, az, h - .10, j * .85 * s) for j in (-1, 0, 1)], 1)       # its edges stay inside the wires
    parts.append(plate(smooth(top), np.array([0, 0, -.44]), rows=True))
    R = petal_frame(az)
    slope = unit([.93, 0, -.36]) @ R
    ax = np.stack([slope, R[1], np.cross(slope, R[1])])
    c = polar(np.float64(2.47 + dR), az, np.float64(14.41 + dh + .02))
    parts.append(bean(c, ax, (.33, .17, .19)))
    parts.append(ball(polar(np.float64(1.97 + 1.5 * dR), az, np.float64(14.54 + .85 * dh)), .16))
    parts.append(tube(polar(np.full(2, 1.97 + 1.5 * dR), az, np.array([14.00, 14.50]) + .85 * dh), .14))         # hidden: its foot on the leaf
    foot = np.array([13.05, h[-1] + .02])
    parts.append(tube(polar(np.array([3.35, r[-1]]), az, foot), .17))      # photo: dark posts under the points
    return parts


def flat_wire(mid, wide, high, closed: bool = False) -> m3.Manifold:
    """A flat wire: its middle line (n, 3), and from it the vectors to its side and to its top. A little crowned with soft corners, as
    drawn wire is: a dead flat face shows every facet that touches it, and no polishing keeps it."""
    f = lambda v: np.sign(v) * np.abs(v) ** .7
    x, y = np.linalg.norm(wide, axis=1).mean(), np.linalg.norm(high, axis=1).mean()
    a = np.linspace(0, np.pi / 2, 4001)
    turn = np.arctan2(np.sin(a) ** 1.3 / y, np.cos(a) ** 1.3 / x)                 # its corners turn as evenly as its flats
    a = np.interp(np.arange(23) * np.pi / 46, turn, a)
    a = np.concatenate([a + k * np.pi / 2 if k % 2 == 0 else k * np.pi / 2 + np.r_[0, np.pi / 2 - a[:0:-1]] for k in range(4)])[:, None]
    return skin(mid[:, None] + f(np.cos(a)) * wide[:, None] + f(np.sin(a)) * high[:, None], closed)


def flat_ring(r0: float, r1: float, z0: float, z1: float) -> m3.Manifold:
    t = np.linspace(0, 2 * np.pi, 360, endpoint=False)
    e = np.stack([np.cos(t), np.sin(t), 0 * t], 1)
    return flat_wire(e * (r0 + r1) / 2 + [0, 0, (z0 + z1) / 2], e * (r1 - r0) / 2, 0 * e + [0, 0, (z1 - z0) / 2], closed=True)


# photo: 1 + 6 + 12 + 18 grains of 0.5, touching. Three that touch hide a pit no printer opens, and what fills it drowns them to a third:
# so every grain is a little smaller than the photo's and touches the next, more than half of it out of its sheet; a neck (see `beads`) fills what stays too fine
SEED = 0.28
STAND = 0.04
BUD_STAND = 0.07
SEED_STAND = 0.13                                         # so high that the sheet under the grains lies in their shadow
LEAF_GRAIN, LEAF_PITCH, LEAF_STAND = 0.185, 0.41, 0.05       # photo: 52 seen, touching. 0.04 apart at their waists, so that the slurry's dimples go as deep as the photo's shadows
SEED_RINGS = [(0, 1, 0), (.53, 6, 0), (1.03, 12, 0), (1.43, 16, 0)]          # photo: 1 + 6 + 12 + 14, the radii fitted to 1 px to the grains' middles. 14 leave bare places between ring and leaves that here no black shadow hides: 16 touch


def flower(light: bool = False) -> list:
    d = np.radians(15)
    petal = slurry(outer_petal(0.), across=.17)                                     # one, closed as one field, a little wider than `closed` below, which then adds nothing; the other 23 are its turned copies
    parts = [petal.rotate((0, 0, (k + .5) * 15)) for k in range(24)] + [q for k in range(24) for q in crown_leaf(k * d)]
    head = [q for k in range(24) for q in inner_petal(k * d, k % 2 == 0)]
    dome = CubicSpline([0.02, .53, 1.03, 1.45, 1.70], [15.29, 15.20, 14.93, 14.51, 14.17])          # the sheet under the grains
    c = np.array([polar(np.float64(R), np.radians(ph) + 2 * np.pi * k / n, dome(R)) for R, n, ph in SEED_RINGS for k in range(n)])
    R = np.hypot(c[:, 0], c[:, 1])[:, None]
    c += SEED_STAND * unit(np.hstack([-dome(R[:, 0], 1)[:, None] * c[:, :2] / np.maximum(R, 1e-9), np.ones((len(c), 1))]))
    head += [ball(p, SEED) for p in c]
    # hidden: the seed head is a hollow dome, 0.4 thick, open below for the casting investment and a brush
    x = np.linspace(0.02, 1.70, 34)
    y = dome(x)
    t = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    prof = np.r_[np.stack([x, y], 1), np.stack([.94 * x[::-1], y[::-1] - DOME_T[light]], 1)]
    turn = np.stack([np.stack([a * np.cos(t), a * np.sin(t), np.full(180, b)], 1) for a, b in prof])
    head.append(skin(turn))
    prof = np.array([(1.35, 13.63), (2.10, 13.63), (2.10, 14.06), (1.95, 14.14), (1.80, 14.22), (1.66, 14.32), (1.50, 14.46), (1.35, 14.56)])
    turn = np.stack([np.stack([a * np.cos(t), a * np.sin(t), np.full(180, b)], 1) for a, b in prof])
    head.append(skin(np.concatenate([turn, turn[:1]])[:-1], True))        # a collar that rises from the leaves' roots to the seeds: one slope instead of a tangle of pits
    parts.append(slurry(head, .016, .21))
    parts.append(flat_ring(3.26, 3.68, 12.78, 13.28))      # photo: the ring that carries both rows of leaves
    parts.append(flat_ring(3.80, 4.34, 11.98, 12.58))        # photo: the ring under the posts
    return parts


def polar_ring(R, h, n=420):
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
    parts = [plate(np.stack([P - .02 * inw, P + .26 * inw], 1), -WALL * out[:, None], rows=True)]
    room = np.clip((-P[:, 1] + .1) / np.maximum(inw[:, 1], .2), .30, 1.08)
    down, up = unit(inw - TILT * out), unit(out + TILT * inw)         # photo: the plate falls away inwards: of the near one only one row shows
    foot = P + .12 * inw - .08 * out
    parts.append(plate(np.stack([foot + .14 * down, foot + room[:, None] * down], 1), -WALL * up[:, None], rows=True))      # .14: inside the edge strip
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    c = []
    for row, first in ((.30, .12), (.72, .37)):       # .12: the plate's end cuts the first grain in half, no graze
        for x in np.arange(first, s[-1] - .1, .43):
            i = np.searchsorted(s, x)
            if room[i] > row + .1 and -P[i, 1] - row * inw[i, 1] > -.05:
                c.append(foot[i] + row * down[i] + STAND * up[i])
    parts += [ball(p, .205) for p in c]
    self_edge = foot + (room[:, None] - .06) * down - .10 * up
    return [slurry(parts, across=.17)] + ribs(self_edge, s)


def ribs(E, s) -> list:
    """photo: ribbed leaves fall from the plate's inner edge towards the middle and the flower: round bars on a sheet."""
    d = unit([-.85, 1.0, -.26])
    keep = (E[:, 1] < -.35) & (s > .5)
    E, s = E[keep], s[keep]
    fine = np.linspace(s[0], s[-1], 2 * len(s))           # the sheet's twisted edge in steps that no polish shows
    E, s = CubicSpline(s, E)(fine), fine
    L = np.minimum(1.30, (-E[:, 1] - .05) / d[1])
    F = E + L[:, None] * d
    n = unit(np.cross(np.gradient(E, axis=0), d))
    n *= np.sign((n * radial(E)).sum(1))[:, None]
    half = (WALL + .06) / 2
    end = F - np.minimum(.2, L / 2)[:, None] * d
    parts = [plate(np.stack([E - .1 * d, end], 1), -2 * half * n[:, None], rows=True),
             tube(end - half * n, half - .003)]           # its end is round: a square one runs out to a thin corner over the finger
    step = np.diff(E, axis=0)
    apart = np.r_[0, np.cumsum(np.linalg.norm(step - (step @ d)[:, None] * d, axis=1))]         # square to the bars: E runs at a slant to them
    for x in np.arange(.12, apart[-1], .52):              # photo: the sheet shows between them, 0.2 wide
        i = min(np.searchsorted(apart, x), len(E) - 1)
        if L[i] < .36:                       # no longer than it is wide: a stub that only runs into its mirror twin
            continue
        run = np.linspace(0, 1, 60)[:, None] * (F[i] - E[i]) + E[i] + .06 * n[i] - BUD_AT
        along = np.maximum(run @ BUD_AXIS, 0)
        inside = np.hypot(np.linalg.norm(run - (run @ BUD_AXIS)[:, None] * BUD_AXIS, axis=1), along) < 1.37
        stop = E[i] + (F[i] - E[i]) * (np.argmax(inside) / 59 if inside.any() else 1)        # its round end stays within the bud's shell
        bar = np.array([E[i], E[i] + .5 * (stop - E[i]) + .10 * n[i], stop]) + .03 * n[i]
        parts += [tube(bar - h * n[i], .155) for h in (0, .07, .14)]           # straight feet: a round underside over the sheet is a crevice
    return parts


def leaf(light: bool = False) -> list:
    """photo: a drop-shaped cushion of grains between two wires."""
    U, S, Lw = (np.array(CURVES[k]) for k in ('leafU', 'leafSide', 'leafL'))
    up = path(np.vstack([U[:-1], S[:3]]), .02)
    lo = path(np.vstack([Lw[:-1], S[:1:-1]]), .02)
    # cut across the leaf's own length: where the two edges meet round the blunt end, sections from edge to edge would fold the sheet
    X = unit(S[2] - (U[0] + Lw[0]) / 2)
    q = 1 - np.linspace(1, 0, 118) ** 1.5
    x0, x1 = max(up[0] @ X, lo[0] @ X), up[-1] @ X - .03
    a, b = (np.stack([np.interp(x0 + q * (x1 - x0), np.maximum.accumulate(c @ X) + 1e-7 * np.arange(len(c)), v) for v in c.T], -1) for c in (up, lo))
    n = unit(np.cross(a - b, X))
    n *= np.sign((n * radial(a)).sum(1))[:, None]
    n = np.broadcast_to(unit(n[20:].mean(0)), n.shape)
    J = (1 - np.cos(np.linspace(0, np.pi, 81))) / 2
    chord = np.linalg.norm(a - b, axis=1)
    # photo: one round cushion. The edges rise and fall along it, so its crest is a plain curve over them, not a height above them
    base = ((a + b) / 2 * n).sum(1)
    crest = np.polyval(np.polyfit(q, base + np.minimum(.33 * chord, .68), 2), q)
    H = np.clip(crest - base, .1, .9) * np.sqrt(np.clip(1 - np.clip((q - .75) / .25, 0, 1) ** 2 * .9, 0, 1)) * np.clip(chord / 1.2, 0, 1)
    H = np.convolve(np.pad(H, 6, 'edge'), np.ones(13) / 13, 'valid')[:, None] * np.sqrt(np.clip(1 - (2 * J - 1) ** 2, 0, 1))
    top = a[:, None] * (1 - J)[None, :, None] + b[:, None] * J[None, :, None] + H[..., None] * n[:, None]
    # the underside is flat along both edges and hollow in the middle: a cushion as thick everywhere, measured along n, would run
    # out to a knife edge where its side is steep
    under = np.maximum(H - LEAF_T[light], 0) - .14 - H
    parts = [plate(top[6:], (under[..., None] * n[:, None])[6:])]
    for q, r in ((np.vstack([U[:-1], S[:1]]), .20), (np.vstack([Lw[:-1], S[-1:]]), .20)):            # photo: no wire shows round the blunt end; the lower one is the thicker, no slit stays under the lowest grains
        parts += [tube(q + (r - .15) * radial(q), r), tube(q - .17 * radial(q), .20)]
    parts.append(tube(S - .12 * radial(S), .20))
    # photo: 52 grains of one size, in rows. The honeycomb's turn and start: the ones that leave no bare place and show 52
    c, n = hexagonal(top[6:], LEAF_PITCH, np.pi / 6, .5, .08, .02)
    # photo: smaller ones at the point and along the edges, where no whole one finds room
    M = unit(np.cross(np.gradient(top, axis=0), np.gradient(top, axis=1)))
    M *= np.sign((M * n[0]).sum(-1))[..., None]
    spots, M = top[10:].reshape(-1, 3), M[10:].reshape(-1, 3)
    inside = cKDTree(np.vstack([path(q, .02) for q in (top[:, 0], top[:, -1])])).query(spots)[0] > .05
    more = packed(c, np.full(len(c), LEAF_GRAIN), spots[inside], (.16, .14))
    small, size = more[0][len(c):], more[1][len(c):]
    m = M[cKDTree(spots).query(small)[1]] if len(small) else small
    print('small ones', np.c_[small.round(2), size].tolist())
    print(f'leaf: {len(c)} grains, {int((n @ CAMERA.towards_viewer > .05).sum())} seen; the photo shows {len(LEAF_GRAINS)}', flush=True)
    return [slurry(parts + [ball(p, LEAF_GRAIN) for p in c + LEAF_STAND * n] + [ball(p, q) for p, q in zip(small + .03 * m, size)])]


SPOKES = 10


def rosette() -> list:
    """photo: a ring, a big grain on its hub, spokes with a small grain each and a larger one on every second."""
    c = np.array([7.99, -4.32, 8.17])
    th, ph = np.radians([45.2, -37.2])
    n = np.array([np.sin(th) * np.cos(ph), np.sin(ph), np.cos(th) * np.cos(ph)])
    a = unit(np.cross([0, 1, 0], n))
    b = np.cross(n, a)
    at = lambda r, w, h: c + r * (np.cos(w)[..., None] * a + np.sin(w)[..., None] * b) + np.asarray(h)[..., None] * n
    t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    parts = [tube(np.array([at(1.10, w, d) for w in t]), .20, 0, True, even=False) for d in (0, -.20)]
    parts += [ball(c + .58 * n, .31), ball(c + .20 * n, .28), skin(np.stack([at(.44, t, np.full(120, h)) for h in (-.34, .08)]))]        # the last one between the spokes' roots, where no daylight fits
    for k in range(SPOKES):                               # photo: about 14; ten leave a window between every two
        w = 2 * np.pi * (k + .3) / SPOKES
        parts.append(tube(np.stack([at(.1, w, .06), at(1.08, w, -.06)]), .152))          # a round wire, free between hub and ring: a wax pattern takes that at 0.30, a flat one not under 0.40
        parts.append(ball(at(.54, w, .18), .17))                          # photo about 0.2; rule: as OVAL
        if k % 2 == 0:
            parts.append(ball(at(.88, w, .21), .18))
            parts.append(tube(np.stack([at(.87, w, .12), at(.99, w, .02)]), .20))          # its foot on the ring: else the nick there closes to a spur
    return parts


def scrolls() -> list:
    s1, s2, s3 = (np.array(CURVES[k]) for k in ('scroll1', 'scroll2', 'scroll3'))
    parts = [tube(s1, np.interp(np.arange(len(s1)), [0, 7, 10], [.20, .20, .20]), step=.04), ball(s1[-1], .24)]
    parts += [tube(s2, np.interp(np.arange(len(s2)), [0, 3, 6, 12], [.20, .20, .20, .20]), step=.04), ball(s2[0], .22)]
    parts += [tube(s3 - d * radial(s3), .20, step=.04) for d in (0, .22)] + [ball(s3[0], .22)]
    return parts


def ties(g: Gallery) -> list:
    """Short posts where the photo shows or hides a soldered contact, so that nothing hangs free."""
    r = lambda s: rope_line(g, np.array([s]))[0]
    U, Lw, S = (np.array(CURVES[k]) for k in ('leafU', 'leafL', 'leafSide'))
    near = lambda p: r(min(np.linspace(0, g.s[11] * 1.15, 300), key=lambda s: np.linalg.norm(r(s) - p)))
    pts = [polar(np.float64(6.62), np.radians(7.5), np.float64(11.6)), Lw[6], np.array([7.7, -4.95, 7.6]), np.array(CURVES['scroll2'])[7]]
    parts = [tube(np.array([p, near(p)]), .20) for p in pts]
    parts.append(tube(np.array([U[0], np.array(CURVES['scroll1'])[5]]), .20))
    parts.append(tube(np.array([S[4], [7.35, -4.35, 8.75]]), .20))
    # the nicks between an eyelet's petal and its wires close to a film: a full drop of metal in each
    parts += [ball(np.array(p), .20) for p in ([5.71, -5.02, 9.57], [5.37, -5.17, 8.78], [6.80, -5.39, 7.57], [7.42, -5.0, 6.72])]
    return parts


def bud(light: bool = False) -> list:
    """photo: a round bud of grains on the middle line of the shoulder, six drops behind it in rows of 3, 2 and 1."""
    c, n, th = BUD_AT, BUD_AXIS, np.radians(50)
    a, b = np.array([np.cos(th), 0, -np.sin(th)]), np.array([0, 1., 0])
    w, k = np.radians(np.r_[1, np.arange(4, 90, 4), np.full(9, 90)]), np.r_[np.zeros(23), np.linspace(0, 1, 9)]
    r, h = 1.28 * np.sin(w) + .02 * np.sin(np.pi * k), 1.30 * np.cos(w) - .5 * k          # its skirt a little round: a flat one shows in the polish
    t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    prof = np.r_[np.stack([r, h], 1), np.stack([r * (1 - .79 * BUD_T[light]), h - BUD_T[light] * np.interp(np.degrees(w), [1, 20, 40, 60, 80, 90], [1, 1, .95, .79, .32, 0])], 1)[::-1]]
    at = lambda R, w, z: c + R * (np.cos(w)[..., None] * a + np.sin(w)[..., None] * b) + np.asarray(z)[..., None] * n
    parts = [skin(np.stack([at(R, t, np.full(120, z)) for R, z in prof]))]
    grains = []
    for q, k, p0 in ((0, 1, 0), (23, 6, 0), (46, 11, .2), (68, 14, 0), (89, 15, .1)):
        R, z = (1.28 + BUD_STAND) * np.sin(np.radians(q)), (1.30 + BUD_STAND) * np.cos(np.radians(q))
        grains += [at(R, np.float64(p0 + 2 * np.pi * i / k), np.float64(z)) for i in range(k)]
    parts += [ball(p, .255) for p in grains]               # photo: they all but touch
    s = np.linspace(0, 2 * np.pi, 240, endpoint=False)                 # hidden: a collar under the lowest grains, or the edge is as thin as their rounds
    parts.append(flat_wire(at(np.float64(1.28), s, np.full(240, -.25)), at(np.float64(1.28), s, 0 * s) * .19 / 1.28 - c * .19 / 1.28, 0 * at(1.28, s, 0 * s) + .24 * n, closed=True))
    parts = [slurry(parts, across=.17)]
    ax = np.array([[1., 0, 0], [0, 1., 0], [0, 0, 1.]])
    for x, z, ys in ((7.85, 10.12, (-1.08, 0, 1.08)), (7.18, 10.72, (-.56, .56)), (6.52, 11.20, (0,))):
        for y in ys:
            p = np.array([x - .18, y, z])
            parts.append(bean(p, ax, (.66, .385, .36)))
            stem = np.array([p - .10 * ax[0], p - .50 * ax[0] - .03 * ax[2], p - .82 * ax[0] - [0, .10 * y, .22], p - .95 * ax[0] - [0, .25 * y, .62]])
            parts.append(tube(stem, [.35, .33, .28, .25]))           # photo: each drop runs out into a stem that bends down
        end = min(1.6, max(ys) + .8)
        parts.append(tube(np.array([[x - .72, -end, z - .30], [x - .72, 0, z - .30], [x - .72, end, z - .30]]), .30))
    parts.append(tube(np.array([[5.75, 0, 11.6], [6.4, 0, 10.75], [7.13, 0, 9.85], [7.9, 0, 9.35]]), .26))
    return parts


# ---------------------------------------------------------------- together
def closed(man) -> m3.Manifold:
    """The fillings, without the specks in the square corners of the lattice's cells: no crevice is there, and on the bare sheet
    each one shines as a wart."""
    def speck(q):
        lo, hi = np.array(q.bounding_box()).reshape(2, 3)
        c = (lo + hi) / 2
        return q.volume() < .005 and np.hypot(c[0], c[2]) < RB + .6 and abs(deg(c)) > 100
    return m3.Manifold.compose([q for q in valleys.fillings(seats.manifold_to_trimesh(man), VALLEY, thin=GAP).decompose() if not speck(q)])


def castings(light: bool = False):
    g, P = Gallery(), strip_curve()
    groups = {
        'wall': lambda: mirrored(side_wall(g), [MIRRORS[0], MIRRORS[2]]),
        'shank': lambda: shank(P),
        'flower': lambda: flower(light),
        'shoulder': lambda: mirrored(shoulder_strip(P), MIRRORS),
        'panel': lambda: mirrored(leaf(light) + rosette() + scrolls() + ties(g), MIRRORS),
        'bud': lambda: mirrored(bud(light), MIRRORS[:2])}
    parts = {}
    for k, f in groups.items():
        q = f()
        parts[k] = m3.Manifold.batch_boolean(q, m3.OpType.Add)
        print(f'{k}: {len(q)} parts, {parts[k].num_tri():,} faces', flush=True)
    man = m3.Manifold.batch_boolean(list(parts.values()), m3.OpType.Add)
    man += closed(man)        # the crevices that no neck or groove above has closed
    for _ in range(2):                                                               # and the open grooves too narrow for a printer
        # read as one body, or facets of two parts that lie alike are never joined
        man = seats.trimesh_to_manifold(seats.manifold_to_trimesh(valleys.floors(man, .14, .155))).simplify(DUST)
    man = seats.trimesh_to_manifold(seats.manifold_to_trimesh(man - wires.finger_hole(BORE))).simplify(DUST)
    man, left = valleys.mended(man)                                                  # the notches where three parts meet
    print('notches left', [(c['mm'], c['at']) for c in left], flush=True)
    return sunk(seats.trimesh_to_manifold(seats.manifold_to_trimesh(man - wires.finger_hole(BORE))).simplify(DUST))     # no more: that joins a wire's facets into ones the printer resolves (turn 31 of 5 degrees)


def sunk(man) -> m3.Manifold:
    """Where two skins lie so close that the STL welds them, metal round that place alone is made 0.02 thicker, so that they run into each
    other. Else the file's cleaning lays a rod of 0.24 there, which stands proud of the work."""
    for more in (.010, .014, .018, .022, .026):
        bare = export.pinch_edges(seats.manifold_to_trimesh(man))
        if not len(bare):
            return man
        bits = []
        for c in export._pinch_clusters(bare, .15):
            q = c.reshape(-1, 3)
            mid = (q.min(0) + q.max(0)) / 2
            near = man ^ m3.Manifold.sphere(np.linalg.norm(q - mid, axis=1).max() + .05, 24).translate(tuple(mid))
            bits.append(near.minkowski_sum(m3.Manifold.sphere(more, 8)))
        man = seats.trimesh_to_manifold(seats.manifold_to_trimesh((man + m3.Manifold.batch_boolean(bits, m3.OpType.Add))
                                                                  - wires.finger_hole(BORE))).simplify(DUST)
    raise ValueError(f'sunflower build: skins that only touch are left at {bare[0].mean(0).round(2).tolist()}')


def one_body(man):
    """The casting. A piece that touches nothing stops the build, except dust of the finger-hole cut."""
    q = sorted(man.decompose(), key=lambda b: -b.volume())
    loose = [b for b in q[1:] if b.volume() > 0.003]
    for b in loose[:20]:
        lo, hi = np.array(b.bounding_box()).reshape(2, 3)
        print('  LOOSE', round(b.volume(), 3), ((lo + hi) / 2).round(2).tolist())
    return q[0], len(loose)


LIGHTER = ('This lighter weight saves little: about 0.07 g of gold, about 1 % of the standard weight, under the seed head, the two buds and the '
           'leaves, where nobody sees it. Nearly everything else on this ring is seen, or already as thin as it may be cast.',)


def build(photo, light: bool = False) -> Piece:
    """The exam's contract: CAMERA was fitted to the photo, with the ring SHIFTed to where it stands there."""
    man, loose = one_body(castings(light))
    if loose:
        raise ValueError(f'sunflower build: {loose} loose pieces')
    pose = np.eye(4)
    pose[:3, 3] = SHIFT
    order = checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=BORE, design='sunflower')
    return Piece(seats.manifold_to_trimesh(man), [], order, CAMERA, [], poses=(pose,), remarks=LIGHTER if light else ())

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
