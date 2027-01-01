"""The ring's plate as one relief: how deep the metal lies under the flat face at every place of it.

plate_lines.json holds the curves, each traced on the museum's photo laid flat (mm, x across the finger, y along it): the edges
of the cut-back ground, the stems' long edge lines, the short accents, the openwork's bands, windows and cuts. Here they become
depths, under the rules a caster and a graver need: LAND of metal stays between any two cuts."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.interpolate import splev, splprep
from scipy.ndimage import distance_transform_edt, gaussian_filter, median_filter
from scipy.spatial import cKDTree
from skimage.draw import polygon2mask
from skimage.measure import find_contours

STEP = .02                                  # mm between two points of a curve
MAP = .0125                                 # mm between two places of the map
HALF = (13.4, 11.8)
LAND = .25                                  # mm of metal between two cuts, at the top
SHIFT = .2                                  # mm a cut may lie off the photo's, to keep LAND
HAIR = .022                                 # half the finest cut
BORDER = .62                                # the quatrefoil's band, its width
GROUND_DEEP, LONG_DEEP, FINE_DEEP, LACE_DEEP, SPIRAL_DEEP = .30, .22, .12, .17, .24
LOBES_FALL = -.55, -1.1                     # the lobes' own metal: next to the bands, and at the rim
OPEN = -9.0
# the plate's outline, on the photo's own edges: its right half is the wider one
SLAB = [(12.75, -.05), (7.25, 11.2), (-6.35, 11.2), (-12.4, -.1), (-6.6, -10.85), (7.2, -10.85)]
RIM = .56                                   # the ticked edge outside the border line

LINES = json.loads((Path(__file__).parent / 'plate_lines.json').read_text())
NX, NY = (int(round(2 * h / MAP)) for h in HALF)
X, Y = np.meshgrid((np.arange(NX) + .5) * MAP - HALF[0], (np.arange(NY) + .5) * MAP - HALF[1], indexing='ij')


def curve(points, close=False, step=.02):
    q = np.asarray(points, float)
    if close:
        q = np.vstack([q, q[:1]])
    knots, at = splprep(q[:, :2].T, s=0, k=min(3, len(q) - 1), per=close)
    n = max(8, int(np.linalg.norm(np.diff(q[:, :2], axis=0), axis=1).sum() / step))
    v = np.linspace(0, 1, n)
    return np.c_[np.array(splev(v, knots)).T, *[np.interp(v, at, q[:, k]) for k in range(2, q.shape[1])]]


def evenly(points, step=.02):
    q = np.asarray(points, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    t = np.linspace(0, s[-1], max(8, int(s[-1] / step)))
    return np.c_[np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])]


def eased(points, over):
    """The same way without its trembling: averaged over `over` mm, its ends kept."""
    q = evenly(points)
    n, m = len(q), int(4 * over / STEP)
    e = np.vstack([2 * q[0] - q[1:min(m, n)][::-1], q, 2 * q[-1] - q[max(0, n - m):-1][::-1]])
    e = gaussian_filter(e, (over / STEP, 0))
    return e[min(m, n) - 1:][:n]


def mask(ring):
    return polygon2mask((NX, NY), (np.asarray(ring)[:, :2] + HALF) / MAP - .5)


def far(a):
    """mm from each place of `a` to the nearest place that is not."""
    return distance_transform_edt(a) * MAP


def signed(rings, a, reach=.6):
    """mm inside the closed lines (under zero outside), measured to the lines themselves near them: read off the map alone a steep
    wall would show the map's stairs. a: the same area as a map."""
    close = [np.vstack([r, r[:1]]) if np.hypot(*(r[0] - r[-1])) > 1e-9 else np.asarray(r) for r in rings]
    dense = [evenly(r, .004)[:-1] for r in close]
    p = np.vstack(dense)
    t = np.vstack([np.roll(q, -1, 0) - np.roll(q, 1, 0) for q in dense])
    out = far(a) - far(~a)
    near = np.abs(out) < reach
    here = np.c_[X[near], Y[near]]
    d, i = cKDTree(p).query(here)
    v = here - p[i]
    square = np.abs(t[i, 0] * v[:, 1] - t[i, 1] * v[:, 0]) / np.maximum(np.linalg.norm(t[i], axis=1), 1e-9)
    d = np.where(d < .02, np.minimum(d, square), d)                         # to the line, not to its nearest point
    side = np.sign(out[near])
    beside_ = d < 1.5 * MAP                                                     # here the map does not know the side: the line does
    turn = np.sign(t[i, 0] * v[:, 1] - t[i, 1] * v[:, 0])
    clear = ~beside_ & (d < 4 * MAP)
    sense = np.ones(len(p))
    at = 0
    for q in dense:                                                         # which hand of each line is inside
        mine = clear & (i >= at) & (i < at + len(q))
        sense[at:at + len(q)] = np.sign((turn * side)[mine].sum()) or 1
        at += len(q)
    out[near] = np.where(beside_, turn * sense[i], side) * d
    return out


