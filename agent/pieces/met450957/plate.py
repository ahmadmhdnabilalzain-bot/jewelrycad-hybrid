"""The plate's engraving, drawn as a graver would lay it out: leaves and lines of steady width on a sunk ground.

Read by eye on sf48-154-10b.jpg laid flat; (x, y) in mm before the ring is drawn in along the finger. A leaf is its middle
line with half its width at each point. Nothing here is taken from the photo's light and shadow: an earlier plate was, and it
came out as ragged islands with ridges of 0.10 mm. Every ridge is at least RIDGE wide, every cut at least CUT.
"""
from __future__ import annotations

import numpy as np
from shapely.geometry import LineString, MultiLineString, Polygon
from shapely.ops import substring, unary_union

RIDGE = .25                     # mm: the least metal left between two cuts
CUT = .17                       # mm: a graver's line, everywhere the same
FULLER = 1.2                    # the leaves stand this much fuller than read: the photo's highlights hide their edges
CRUMB = .3                      # mm2: a smaller bit of a leaf that shows between others is left out
OUTLINE = .335                  # mm from a leaf's edge to the line that runs along inside it

# the four fields' leaves, each (x, y, half width) along its middle
LEAVES = [
    # far right: a leaf from the far point that turns into the long stem, its curl over it, the shoot under it
    [(1.55, 9.9, .13), (2.6, 9.45, .22), (3.7, 9.15, .38), (4.55, 8.5, .5), (4.75, 7.7, .42), (5.05, 6.95, .32), (5.75, 6.25, .3),
     (6.7, 5.75, .33), (7.7, 5.4, .36), (8.5, 4.9, .4), (8.85, 4.1, .38), (8.85, 3.2, .34), (8.7, 2.3, .28), (8.75, 1.5, .18)],
    [(4.6, 8.6, .4), (5.4, 8.3, .42), (6.15, 8.1, .45), (6.7, 7.65, .42), (6.6, 7.2, .36), (6.15, 7.25, .28)],
    [(6.7, 7.4, .3), (7.05, 6.95, .28), (7.55, 6.65, .3), (8.05, 6.9, .28), (8.0, 7.4, .24), (7.6, 7.6, .16)],
    [(6.75, 4.75, .15), (7.2, 4.3, .25), (7.6, 3.8, .33), (8.2, 3.5, .36), (8.75, 3.4, .36)],
    [(7.35, 4.85, .13), (7.75, 4.4, .16), (8.1, 4.05, .13)],
    [(9.45, 4.6, .13), (9.55, 3.6, .19), (9.75, 2.7, .22), (10.05, 1.9, .16)],
    [(1.35, 9.25, .14), (2.3, 8.9, .2), (3.2, 8.3, .22), (3.9, 7.5, .2), (4.35, 6.5, .18), (4.6, 5.6, .12)],
    [(2.0, 9.75, .1), (3.6, 9.65, .17), (5.0, 9.3, .2), (6.0, 8.85, .2), (6.9, 8.4, .12)],
    # near right: the big leaf round its core, running on into the stem; a second curl; the inner leaf and its foot
    [(8.35, -2.3, .15), (8.85, -1.65, .3), (9.4, -1.1, .38), (9.95, -1.25, .38), (10.05, -2.0, .36), (9.6, -2.75, .38),
     (8.75, -3.25, .36), (7.95, -3.55, .36), (7.35, -4.1, .32), (7.2, -4.95, .27), (7.25, -5.85, .26), (7.55, -6.55, .16)],
    [(8.0, -3.6, .3), (8.6, -3.75, .33), (8.95, -4.2, .3), (8.8, -4.75, .27), (8.3, -4.95, .2)],
    [(6.85, -3.95, .14), (6.65, -4.9, .2), (6.6, -5.9, .22), (6.45, -6.8, .22), (6.15, -7.6, .2), (5.95, -8.3, .14)],
    [(4.95, -4.75, .14), (5.5, -4.8, .27), (5.85, -5.3, .32), (5.65, -5.9, .34), (5.1, -6.35, .38), (4.5, -6.9, .42),
     (4.15, -7.6, .4), (4.3, -8.25, .42), (4.95, -8.65, .3), (5.6, -8.6, .16)],
    [(4.95, -6.4, .35), (5.4, -6.75, .3), (5.5, -7.2, .25), (5.2, -7.45, .16)],
    [(.75, -9.65, .13), (1.6, -9.3, .3), (2.5, -8.95, .38), (3.3, -8.75, .38), (4.1, -8.35, .38)],
    [(6.75, -7.1, .1), (6.5, -8.0, .2), (5.95, -8.95, .2), (4.9, -9.3, .13), (3.8, -9.4, .1)],
    [(7.75, -2.3, .1), (7.05, -3.2, .16), (6.0, -3.95, .18), (5.0, -4.3, .12)],
    [(4.15, -5.2, .1), (3.9, -6.2, .18), (3.35, -7.2, .2), (2.55, -8.0, .17), (1.7, -8.45, .1)],
    # far left
    [(-1.2, 9.75, .1), (-2.6, 9.55, .18), (-4.0, 9.4, .24), (-5.2, 9.05, .26), (-6.05, 8.4, .25), (-6.65, 7.4, .2), (-7.0, 6.4, .12)],
    [(-7.5, 6.3, .11), (-8.05, 5.1, .2), (-8.75, 3.8, .24), (-9.35, 2.6, .22), (-9.85, 1.4, .13)],
    [(-3.3, 6.7, .1), (-3.7, 5.8, .17), (-4.25, 4.95, .17), (-5.2, 4.2, .12)],
    [(-.55, 9.85, .13), (-1.3, 9.4, .22), (-2.3, 8.95, .33), (-3.3, 8.6, .42), (-4.4, 8.3, .5), (-5.3, 7.95, .5), (-5.95, 7.4, .42),
     (-6.35, 6.6, .36), (-6.5, 5.6, .33), (-6.5, 4.6, .32), (-6.65, 3.7, .32), (-7.15, 3.0, .32), (-7.95, 2.5, .3), (-8.7, 1.9, .24),
     (-9.15, 1.2, .14)],
    [(-4.35, 8.2, .42), (-4.1, 7.5, .3), (-4.25, 6.85, .3), (-4.7, 6.35, .35), (-5.1, 5.8, .33), (-5.3, 5.2, .28), (-5.15, 4.75, .16)],
    [(-7.5, 4.6, .14), (-7.85, 4.15, .25), (-8.1, 3.6, .3), (-8.2, 3.0, .32), (-8.0, 2.5, .3)],
    # near left
    [(-8.5, -1.05, .15), (-8.95, -.9, .25), (-9.2, -1.4, .34), (-8.95, -2.1, .38), (-8.2, -2.7, .38), (-7.4, -3.25, .38),
     (-6.85, -4.0, .37), (-6.65, -4.9, .34), (-6.7, -5.8, .32), (-6.8, -6.7, .34), (-6.5, -7.6, .36), (-5.9, -8.15, .3), (-5.3, -8.35, .15)],
    [(-3.95, -8.6, .16), (-4.5, -8.35, .36), (-4.65, -7.6, .4), (-4.6, -6.9, .38), (-4.95, -6.35, .34), (-5.35, -5.8, .32),
     (-5.3, -5.2, .3), (-4.8, -4.95, .2)],
    [(-4.8, -7.35, .33), (-5.35, -7.2, .28), (-5.65, -7.55, .16)],
    [(-8.95, -3.2, .14), (-8.8, -3.8, .26), (-8.35, -4.05, .26), (-8.05, -3.6, .22), (-8.1, -3.05, .15)],
    [(-7.35, -3.5, .3), (-7.4, -4.2, .22), (-7.55, -4.9, .22), (-7.7, -5.55, .14)],
    [(-7.4, -5.9, .14), (-7.4, -6.9, .19), (-7.15, -7.75, .21), (-6.5, -8.5, .21), (-5.5, -8.95, .19), (-4.7, -9.4, .14)],
    [(-.7, -9.45, .13), (-1.6, -9.1, .3), (-2.6, -8.85, .34), (-3.4, -8.95, .32), (-3.75, -9.4, .16)],
    [(-7.9, -1.3, .1), (-7.55, -2.2, .17), (-6.75, -3.05, .2), (-5.75, -3.75, .18), (-4.75, -4.35, .11)],
    [(-5.95, -4.9, .1), (-6.0, -5.9, .17), (-6.0, -6.8, .17), (-5.95, -7.4, .1)],
    [(-3.95, -5.3, .1), (-3.8, -6.4, .18), (-3.35, -7.35, .2), (-2.55, -8.05, .17), (-1.7, -8.45, .1)],
]
# the bars that part the fields at the side, far and near points: one piece with the rims
LEAVES += [[(8.6, .15, .26), (9.4, .1, .24), (10.9, .05, .26)], [(-8.0, .2, .26), (-9.0, .1, .24), (-10.6, 0, .26)],
           [(.9, 9.3, .2), (.95, 10.4, .24)], [(0, -9.1, .2), (0, -10.2, .24)]]
