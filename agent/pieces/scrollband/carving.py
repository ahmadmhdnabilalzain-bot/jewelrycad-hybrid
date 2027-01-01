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


@dataclass(frozen=True)
class Leaf:
    """A broad leaf: one outline, and in its top the hollows that make it a dish. A rim stays all round."""
    line: tuple                    # (s, v) mm round the leaf; with `half`, the right half from the root to the tip
    hollows: tuple = ()            # ((s, v), ..) the line it lies along, half width, depth mm
    height: float = 0.36           # mm over the field along the rim
    half: bool = False
    low: tuple = ()                # ((v, share of the height), ..): a tip that comes down
    root: tuple = ()               # (s, v) where it grows out of its neighbour, and how far from there it is lower
    reach: float = .4
    folds: tuple = ()              # valleys like the hollows, where two meet no deeper than one; they run out over the far edge


@dataclass(frozen=True)
class Stroke:
    """A scroll or curl of the same kind: a middle line with a half width, blunt round ends, and cuts along it."""
    line: tuple                    # (s, v, half width) mm from root to tip
    cuts: tuple = ()               # (where across, -1 .. 1, half width, depth mm) of a groove along it
    height: float = 0.38
    crown: float = 0.05            # mm the top falls from its middle to its edge
    half: bool = False
    low: tuple = ()
    root: tuple = ()
    reach: float = .4


def B(*line, **k):
    return Blade(tuple(line), **k)


