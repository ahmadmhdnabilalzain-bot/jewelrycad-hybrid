"""The cast cap above the bird: loop, collar with its blue band, waisted neck, hollow flower, cupped leaves, ledge, three ears.

Read on the photo at five times the shown size: `at(x, y)` takes the pixels of that crop (it starts at shown 680, 120).
A leaf is 0.8 mm wide, so it is no bent sheet but a full body with a hollow scooped out of its face: the rim is thin and
casts. Depths (z) cannot be read from one front photo: they are decisions. The hidden back repeats the front.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from shapely.geometry import Point, Polygon

from bench.solids import joined as union
from frame import length, mm

CROP = (680.0, 120.0, 250 / 1300)                         # the crop's corner in shown px, and shown px per crop px
AXIS_U = 808
BALL = 48                                                 # facets round a leaf: 7.5 degrees each, on 0.2 mm that is under 0.001
LOOP_HALF_Z = 0.7                                         # decision: a flat plate 1.4 mm thick
LOOP = [(408, 565), (420, 655), (450, 730), (482, 785), (496, 822), (496, 850), (856, 850), (856, 822), (866, 785),
        (888, 730), (906, 655), (910, 565)]               # the plate's sides, one line from the ring into the neck
LOOP_TOP = ((659, 562), 251)                              # the round upper half
LOOP_C, LOOP_HOLE_R = (807.5, 228.8), 19.5                # shown px: the opening
NECK = [(303, 35), (312, 37.5), (322, 44), (334, 52), (348, 58), (364, 62), (382, 63), (396, 52)]        # (shown v, half width px)
NECK_Z = 0.70                                             # its plan is oval
# the open flower: its lip as seen, its middle, how much smaller it is at its root, and how far it stands out
LIP = [(545, 1345), (500, 1290), (470, 1225), (466, 1170), (490, 1110), (550, 1064), (630, 1046), (708, 1058), (768, 1105),
       (800, 1170), (808, 1240), (796, 1300), (762, 1350), (655, 1385)]
FLOWER_AT, FLOWER_ROOT, FLOWER_OUT, LIP_WIDE = (640, 1215), 0.72, 1.25, 20
STAMEN = [((652, 1165), 24, 0.10), ((648, 1235), 38, 0.62), ((650, 1300), 42, 0.80), ((655, 1345), 30, 0.55)]     # place, half width, out
# leaves: rows of (place, half width across, how far its face stands before the neck's middle plane), from the root to the tip
LEAVES = {
    'left outer': [((545, 1372), 40, 1.70), ((430, 1345), 70, 1.55), ((345, 1270), 88, 1.40), ((312, 1185), 74, 1.45), ((292, 1112), 34, 1.75)],
    'left inner': [((565, 1375), 30, 2.10), ((490, 1330), 48, 2.20), ((425, 1268), 56, 2.20), ((372, 1205), 48, 2.25), ((345, 1165), 26, 2.40)],
    'right inner': [((765, 1378), 30, 2.10), ((838, 1330), 54, 2.15), ((900, 1262), 66, 2.15), ((935, 1195), 58, 2.20), ((945, 1150), 30, 2.40)],
    'right outer': [((870, 1375), 40, 1.70), ((985, 1315), 60, 1.60), ((1050, 1230), 62, 1.45), ((1060, 1150), 52, 1.50), ((1040, 1088), 28, 1.75)],
}
RIM, SCOOP = 0.11, 0.50                                   # mm: a leaf's rim, and how deep its hollow goes
LEDGE_LEFT = [(158, 1428), (236, 1412), (330, 1388), (470, 1372), (640, 1392), (640, 1480), (560, 1486), (420, 1494), (168, 1502)]
LEDGE_RIGHT = [(655, 1392), (800, 1392), (905, 1378), (1010, 1322), (1100, 1296), (1172, 1292), (1206, 1330), (1186, 1382), (1070, 1428),
               (900, 1452), (780, 1470), (655, 1480)]
LEDGE_HALF_Z, EAR_HALF_Z = 0.85, 0.44
EYES = {'left': ((733, 437), 34, 14), 'middle': ((810, 408), 38, 17), 'right': ((896, 428), 34, 14)}      # shown px: middle, outer, hole
WEBS = {'left': [(150, 1470), (470, 1470), (478, 1600), (120, 1640)], 'middle': [(480, 1440), (870, 1440), (868, 1560), (490, 1560)],
        'right': [(915, 1430), (1160, 1370), (1262, 1470), (1292, 1590), (950, 1620)]}      # each ear is one plate with the ledge


def at(x: float, y: float, z: float = 0.0) -> np.ndarray:
    return mm(CROP[0] + x * CROP[2], CROP[1] + y * CROP[2], z)


def px(n: float) -> float:
    """A length on the crop as mm."""
    return length(n * CROP[2])


def polygon(points) -> Polygon:
    return Polygon([at(*p)[:2] for p in points])


def rounded(polygon_: Polygon, r: float) -> Polygon:
    return polygon_.buffer(-r, quad_segs=24).buffer(2 * r, quad_segs=24).buffer(-r, quad_segs=24)


def loop_plate(plate) -> m3d.Manifold:
    """A flat plate with a bevelled rim that thickens where it runs down into the neck."""
    (x, y), r = LOOP_TOP
    turn = np.linspace(0, np.pi, 60)
    top = [(x + r * np.cos(a), y - r * np.sin(a)) for a in turn]
    sides = np.array(LOOP, float)
    half = len(sides) // 2
    line = lambda rows: np.c_[PchipInterpolator(range(len(rows)), rows[:, 0])(np.linspace(0, len(rows) - 1, 40)),
                              PchipInterpolator(range(len(rows)), rows[:, 1])(np.linspace(0, len(rows) - 1, 40))]
    ring = [*top, *line(sides[:half]), *line(sides[half:])]
    solid = plate(polygon(ring), LOOP_HALF_Z, 0.28, 0.40)
    foot, start = at(0, 850)[1], at(0, 480)[1]

    def widen(p):
        q = np.array(p)
        k = np.clip((start - p[:, 1]) / (start - foot), 0, 1)
        q[:, 2] *= 1 + 0.55 * k ** 3 * (4 - 3 * k)
        return q
    return solid.refine_to_length(0.12).warp_batch(widen)


def collar(turned) -> m3d.Manifold:
    """Two soft beads with the blue band's cell between them."""
    rows = [(272, 36), (274, 41), (278, 45.5), (282, 47), (300, 47), (304, 45.8), (308, 42), (310, 36)]
    v, half = np.array(rows, float).T
    fine = np.linspace(v[0], v[-1], 90)
    return turned([(length(r), q) for q, r in zip(fine, PchipInterpolator(v, half)(fine))])