BARS = len(LEAVES) - 4
# small curls cut into the broad leaves
CURLS = [
    [(5.0, 8.72), (4.72, 8.42), (4.42, 8.6), (4.52, 8.9)],
    [(-4.75, 8.05), (-4.4, 8.3), (-4.05, 8.15), (-4.2, 7.88)],
    [(9.55, -1.35), (9.75, -1.75), (9.6, -2.3)], [(4.45, -7.35), (4.3, -7.9), (4.65, -8.3)],
    [(3.0, -8.95), (3.4, -8.65), (3.75, -8.75)], [(-9.0, -1.35), (-8.9, -1.75), (-8.5, -2.1)],
    [(-4.75, -7.95), (-4.5, -7.55), (-4.75, -7.2)], [(-3.0, -8.75), (-3.35, -8.95), (-3.3, -9.2)],
]

# ------------------------------------------------------------ the woven centre: (x, y) and height over the lace's face
OVER, UNDER = .34, .06          # mm over the lace's face: a strand where it lies over the other, and where it dives under it
STRAND = .32                    # half its width
STRANDS = [                     # two strands cross in the middle and go round both almonds; one is over at the middle
    [(.55, 7.0, .2), (-.5, 6.4, .3), (-1.2, 5.6, .3), (-1.62, 4.6, .3), (-1.62, 3.5, .3), (-1.3, 2.45, .3), (-.72, 1.45, .32), (-.1, .45, OVER),
     (.42, -.65, .32), (.95, -1.75, .3), (1.42, -2.85, .3), (1.5, -3.95, .3), (1.2, -4.95, .3), (.62, -5.95, .3), (.12, -6.9, .22), (0, -7.6, .16)],
    [(.45, 7.0, .2), (1.35, 6.0, .3), (1.8, 5.0, .3), (1.88, 3.95, .3), (1.62, 2.9, .3), (1.02, 1.85, .28), (.45, 1.1, .16), (-.05, .4, UNDER),
     (-.5, -.4, .16), (-.95, -1.3, .28), (-1.42, -2.3, .3), (-1.62, -3.4, .3), (-1.42, -4.55, .3), (-.88, -5.7, .3), (-.3, -6.8, .22), (0, -7.6, .16)],
]
STRAPS = [                      # the two broad straps that carry the curls, under the strands: middle line, half width
    [(-3.75, 3.75, .72), (-3.0, 2.75, .8), (-2.2, 1.7, .85), (-1.5, .7, .85), (-1.35, -.15, .6)],
    [(3.75, 3.95, .72), (3.05, 2.95, .8), (2.3, 1.85, .85), (1.45, .8, .85), (1.2, -.15, .6)],
]
STRAP_HIGH = .16
SPIRALS = [((1.36, .5), .78, 1.6, 1), ((-1.52, .45), .78, 1.6, -1)]      # middle, outer radius, turns, hand
COMB = 1.25, .43, 5, .56          # the comb of cuts up each strap: where it begins from the strap's far end, step, number, half length
PITCH = RIDGE + CUT + .02             # two graver's lines side by side
FEATHERS = [                    # (a line, how many beside it on its left, on its right): the feather cuts of the lobes
    ([(5.35, 3.0), (5.2, 1.7), (5.1, .6), (5.15, -.4), (4.95, -1.6), (4.45, -2.95)], 3, 3),
    ([(-4.75, 1.9), (-5.05, .9), (-5.25, 0), (-5.3, -1), (-5.05, -2.0), (-4.7, -2.9)], 3, 3),
    ([(2.25, -2.6), (2.7, -3.6), (2.85, -4.6), (2.75, -5.3)], 2, 3),
    ([(-2.4, -2.9), (-2.65, -3.8), (-2.7, -4.7), (-2.5, -5.4)], 3, 2),
    ([(2.35, 6.9), (2.45, 5.9), (2.6, 4.9), (2.75, 4.2)], 1, 1), ([(-1.75, 7.1), (-2.1, 6.3), (-2.25, 5.3), (-2.4, 4.4)], 1, 1),
    ([(-1.45, -5.7), (-1.0, -6.6), (-.5, -7.5)], 1, 1), ([(1.4, -5.7), (1.0, -6.6), (.5, -7.5)], 1, 1),
]
DROPS = [(-1.2, -.95), (-.82, -1.0), (1.15, -.95), (.85, -.7)]                     # the small punched marks on the near straps