WING = {
    'scroll': Stroke(((9.316, 2.102, 0.157), (8.923, 2.21, 0.167), (8.432, 2.279, 0.177), (7.94, 2.269, 0.177), (7.449, 2.112,
        0.177), (7.056, 1.837, 0.177), (6.84, 1.474, 0.177), (6.771, 1.081, 0.172), (6.84, 0.707, 0.167), (7.037, 0.413, 0.162),
        (7.312, 0.236, 0.157), (7.626, 0.216, 0.157), (7.911, 0.413, 0.152), (8.049, 0.737, 0.147), (7.97, 1.061, 0.147),
        (7.744, 1.218, 0.147), (7.547, 1.12, 0.128), (7.493, 0.914, 0.098)), ((0.35, 0.066, 0.09),), height=0.38),
    'stem': Stroke(((7.498, 1.336, 0.098), (7.803, 1.444, 0.128), (8.157, 1.336, 0.138), (8.53, 1.032, 0.147), (8.874, 0.727,
        0.152), (9.218, 0.481, 0.157), (9.561, 0.363, 0.167), (9.856, 0.413, 0.167), (10.072, 0.609, 0.157), (10.082, 0.845,
        0.147), (9.945, 1.012, 0.128), (9.787, 1.051, 0.108)), ((-0.35, 0.066, 0.08),), height=0.385, root=(7.498, 1.336),
        reach=0.25),
    'lip2': Stroke(((9.886, 0.432, 0.118), (10.062, 0.314, 0.128), (10.17, 0.246, 0.108)), (), height=0.36, root=(9.886, 0.432),
        reach=0.2),
    'tongue': Leaf(((8.432, 1.159), (8.392, 0.835), (8.383, 0.491), (8.491, 0.275), (8.628, 0.334), (8.766, 0.118), (8.972,
        0.0), (9.168, 0.049), (9.208, 0.196), (9.06, 0.432), (8.903, 0.747), (8.677, 1.061)), ((((8.51, 0.904), (8.51, 0.511)),
        0.066, 0.08), (((8.707, 0.865), (8.874, 0.491), (9.001, 0.216)), 0.066, 0.09)), root=(8.53, 1.1), reach=0.3),
    'throat': Leaf(((8.432, 2.21), (8.825, 2.063), (9.021, 1.867), (9.109, 1.621), (9.06, 1.277), (8.942, 0.982), (8.962,
        0.806), (9.119, 0.825), (9.267, 1.061), (9.335, 1.238), (9.493, 1.336), (9.483, 1.493), (9.414, 1.67), (9.473, 1.916),
        (9.414, 2.112), (9.119, 2.26), (8.726, 2.318)), ((((8.874, 2.161), (9.168, 1.935), (9.257, 1.621), (9.188, 1.228)),
        0.066, 0.1),), root=(8.432, 2.26), reach=0.4),
    'crest': Stroke(((8.726, 2.279, 0.128), (9.119, 2.21, 0.147), (9.611, 2.073, 0.152), (10.102, 1.965, 0.157), (10.554, 1.945,
        0.157), (10.858, 2.073, 0.157), (10.986, 2.279, 0.147), (10.947, 2.407, 0.128)), ((-0.35, 0.066, 0.09),), height=0.37,
        root=(8.726, 2.279), reach=0.45),
    'hook': Leaf(((9.218, 1.965), (10.102, 1.67), (10.691, 1.444), (11.084, 1.346), (11.477, 1.248), (11.693, 1.238), (11.762,
        1.356), (11.919, 1.366), (12.076, 1.444), (12.086, 1.582), (12.263, 1.66), (12.351, 1.778), (12.234, 1.896), (12.175,
        2.083), (12.086, 2.26), (11.929, 2.377), (11.772, 2.368), (11.782, 2.22), (11.811, 2.014), (11.732, 1.857), (11.526,
        1.758), (11.182, 1.739), (10.789, 1.778), (10.2, 1.965), (9.512, 2.161), (9.218, 2.142)), ((((10.298, 1.808), (10.789,
        1.611), (11.281, 1.552), (11.703, 1.631), (11.968, 1.886), (11.949, 2.161)), 0.066, 0.1),), root=(9.218, 2.063),
        reach=0.5),
    'leaf': Leaf(((9.267, 2.043), (9.296, 1.749), (9.611, 1.69), (10.102, 1.415), (10.691, 1.032), (11.084, 0.786), (11.575,
        0.589), (12.116, 0.491), (12.607, 0.521), (12.951, 0.707), (13.127, 0.914), (13.206, 1.149), (13.049, 1.189), (12.656,
        1.12), (12.066, 1.071), (11.526, 1.12), (10.986, 1.277), (10.396, 1.542), (9.807, 1.847)), ((((9.905, 1.67), (10.495,
        1.356), (11.084, 1.1), (11.87, 0.933), (12.803, 0.982)), 0.066, 0.08), (((10.298, 1.356), (10.986, 0.973), (11.575,
        0.766), (12.165, 0.678), (12.754, 0.756)), 0.066, 0.1)), height=0.385, root=(9.267, 1.867), reach=0.4),
    'frond': Leaf(((9.365, 1.768), (9.414, 1.572), (9.856, 1.277), (10.298, 0.923), (10.593, 0.678), (10.73, 0.491), (10.691,
        0.363), (10.534, 0.305), (10.347, 0.285), (10.269, 0.167), (10.367, 0.049), (10.593, 0.01), (10.839, -0.02), (11.084,
        0.049), (11.212, 0.187), (11.173, 0.344), (11.222, 0.491), (11.104, 0.707), (10.956, 0.865), (10.691, 1.032), (10.102,
        1.415)), ((((9.905, 1.405), (10.396, 1.041), (10.789, 0.727), (10.956, 0.442), (10.888, 0.216), (10.593, 0.157)), 0.066,
        0.1),), root=(9.365, 1.67), reach=0.55),
}
FLEUR = {
    'palmette': Leaf(((0.0, 1.002), (0.069, 1.1), (0.196, 1.326), (0.354, 1.533), (0.521, 1.69), (0.707, 1.808), (0.884, 1.867),
        (0.982, 1.916), (0.923, 2.034), (0.786, 2.142), (0.609, 2.21), (0.442, 2.21), (0.334, 2.161), (0.285, 2.26), (0.285,
        2.377), (0.236, 2.535), (0.128, 2.721), (0.0, 2.967)), half=True, height=0.37, low=((2.65, 1.0), (2.95, 0.65)), folds=(
        (((.09, 1.42), (.11, 1.65), (.135, 1.95), (.155, 2.3), (.13, 2.55), (.05, 2.84)), .072, .16),
        (((.22, 1.53), (.36, 1.70), (.55, 1.85), (.80, 1.935)), .062, .12),
        (((.25, 1.69), (.36, 1.85), (.57, 1.98), (.88, 1.99)), .062, .12),
        (((.27, 1.88), (.37, 2.02), (.52, 2.105), (.74, 2.085)), .060, .12))),
    'petal': Stroke(((0.069, 0.57, 0.13), (0.138, 0.786, 0.13), (0.324, 1.081, 0.135), (0.54, 1.297, 0.152), (0.835, 1.464,
        0.182), (1.13, 1.533, 0.211), (1.336, 1.434, 0.236), (1.424, 1.218, 0.226), (1.405, 1.11, 0.167)), ((-0.35, 0.066,
        0.09),), height=0.38, root=(0.069, 0.57), reach=0.25),
    'volute': Stroke(((0.098, 0.196, 0.098), (0.246, -0.079, 0.128), (0.491, -0.305, 0.157), (0.835, -0.403, 0.167), (1.179,
        -0.354, 0.172), (1.454, -0.147, 0.172), (1.572, 0.177, 0.172), (1.493, 0.491, 0.192), (1.238, 0.697, 0.216), (0.963,
        0.639, 0.196), (0.786, 0.432, 0.152), (0.727, 0.236, 0.066)), ((-0.35, 0.066, 0.09),), height=0.38, root=(0.098, 0.196),
        reach=0.25),
    'tie': Stroke(((-0.255, 0.442, 0.211), (0.0, 0.452, 0.221), (0.255, 0.442, 0.211)), (), height=0.42, crown=0.16),
    'drop': Stroke(((1.817, 0.147, 0.118), (1.955, 0.413, 0.118), (2.024, 0.648, 0.167), (2.063, 0.865, 0.201)), (),
        height=0.37, crown=0.14, root=(1.847, 0.196), reach=0.25),
    'curl': Stroke(((1.749, 0.0, 0.118), (1.984, 0.098, 0.147), (2.21, 0.029, 0.167), (2.338, -0.177, 0.177), (2.328, -0.462,
        0.172), (2.151, -0.658, 0.157), (1.965, -0.609, 0.138), (1.925, -0.472, 0.118)), ((0.1, 0.066, 0.08),), height=0.36,
        root=(1.749, 0.0), reach=0.25),
    'eye': Stroke(((2.043, -0.295, 0.167), (2.092, -0.354, 0.167)), (), height=0.33, crown=0.12),
    'shell': Leaf(((0.049, -0.118), (0.196, -0.393), (0.491, -0.688), (0.786, -0.815), (1.081, -0.894), (1.375, -0.884), (1.591,
        -0.806), (1.739, -0.727), (1.827, -0.865), (1.847, -1.061), (1.778, -1.218), (1.621, -1.307), (1.454, -1.356), (1.356,
        -1.483), (1.179, -1.591), (0.982, -1.572), (0.786, -1.444), (0.589, -1.248), (0.413, -1.002), (0.206, -0.806), (0.02,
        -0.589), (-0.02, -0.373)), height=0.37,
        root=(0.059, -0.354), reach=0.3, folds=(
        (((.28, -.60), (.55, -.86), (.95, -1.01), (1.4, -1.02), (1.84, -.95)), .078, .16),
        (((.33, -.76), (.6, -1.05), (.95, -1.205), (1.35, -1.23), (1.80, -1.17)), .078, .16),
        (((.52, -1.04), (.75, -1.27), (1.0, -1.39), (1.2, -1.405), (1.33, -1.385)), .07, .15))),
    'dart': Leaf(((0.029, -0.786), (0.177, -0.825), (0.324, -1.081), (0.472, -1.424), (0.609, -1.768), (0.697, -2.063), (0.727,
        -2.23), (0.648, -2.26), (0.511, -2.122), (0.354, -1.867), (0.216, -1.552), (0.098, -1.199), (0.01, -0.933)), ((((0.196,
        -1.061), (0.354, -1.424), (0.511, -1.768), (0.648, -2.102)), 0.075, 0.075), (((0.118, -1.13), (0.265, -1.523), (0.413,
        -1.827), (0.55, -2.063)), 0.075, 0.05)), height=0.35, root=(0.098, -0.835), reach=0.35),
    'dart0': Leaf(((0.0, -0.766), (0.066, -0.933), (0.128, -1.277), (0.162, -1.67), (0.201, -2.014), (0.211, -2.26), (0.167,
        -2.554), (0.079, -2.81), (0.0, -2.928)), ((((0.069, -1.179), (0.066, -1.67), (0.113, -2.161), (0.066, -2.554)), 0.075,
        0.075),), half=True, height=0.37, root=(0.0, -0.786), reach=0.35),
}