def neck(turned) -> m3d.Manifold:
    rows, half = np.array(NECK, float).T
    fine = np.linspace(rows[0], rows[-1], 120)
    body = turned([(length(r), v) for v, r in zip(fine, PchipInterpolator(rows, half)(fine))])
    x = mm(AXIS_U, 0)[0]
    return body.translate([-x, 0, 0]).scale([1, 1, NECK_Z]).translate([x, 0, 0])


def layer(shape: m3d.CrossSection, z: float) -> m3d.Manifold:
    return m3d.Manifold.extrude(shape, 0.01).translate([0, 0, z])


def horn(points, middle, root: float, low: float, high: float, shrink: float = 0.0, flare: float = 1.8) -> m3d.Manifold:
    """A horn that opens forward: the outline `points` at `high`, `root` times as large at `low`, with a flaring side."""
    line = np.array([at(*p)[:2] for p in (*points, points[0])])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    curve = CubicSpline(s, line, bc_type='periodic')(np.linspace(0, s[-1], 145)[:-1])
    shape = m3d.CrossSection([curve.tolist()], m3d.FillRule.NonZero)
    smooth = shape.offset(-shrink, m3d.JoinType.Round, 2.0, 192) if shrink else shape
    c = at(*middle)[:2]
    rows = []
    for t in np.linspace(0, 1, 24):
        k = root + (1 - root) * t ** flare
        rows.append(layer(smooth.translate((-c).tolist()).scale([k, k]).translate(c.tolist()), low + t * (high - low)))
    return union(m3d.Manifold.batch_hull([a, b]) for a, b in zip(rows, rows[1:]))