def graver(q, w):
    """One cut of a graver: it swells in the bend and runs out in a point at both ends."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    t = np.gradient(q, axis=0)
    bend = gaussian_filter(np.abs(np.gradient(np.unwrap(np.arctan2(t[:, 1], t[:, 0])))) / STEP, 6)
    ends = np.minimum(s, s[-1] - s) / min(.35, s[-1] / 3)
    return np.c_[q, w * (1.05 + .4 * np.clip(bend / 2.5, 0, 1)) * np.clip(ends, .02, 1) ** .5]


def runs(ok):
    return [r for r in np.split(np.arange(len(ok)), np.where(np.diff(ok.astype(int)) != 0)[0] + 1) if ok[r[0]]]


def long_stroke(q, w, ground, others):
    """One unbroken edge line of a stem. Beside a cut-back patch it keeps LAND of metal or runs into the patch's own edge, which
    then draws the stem; it ends only where another long line leaves no room."""
    q = evenly(q)
    d, i = cKDTree(ground).query(q)
    need, away = LAND + w * 1.5 - d, (q - ground[i]) / np.maximum(d, 1e-6)[:, None]
    joins = median_filter((need > SHIFT * .75).astype(int), 61, mode='nearest') > 0        # a short touch is no run-in
    off = np.where(joins[:, None], -d[:, None] * away, np.clip(need, 0, SHIFT)[:, None] * away)
    q = eased(q + gaussian_filter(off, (13, 0), mode='nearest'), .2)
    g = graver(q, w)
    o = np.vstack(others)
    d, i = cKDTree(o[:, :2]).query(q)
    left = runs(d - o[i, 2] - g[:, 2] >= LAND)
    best = max(left, key=len, default=())
    return graver(q[best], w) if len(best) * STEP > .5 else None


def kept(strokes, taken):
    """The strokes: one too near one before it moves over (at most SHIFT), then runs finer, and ends where even a hair line
    would leave less than LAND."""
    out, old = [], list(taken)
    for q, w in strokes:
        q = evenly(q)
        o = np.vstack(old)
        tree, was = cKDTree(o[:, :2]), q.copy()
        for _ in range(30):
            d, i = tree.query(q)
            need = np.clip(LAND + .005 + o[i, 2] + w * 1.3 - d, 0, None)
            need[d < .06] = 0
            off = q + .5 * need[:, None] * (q - o[i, :2]) / np.maximum(d, 1e-6)[:, None] - was
            off *= np.minimum(1, SHIFT / np.maximum(np.linalg.norm(off, axis=1), 1e-9))[:, None]
            q = was + gaussian_filter(off, (9, 0), mode='nearest')
        d, i = tree.query(q)
        room, mine = d - o[i, 2] - LAND, []
        for r in sorted(runs(room >= HAIR), key=len, reverse=True):
            if len(r) * STEP < .3 or mine and min(cKDTree(m[:, :2]).query(q[r])[0].min() for m in mine) < LAND + .16:
                continue
            g = graver(q[r], w)
            g[:, 2] = np.minimum(g[:, 2], room[r])
            mine.append(g)
        out += mine
        old += mine
    return out


def beside(cuts):
    """mm from every place to the nearest cut's edge; inside a cut, under zero."""
    p = np.vstack(cuts)
    d, i = cKDTree(p[:, :2]).query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=.3)
    out, ok = np.full(X.size, 9.0), np.isfinite(d)
    out[ok] = d[ok] - p[i[ok], 2]
    return out.reshape(X.shape)


def engraved(high, cuts, deep, where, half=.042):
    return np.where(where, high - deep * np.clip(-beside(cuts) / half, 0, 1), high)