def smooth(points, step=.06) -> np.ndarray:
    """A curve through the points (every column), a point about every `step` mm."""
    from scipy.interpolate import PchipInterpolator, splev, splprep

    p = np.asarray(points, float)
    tck, u = splprep(p[:, :2].T, s=0, k=min(3, len(p) - 1))
    n = max(int(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1).sum() / step), 8)
    t = np.linspace(0, 1, n)
    xy = np.stack(splev(t, tck), 1)
    return np.c_[xy, *(PchipInterpolator(u, p[:, k])(t) for k in range(2, p.shape[1]))]


def ribbon(points) -> Polygon:
    """The outline of a leaf from its middle line and half widths, its ends round."""
    q = smooth(points)
    parts = [LineString([a[:2], b[:2]]).buffer((a[2] + b[2]) / 2, 16) for a, b in zip(q, q[1:])]
    return unary_union(parts)


def fuller(leaf):
    return [(x, y, max(h * FULLER, RIDGE / 2 + .02)) for x, y, h in leaf]


def opened(area, r):
    """The area without anything narrower than 2 r; its corners round."""
    return area.buffer(-r, 16).buffer(r, 16)


def closed(area, r):
    return area.buffer(r, 16).buffer(-r, 16)


def parts(shape):
    return [g for g in getattr(shape, 'geoms', [shape]) if not g.is_empty]