def bead(place, half: float, z: float, deep: float) -> m3d.Manifold:
    return m3d.Manifold.sphere(1.0, BALL).scale([half, half, deep]).translate(list(at(*place, z)))


def fine_rows(rows, per: int = 7) -> list:
    p = np.array([(*place, half, z) for place, half, z in rows], float)
    s = np.linspace(0, len(p) - 1, (len(p) - 1) * per + 1)
    q = np.column_stack([PchipInterpolator(range(len(p)), p[:, k])(s) for k in range(4)])
    return [((a, b), px(h), z) for a, b, h, z in q]


def swept(rows, deep: float) -> m3d.Manifold:
    beads = [bead(place, half, z, deep) for place, half, z in rows]
    return union(m3d.Manifold.batch_hull([a, b]) for a, b in zip(beads, beads[1:]))


def leaf(rows) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(a full leaf, its hollow): the hollow runs out towards the root, and leaves a thin rim round side and tip."""
    fine = fine_rows(rows)
    body = swept([(p, h, z - 0.42) for p, h, z in fine], 0.55).trim_by_plane([0, 0, -1], -10.0)
    n = len(fine)
    hollow = [(p, h - RIM, z + 0.10 - 0.12 * (1 - k / (n - 1)) + 0.12) for k, (p, h, z) in enumerate(fine) if 3 <= k < n - 2]
    return body, swept(hollow, SCOOP)


def front() -> tuple[m3d.Manifold, m3d.Manifold]:
    """(solids, hollows) of the front face."""
    full, bare = [], []
    for rows in LEAVES.values():
        a, b = leaf(rows)
        full.append(a)
        bare.append(b)
    low = 1.05
    full.append(horn(LIP, FLOWER_AT, FLOWER_ROOT, low, low + FLOWER_OUT + 0.35))
    inside = horn(LIP, FLOWER_AT, 0.30, low + 0.10, low + FLOWER_OUT + 0.36, shrink=px(LIP_WIDE), flare=0.8)
    mouth = polygon([(560, 1290), (760, 1290), (720, 1372), (600, 1372)])                       # open below, between the lip's two ends
    mouth = m3d.CrossSection([np.array(mouth.exterior.coords)[:-1].tolist()], m3d.FillRule.NonZero)
    bare.append(inside + m3d.Manifold.extrude(mouth, 2.0).translate([0, 0, low + FLOWER_OUT - 0.25]))
    return union(full), union(bare)


def stamen() -> m3d.Manifold:
    beads = [bead(place, px(half), 1.25 + out, px(half)) for place, half, out in STAMEN]
    beads.insert(0, bead((652, 1165), px(24), 0.9, px(24)))
    return union(m3d.Manifold.batch_hull([a, b]) for a, b in zip(beads, beads[1:]))


def hole(centre, r_px: float) -> m3d.Manifold:
    r = length(r_px)
    return m3d.Manifold.cylinder(8, r, r, 96, center=True).translate(list(mm(*centre)))


def cap(plate, turned) -> m3d.Manifold:
    """All of it in one solid, its four holes open. The helpers are hanging.py's."""
    full, bare = front()
    both = lambda solid: solid + solid.mirror([0, 0, 1])
    core = neck(turned)
    ledge = union(plate(rounded(polygon(p), 0.12), LEDGE_HALF_Z, 0.30, 0.42) for p in (LEDGE_LEFT, LEDGE_RIGHT))
    ears = union(plate(rounded(polygon(WEBS[n]).union(ring_disc(c, r)), 0.30), EAR_HALF_Z, 0.18) for n, (c, r, _) in EYES.items())
    leaves = both(full - bare) - both(bare)
    solid = core - both(bare.trim_by_plane([0, 0, 1], 1.35)) + leaves + both(stamen()) + ledge + ears + collar(turned) + loop_plate(plate)
    holes = [hole(c, r) for c, _, r in EYES.values()] + [hole(LOOP_C, LOOP_HOLE_R)]
    return solid - union(holes)


def ring_disc(centre, r_px: float) -> Polygon:
    return Point(*mm(*centre)[:2]).buffer(length(r_px), quad_segs=48)