def ticks(ring, outward, pitch, near, out_):
    """Thin cuts square across a closed line, all alike."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))]
    t = np.gradient(ring, axis=0)
    n = np.c_[t[:, 1], -t[:, 0]] / np.linalg.norm(t, axis=1)[:, None]
    n *= outward * np.sign((n * (ring - ring.mean(0))).sum(1).mean())
    at = np.searchsorted(s, (np.arange(round(s[-1] / pitch)) + .5) * s[-1] / round(s[-1] / pitch))
    return [np.c_[np.linspace(ring[i] + near * n[i], ring[i] + out_ * n[i], 24), np.full(24, .04)] for i in at]


def openwork(inside):
    """The centre's metal without its cuts: bands over the lobes' ground, thirteen windows with walls that lean in."""
    hole, rings = np.zeros(X.shape, bool), [curve(ring, True) for ring in LINES['holes']]
    for ring in rings:
        hole |= mask(ring)
    deep = signed(rings, hole) - .05
    hole = deep > 0
    high = LOBES_FALL[1] + (LOBES_FALL[0] - LOBES_FALL[1]) * np.sin(np.clip(far(inside) / 1.6, 0, 1) * np.pi / 2)
    high -= .12 * np.exp(-np.clip(-deep, 0, None) / .12)
    high = np.where(hole, np.where(deep > .42, OPEN, -.95 - 1.6 * np.clip(deep / .42, 0, 1)), high)
    for name, band in LINES['bands'].items():
        c = curve(band)
        d, i = cKDTree(c[:, :2]).query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=1.5)
        ok = np.isfinite(d)
        u, stout = d[ok] / c[i[ok], 2], name[0] in 'ux'
        top, side = np.full(X.size, OPEN), 8.0                                # the band's sides fall steeply, all alike
        top[ok] = np.where(u < 1, c[i[ok], 3] - (.42 if stout else .2) * (1 - np.sqrt(np.clip(1 - u ** (3.4 if stout else 2.6), 0, 1))),
                           c[i[ok], 3] - (.42 if stout else .2) - side * (d[ok] - c[i[ok], 2]))
        high = np.maximum(high, top.reshape(X.shape))
    return high


@lru_cache(maxsize=1)
def drawing():
    """(depth map, ground, the map before its cuts, every cut): mm over the plate's face, OPEN where the windows go through."""
    ring = curve(LINES['quatrefoil'], True)
    q = mask(ring)
    out_ = far(~q)
    lace = openwork(q)
    spirals = []
    for m, r, n, hand, start in LINES['spirals']:
        t = np.linspace(0, 1, 260)
        a = start + hand * 2 * np.pi * n * t
        spirals.append(np.c_[m[0] + r * (1 - .86 * t) * np.cos(a), m[1] + r * (1 - .86 * t) * np.sin(a),
                             .08 * np.clip(np.minimum(t, 1 - t) / .12, .05, 1) ** .6])
    t = np.linspace(0, 2 * np.pi, 60)
    eyes = [np.c_[x + a * np.cos(t), y + b * np.sin(t), np.full(60, .035)] for x, y, a, b in LINES['rings']]
    cuts = list(eyes)
    for name, more in (('arms', []), ('lobes', spirals), ('strokes', spirals)):
        cuts += kept(LINES[name], cuts + more)
    metal = q & (lace > -3)
    whole = np.where(q, lace, 0.0)
    lace = engraved(lace, cuts, LACE_DEEP, metal)
    lace = engraved(lace, spirals, SPIRAL_DEEP, metal, .07)

    # the quatrefoil's band: unbroken, a line round it, thin cuts across
    wall = np.clip(.5 + signed([ring], q) / .1, 0, 1)
    high = np.where(lace > -3, wall * np.clip(lace, -3, None), np.where(wall > 0, np.minimum(lace, 0), 0))
    high = engraved(high, ticks(ring, 1, .52, .1, BORDER - .06), .13, ~q & (out_ < BORDER), .04)
    high -= np.where(~q, .15 * np.clip(1 - ((out_ - BORDER) / .07) ** 2, 0, 1), 0)
    # the plate's edge: a line all round and fine ticks outside it, the same on every side
    slab = mask(SLAB)
    edge = far(slab)
    high -= np.where(slab, .15 * np.clip(1 - ((edge - RIM) / .07) ** 2, 0, 1), 0)
    outline = evenly(np.vstack([SLAB, SLAB[:1]]))
    high = engraved(high, ticks(outline, -1, .5, -.05, RIM - .1), .13, slab & (edge < RIM), .04)

    # the cut-back ground: crisp edges, pointed tails, an even punched floor
    room = ~q & (out_ > BORDER + .07 + LAND) & (edge > RIM + .07 + LAND)
    g = np.zeros(X.shape, bool)
    for patch in LINES['ground']:
        one = mask(patch) & room
        g |= one & (far(~g) > LAND + .01) if g.any() else one
    g = ~(far(~(far(g) > .05)) > .055)                              # no sliver finer than a tool
    edges = [(c + .5) * MAP - HALF for c in find_contours(gaussian_filter(g.astype(float), 1.6), .5)]
    depth = signed(edges, g)
    high = np.where(depth > 0, -GROUND_DEEP * np.clip(depth / .09, 0, 1), high)
    punch = np.cos(2 * np.pi * (X + .5 * Y) / .16) * np.cos(2 * np.pi * Y * .866 / .16)
    high += np.where(depth > 0, .022 * punch * np.clip((depth - .05) / .05, 0, 1), 0)
    rims = [np.c_[(c + .5) * MAP - HALF, np.full(len(c), .07)] for part, at in ((out_ * ~q, BORDER), (edge, RIM))
            for c in find_contours(part, at) if len(c) > 400]
    lines = list(rims)
    border = np.vstack(edges)
    for stroke, w in LINES['long']:
        one = long_stroke(stroke, w, border, lines)
        lines += [] if one is None else [one]
    fine = kept([(s, w * .85) for s, w in LINES['short']], [np.c_[e, np.zeros(len(e))] for e in edges] + lines)
    field = ~q & (out_ > BORDER - .1) & (edge > RIM - .1)
    for cuts_, deep, half in ((lines[len(rims):], LONG_DEEP, .05), (fine, FINE_DEEP, .038)):
        high = np.where(field, np.minimum(high, -deep * np.clip(-beside(cuts_) / half, 0, 1)), high)
    return high, g, whole, lines[len(rims):] + fine + cuts + spirals


