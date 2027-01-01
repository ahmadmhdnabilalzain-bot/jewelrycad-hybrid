"""scrollband's ornament: every leaf, scroll and dart as a blade with its own section, traced on the unwrapped photo.

A blade is a middle line with a half width at each point and a section across it (`SECTIONS`). It stands with steep walls
on the field; where two blades meet, the higher one shows and a crease stays between them, as a graver leaves it.
Coordinates are (s, v) mm on the field of the photo's ring: s along the finger's round, v across the band. The wing is
given for the upper half and mirrored in v; the fleur for the right half, s from its own middle line, and mirrored in s.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator


@dataclass(frozen=True)
class Blade:
    line: tuple                    # (s, v, half width) mm from root to tip
    section: str = 'flute'
    n: int = 2                     # ridges across, for 'flute'
    height: float = 0.50           # mm over the field at the highest line
    tip: float = 0.62              # share of the height that is left at the last point
    root: float = 0.85             # ... and at the first


def B(*line, **k):
    return Blade(tuple(line), **k)


WING = {
    'scroll': B((9.34, 2.10, .16), (8.99, 2.22, .19), (8.53, 2.32, .20), (8.02, 2.33, .19), (7.51, 2.19, .17), (7.10, 1.91, .145),
                (6.84, 1.54, .13), (6.75, 1.12, .125), (6.83, .73, .13), (7.05, .41, .14), (7.37, .24, .15), (7.69, .27, .15),
                (7.96, .46, .14), (8.07, .76, .135), (8.00, 1.08, .15), (7.77, 1.26, .16), (7.54, 1.18, .125), (7.44, .97, .09),
                section='roll', height=.50),
    'stem': B((7.31, 1.15, .06), (7.43, 1.38, .095), (7.73, 1.53, .10), (8.12, 1.41, .10), (8.51, 1.08, .11), (8.88, .72, .13),
              (9.24, .46, .14), (9.57, .34, .14), (9.85, .38, .15), (10.06, .56, .14), (10.09, .82, .12), (9.98, 1.0, .10),
              (9.75, 1.06, .09), section='roll', height=.55),
    'lip': B((9.3, .42, .04), (9.55, .27, .12), (9.76, .10, .02), n=1, height=.48, tip=.75, root=.7),
    'lip2': B((9.80, .40, .04), (9.97, .35, .11), (10.18, .23, .02), n=1, height=.48, tip=.75, root=.7),
    'tongue': B((8.52, 1.08, .06), (8.44, .75, .10), (8.50, .38, .02), n=1, height=.46),
    'tongue2': B((8.65, .95, .08), (8.76, .60, .16), (8.90, .33, .13), (9.05, .05, .02), n=2, height=.50),
    'throat': B((8.58, 2.2, .06), (8.99, 1.90, .13), (9.21, 1.55, .15), (9.17, 1.2, .12), (9.04, .87, .04), n=2, height=.49),
    'burr': B((9.20, 2.02, .03), (9.38, 1.70, .10), (9.37, 1.35, .02), n=1, height=.46, root=.5),
    'crest': B((8.6, 2.34, .03), (9.1, 2.27, .11), (9.65, 2.14, .15), (10.21, 2.01, .155), (10.72, 2.04, .15), (11.01, 2.22, .13), (11.05, 2.43, .10),
               (10.93, 2.55, .09), n=2, height=.50, root=.6),
    'hook': B((8.9, 2.12, .03), (9.45, 1.99, .10), (10.26, 1.80, .125), (10.82, 1.61, .14), (11.33, 1.58, .16), (11.79, 1.73, .17), (12.03, 2.0, .15),
              (11.96, 2.28, .12), (11.73, 2.43, .09), n=2, height=.51, root=.6),
    'hook tip': B((11.90, 1.84, .03), (12.02, 1.80, .11), (12.35, 1.70, .02), n=1, height=.49, tip=.75, root=.7),
    'hook tip2': B((11.40, 1.62, .04), (11.72, 1.55, .11), (12.08, 1.45, .02), n=1, height=.48, tip=.75, root=.7),
    'hook root': B((10.75, 1.60, .04), (11.25, 1.42, .10), (11.68, 1.23, .02), n=1, height=.46, tip=.75, root=.7),
    'leaf': B((9.05, 2.02, .03), (9.4, 1.86, .13), (9.9, 1.62, .19), (10.47, 1.29, .22), (11.08, .99, .235), (11.69, .81, .24), (12.3, .76, .235),
              (12.77, .82, .18), (13.15, 1.03, .02), n=2, height=.53, root=.6),
    'frond': B((9.2, 1.88, .03), (9.6, 1.62, .09), (10.05, 1.30, .115), (10.52, .97, .13), (10.88, .70, .15), (11.01, .42, .16), (10.82, .18, .13),
               (10.52, .07, .11), (10.34, .03, .10), n=2, height=.50, root=.6),
    'frond tip': B((10.72, .88, .04), (11.03, .68, .11), (11.24, .42, .02), n=1, height=.48, tip=.75, root=.7),
    'frond tip2': B((10.98, .48, .04), (11.09, .30, .10), (11.20, .10, .02), n=1, height=.47, tip=.75, root=.7),
}
FLEUR = {
    'spear': B((0.00, 1.12, .04), (0.00, 1.55, .11), (0.00, 1.95, .14), (0.00, 2.22, .19), (0.00, 2.45, .24), (0.00, 2.7, .14), (0.00, 2.93, .03),
               section='ridge', height=.60, tip=.6),
    'body': B((0, 1.15, .05), (0, 1.5, .17), (0, 1.8, .30), (0, 2.0, .36), section='ridge', height=.44, tip=.9),
    'lobe': B((.05, 1.17, .04), (.17, 1.5, .11), (.33, 1.87, .16), (.52, 2.12, .18), (.74, 2.15, .17), (.94, 2.03, .10),
              (1.02, 1.95, .04), n=2, height=.50),
    'petal': B((.10, .85, .09), (.22, 1.1, .15), (.45, 1.40, .19), (.78, 1.57, .225), (1.09, 1.58, .235), (1.33, 1.41, .20), (1.43, 1.17, .13),
               (1.41, .95, .03), section='roll', height=.55),
    'tie': B((-.43, .56, .17), (0, .59, .20), (.43, .56, .17), section='dome', height=.60, tip=1.0, root=1.0),
    'volute': B((.08, .25, .05), (.2, .06, .12), (.42, -.17, .18), (.76, -.31, .20), (1.10, -.25, .20), (1.38, -.0, .20), (1.50, .34, .20),
                (1.41, .66, .21), (1.16, .79, .20), (.94, .67, .14), (.84, .47, .105), (.86, .30, .09), section='roll', height=.55),
    'drop': B((1.77, .30, .04), (1.84, .52, .09), (1.95, .80, .175), (2.02, .98, .19), section='dome', height=.50, tip=1.0, root=.7),
    'curl': B((1.73, .06, .05), (1.96, .18, .12), (2.18, .08, .16), (2.27, -.17, .17), (2.16, -.42, .17), (1.97, -.46, .13),
              (1.92, -.30, .08), n=1, height=.52),
    'eye': B((1.99, -.20, .16), (2.03, -.23, .16), section='dome', height=.44, tip=1.0, root=1.0),
    'fan': B((.06, -.25, .04), (.26, -.52, .10), (.58, -.78, .16), (.98, -.90, .21), (1.36, -.87, .245), (1.60, -.80, .23), n=2, height=.52, tip=.85),
    'fan tip': B((1.15, -.74, .04), (1.52, -.62, .10), (1.76, -.43, .015), n=1, height=.48, root=.7),
    'fan2': B((.05, -.40, .04), (.2, -.72, .09), (.45, -1.02, .15), (.78, -1.20, .19), (1.08, -1.27, .20), n=2, height=.47, tip=.85),
    'dart': B((0.07, -.65, .04), (0.22, -1.05, .11), (0.41, -1.45, .16), (0.58, -1.80, .125), (0.71, -2.10, .03), section='ridge', height=.50),
    'dart0': B((0.00, -.5, .04), (0.00, -1.1, .12), (0.00, -1.6, .19), (0.00, -2.0, .235), (0.00, -2.35, .16), (0.00, -2.72, .03), section='ridge', height=.55),
}

SHOULDER = 0.055                # mm: radius of a blade's upper edges
TIP = 0.075                     # mm: half the width of the narrowest tip: what prints and casts
SLIM, TAPER = 0.15, 0.45        # mm: half the width no blade goes under, and how far from a pointed end that holds: a wall thinner
#                                 than 0.25 as made is refused (castability's true walls); a point is an edge, no wall
FLUTE = 0.085                   # mm: depth of the grooves between a blade's ridges
WALL = np.tan(np.radians(8))    # a wall leans outwards by this going down: no undercut
ALONG = 0.002                   # mm between the points of a middle line
LONG, TURN = 0.07, np.radians(2.5)               # a blade's sections stand no farther apart than this
ROLL_CUT = 0.27                 # where across a petal its cut line runs
SLIT, WEB_H = 0.09, 0.10         # mm: a gap narrower than this is closed, up to this height over the field
POINT, SLOPE = 0.62, 0.35        # a point's height at its end, as a share, and the mm over which it comes down
SUNK = 0.15                     # mm a blade reaches into the field
SIMPLIFY = 0.00004               # mm the carving may move when its facets are merged


def middle(b: Blade):
    """The middle line drawn through its points, and for each of its points: half width, share of the length."""
    p = np.asarray(b.line, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1) ** .5)]           # centripetal: no loops
    if len(p) > 2:
        fine = np.linspace(0, t[-1], 3000)
        q = CubicSpline(t, p[:, :2])(fine)
    else:
        fine = np.linspace(0, t[-1], 400)
        q = np.c_[np.interp(fine, t, p[:, 0]), np.interp(fine, t, p[:, 1])]
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    a, z = max(TIP - p[0, 2], 0), length[-1] - max(TIP - p[-1, 2], 0)   # a traced point ends where its round tip does
    at = np.linspace(a, z, max(int((z - a) / ALONG), 8))
    f = np.interp(at, length, fine)
    line = np.c_[np.interp(at, length, q[:, 0]), np.interp(at, length, q[:, 1])]
    wide = PchipInterpolator(t, np.maximum(p[:, 2], TIP))(f)
    far = np.full(len(at), TAPER)                                       # mm to the nearest pointed end
    for pointed, away in ((p[0, 2] < TIP, at - a), (p[-1, 2] < TIP, z - at)):
        far = np.minimum(far, away) if pointed else far
    return line, np.maximum(wide, TIP + (SLIM - TIP) * smoothstep(far / TAPER)), (at - a) / (z - a)


def edges(b: Blade):
    """Both upper edges, to draw them on the photo."""
    q, w, _ = middle(b)
    d = np.gradient(q, axis=0)
    n = np.c_[-d[:, 1], d[:, 0]] / np.linalg.norm(d, axis=1)[:, None]
    return np.r_[q + n * w[:, None], (q - n * w[:, None])[::-1]]


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def section(b: Blade, u, w, side, out=0.0):
    """mm below the blade's highest line, at u = -1..1 across a blade of half width w. side: +1 when its outer edge is at u = 1.
    out: at a round end, the share of the way out along the blade."""
    a = np.abs(u)
    deep = smoothstep((w - TIP) / .06)                                  # a narrow tip carries no groove
    if b.section == 'ridge':                                            # a dart: two hollow faces meeting in a line
        return .20 * a ** .8 * deep + .05 * a
    if b.section == 'dome':
        return .22 * (1 - np.sqrt(1 - .93 ** 2 * np.minimum(out ** 2 + a ** 2 * (1 - out ** 2), 1)))
    if b.section == 'roll':                                             # a thick petal: rounded, one cut line along its inside
        x = (u * side + 1) / 2                                          # 0 at the inner edge, 1 at the outer
        return .20 * (2 * np.abs(x - .62) / 1.24) ** 2.2 + .10 * deep * np.clip(1 - np.abs(x - ROLL_CUT) * 2 * w / .05, 0, 1)
    if b.n == 1:
        return .12 * a ** 1.8 * deep + .03 * a
    return FLUTE * deep * (1 - np.abs(np.sin(np.pi / 2 * b.n * (u + 1))) ** .9) + .07 * a ** 2     # round ridges, cut lines between


def across(b: Blade) -> np.ndarray:
    """Where the section is sampled, u = -1..1: every ridge and cut line lies on one of these."""
    if b.section == 'roll':
        cut = 2 * ROLL_CUT - 1
        return np.unique(np.r_[np.linspace(-1, 1, 17), cut, cut - .13, cut + .13, -cut, -cut - .13, -cut + .13].round(6))
    return np.linspace(-1, 1, {'ridge': 13, 'dome': 17}.get(b.section, 14 * b.n + 1 if b.n > 1 else 15))


ARC = np.radians([8, 12, 20, 32, 46, 62, 78])       # the rounded upper edge, from the wall (which leans as much as it starts with)


def _rim(w: float) -> float:
    """Radius of the rounded upper edge of a blade this half width."""
    return min(SHOULDER, .8 * w)


def _stations(b: Blade):
    """Along the blade, its two round ends included: middle points, square directions, half widths, shares of the length,
    bends, and how far out on a round end (-1 .. 1; 0 along the blade)."""
    q, w, t = middle(b)
    d = np.gradient(q, axis=0)
    way = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    bend = np.gradient(way) / np.linalg.norm(d, axis=1)
    slope = np.gradient(w) / np.linalg.norm(d, axis=1)
    keep, last = [0], 0                                                 # closer together where the line bends or the width changes
    for i in range(1, len(q)):
        if (i - last) * ALONG >= LONG or abs(way[i] - way[last]) + abs(slope[i] - slope[last]) > TURN or i == len(q) - 1:
            keep.append(i)
            last = i
    ends = np.cos(np.radians(np.linspace(0, 88.5, 31)))                # a round end: this share of the width ...
    out = []
    for i, sign, order in ((0, -1, -1), (len(q) - 1, 1, 1)):
        o = np.array([np.cos(way[i]), np.sin(way[i])])
        reach = w[i] - _rim(w[i]) * (1 - np.cos(ARC[0]))                # ... where the wall begins
        cap = [(q[i] + sign * o * reach * np.sqrt(1 - e * e), way[i], w[i], t[i], 0., sign * np.sqrt(1 - e * e)) for e in ends[1:]]
        out.append(cap[::order])
    body = [(q[i], way[i], w[i], t[i], bend[i], 0.) for i in keep]
    every = out[0] + body + out[1]
    return [np.array([e[k] for e in every]) for k in range(6)]


def swept(b: Blade, radius: float, scale: float, cover: float = 0.0):
    """The blade as one closed body on the finger: its section carried along its middle line, sunk SUNK into the field.
    cover: instead, a plain hood that stands this far off it on every side, for the plating."""
    import manifold3d as m3d
    q, way, w, t, bend, end = _stations(b)
    side = -np.sign(way[-1] - way[0]) or 1.0
    tall = b.height * (b.root + (1 - b.root) * smoothstep(t / .25)) * (1 - (1 - b.tip) * smoothstep((t - .55) / .45))
    fine = np.asarray(b.line)[[0, -1], 2] < TIP                         # a pointed end comes down to the field as it narrows
    long = np.linalg.norm(q - q[0], axis=1), np.linalg.norm(q - q[-1], axis=1)
    for pointed, far in zip(fine, long):
        if pointed:
            tall = tall * (POINT + (1 - POINT) * smoothstep(np.clip(far / SLOPE, 0, 1) ** .8))
    u, arc = across(b), ARC[:3] if b.section == 'dome' else ARC         # a dome falls steeply at its rim already
    left = 1 - np.sin(arc[-1]) if b.section == 'dome' else 0.
    rings = []
    for at, a, half, high, k, out in zip(q, way, w, tall, bend, end):
        r, share = _rim(half), np.sqrt(1 - out ** 2)
        rho = half - r * (1 - np.cos(arc))                              # the rounded edge is as far from the outline everywhere,
        off = abs(out) * rho[0]                                         # round the end too: this ring stands so far out on it
        rim = np.maximum(np.sqrt(np.maximum(rho ** 2 - off ** 2, 0)), rho[0] * share * np.linspace(1, .3, len(arc)))
        x = np.r_[-rim, u * rim[-1] * .98, rim[::-1]]
        near = np.maximum(r - half + np.hypot(off, x), 0)
        drop = np.maximum(r - np.sqrt(np.maximum(r * r - near ** 2, 0)) - r * left, 0)
        h = high - section(b, np.clip(x / rim[-1], -1, 1), half * share, side, out) - drop
        if cover:
            x, h = np.array([-half * share - .04 - cover, half * share + .04 + cover]), np.full(2, b.height + cover)
            foot, low, lean = x, .004, 0.
        else:                                                           # the wall leans out square to the outline, round an end too
            lean, low = WALL * (h[0] + SUNK), -SUNK
            foot = np.array([x[0] - lean * share, x[-1] + lean * share])
        x, h = np.r_[foot[0], x, foot[1]], np.r_[low, h, low]
        if k:                                                           # inside a tight bend the section ends before it folds
            room = .9 / abs(k)
            x = np.clip(x, -np.inf, room) if k > 0 else np.clip(x, -room, np.inf)
            x = x + np.arange(len(x)) * 1e-6
        n = np.array([-np.sin(a), np.cos(a)])
        ring = at + x[:, None] * n
        ring[[0, -1]] += lean * out * np.array([np.cos(a), np.sin(a)])
        rings.append(np.c_[ring, h])
    p = np.array(rings) * scale
    m, c = p.shape[:2]
    s, v, r = p[..., 0] / radius, p[..., 1], radius + p[..., 2]
    xyz = np.stack([r * np.sin(s), v, r * np.cos(s)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(m - 1), np.arange(c), indexing='ij')
    a, d = (i * c + j).ravel(), (i * c + (j + 1) % c).ravel()
    faces = np.r_[np.c_[a, d, a + c], np.c_[d, d + c, a + c]]
    fan = np.arange(1, c - 1)
    faces = np.r_[faces, np.c_[0 * fan, fan + 1, fan], (m - 1) * c + np.c_[0 * fan, fan, fan + 1]]
    man = m3d.Manifold(m3d.Mesh(np.asarray(xyz, np.float32), np.asarray(faces, np.uint32)))
    assert man.status() == m3d.Error.NoError, (b, man.status())
    if man.volume() < 0:
        man = m3d.Manifold(m3d.Mesh(np.asarray(xyz, np.float32), np.asarray(faces[:, ::-1], np.uint32)))
    return man


def solid(blades: dict, radius: float, scale: float, mirrored: bool = False, cover: float = 0.0):
    """The blades as one body on a finger of this radius (mm, as made), every traced length times `scale`. mirrored: with
    the other half in s; a blade that lies across s = 0 is its own other half."""
    import manifold3d as m3d
    out = []
    for b in blades.values():
        one = swept(b, radius, scale, cover)
        out.append(one)
        if mirrored and abs(np.mean([x for x, _, _ in b.line])) > .01:
            out.append(one.mirror((1, 0, 0)))
    if not cover:
        out.append(web(blades, radius, scale, mirrored))
    return m3d.Manifold.batch_boolean(out, m3d.OpType.Add).simplify(SIMPLIFY)


def web(blades: dict, radius: float, scale: float, mirrored: bool):
    """Slits between neighbours that would fill in the casting anyway, closed on purpose up to WEB_H: a carver's crease."""
    import manifold3d as m3d
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    plan = [Polygon(np.r_[edges(b)]).buffer(0) for b in blades.values()]
    if mirrored:
        plan += [Polygon(np.asarray(p.exterior.coords) * [-1, 1]) for q in plan for p in getattr(q, 'geoms', [q])]
    whole = unary_union([p.buffer(.01) for p in plan])
    slits = whole.buffer(SLIT / 2, 12).buffer(-SLIT / 2, 12).difference(whole).buffer(-.012).buffer(.012)
    closed = slits.buffer(.05, 6).intersection(whole.union(slits)).simplify(.002)          # keyed into the blades beside it
    loops = [np.asarray(o.coords)[:-1] * scale for p in getattr(closed, 'geoms', [closed]) for o in (p.exterior, *p.interiors)]
    slab = m3d.CrossSection(loops, m3d.FillRule.EvenOdd).extrude((WEB_H + SUNK) * scale).refine_to_length(.25)

    def wrap(p):
        s, r = p[:, 0] / radius, radius - SUNK * scale + p[:, 2]
        return np.stack([r * np.sin(s), p[:, 1], r * np.cos(s)], 1)
    return slab.warp_batch(wrap)