SHOULDER = 0.055                # mm: radius of a blade's upper edges
EASE = 0.002                    # mm: the first step of that round, next to the wall
TIP = 0.075                     # mm: half the width of the narrowest tip: what prints and casts
SLIM, TAPER = 0.15, 0.45        # mm: half the width no blade goes under, and how far from a pointed end that holds: a wall thinner
#                                 than 0.25 as made is refused (castability's true walls); a point is an edge, no wall
FLUTE = 0.085                   # mm: depth of the grooves between a blade's ridges
WALL = np.tan(np.radians(8))    # a wall leans outwards by this going down: no undercut
ALONG = 0.002                   # mm between the points of a middle line
LONG, TURN = 0.07, np.radians(2.5)               # a blade's sections stand no farther apart than this
ROLL_CUT = 0.27                 # where across a petal its cut line runs
OPEN, ROUND = 0.62, 0.11           # mm: by this width the filled floor has sunk to the ground; how far the floor is evened out
SLIT, UNDER = 0.25, 0.11         # mm: a gap narrower than this between two tops (0.15 at the foot: the walls lean) is closed, to
#                                 this far below the rims beside it
POINT, SLOPE = 0.62, 0.35        # a point's height at its end, as a share, and the mm over which it comes down
NOTCH = 0.05                    # mm: radius in the notches of a broad leaf's outline
DIVE = 0.10                     # mm a leaf is lower at its root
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


