"""The cast cap above the bird: loop, collar with its blue band, waisted neck, hollow flower, cupped leaves, two twigs, three ears.

Modelled as one clay (bench.forms), so that loop, twigs, ears and leaves run into each other with soft joins, as in the photo.
Read on the photo at five times the shown size: `at(x, y)` takes the pixels of that crop (it starts at shown 680, 120).
Depths (z) cannot be read from one front photo: they are decisions. The hidden back repeats the front.
"""
from __future__ import annotations

from functools import cached_property

import manifold3d as m3d
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator, RectBivariateSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from shapely.geometry import MultiPoint, Point

import body
import seats
from bench import forms
from bench.forms import Ball, Half, Limb, Shape, Stroke
from frame import length, mm

CROP = (680.0, 120.0, 250 / 1300)                         # the crop's corner in shown px, and shown px per crop px
STEP = 0.04                                               # mm, the clay's grid
AXIS_U = 808
LOOP_C, LOOP_HOLE_R = (807.5, 228.8), 19.5                # shown px: the opening
LOOP_TOP = ((659, 562), 251)                              # crop px: the round upper half
LOOP_SIDES = [(408, 565), (420, 655), (450, 730), (482, 785), (494, 822), (490, 875), (862, 875), (858, 822), (868, 785),
              (888, 730), (906, 655), (910, 565)]         # one line from the ring into the neck
LOOP_HALF_Z, LOOP_ROLL = 0.85, 0.60                       # thickest in the middle of the ring, worn soft to both edges
NECK = [(303, 35), (312, 37.5), (322, 44), (334, 52), (348, 58), (364, 62), (382, 63), (396, 52)]        # (shown v, half width px)
NECK_Z = 0.70                                             # its plan is oval
# the flower: one petal curled forward like a shell. Its lip from the lower left over the top to the lower right, each point
# with how far it stands out and the sheet's half thickness there: by hand uneven, thinning to both ends
LIP = [(552, 1352, 1.75, .13), (503, 1292, 2.10, .15), (472, 1225, 2.34, .16), (468, 1165, 2.52, .17), (494, 1108, 2.68, .18),
       (552, 1066, 2.80, .19), (632, 1047, 2.84, .19), (706, 1060, 2.76, .18), (766, 1106, 2.66, .18), (799, 1172, 2.50, .17),
       (806, 1240, 2.36, .16), (790, 1302, 2.08, .15), (752, 1356, 1.72, .13)]
PETAL = [(0.50, 1.20), (0.74, 0.62), (0.90, 0.26), (1.00, 0.04), (1.075, 0.06)]      # from wall to lip: size against the lip, mm behind it
PETAL_AT, PETAL_ROOM = (640, 1222), ((642, 1225, 2.15), (0.86, 1.02, 1.08))         # its middle; the hollow that runs back to the wall
BUD = [(645, 1150, 1.10, .12), (646, 1200, 2.05, .24), (648, 1250, 2.58, .33), (651, 1305, 2.84, .37), (652, 1350, 2.95, .30)]
# leaves, root to tip: place, half width across (crop px), how far the middle stands out (mm); then how much more its left and
# right rims stand out. No two are alike, the tips bend outward
LEAVES = [
    ([(512, 1374, 30, 1.50), (430, 1356, 52, 1.45), (344, 1300, 58, 1.35), (292, 1206, 46, 1.48), (296, 1112, 10, 1.95)], .36, .24),
    ([(528, 1350, 22, 1.62), (474, 1328, 38, 2.04), (416, 1278, 40, 2.08), (366, 1216, 32, 2.22), (340, 1162, 7, 2.65)], .24, .34),
    ([(812, 1358, 22, 1.62), (858, 1326, 40, 2.00), (900, 1272, 44, 2.02), (934, 1204, 34, 2.20), (948, 1138, 8, 2.65)], .36, .20),
    ([(900, 1374, 28, 1.50), (980, 1342, 46, 1.48), (1046, 1274, 46, 1.38), (1074, 1184, 36, 1.50), (1042, 1086, 9, 2.00)], .22, .30),
]
LEAF_R, LEAF_RIM = 0.16, 0.20                             # mm: half the sheet's thickness in the hollow and at its raised rim
# the two twigs the leaves grow from, cut off round: middle line with its radius in mm; the ends' planes
TWIGS = [([(120, 1462, .31), (230, 1456, .33), (350, 1440, .35), (480, 1432, .40), (640, 1438, .48)], ((166, 1460), (-1.0, .08))),
         ([(655, 1440, .48), (800, 1438, .42), (920, 1410, .36), (1030, 1368, .36), (1130, 1338, .38), (1230, 1318, .38)], ((1188, 1327), (1.0, .18)))]