# the sunk field's outer edge, inside the plate's nicked border
FIELD = [(10.95, 0), (7.15, 9.2), (6.2, 10.1), (-4.9, 10.1), (-6.4, 9.0), (-10.5, .2), (-10.2, -1.5), (-6.8, -8.6), (-5.6, -9.75),
         (6.2, -9.75), (7.35, -8.5), (10.85, -1.2)]


def border() -> Polygon:
    """The line that runs all round the plate inside its nicks."""
    return opened(Polygon(FIELD), .3)


def field(lobes, band: float) -> Polygon:
    """The sunk fields between the outer border and the quatrefoil, whose frame's middle line is `lobes`. A fillet of RIDGE
    stands round them, inside the line `border`."""
    return border().buffer(-RIDGE - CUT / 2).difference(Polygon(lobes).buffer(band, 16))


def ground(area):
    """The matted ground: the field less its leaves. The leaves are laid one over another, the broadest on top, each with a cut
    all round it. No ridge under RIDGE is left, no crumb of a leaf and no speck of ground."""
    inside = area.buffer(-CUT)
    metal = Polygon()
    laid_ = [ribbon(leaf).intersection(area.buffer(.6)) for leaf in LEAVES[BARS:]]
    laid_ += [ribbon(fuller(leaf)).intersection(inside) for leaf in sorted(LEAVES[:BARS], key=lambda q: max(h for *_, h in q))]
    for shape in laid_:
        metal = metal.difference(shape.buffer(CUT, 16)).union(shape)
        metal = opened(metal, RIDGE / 2 - .005)
    metal = unary_union([g for g in parts(metal) if g.area > CRUMB])
    return opened(area.difference(metal), CUT / 2 - .01)


def laid(lines, taken, room=RIDGE, least=.5):
    """The lines, each stopped short of what is already cut (`taken`), so that no thin ridge is left between them."""
    out = []
    for line in lines:
        left = line.difference(taken.buffer(room + CUT / 2, 8)) if taken is not None else line
        for piece in parts(left):
            if piece.length > least:
                out.append(piece)
        if out:
            cut = MultiLineString(out).buffer(CUT / 2, 8)
            taken = cut if taken is None else taken.union(cut)
    return out