def spine(b: Stroke, n: int = 160):
    """(points, half widths) along a stroke's middle line."""
    p = np.asarray(b.line, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1) ** .5)]
    at = np.linspace(0, t[-1], n)
    return CubicSpline(t, p[:, :2])(at), PchipInterpolator(t, p[:, 2])(at)


def outline(b: Leaf | Stroke):
    """The leaf's outline as a polygon: a smooth line through its points, no tip narrower than TIP, no notch sharper."""
    from shapely import Point, unary_union
    from shapely.geometry import Polygon
    p = np.asarray(b.line, float)
    if isinstance(b, Stroke):
        q, w = spine(b)
        rounds = [Point(c).buffer(r, 16) for c, r in zip(q, w)]
        whole = unary_union([unary_union([x, y]).convex_hull for x, y in zip(rounds[:-1], rounds[1:])])
        assert sum(Polygon(r).area for r in whole.interiors) < .03, (b, 'a stroke that shuts a ring: draw it as two')
        return Polygon(whole.exterior).buffer(NOTCH, 24).buffer(-NOTCH, 24)
    if b.half:
        p = np.r_[p, p[-2:0:-1] * [-1, 1]]
    ring = np.r_[p, p[:1]]
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1) ** .5)]
    q = CubicSpline(t, ring, bc_type='periodic')(np.linspace(0, t[-1], 1500)[:-1])
    return Polygon(q).buffer(0).buffer(-TIP, 24).buffer(TIP + NOTCH, 24).buffer(-NOTCH, 24)


def _groove(p, line, wide, out=False):
    """0 .. 1: how deep in a groove along a smooth line each point lies. It runs out at both ends; out: over the far edge."""
    from scipy.spatial import cKDTree
    line = np.asarray(line, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1) ** .5)]
    at = np.linspace(0, t[-1], 600)
    fine = CubicSpline(t, line)(at) if len(line) > 2 else np.c_[np.interp(at, t, line[:, 0]), np.interp(at, t, line[:, 1])]
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]
    d, i = cKDTree(fine).query(p)
    return np.exp(-(d / wide) ** 2) * (.25 + .75 * smoothstep(np.minimum(far[i], far[-1] - far[i]) / (min(3 * wide, far[-1] / 2.2))) + out * .25 * (far[i] > far[-1] / 2) * (1 - smoothstep((far[-1] - far[i]) / (3 * wide))))


def leaf_top(b: Leaf | Stroke, p, off):
    """mm over the field at the points p, which lie `off` inside the outline."""
    h = np.full(len(p), b.height)
    hollows = () if isinstance(b, Stroke) else b.hollows
    if isinstance(b, Stroke):
        q, w = spine(b)
        h = h - b.crown * np.clip(1 - off / w.mean(), 0, 1) ** 2
        d = np.gradient(q, axis=0)
        side = np.c_[-d[:, 1], d[:, 0]] / np.linalg.norm(d, axis=1)[:, None]
        hollows = [((q + side * (w * u)[:, None])[8:-10:3], wide, deep) for u, wide, deep in b.cuts]
    for line, wide, deep in hollows:
        for side in ((1, -1) if b.half else (1,)):
            h = h - deep * _groove(p, np.asarray(line) * [side, 1], wide)
    if folds := getattr(b, 'folds', ()):
        h = h - np.max([deep * _groove(p, np.asarray(line) * [side, 1], wide, not b.half)
                        for line, wide, deep in folds for side in ((1, -1) if b.half else (1,))], axis=0)
    if b.root:                                                          # dives under what it grows from
        h = h - DIVE * np.exp(-(np.linalg.norm(p - b.root, axis=1) / b.reach) ** 2)
    near = np.maximum(SHOULDER - off, 0)
    h = h - (SHOULDER - np.sqrt(np.maximum(SHOULDER ** 2 - near ** 2, 0))) * .9
    return h * np.interp(p[:, 1], *zip(*b.low)) if b.low else h