TWIG_Z = 0.46                                             # mm before and behind the middle: a pair, one per face
EYES = {'left': ((733, 437), 34, 14), 'middle': ((810, 408), 38, 17), 'right': ((896, 428), 34, 14)}      # shown px: middle, outer, hole
ROOTS = {'left': [(178, 1452), (440, 1446)], 'middle': [(510, 1432), (850, 1432)], 'right': [(925, 1420), (1182, 1345)]}    # where each ear leaves its twig
EAR_HALF_Z, EAR_ROLL = 0.44, 0.36
SOFT, CRISP = 0.28, 0.14                                  # mm of blend: where forms grow out of each other, and where one lies on another


def at(x: float, y: float, z: float = 0.0) -> np.ndarray:
    return mm(CROP[0] + x * CROP[2], CROP[1] + y * CROP[2], z)


def px(n: float) -> float:
    """A length on the crop as mm."""
    return length(n * CROP[2])


def shown(points) -> list:
    return [(CROP[0] + x * CROP[2], CROP[1] + y * CROP[2]) for x, y in points]


class Ringed(body.Pillow):
    """A domed plate with a round opening: it thins softly to the opening as it does to its outer edge."""

    def __init__(self, outline, hole, half_z: float, roll: float):
        super().__init__(outline, -half_z, 0.0, half_z, roll, edge=0.12)
        (u, v), r = hole
        x, y = (self.lo[k] + np.arange(self.flat.shape[k]) * body.GRID for k in (0, 1))
        X, Y = np.meshgrid(x, y, indexing='ij')
        c = mm(u, v)
        self.flat = np.maximum(self.flat, length(r) - np.hypot(X - c[0], Y - c[1]))


class Sheet:
    """A curved sheet of varying thickness with round edges, through a grid of (x, y, z, half thickness)."""

    def __init__(self, grid: np.ndarray, fine: float = 0.025):
        self.grid, self.fine = np.asarray(grid, float), fine

    @cached_property
    def _points(self) -> tuple:
        g = self.grid
        n, m = g.shape[:2]
        size = [np.linalg.norm(np.diff(g[..., :3], axis=k), axis=-1).sum(k).max() for k in (0, 1)]
        s, t = (np.linspace(0, k - 1, int(np.ceil(w / self.fine)) + 1) for k, w in zip((n, m), size))
        q = np.stack([RectBivariateSpline(range(n), range(m), g[..., k], kx=min(3, n - 1), ky=min(3, m - 1))(s, t) for k in range(4)], -1)
        q = q.reshape(-1, 4)
        return cKDTree(q[:, :3]), q[:, 3]

    @cached_property
    def box(self) -> np.ndarray:
        tree, r = self._points
        return np.stack([tree.data.min(0) - r.max(), tree.data.max(0) + r.max()])

    def distance(self, p: np.ndarray) -> np.ndarray:
        """Of the nearest few points the one whose ball reaches furthest: no step where the thickness changes."""
        tree, r = self._points
        d, i = tree.query(p, k=6)
        return (d - r[i]).min(1)


def loop() -> Ringed:
    (x, y), r = LOOP_TOP
    turn = np.linspace(0, np.pi, 40)
    sides = np.array(LOOP_SIDES, float)
    half = len(sides) // 2
    fine = lambda rows: PchipInterpolator(range(len(rows)), rows)(np.linspace(0, len(rows) - 1, 24))
    ring = [*((x + r * np.cos(a), y - r * np.sin(a)) for a in turn), *fine(sides[:half]), *fine(sides[half:])]
    ring = gaussian_filter1d(np.array(ring), 2.0, axis=0, mode='wrap')      # by hand: one even line, no corner where arc and side meet
    return Ringed(shown(ring), (LOOP_C, LOOP_HOLE_R), LOOP_HALF_Z, LOOP_ROLL)


def ear(name: str) -> Ringed:
    """One plate: the ring and the straight flanks it leaves its twig with."""
    c, r, hole = EYES[name]
    plate = Point(*c).buffer(r, quad_segs=32).union(MultiPoint(shown(ROOTS[name]))).convex_hull
    return Ringed(np.array(plate.exterior.coords)[:-1].tolist(), (c, hole), EAR_HALF_Z, EAR_ROLL)


def neck() -> Shape:
    """An oval turned body about the upright."""
    rows, half = np.array(NECK, float).T
    y, r = mm(AXIS_U, rows[0])[1], PchipInterpolator(rows, half)
    x0, low = mm(AXIS_U, 0)[0], mm(0, rows[-1])[1]
    px_mm = length(1.0)

    def of(p):
        v = np.clip(rows[0] + (y - p[:, 1]) / px_mm, rows[0], rows[-1])
        wide = r(v) * px_mm
        k = np.hypot((p[:, 0] - x0) / wide, p[:, 2] / (wide * NECK_Z))
        slope = np.hypot((p[:, 0] - x0) / wide ** 2, p[:, 2] / (wide * NECK_Z) ** 2)
        side = k * (k - 1) / np.maximum(slope, 1e-6)
        return np.maximum(side, np.maximum(p[:, 1] - y, low - p[:, 1]))
    w = half.max() * px_mm
    return Shape(of, np.array([[x0 - w, low, -w * NECK_Z], [x0 + w, y, w * NECK_Z]]))