def above(face, under, spared, lift=.05):
    """What is cut from a solid plate whose face lies at z = `face`: a closed body from the relief up to `lift` over the face,
    down through `under` in the windows. spared: places (x, y mask) other metal stands on, left whole."""
    import manifold3d as m3
    high, *_ = drawing()
    high = gaussian_filter(np.maximum(high, under - face - .6), .7)
    use = (mask(np.asarray(SLAB) * 1.004) & ~spared)
    use = use[:-1, :-1] & use[1:, :-1] & use[1:, 1:] & use[:-1, 1:]                      # whole squares of the map
    use[1:-1, 1:-1] &= ~(use[1:-1, 1:-1] & ~(use[:-2, 1:-1] & use[2:, 1:-1] | use[1:-1, :-2] & use[1:-1, 2:]))
    corner = ~use[:-1, :-1] & ~use[1:, 1:] & use[1:, :-1] & use[:-1, 1:] | use[:-1, :-1] & use[1:, 1:] & ~use[1:, :-1] & ~use[:-1, 1:]
    for k, m in zip(*np.nonzero(corner)):                                                # no two squares that meet at one point
        use[k:k + 2, m:m + 2] = False
    nx, ny = X.shape
    n = np.arange(nx * ny).reshape(nx, ny)
    a, b, c, d = (v[use] for v in (n[:-1, :-1], n[1:, :-1], n[1:, 1:], n[:-1, 1:]))
    top = np.r_[np.c_[a, b, c], np.c_[a, c, d]]
    edges = np.r_[top[:, [0, 1]], top[:, [1, 2]], top[:, [2, 0]]]
    lone = ~np.isin(edges @ [nx * ny, 1], edges[:, ::-1] @ [nx * ny, 1])
    a, b = edges[lone].T
    up = nx * ny
    faces = np.r_[top[:, ::-1], top + up, np.c_[a, b, b + up], np.c_[a, b + up, a + up]]
    flat = np.c_[X.ravel(), Y.ravel()]
    points = np.r_[np.c_[flat, face + np.minimum(high, 0).ravel()], np.c_[flat, np.full(len(flat), face + lift)]]
    there, faces = np.unique(faces, return_inverse=True)
    points, faces = points[there], faces.reshape(-1, 3)
    body = m3.Manifold(m3.Mesh64(points, faces.astype(np.uint64)))
    if body.status() != m3.Error.NoError or body.volume() <= 0:
        raise ValueError(f'the relief is not closed: {body.status()}, {body.volume():.3f}')
    return body.simplify(.0012)


def dark(under, band=.08):
    """[(outlines, height)]: where old gold stays, `under` mm below the metal it was cut into: the ground, every cut and the
    openwork's depth. In steps of `band`, because the openwork's metal rises and falls."""
    high, _, whole, _ = drawing()
    here = (high > -3) & (whole > -3) & (high < whole - under)
    low = (whole > -3) & (whole < -.92)
    out = []
    level = np.where(low, np.maximum(whole, -2.5) + .1, np.where(here, whole - under, np.nan))
    steps = np.floor(level / band)
    for k in np.unique(steps[np.isfinite(steps)]):
        rings = [(c - 1 + .5) * MAP - HALF for c in find_contours(np.pad((steps == k).astype(float), 1), .5) if len(c) > 8]
        if rings:
            out.append((rings, float(k * band)))
    return out