def leaf_lines(area):
    """The line that runs along inside every leaf's edge; a slim leaf has one down its middle; the small curls."""
    low = ground(area)
    metal = area.difference(low)
    curls = laid([LineString(smooth(c)[:, :2]) for c in CURLS], low)
    inner = opened(metal.buffer(-OUTLINE, 16), (RIDGE + CUT) / 2)
    round_ = [LineString(ring.coords) for g in parts(inner) for ring in (g.exterior, *g.interiors)]
    round_ = [line for line in round_ if line.length > 3]
    middles = []
    for leaf in LEAVES[:BARS]:
        q = smooth(fuller(leaf))
        broad = q[:, 2] > RIDGE + CUT / 2 - .01
        for run in np.split(np.arange(len(q)), np.flatnonzero(np.diff(broad)) + 1):
            if broad[run[0]] and len(run) > 6:
                middles.append(LineString(q[run, :2]))
    return [LineString(border().exterior.coords), *laid([*curls, *round_, *middles], low)]


def spiral(at, r, turns, hand):
    t = np.linspace(0, 1, 60)
    a = np.pi / 2 + hand * t * turns * 2 * np.pi
    d = r * (1 - .86 * t)
    return LineString(np.c_[at[0] + d * np.cos(a), at[1] + d * np.sin(a)])


def rings(areas):
    """Every outline of the areas, holes too, as closed lists of (x, y)."""
    return [np.asarray(ring.coords)[:-1] for a in areas for g in parts(a) for ring in (g.exterior, *g.interiors)]


def cuts(lines):
    """The lines as areas a graver takes away."""
    return unary_union([line.buffer(CUT / 2, 8) for line in lines])


def beside(line, left, right):
    """The line and its fellows one PITCH apart."""
    out = [line]
    for k in range(1, max(left, right) + 1):
        out += [line.offset_curve(sign * k * PITCH) for sign, count in ((1, left), (-1, right)) if k <= count]
    return [g for shape in out for g in parts(shape)]


def combs():
    """Up each strap: lines along it from its far end, then the comb of short cuts across it."""
    out = []
    begin, step, count, half = COMB
    for strap in STRAPS:
        line = LineString(smooth(strap)[:, :2])
        for d in (0, PITCH, -PITCH):
            out += parts(substring(line.offset_curve(d) if d else line, .15, begin - PITCH))
        for k in range(count):
            a, b = (np.array(line.interpolate(begin + k * step + e).coords[0]) for e in (-.05, .05))
            n = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a)
            out.append(LineString([(a + b) / 2 + half * n, (a + b) / 2 - half * n]))
    return out


def lace_lines(windows, opening):
    """The centre's engraving, clear of the strands' edges and of every window. windows: their outlines."""
    room = Polygon(opening).buffer(-.1)
    holes = unary_union([Polygon(w).buffer(0) for w in windows] + [room.buffer(3).difference(room)])
    strands = unary_union([ribbon([(x, y, STRAND) for x, y, _ in s]) for s in STRANDS])
    straps = unary_union([ribbon(s) for s in STRAPS])
    edges = strands.boundary.buffer(.02).union(holes)
    on_straps = [spiral(*s) for s in SPIRALS] + combs()
    other = [side for q, left, right in FEATHERS for side in beside(LineString(smooth(q)[:, :2]), left, right)]
    middles = [LineString(smooth(s)[:, :2]) for s in STRANDS]
    # a strand's own line stops where it dives under the other
    over, under = (ribbon([(x, y, STRAND) for x, y, _ in s]) for s in STRANDS)
    crossing = over.intersection(under)
    middles = [middles[0], middles[1].difference(crossing.buffer(.1))]
    first = laid(on_straps, edges.union(strands), .16, .3)
    taken = edges.union(strands).union(straps.boundary.buffer(.02))
    if first:
        taken = taken.union(MultiLineString(first).buffer(CUT / 2))
    return first + laid(other, taken) + laid([g for m in middles for g in parts(m)], holes, .22)