def petal(side: int) -> Sheet:
    lip = np.array(LIP, float)
    c = np.array(PETAL_AT, float)
    rows = []
    for k, (share, back) in enumerate(PETAL):
        row = []
        for x, y, z, r in lip:
            p = at(*(c + share * (np.array([x, y]) - c)), side * (z - back * (z - 1.0)))
            row.append([*p, r + 0.05 * (1 - k / (len(PETAL) - 1))])
        rows.append(row)
    return Sheet(rows)


def leaf(rows, left: float, right: float, side: int) -> tuple[Sheet, Limb]:
    """(the cupped sheet, the flesh behind its lower half that joins it to the cap)."""
    p = np.array(rows, float)
    line = CubicSpline(range(len(p)), p[:, :2])
    s = np.linspace(0, len(p) - 1, 13)
    middle, way = line(s), line(s, 1)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    across = np.c_[-way[:, 1], way[:, 0]]
    half, out = (PchipInterpolator(range(len(p)), p[:, k])(s) for k in (2, 3))
    cup = np.clip(half / half.max(), 0, 1)
    grid = []
    for m, a, h, z, k in zip(middle, across, half, out, cup):
        row = []
        for c in np.linspace(-1, 1, 9):
            rim = (left if c * a[0] < 0 else right) * abs(c) ** 2.2 * k
            row.append([*at(*(m + c * h * a), side * (z + rim)), LEAF_R + (LEAF_RIM - LEAF_R) * abs(c) ** 3])
        grid.append(row)
    flesh = Limb([at(x, y, side * (z - 0.42)) for x, y, _, z in rows[:3]], [(max(px(h) * 0.8, .2), .42) for _, _, h, _ in rows[:3]],
                 side=(0.35, 1.0, 0.0))
    return Sheet(grid), flesh


def clay() -> list:
    ground = [Stroke(neck())]
    for points, (end, out) in TWIGS:
        for side in (1, -1):
            twig = Limb([at(x, y, side * TWIG_Z) for x, y, _ in points], [r for *_, r in points], side=(0, 0, 1))
            cut = Half(tuple(at(*end)), (*out, 0.0), twig.box + np.array([[-.5], [.5]]))
            ground.append(Stroke((Stroke(twig), Stroke(cut, 'keep', 0.24)), blend=SOFT))
    ground += [Stroke(ear(n), blend=CRISP) for n in EYES]
    for side in (1, -1):
        (x, y, z), half = PETAL_ROOM
        room = Ball(tuple(at(x, y, side * z)), half)
        ground += [Stroke(form, blend=b) for rows in LEAVES for form, b in zip(reversed(leaf(*rows, side)), (SOFT, CRISP))]
        ground += [Stroke(petal(side), blend=CRISP), Stroke(room, 'cut', CRISP), Stroke(petal(side), blend=0.03)]
        ground.append(Stroke(Limb([at(x, y, side * z) for x, y, z, _ in BUD], [r for *_, r in BUD], side=(1, 0, 0)), blend=CRISP))
    return ground


def collar(turned) -> m3d.Manifold:
    """Two soft beads with the blue band's cell between them."""
    rows = [(272, 36), (274, 41), (278, 45.5), (282, 47), (300, 47), (304, 45.8), (308, 42), (310, 36)]
    v, half = np.array(rows, float).T
    fine = np.linspace(v[0], v[-1], 90)
    return turned([(length(r), q) for q, r in zip(fine, PchipInterpolator(v, half)(fine))])


def hole(centre, r_px: float) -> m3d.Manifold:
    r = length(r_px)
    return m3d.Manifold.cylinder(8, r, r, 96, center=True).translate(list(mm(*centre)))


def cap(turned) -> m3d.Manifold:
    """All of it in one solid, its four holes open. turned: hanging.py's turned body about the upright."""
    modelled = seats.trimesh_to_manifold(forms.mesh(clay(), STEP)) + seats.trimesh_to_manifold(forms.mesh([Stroke(loop())], STEP))
    solid = modelled + collar(turned)
    return solid - m3d.Manifold.batch_boolean([hole(c, r) for c, _, r in EYES.values()] + [hole(LOOP_C, LOOP_HOLE_R)], m3d.OpType.Add)