def leaf_solid(b: Leaf | Stroke, radius: float, scale: float, cover: float = 0.0):
    """The leaf as one closed body on the finger, sunk SUNK into the field; cover: its plain hood (see `swept`)."""
    import manifold3d as m3d
    from matplotlib.path import Path
    from scipy.spatial import Delaunay
    from shapely import contains_xy, distance, points
    shape = outline(b)
    if cover:
        shape = shape.buffer(.04 + cover)
    loops = []
    for off in (0, .006, .016, .03, .045, .06):
        inner = shape.buffer(-off, 24)
        for g in getattr(inner, 'geoms', [inner]):
            if g.is_empty or g.exterior.length < .05:
                continue
            n = int(np.ceil(g.exterior.length / (.014 if off < .05 else .028)))
            loops.append((np.array([g.exterior.interpolate(x).coords[0] for x in np.linspace(0, g.exterior.length, n, endpoint=False)]), off))
    (s0, v0, s1, v1), step = shape.bounds, .010 if getattr(b, 'folds', ()) else .017                         # ... and inside them an even net
    net = np.array([(x + (k % 2) * step / 2, y) for k, y in enumerate(np.arange(v0, v1, step * .866)) for x in np.arange(s0, s1, step)])
    inside = net[contains_xy(shape.buffer(-.075), net)]
    loops.append((inside, distance(shape.exterior, points(inside))))
    p, off = np.concatenate([q for q, _ in loops]), np.concatenate([np.broadcast_to(o, len(q)) for q, o in loops])
    rim = len(loops[0][0])
    tri = Delaunay(p).simplices
    a, c, d = p[tri[:, 0]], p[tri[:, 1]], p[tri[:, 2]]
    turn = (c[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (c[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0])
    tri = np.where((turn > 0)[:, None], tri, tri[:, ::-1])
    tri = tri[Path(loops[0][0]).contains_points(p[tri].mean(1)) & (abs(turn) > 1e-9)]
    top = np.full(len(p), b.height + cover) if cover else leaf_top(b, p, off)
    way = np.roll(p[:rim], -1, 0) - np.roll(p[:rim], 1, 0)
    if not shape.exterior.is_ccw:
        way = -way
    out = np.c_[way[:, 1], -way[:, 0]] / np.linalg.norm(way, axis=1)[:, None]
    foot, edge = p.copy(), np.c_[p[:rim], top[:rim]]                    # the round leaves the wall without a kink: its first
    if not cover:                                                       # step is only EASE wide
        p[:rim] -= out * EASE
        top[:rim] = leaf_top(b, p[:rim], np.full(rim, EASE))
    if not cover:                                                       # the wall leans out: no undercut
        foot[:rim] += out * (WALL * (edge[:, 2] + SUNK))[:, None]
    low = np.full(len(p), .004 if cover else -SUNK)
    n, i = len(p), np.arange(rim)
    j = (i + 1) % rim
    if not shape.exterior.is_ccw:
        i, j = j, i
    faces = np.r_[tri, tri[:, ::-1] + n, np.c_[i, i + 2 * n, j], np.c_[j, i + 2 * n, j + 2 * n],
                  np.c_[i + 2 * n, i + n, j + 2 * n], np.c_[j + 2 * n, i + n, j + n]]
    flat = np.r_[np.c_[p, top], np.c_[foot, low], edge] * scale
    s, r = flat[:, 0] / radius, radius + flat[:, 2]
    man = m3d.Manifold(m3d.Mesh(np.asarray(np.c_[r * np.sin(s), flat[:, 1], r * np.cos(s)], np.float32), np.asarray(faces, np.uint32)))
    assert man.status() == m3d.Error.NoError, (b, man.status())
    return man if man.volume() > 0 else m3d.Manifold(m3d.Mesh(man.to_mesh().vert_properties, man.to_mesh().tri_verts[:, ::-1]))


def edges(b):
    """The upper edge all round, to draw it on the photo."""
    if isinstance(b, (Leaf, Stroke)):
        return np.asarray(outline(b).exterior.coords)[:-1]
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
        one = (leaf_solid if isinstance(b, (Leaf, Stroke)) else swept)(b, radius, scale, cover)
        out.append(one)
        if mirrored and not getattr(b, 'half', False) and abs(np.mean([x[0] for x in b.line])) > .01:
            out.append(one.mirror((1, 0, 0)))
    return m3d.Manifold.batch_boolean(out, m3d.OpType.Add).simplify(SIMPLIFY)


def plan(blades: dict) -> list[tuple]:
    """(outline, points just inside it, their height) of every blade: what `web` has to lie between."""
    from shapely.geometry import Polygon
    out = []
    for b in blades.values():
        shape = outline(b) if isinstance(b, (Leaf, Stroke)) else Polygon(np.r_[edges(b)]).buffer(0)
        rim = shape.buffer(-SHOULDER).exterior
        at = np.array([rim.interpolate(x).coords[0] for x in np.arange(0, rim.length, .02)])
        high = leaf_top(b, at, np.full(len(at), SHOULDER)) if isinstance(b, (Leaf, Stroke)) else np.full(len(at), b.height)
        out.append((shape, at, high))
    return out


def moved(shapes: list, flip=(1, 1), by=(0.0, 0.0)) -> list[tuple]:
    """The same plan mirrored and then moved."""
    from shapely import transform
    way = lambda q: q * np.array(flip) + np.array(by)
    return [(transform(s, way), way(at), high) for s, at, high in shapes]


def web(shapes: list, radius: float, scale: float):
    """Slits between neighbours that no printer and no polish reaches, filled on purpose to UNDER below the rims beside them: an
    open crease, as a carver cuts it, in place of a slot. Where the gap opens (SLIT to OPEN) the floor sinks to the ground in one
    round slope: the fill has no end that shows."""
    import manifold3d as m3d
    from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
    from scipy.spatial import cKDTree
    from shapely import contains_xy, prepare
    from shapely.ops import unary_union
    whole = unary_union([s.buffer(.01) for s, _, _ in shapes])
    filled = whole.buffer(OPEN / 2, 12).buffer(-OPEN / 2, 12).difference(whole).buffer(-.004).buffer(.004)
    closed = filled.buffer(.03, 6).intersection(whole.union(filled)).buffer(-.03).buffer(.03).simplify(.002)        # keyed into the blades beside it
    loops = [np.asarray(o.coords)[:-1] * scale for p in getattr(closed, 'geoms', [closed]) for o in (p.exterior, *p.interiors)]
    slab = m3d.CrossSection(loops, m3d.FillRule.EvenOdd).extrude(1).refine_to_length(.03)
    cell, lo, hi = .01, np.array(whole.bounds[:2]) - OPEN, np.array(whole.bounds[2:]) + OPEN
    xs, ys = np.arange(lo[0], hi[0], cell), np.arange(lo[1], hi[1], cell)
    at = np.stack(np.meshgrid(xs, ys, indexing='ij'), -1)
    prepare(whole)
    solid = contains_xy(whole, at[..., 0], at[..., 1])
    far, gap = distance_transform_edt(~solid) * cell, np.full(solid.shape, OPEN + .05)
    for wide in np.linspace(OPEN + .04, SLIT, 20):                                  # how wide the gap is round each place
        gap[distance_transform_edt(far <= wide / 2) * cell > wide / 2] = wide
    near = ~solid & (far < OPEN)
    tree, high = cKDTree(np.vstack([a for _, a, _ in shapes])), np.concatenate([h for _, _, h in shapes])
    away, i = tree.query(at[near], 160)
    share = np.exp(-(away ** 2 - away[:, :1] ** 2) / (2 * .07 ** 2))                # the rims close by, smoothed along them
    up = np.zeros(solid.shape)
    full = (share * high[i]).sum(1) / share.sum(1) - UNDER
    up[near] = full - (full + .03) * smoothstep((gap[near] - SLIT) / (.68 * (OPEN - SLIT)))
    weight = gaussian_filter(near.astype(float), ROUND / cell)
    up = gaussian_filter(up, ROUND / cell) / np.maximum(weight, 1e-6)

    def wrap(p):
        top = map_coordinates(up, ((p[:, :2] / scale - lo) / cell).T, order=1, mode='nearest') * scale
        s, r = p[:, 0] / radius, radius + np.where(p[:, 2] > .5, top, -SUNK * scale)
        return np.stack([r * np.sin(s), p[:, 1], r * np.cos(s)], 1)
    return slab.warp_batch(wrap)
