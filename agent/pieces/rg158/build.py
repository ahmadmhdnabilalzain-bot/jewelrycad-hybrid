"""rg158 from its one photo: a split band whose two arms cross at the head, a pointed peak, a flat wire loop laid over the
left arm, and an S ribbon that arches over the crossing with six graded stones (US 7).

    python agent/pieces/rg158/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo or is a named trade rule; none comes from a file of the piece. `_PX` constants are photo
pixels, all others mm. X runs across the head, Y along the finger, Z from the finger out through the head.
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import cached_property, partial
from pathlib import Path

import manifold3d as m3d
import numpy as np
import shapely
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator, splev, splprep
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates, maximum_filter1d
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, facets, look, solids, trace, wires
from bench.piece import Piece, own_photo
from final_check import ReadStones

BORE = 17.35                                    # US 7: the order gave no size
T = 1.0                                         # the band's thickness, read on its rim; also the floor of a cast shank
BAND_W = 1.57                                   # read with the camera, front, sides and back
HEAD = trace.Finger(BORE / 2 + T)               # the chart of the arms: their outer face
TURN = 2 * np.pi * HEAD.r
SPARE = 0.006                                   # the finger hole is part of the one soft shape, this much wide of BORE: a cut that
                                                # only grazes a soft face leaves a fringe

# The camera: solved from the band's four edge circles together with the swing of its two arms out of the ring's plane.
# Lens distances of 60 to 80 mm fit alike (1.2 to 2.7 px left), 50 and 120 fit worse. The six stones, solved apart from
# it as tilted circles, then lie girdle to girdle within 0.04 mm: camera and stones prove each other.
CAMERA = {'rot': [[0.99979, 0.01989, -0.0051], [-0.02054, 0.9685, -0.24815], [0.0, 0.2482, 0.96871]],
          'dist': 75.0, 'focal': 7459.825, 'cx': 1291.87, 'cy': 1097.486}

# ---- the two arms: px on the photo in front, mm on HEAD (middle line) at the sides and the back
RIGHT_LOW_PX = [(1326, 1255), (1352, 1292), (1380, 1329), (1422, 1382), (1468, 1428), (1510, 1463), (1562, 1499), (1620, 1534),
                (1684, 1561), (1750, 1580), (1806, 1592)]
RIGHT_UP_PX = [(1462, 1264), (1510, 1291), (1568, 1322), (1605, 1348), (1645, 1370), (1710, 1396), (1766, 1412),
               (1824, 1421)]
RIGHT_MID = [(8.10, -2.04), (11.48, -1.69), (14.86, -0.85), (18.24, -0.36), (22.5, 0.0)]
LEFT_LOW_PX = [(690, 1270), (745, 1264), (837, 1245), (918, 1218), (975, 1194), (1030, 1166), (1070, 1140), (1113, 1112),
               (1172, 1068), (1212, 1034), (1238, 1023), (1252, 1043), (1269, 1096), (1284, 1146), (1290, 1166)]
LEFT_UP_PX = [(1416, 1162), (1384, 1097), (1354, 1035), (1330, 979), (1300, 893), (1272, 811), (1264, 785),
              (1220, 860), (1175, 899), (1132, 931), (1080, 960), (1030, 985), (1009, 1004), (968, 1025), (933, 1040),
              (876, 1061), (810, 1078), (716, 1092), (670, 1094)]
PEAK_PX = (1264, 785)            # 14 px past the photo's tip: its corner is rounded
CORNER = 0.16                                   # every corner of the arms' outline is rounded to this: the peak must not prick
FINGER_EDGE = 0.08                              # the band's edges at the finger
LOW_ROLL, ROLL_OVER = 0.30, (0.30, 1.50)         # and their lower edge at the finger is rolled this round there, fading out over this way
END_OVER = 1.0                                  # mm from an arm's end: only there (the ribbon's tails lie in the arms, which stay whole)
RISE_IN, RISE, RISE_SOFT = 0.35, 0.6, 0.5                        # both arms end under the ribbon: this far inside its outline their undersides lie in its
                                                # own, and run down to the finger from there at this slope: no step is left there
LEFT_MID = [(-22.5, 0.0), (-18.24, 0.15), (-14.86, 0.27), (-11.48, 0.32), (-8.10, 0.63)]
ARM_EDGE, BACK_EDGE = 0.15, 0.30                # rounding of the outer edges: crisp in front, as the photo's lines are; rounder behind
BACK_FROM = (5.0, 9.0)                          # from the sides (arc mm) round the back

# ---- the ribbon: an arch along X, straight along Y. Stones 1 to 6 as solved on the photo: x, y, z, lean about Y (deg)
STONES = [(-1.44, 1.20, 9.72, -37.0), (-0.46, 1.12, 10.22, -17.0), (0.80, 1.26, 10.20, 18.0), (1.99, 1.33, 9.66, 31.0),
          (3.03, 1.15, 9.01, 32.0), (3.81, 0.68, 8.51, 30.0)]
STONE_D = [0.9, 1.2, 1.3, 1.25, 1.15, 0.9]      # read 0.96, 1.26, 1.36, 1.28, 1.17, 0.86: the trade's sizes that leave
TAIL_FROM, TAIL_DIVE = -1.60, 0.40               # x where the arch turns down, and how fast
SEAT_STONE = 1.15                               # the stone whose seat height the one seats' face has
STONE_GAP = 0.05                                # this between two girdles
RIM = 0.10                                      # the ribbon's rim over the girdles: tables stand just proud of it
RIBBON_T = 0.95                                 # its outline's height to its underside, which is hidden
LIP = 0.23                                      # the border over the seats' face, one height all round: 0.06 to 0.11 over the girdles
SCALLOP = (0.05, 0.11)                          # photo: above and below every stone one smooth hollow from bead to bead, a single arc so wide at least
BORDER = 0.10                                   # and at most; where it is widest the flat border beside it is no narrower than this
TONGUE, TONGUE_SIDE = 0.21, 0.12                 # half the metal left at every bead; between the two beads of a seam the cut is back over this way
SCALLOP_EDGE = 0.05                             # its upper edge is this soft
RIM_ROUND = 0.10                                # the border's outer edge
BESIDE = (0.19,) * 6, (0.18, 0.18, 0.18, 0.13, 0.11, 0.17)      # metal above and below every girdle, less where the photo looks past it
BEAD_LIP, CALMLY = 0.0, 1.20                    # metal beside every pin: none, it stands flush. On the photo the end stones reach the
                                                # ribbon's very edge, which nobody can cast or set. The line gives way over
                                                # this length, so that it stays one S
RIBBON_EDGE, RIBBON_UNDER = 0.18, 0.22          # roundings of its rim and of its lower edge
RIBBON_UP_PX = [(1194, 1161), (1234, 1162), (1272, 1158), (1330, 1146), (1412, 1132),
             (1490, 1127), (1538, 1123), (1595, 1124), (1627, 1129), (1704, 1164), (1724, 1184),
             (1740, 1205), (1754, 1232), (1765, 1264), (1769, 1288), (1770, 1314), (1767, 1343), (1757, 1393)]
RIBBON_LOW_PX = [(1652, 1315), (1632, 1307), (1600, 1300),
             (1563, 1300), (1520, 1298), (1480, 1303), (1440, 1314), (1405, 1322), (1338, 1338), (1302, 1344), (1268, 1347),
             (1229, 1345), (1206, 1340), (1183, 1332), (1158, 1319), (1142, 1308), (1122, 1291),
             (1086, 1243), (1070, 1208), (1056, 1170)]
# mm from the outline's last point at each end to the rest of that end: its two corners lie inside the arms. The photo's tails
# taper to 0.2 there, too thin to cast; these keep 0.3
RIBBON_TAIL_RIGHT = [(0.0, -0.40), (-0.22, -0.40), (-0.22, 0.0), (-0.30, 0.28)]        # its inner side is the slim opening's edge
RIBBON_TAIL_LEFT = [(0.0, 0.62), (0.26, 0.78), (0.36, 0.50), (0.52, 0.27), (0.78, 0.14)]
LIMBS, LIMB_T = ((4.0, 4.7), (-1.9, -2.5)), 0.50  # arc mm: past its end stones it thins to this, its side wall's 22 px
BRACE = [(1663, 1296, 0.18), (1666, 1345, 0.18), (1674, 1420, 0.19)]            # photo px, radius: round, so that it looks no wider
                                                # than it is; 0.36 is the finest this casting has, the photo's is 0.2 at its top
FOOT = [(4.08, -0.42, 8.08, 0.14), (4.08, -0.58, 8.08, 0.185), (4.07, -0.90, 8.08, 0.20)]     # mm x, y, z, radius: a bar inside the foot of
                                                # the ribbon's tail, on the finger's side: without it the foot is 0.24 thin on a slant
BRACE_LIFT = -0.58                              # lower, its end came out through the ribbon's underside

# ---- the loop: a flat wire with rounded edges, px of its two outlines from the joint over the peak's back to the right arm
LOOP_OUT_PX = [(1150, 940), (1115, 921), (1081, 880), (1044, 829), (998, 802), (942, 788), (896, 792), (855, 806),
               (826, 822), (795, 848), (757, 905), (734, 970), (722, 1019), (716, 1092), (723, 1170), (745, 1264),
               (762, 1307), (803, 1384), (871, 1472), (940, 1536), (1013, 1586), (1103, 1628), (1198, 1656), (1304, 1670),
               (1398, 1668), (1488, 1652), (1560, 1627), (1628, 1589), (1661, 1564), (1700, 1530)]
LOOP_IN_PX = [(1070, 1030), (1036, 984), (1010, 933), (985, 902), (955, 884), (920, 880), (885, 895), (855, 922), (832, 958),
              (816, 1006), (808, 1052), (806, 1100), (815, 1170), (837, 1245), (871, 1318), (918, 1384), (974, 1443),
              (1043, 1494), (1118, 1533), (1182, 1555), (1273, 1573), (1353, 1576), (1415, 1572), (1476, 1558), (1529, 1537),
              (1572, 1509), (1610, 1478)]
LOOP_W = [(0.0, 0.74), (0.18, 0.72), (0.27, 0.64), (0.42, 0.66), (0.55, 0.72), (1.0, 0.74)]     # at the share of its way
LOOP_T, LOOP_EDGE = 0.75, 0.26
# height of its top over the arms' faces, at the share of its way: under them at both ends, 0.45 over the left arm
LOOP_TOP = [(0.0, -0.60), (0.022, -0.42), (0.036, -0.36), (0.055, -0.33), (0.17, 0.10), (0.27, 0.42), (0.34, 0.46), (0.42, 0.38), (0.55, 0.05), (0.7, -0.08),
            (0.9, -0.14), (0.947, -0.17),
            (0.964, -0.23), (0.978, -0.36), (1.0, -0.60)]

POCKET_WALL, POCKET_ROUND = 0.42, 0.50           # the lighter weight's channel on the finger's side: the walls beside it, its two round ends
POCKET_DEEP, POCKET_FROM = 0.16, 6.8              # its depth (0.84 stays, the floor is 0.80) and where it starts, arc mm from the middle: none on the
                                                # shoulders, where a ring bends
POCKET_END = 13.0                               # it stops here: the photo looks into the ring at the back, from about 15 on
CAST_D = 0.36                                   # the photo's are 0.20 to 0.24, too small to cast and to hold; 0.35 is the
                                                # smallest bead designers cast (knowledge vs_designer_files.csv VS-22)
BEAD_D, FOOT_D, FOOT_HIGH = 0.25, 0.38, 0.24     # after setting: the beading tool rounds each pin's top to a grain this wide (photo 0.21). The
                                                # rest of its gold runs out softly from it into a foot pressed over the girdles: that
                                                # holds the stone; its edge stands this high
BEAD_HIGH = 0.42                                # over the seat (seats.RULES bead_height_min 0.40)
END_TURN, END_BITE = (30.0, 31.0), 0.115                         # degrees: the photo's end beads leave 177 of their stone bare, it could slide out
OPEN_BITE, END_OPEN, OPEN_HIGH, DROP = 0.04, 0.08, 0.464, 0.02   # as cast the beads stand up beside the stones: 0.26 of each is left when the
                                                # way in for the stones (this wider than the girdle) is cut, 0.25 is the floor
PIN_FOOT, PIN_FOOT_IN = 0.07, 0.08                # the two end pins stand on a slope this wide, this far inside the ribbon's edge: a square
                                                # corner between pin and border reads as a cut of 0.13 to 0.16, a printer's pixel is 0.17
BEAD_BITE = 0.105                               # a bead's foot reaches this far over a girdle
END_BEADS_PX = [(1080, 1200), (1740, 1313)]
SEAT_ROOM = 0.015                                # mm the seat stands off the girdle's middle
FILLET = 0.10
HOLE_ROUND = 0.06                               # chamfer: the rims of the holes under the stones, on the finger's side
STEP = 0.026                                    # the grid
SOFT = 2.1                                      # 2 = a circle
CALM = 0.012                                    # an outline may leave its read points by this much, about 1.4 px


def cam_from_photo() -> camera.Camera:
    return camera.Camera(np.array(CAMERA['rot']), CAMERA['dist'], CAMERA['focal'], CAMERA['cx'], CAMERA['cy'], 2600, 2600)


# ---------------------------------------------------------------- charts

@dataclass(frozen=True)
class Arch:
    """The ribbon's face: a curve in the X-Z plane drawn straight along Y. s: mm along the curve from x = 0, v = Y,
    h: mm out from it."""
    line: np.ndarray                            # (n, 2) x, z every 0.005 mm

    @cached_property
    def s(self):
        way = np.r_[0, np.cumsum(np.linalg.norm(np.diff(self.line, axis=0), axis=1))]
        return way - np.interp(0, self.line[:, 0], way)

    @cached_property
    def out(self):
        t = np.gradient(self.line, axis=0)
        return np.stack([-t[:, 1], t[:, 0]], 1) / np.linalg.norm(t, axis=1, keepdims=True)

    @cached_property
    def tree(self):
        return cKDTree(self.line)

    def _at(self, s, rows):
        return np.stack([np.interp(s, self.s, rows[:, k]) for k in range(2)], -1)

    def place(self, s, v, h=0.0):
        s, v, h = np.broadcast_arrays(*(np.asarray(q, float) for q in (s, v, h)))
        p = self._at(s, self.line) + h[..., None] * self._at(s, self.out)
        return np.stack([p[..., 0], v, p[..., 1]], -1)

    def normal(self, s, v):
        n = self._at(np.asarray(s, float), self.out)
        return np.stack([n[..., 0], 0 * n[..., 0], n[..., 1]], -1)

    def read(self, points):
        p = np.asarray(points, float)
        q = p[..., [0, 2]]
        i = self.tree.query(q)[1]
        n, d = self.out[i], q - self.line[i]
        return np.stack([self.s[i] + d[..., 0] * n[..., 1] - d[..., 1] * n[..., 0], p[..., 1], (d * n).sum(-1)], -1)


def arch() -> Arch:
    """Through the six girdles' middles, square to their lean; straight on past the two ends."""
    x, _, z, lean = np.array(STONES).T
    slope = -np.tan(np.radians(lean))
    ends = (-3.4, 5.6)
    x = np.r_[ends[0], x, ends[1]]
    z = np.r_[z[0] + slope[0] * (ends[0] + 1.44), z, z[-1] + slope[-1] * (ends[1] - 3.81)]
    curve = CubicHermiteSpline(x, z, np.r_[slope[0], slope, slope[-1]])
    fine = np.linspace(*ends, 4001)
    from scipy.interpolate import UnivariateSpline
    z = UnivariateSpline(fine, curve(fine), s=len(fine) * 0.02 ** 2, k=4)(fine)      # one calm arch, 0.02 off the six
    z -= TAIL_DIVE * np.maximum(TAIL_FROM - fine, 0) ** 2               # its left tail goes in under the arm's face
    return Arch(np.stack([fine, z], 1))


def on_chart(cam, chart, pixels, lift) -> np.ndarray:
    """Photo px -> (s, v) on the chart, each point standing `lift` (one, or one a point) over it."""
    o, d = cam.rays(np.atleast_2d(np.asarray(pixels, float)))
    lift = np.broadcast_to(lift, len(d))
    near = (10.0 - o[2]) / d[:, 2]
    for _ in range(60):                         # walk along the ray until it stands at its height
        h = chart.read(o + d * near[:, None])[..., 2] - lift
        near = near + np.clip(h, -1, 1) * 0.8
        if np.abs(h).max() < 1e-5:
            break
    else:
        raise ValueError(f'these pixels miss the surface: {np.asarray(pixels)[np.abs(h) > 1e-3].tolist()}')
    return chart.read(o + d * near[:, None])[..., :2]


def outline_on(cam, chart, pixels, thick, edge: float, outward: int) -> np.ndarray:
    """A plate's outline from its outline on the photo. Where its side wall faces the lens the outline seen is the wall's
    lower edge, elsewhere the rounding of its upper one. `outward`: 1 when the points run clockwise in the photo."""
    p = np.asarray(pixels, float)
    flat = on_chart(cam, chart, p, 0.0)
    t = np.gradient(flat, axis=0)
    n = np.stack([-t[:, 1], t[:, 0]], 1) * outward / np.linalg.norm(t, axis=1, keepdims=True)
    at = chart.place(flat[:, 0], flat[:, 1])
    up = chart.normal(flat[:, 0], flat[:, 1])
    wall = np.cross([0.0, 1.0, 0.0], up) * n[:, :1] + np.array([0.0, 1.0, 0.0]) * n[:, 1:]
    lens = cam.rays(np.zeros(2))[0]
    see = lens - at
    see /= np.linalg.norm(see, axis=1, keepdims=True)
    faces, high = (wall * see).sum(1), (up * see).sum(1)
    seen = faces > 0                                                  # else the upper edge's round is the outline
    size = np.hypot(faces, high)
    thick = thick(flat[:, 0]) if callable(thick) else thick
    lift = np.where(seen, -(thick - 0.02), -edge * (1 - np.abs(faces) / size))
    past = np.where(seen, 0.0, edge * (1 - high / size))              # the round is seen this far inside the outline
    got = on_chart(cam, chart, p, lift) + n * past[:, None]
    keep = [0]                                  # where the lens passes from one edge to the other the same stretch of the
    for i in range(1, len(got)):                # outline is read twice: points that step back are left out
        if (got[i] - got[keep[-1]]) @ t[i] > 0.02 * np.linalg.norm(t[i]):
            keep.append(i)
    return got[keep]


# ---------------------------------------------------------------- distances

@dataclass(frozen=True)
class Outline:
    """A closed line on a chart; distance(q): mm outside it, negative inside, exact."""
    line: np.ndarray

    def __post_init__(self):
        a = self.line
        b = np.roll(a, -1, 0)
        t = (b - a) / np.linalg.norm(b - a, axis=1, keepdims=True)
        turn = np.sign((a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]).sum())
        n = np.stack([t[:, 1], -t[:, 0]], 1) * turn                   # each side's outward normal
        self.__dict__.update(t=t, n=n, long=np.linalg.norm(b - a, axis=1), tree=cKDTree(a), at_point=n + np.roll(n, 1, 0))

    def distance(self, q: np.ndarray) -> np.ndarray:
        _, i = self.tree.query(q)
        best, sign = np.full(len(q), np.inf), np.ones(len(q))
        for side in (i, i - 1):                                       # the two sides that meet at the nearest point
            r = q - self.line[side]
            along = (r * self.t[side]).sum(1)
            inside = (along > 0) & (along < self.long[side])
            d = np.where(inside, np.abs((r * self.n[side]).sum(1)), np.inf)
            closer = d < best
            best = np.where(closer, d, best)
            sign = np.where(closer, np.sign((r * self.n[side]).sum(1)), sign)
        r = q - self.line[i]
        point = np.linalg.norm(r, axis=1)
        closer = point < best
        return np.where(closer, point * np.sign((r * self.at_point[i]).sum(1)), best * sign)


def corner(a, b, r):
    """The distance to a rounded corner, a and b mm outside its two inner lines: a shade squarer than a circle, so that it
    runs into both flats without a jump in the shine."""
    out = (np.maximum(a, 0) ** SOFT + np.maximum(b, 0) ** SOFT) ** (1 / SOFT)
    return out + np.minimum(np.maximum(a, b), 0) - r


def rounded(side, height, low, high, r_low, r_high):
    """Distance to a plate from the distance to its outline and the height: its edges rounded by r_high and r_low."""
    mid = (low + high) / 2
    r = np.where(height > mid, r_high, r_low)
    a, b = side + r, np.abs(height - mid) - (high - low) / 2 + r
    return corner(a, b, r)


@dataclass(frozen=True)
class Slab:
    """A plate on a chart. `whole` = one turn when the chart closes on itself."""
    chart: object
    outline: Outline
    low: object                                 # height of its underside: mm, or a function of s
    high: float
    r_low: object                               # of its lower edge: mm, or a function of (s, v)
    r_high: object                              # rounding of the outer edge: mm, or a function of s
    turns: tuple = (0.0,)
    ends: tuple = ()                            # its free ends, each a stretch ((s, v), (s, v))

    def from_ends(self, p):
        q, far = self.chart.read(p)[:, :2], np.full(len(p), 9.0)
        for a, b in self.ends:
            for t in self.turns:
                w = q + [t, 0.0] - a
                k = np.clip(w @ (b - a) / ((b - a) @ (b - a)), 0, 1)
                far = np.minimum(far, np.linalg.norm(w - k[:, None] * (b - a), axis=1))
        return far

    def distance(self, p):
        q = self.chart.read(p)
        side = np.full(len(q), 9.0)
        for t in self.turns:
            uv = q[:, :2] + [t, 0.0]
            box = self.outline.line
            near = ((uv > box.min(0) - 1) & (uv < box.max(0) + 1)).all(1)
            if near.any():
                side[near] = np.minimum(side[near], self.outline.distance(uv[near]))
        return rounded(side, q[:, 2], self.low(q[:, :2]) if callable(self.low) else self.low, self.high,
                       self.r_low(q[:, :2]) if callable(self.r_low) else self.r_low,
                       self.r_high(q[:, 0]) if callable(self.r_high) else self.r_high)


@dataclass(frozen=True)
class Strap:
    """A flat wire with rounded edges along a line in space."""
    xyz: np.ndarray
    up: np.ndarray
    half: np.ndarray                            # half its width at every point
    thick: float
    edge: float

    def __post_init__(self):
        t = np.gradient(self.xyz, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        up = self.up - (self.up * t).sum(1, keepdims=True) * t
        up /= np.linalg.norm(up, axis=1, keepdims=True)
        self.__dict__.update(t=t, up=up, side=np.cross(up, t), tree=cKDTree(self.xyz))

    def distance(self, p):
        _, i = self.tree.query(p)
        r = p - self.xyz[i]
        along = (r * self.t[i]).sum(1)
        past = np.where(i == 0, -along, np.where(i == len(self.xyz) - 1, along, -9.0))      # mm beyond its end
        a = np.abs((r * self.side[i]).sum(1)) - self.half[i] + self.edge
        b = np.abs((r * self.up[i]).sum(1)) - self.thick / 2 + self.edge
        d = corner(a, b, self.edge)
        return np.where(past > 0, np.hypot(np.maximum(d, 0), past), d)


@dataclass(frozen=True)
class Strut:
    """A round bar through points, its radius running from one to the next."""
    xyz: np.ndarray
    r: np.ndarray

    def distance(self, p):
        best = np.full(len(p), 9.0)
        for a, b, ra, rb in zip(self.xyz, self.xyz[1:], self.r, self.r[1:]):
            t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            best = np.minimum(best, np.linalg.norm(p - a - t[:, None] * (b - a), axis=1) - ra - (rb - ra) * t)
        return best


@dataclass(frozen=True)
class Body:
    """All parts as one distance field with a small fillet at every joint: the `base` of wires.solid."""
    parts: tuple                                # the arms first, the ribbon second
    bounds: np.ndarray = field(default_factory=lambda: np.array([[-10.6, -5.2, -10.0], [10.6, 5.2, 11.0]]))

    def distance(self, p):
        q = np.asarray(p, float).reshape(-1, 3)
        total = np.full(len(q), 9.0)
        for part in self.parts:
            d = part.distance(q)
            if part is self.parts[0]:
                d = -wires.blend(-d, -(self.parts[1].above(q) - 1.6 * np.maximum(part.from_ends(q) - END_OVER, 0) ** 2), RISE_SOFT)
            total = wires.blend(total, d, FILLET)
        total = -wires.blend(-total, np.hypot(q[:, 0], q[:, 2]) - BORE / 2 - SPARE, 0.04)
        return total.reshape(p.shape[:-1])


def channels(arms: Slab) -> m3d.Manifold:
    """The lighter weight: a soft channel in each side of the band, on the finger, with a full wall on both sides of it. Cut exactly and in
    steps under 0.05 mm across: a grid draws its small hollow coarse."""
    shape, out = shapely.Polygon(arms.outline.line), []
    for a, b in ((POCKET_FROM, POCKET_END), (TURN - POCKET_END, TURN - POCKET_FROM)):
        ends = np.sin(np.linspace(-np.pi / 2, np.pi / 2, 41)[1:-1])
        s = np.r_[a + POCKET_ROUND * (1 + ends[:20]), np.arange(a + POCKET_ROUND + .05, b - POCKET_ROUND - .02, .1), b - POCKET_ROUND * (1 - ends[19:])]
        sides = []
        for x in s:
            for t in arms.turns:
                cut = shape.intersection(shapely.LineString([(x + t, -20), (x + t, 20)]))
                if cut.length > 0:
                    sides.append((cut.bounds[1] + POCKET_WALL, cut.bounds[3] - POCKET_WALL))
                    break
        low, high = np.array(sides).T
        full = np.sqrt(np.clip(1 - np.clip(1 - np.minimum(s - a, b - s) / POCKET_ROUND, 0, 1) ** 2, 0, 1))     # round at both ends
        turn = np.linspace(0, np.pi, 41)
        across, deep = -np.sign(np.cos(turn)) * np.abs(np.cos(turn)) ** (2 / 3), np.sin(turn) ** (2 / 3)         # steep sides, soft floor
        v = (low + high)[:, None] / 2 + (high - low)[:, None] / 2 * full[:, None] * across
        rows = []
        for h, y in ((-T + POCKET_DEEP * full[:, None] * deep, v), (np.full_like(v, -T - .3), v)):
            way = s[:, None] / HEAD.r + 0 * y
            rows.append(np.stack([(HEAD.r + h) * np.sin(way), y, (HEAD.r + h) * np.cos(way)], -1))
        out.append(closed_sheet(*rows))
    return out[0] + out[1]


def closed_sheet(top, bottom) -> m3d.Manifold:
    """The solid between two grids of points, (n, m, 3) each, that share their rows."""
    n, m = top.shape[:2]
    at = np.arange(n * m).reshape(n, m)
    a, b, c, d = at[:-1, :-1].ravel(), at[1:, :-1].ravel(), at[1:, 1:].ravel(), at[:-1, 1:].ravel()
    face = np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    rim = np.r_[at[0, :-1], at[:-1, -1], at[-1, :0:-1], at[:0:-1, 0]]
    after, k = np.roll(rim, -1), n * m
    f = np.vstack([face, face[:, ::-1] + k, np.stack([rim, after, rim + k], 1), np.stack([after, after + k, rim + k], 1)])
    v = np.asarray(np.vstack([top.reshape(-1, 3), bottom.reshape(-1, 3)]), np.float32)
    for g in (f, f[:, ::-1]):
        man = m3d.Manifold(m3d.Mesh(v, np.asarray(g, np.uint32)))
        if man.status() == m3d.Error.NoError and man.volume() > 0:
            return man
    raise ValueError(f'the channel is no solid: {man.status()} {man.volume()}')


# ---------------------------------------------------------------- the parts

def dense(points, sharp) -> np.ndarray:
    """A calm curve through the points, true corners only at `sharp`."""
    p, cuts = np.asarray(points, float), sorted(sharp)
    p = np.roll(p, -cuts[0], 0)
    cuts = [c - cuts[0] for c in cuts] + [len(p)]
    p = np.vstack([p, p[:1]])
    return np.vstack([calm(p[a:b + 1])[:-1] for a, b in zip(cuts[:-1], cuts[1:])])


def arm_edge(s):
    k = np.clip((np.abs((s + TURN / 2) % TURN - TURN / 2) - BACK_FROM[0]) / (BACK_FROM[1] - BACK_FROM[0]), 0, 1)
    return ARM_EDGE + (BACK_EDGE - ARM_EDGE) * k * k * (3 - 2 * k)


def band(cam) -> Slab:
    """Both arms are ONE outline, open at the head only: under the ribbon, along the lower edges, round the back, up the
    left arm to its peak, down the leg, and home."""
    low = outline_on(cam, HEAD, RIGHT_LOW_PX, T, ARM_EDGE, -1)
    up = outline_on(cam, HEAD, RIGHT_UP_PX, T, ARM_EDGE, 1)
    left_low = outline_on(cam, HEAD, LEFT_LOW_PX, T, ARM_EDGE, -1)
    k = LEFT_UP_PX.index(PEAK_PX)
    left_up = np.vstack([outline_on(cam, HEAD, LEFT_UP_PX[:k + 1], T, ARM_EDGE, -1)[:-1],
                         on_chart(cam, HEAD, [PEAK_PX], -T + 0.05), outline_on(cam, HEAD, LEFT_UP_PX[k:], T, ARM_EDGE, -1)[1:]])

    def edge(mid, side, first=False):
        s, v = np.array(mid).T
        return np.stack([s, v + side * BAND_W / 2 * np.hypot(1, np.gradient(v, s))], 1)
    turn = np.array([TURN, 0.0])
    back = np.array([[s, 0.0] for s in np.linspace(25.5, TURN - 25.5, 5)])
    half = np.array([0.0, BAND_W / 2])
    line = np.vstack([low, edge(RIGHT_MID[1:], -1), back - half, edge(LEFT_MID[:-1], -1) + turn, left_low + turn,
                      left_up + turn, edge(LEFT_MID[:-1], 1)[::-1] + turn, (back + half)[::-1],
                      edge(RIGHT_MID[1:], 1)[::-1], up[::-1]])
    first = len(low) + 2 * (len(RIGHT_MID) - 1) // 2 + len(back) + len(LEFT_MID) - 1 + len(left_low)
    sharp = (0, first - 1, first, first + k, len(line) - 1)
    whole = shapely.Polygon(dense(line, sharp))
    soft = whole.buffer(-CORNER, 64).buffer(CORNER, 64)               # the peak and the two ends under the ribbon: no corner stays
    soft = np.array(shapely.segmentize(soft.exterior, 0.02).coords)[:-1]
    peak = np.array(whole.exterior.coords)[np.argmax([y for _, y in whole.exterior.coords])]
    tip = soft[np.argmin(np.linalg.norm(soft - peak, axis=1))]
    ends = (line[0], line[-1]), (line[first - 1], line[first])      # the arms' two ends under the ribbon

    def near(q):                                                      # 1 at the peak's tip
        far = np.min([np.linalg.norm(q + [t, 0.0] - tip, axis=1) for t in (0.0, TURN)], axis=0)
        k = np.clip((ROLL_OVER[1] - far) / (ROLL_OVER[1] - ROLL_OVER[0]), 0, 1)
        return k * k * (3 - 2 * k)
    return Slab(HEAD, Outline(soft), -T + SPARE, 2 * SPARE,
                lambda q: FINGER_EDGE + (LOW_ROLL - FINGER_EDGE) * near(q), arm_edge, (0.0, TURN), ends)


def calm(points) -> np.ndarray:
    """An open run through read points as one calm curve, a point every 0.02 mm."""
    q = np.asarray(points, float)
    if len(q) > 2:
        weight = np.r_[50, np.ones(len(q) - 2), 50]
        tck, _ = splprep(q.T, s=len(q) * CALM ** 2, k=min(3, len(q) - 1), w=weight)
        q = np.stack(splev(np.linspace(0, 1, 60 * len(q)), tck), 1)
    way = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    t = np.linspace(0, way[-1], max(int(way[-1] / 0.02), 2) + 1)
    return np.stack([np.interp(t, way, q[:, k]) for k in range(2)], 1)


def widened(points, discs) -> np.ndarray:
    """A run of the outline (outside on its left) moved out, only where a disc (s, v, radius) would stand over it, in one
    long soft swell; a point every 0.1 mm."""
    line = calm(points)
    t = np.gradient(line, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    need = np.zeros(len(line))
    for s, v, size in discs:
        way = np.array([s, v]) - line
        reach = size ** 2 - (way * t).sum(1) ** 2
        need = np.maximum(need, np.where(reach > 0, (way * n).sum(1) + np.sqrt(np.maximum(reach, 0)), 0))
    need = np.where(need > 0.6, 0, need)                              # a disc on the far side of the ribbon
    k = int(CALMLY / 0.02)
    soft = gaussian_filter1d(maximum_filter1d(need, k, mode='nearest'), k / 3, mode='nearest')
    return (line + n * soft[:, None])[np.unique(np.r_[0:len(line):5, len(line) - 1])]


def seat_face(face: Arch) -> Arch:
    """The one surface all seats stand on, under the girdles' arch."""
    return Arch(face.line - seats.girdle_height(SEAT_STONE) * face.out)


@dataclass(frozen=True)
class Relief:
    """Heights over a chart on an even net: (height, slope) at (s, v)."""
    low: np.ndarray
    step: float
    high: np.ndarray

    def __call__(self, q):
        at = ((q - self.low) / self.step).T
        du, dv = np.gradient(self.high, self.step)
        return [map_coordinates(k, at, order=1, mode='nearest') for k in (self.high, np.hypot(du, dv))]


@dataclass(frozen=True)
class Carved:
    """A plate on a chart whose upper face is a relief."""
    chart: object
    outline: Outline
    low: object
    r_low: float
    face: Relief

    def above(self, p):
        """How far under its underside, carried on down beside it at the slope RISE: what the arms may not fill."""
        q = self.chart.read(p)
        box, out = self.outline.line, np.full(len(q), -9.0)
        near = ((q[:, :2] > box.min(0) - 2) & (q[:, :2] < box.max(0) + 2)).all(1) & (np.abs(q[:, 2]) < 2.5)
        uv = q[near, :2]
        out[near] = (self.low(uv) - q[near, 2] - RISE * np.maximum(self.outline.distance(uv) + RISE_IN, 0)) / np.hypot(1, RISE)
        return out

    def distance(self, p):
        q = self.chart.read(p)
        box, out = self.outline.line, np.full(len(q), 9.0)
        near = ((q[:, :2] > box.min(0) - 1) & (q[:, :2] < box.max(0) + 1)).all(1) & (np.abs(q[:, 2]) < 2.5)
        r, (uv, z) = self.r_low, (q[near, :2], q[near, 2])
        high, slope = self.face(uv)
        top = (z - high) / np.sqrt(1 + np.minimum(slope, 3) ** 2)
        out[near] = -wires.blend(-top, -corner(self.outline.distance(uv) + r, self.low(uv) - z + r, r), 0.06)
        return out


def ribbon_lines(cam, face: Arch):
    """Its two long edges on the seats' face, wide enough round every stone and bead."""
    rim = Arch(face.line + RIM * face.out)
    up, low = (outline_on(cam, rim, px, RIBBON_T, RIBBON_EDGE, 1) for px in (RIBBON_UP_PX, RIBBON_LOW_PX))
    girdles = stone_frames(face)
    beads = [(f, CAST_D / 2 + BEAD_LIP) for f in bead_frames(cam, face, girdles, True)]

    def wide(edge, beside):
        discs = [(f, d / 2 + b) for f, d, b in zip(girdles, STONE_D, beside)] + beads
        return widened(edge, [(*rim.read(f[:3, 3])[:2], size) for f, size in discs])
    up, low = wide(up, BESIDE[0]), wide(low, BESIDE[1])
    line = np.vstack([up, up[-1] + RIBBON_TAIL_RIGHT, low, low[-1] + RIBBON_TAIL_LEFT])
    line[:, 0] = seat_face(face).read(rim.place(line[:, 0], line[:, 1]))[:, 0]
    return dense(line, (len(up), len(up) + 1, len(line) - 5, len(line) - 4))


def border(line) -> Relief:
    """The ribbon's face before its stones are let in: one height, its outer edge rounded."""
    low, step, area = line.min(0) - 0.1, 0.01, shapely.Polygon(line)
    s, v = (np.arange(a, b, step) for a, b in zip(low, line.max(0) + 0.1))
    q = np.stack(np.meshgrid(s, v, indexing='ij'), -1).reshape(-1, 2)
    deep = shapely.distance(area.exterior, shapely.points(q)) * shapely.contains_xy(area, q[:, 0], q[:, 1])
    drop = np.maximum(RIM_ROUND - deep, 0)
    high = LIP - RIM_ROUND + np.sqrt(np.maximum(RIM_ROUND ** 2 - drop ** 2, 0))
    return Relief(low, step, gaussian_filter(high.reshape(len(s), len(v)), 1.0))


def hollow(cam, face: Arch, line, k: int) -> m3d.Manifold:
    """Stone k's way in, from the rim of the library's bearing cone (seat plane, z = 0): one cone to its girdle, then the scallop the
    setter cuts round it, a hollow that runs out flat and ends in a steep wall. Its outer line is ONE closed curve: it keeps the
    border's width, and swings in to the stone at every bead, so that a tongue of metal is left there."""
    d, on, girdles = STONE_D[k], seat_face(face), stone_frames(face)
    at = on.read(girdles[k][:3, 3])[:2]
    beads = np.array([on.read(f[:3, 3])[:2] for f in bead_frames(cam, face, girdles, True)])
    beads = beads[np.linalg.norm(beads - at, axis=1) < d / 2 + CAST_D / 2 + .05]
    t = np.linspace(0, 2 * np.pi, 360, endpoint=False)
    way = np.stack([np.cos(t), np.sin(t)], 1)
    room = shapely.distance(shapely.Polygon(line).exterior, shapely.points(at + d / 2 * way)) - BORDER
    turn = np.sort(np.arctan2(*(beads - at).T[::-1]) % (2 * np.pi))
    half = TONGUE / np.linalg.norm(beads - at, axis=1).mean()
    wide = np.zeros(360)
    for a, b in zip(turn, np.r_[turn[1:], turn[0] + 2 * np.pi]):
        u = (t - a) % (2 * np.pi)
        on_it, x = u < b - a, np.clip(2 * (u - half) / (b - a - 2 * half) - 1, -1, 1)
        if b - a > np.radians(75):                                     # above or below the stone: one arc, running out along the stone at both beads
            size = np.clip(room[on_it].min(), *SCALLOP)
            wide = np.where(on_it, size * (1 - x ** 4) ** 1.5, wide)
        else:                                                          # towards the next stone: nothing stands up between the two
            k = np.clip((1 - np.abs(x)) * (b - a - 2 * half) / 2 * d / 2 / TONGUE_SIDE, 0, 1)
            wide = np.where(on_it, SCALLOP[1] * k * k * (3 - 2 * k), wide)
    wide = gaussian_filter1d(wide, 3, mode='wrap')
    rim, middle = seats.RULES['cone_rim_ratio'] * d / 2, seats.girdle_level('round', d)
    u = np.sin(np.linspace(0, np.pi / 2, 14))
    low = np.array([[rim - 0.01 * (d / 2 + SEAT_ROOM - rim) / middle, -0.01]])
    top, turned = LIP - SCALLOP_EDGE * np.sin(np.radians(65)), np.radians(np.linspace(3, 65, 7))
    ring = [(np.full(360, low[0, 0]), low[0, 1])] + [(d / 2 + SEAT_ROOM + x * wide, middle + (top - middle) * (1 - np.sqrt(max(1 - x * x, 0)))) for x in u]
    ring += [(ring[-1][0] + SCALLOP_EDGE * (1 - np.cos(a)), top + SCALLOP_EDGE * np.sin(a)) for a in turned]
    ring.append((ring[-1][0] + .3, LIP + .3))
    ring.append((ring[-1][0], 1.2))
    p = np.vstack([np.column_stack([a[:, None] * way, np.full(360, z)]) for a, z in ring] + [[[0, 0, ring[0][1]], [0, 0, 1.2]]])
    n, i, j = len(ring), np.arange(360), (np.arange(360) + 1) % 360
    f = [np.column_stack([a * 360 + i, a * 360 + j, (a + 1) * 360 + j]) for a in range(n - 1)] + [np.column_stack([a * 360 + i, (a + 1) * 360 + j, (a + 1) * 360 + i]) for a in range(n - 1)]
    f += [np.column_stack([np.full(360, n * 360), j, i]), np.column_stack([np.full(360, n * 360 + 1), (n - 1) * 360 + i, (n - 1) * 360 + j])]
    frame = np.eye(4)
    frame[:3, :3] = np.stack([on.place(*(at + [1e-4, 0])) - on.place(*at), on.place(*(at + [0, 1e-4])) - on.place(*at), on.normal(*at) * 1e-4], 1) * 1e4
    frame[:3, :3] /= np.linalg.norm(frame[:3, :3], axis=0)
    frame[:3, 3] = on.place(*at)
    man = m3d.Manifold(m3d.Mesh(np.asarray(p, np.float32), np.asarray(np.vstack(f), np.uint32)))
    if man.status() != m3d.Error.NoError or man.volume() <= 0:
        raise ValueError(f'the hollow of stone {k} is no solid: {man.status()} {man.volume()}')
    return man.transform(frame[:3])


def ribbon(cam, face: Arch) -> Carved:
    line, on = ribbon_lines(cam, face), seat_face(face)
    top = RIM + seats.girdle_height(SEAT_STONE)

    def under(q):
        k = sum(np.clip((q[:, 0] - a) / (b - a), 0, 1) for a, b in LIMBS)
        low = top - (RIBBON_T + (LIMB_T - RIBBON_T) * k * k * (3 - 2 * k))
        at, n = on.place(q[:, 0], q[:, 1]), on.normal(q[:, 0], q[:, 1])
        b = at[:, 0] * n[:, 0] + at[:, 2] * n[:, 2]                     # the finger hole's height under it: it stays just clear of that, so
        c = at[:, 0] ** 2 + at[:, 2] ** 2 - (BORE / 2 + .02) ** 2       # that the hole's cut leaves no step across it
        return -wires.blend(-low, -(np.sqrt(np.maximum(b * b - c, 0)) - b), 0.2)
    return Carved(on, Outline(line), under, RIBBON_UNDER, border(line))


def brace(cam) -> Strut:
    px, r = np.array(BRACE)[:, :2], np.array(BRACE)[:, 2]
    return Strut(HEAD.place(*on_chart(cam, HEAD, px, BRACE_LIFT).T, BRACE_LIFT), r)


def loop(cam) -> Strap:
    """Its middle runs halfway between its two outlines; each is read at the height where that side is seen."""
    n = 1200
    share = np.linspace(0, 1, n)
    top = PchipInterpolator(*np.array(LOOP_TOP).T)(share)

    def even(px):
        tck, _ = splprep(np.array(px, float).T, s=len(px) * 0.5)
        q = np.stack(splev(np.linspace(0, 1, 4000), tck), 1)
        w = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        return np.stack([np.interp(share * w[-1], w, q[:, i]) for i in range(2)], 1)
    outer, inner = even(LOOP_OUT_PX), even(LOOP_IN_PX)
    pair = cKDTree(inner).query(outer)[1]                             # across, not share by share
    middle = (outer + inner[np.maximum.accumulate(pair)]) / 2
    at = on_chart(cam, HEAD, middle, top - LOOP_T / 2)          # the section is symmetric: halfway is its middle
    tck, _ = splprep(at.T, s=n * 0.012 ** 2)
    at = np.stack(splev(share, tck), 1)
    lift = top - LOOP_T / 2
    return Strap(HEAD.place(at[:, 0], at[:, 1], lift), HEAD.normal(at[:, 0], at[:, 1]), np.interp(share, *np.array(LOOP_W).T) / 2, LOOP_T, LOOP_EDGE)


# ---------------------------------------------------------------- the stones

def stone_frames(face: Arch) -> list[np.ndarray]:
    """Girdle frames on the arch where the photo has them; from the largest outwards a neighbour that would stand closer
    than STONE_GAP moves along the row."""
    at = [face.read(np.array(q[:3]))[:2] for q in STONES]
    big = int(np.argmax(STONE_D))
    for chain, back in ((range(big + 1, 6), -1), (range(big - 1, -1, -1), 1)):
        for i in chain:
            j, need = i + back, (STONE_D[i] + STONE_D[i + back]) / 2 + STONE_GAP + 0.004
            for _ in range(40):
                short = need - np.linalg.norm(face.place(*at[i]) - face.place(*at[j]))
                if short <= 1e-6:
                    break
                at[i] = at[i] + (at[i] - at[j]) / np.linalg.norm(at[i] - at[j]) * short
    return [seats.frame_at(face.place(s, v), face.normal(s, v)) for s, v in at]


def bead_frames(cam, face: Arch, girdles, cast: bool = False) -> list[np.ndarray]:
    """Two shared beads at each seam and one at each end, as the photo has them: girdle frames of their middles. cast: the pins
    they are made of, standing open."""
    at = [face.read(f[:3, 3])[:2] for f in girdles]
    size = CAST_D if cast else FOOT_D
    reach = [d / 2 + size / 2 - (OPEN_BITE if cast else BEAD_BITE) for d in STONE_D]
    out = []
    for i in range(5):
        along = at[i + 1] - at[i]
        gap = np.linalg.norm(along)
        along = along / gap
        x = (gap ** 2 + reach[i] ** 2 - reach[i + 1] ** 2) / (2 * gap)
        y = np.sqrt(reach[i] ** 2 - x ** 2)
        out += [at[i] + x * along + side * y * np.array([-along[1], along[0]]) for side in (-1, 1)]
    for i, px in zip((0, 5), END_BEADS_PX):
        away = on_chart(cam, face, [px], 0.25)[0] - at[i]
        a = np.arctan2(away[1], away[0]) + np.radians(END_TURN[i > 0])
        out.append(at[i] + (STONE_D[i] / 2 + size / 2 - (END_OPEN if cast else END_BITE)) * np.array([np.cos(a), np.sin(a)]))
    return [seats.frame_at(face.place(*q), face.normal(*q)) for q in out]


def pressed() -> np.ndarray:
    """Half the section of a bead after the beading tool, (radius, height over the seat)."""
    low, r, out = -seats.RULES['bead_embed'], BEAD_D / 2, FOOT_D / 2
    a = np.radians(np.linspace(28, 90, 24))
    grain = np.stack([r * np.cos(a), BEAD_HIGH - r + r * np.sin(a)], 1)
    t = np.linspace(0, 1, 12)[:, None]                                # from the foot's edge in, then up into the grain without a crease
    edge, turn = np.array([out, FOOT_HIGH]), np.array([grain[0, 0] + .012, grain[0, 1] - .025])
    skirt = (1 - t) ** 2 * edge + 2 * t * (1 - t) * turn + t ** 2 * grain[0]
    return np.vstack([[(0, low), (out, low)], skirt, grain[1:]])


def pin_foot(on: Arch, line, at) -> m3d.Manifold:
    """The slope from the border up to a cast pin that stands at `at` (s, v)."""
    t = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    way, r = np.stack([np.cos(t), np.sin(t)], 1), CAST_D / 2
    area, edge = shapely.Polygon(line), shapely.points(at + r * way)
    room = np.where(shapely.contains(area, edge), shapely.distance(area.exterior, edge), 0) - PIN_FOOT_IN
    leg = gaussian_filter1d(np.clip(room, .002, PIN_FOOT), 2, mode='wrap')[:, None]
    rings = [(.05 + 0 * leg, LIP - .04), (r + leg, LIP - .04), (r + leg, LIP), (r - .01 + 0 * leg, LIP + leg + .01), (.05 + 0 * leg, LIP + leg + .01)]
    q = [np.hstack([at + a * way, np.broadcast_to(h, (96, 1))]) for a, h in rings]
    p = np.vstack([on.place(*k.T) for k in q])
    i, j, n = np.arange(96), (np.arange(96) + 1) % 96, len(q)
    f = np.vstack([np.vstack([np.column_stack([a * 96 + i, a * 96 + j, b * 96 + j]), np.column_stack([a * 96 + i, b * 96 + j, b * 96 + i])])
                   for a, b in zip(range(n), np.r_[1:n, 0])])           # a ring: its own middle lies inside the pin
    for g in (f, f[:, ::-1]):
        man = m3d.Manifold(m3d.Mesh(np.asarray(p, np.float32), np.asarray(g, np.uint32)))
        if man.status() == m3d.Error.NoError and man.volume() > 0:
            return man
    raise ValueError(f'the foot of a pin is no solid: {man.status()}')


def settings(cam, face: Arch, cast: bool):
    """Seats and beads: pushed over the stones as in the photo, or standing up beside them, as it is cast."""
    on, sets, line, under = seat_face(face), [], ribbon_lines(cam, face), ribbon(cam, face).low
    girdles = stone_frames(face)

    def standing(f):
        s, v = on.read(f[:3, 3])[:2]
        return seats.frame_at(on.place(s, v), on.normal(s, v))
    for k, (d, f) in enumerate(zip(STONE_D, girdles)):
        s = seats.seat_only(d, standing(f), depth=2.0, hole_ratio=0.5)
        cone = seats.round_seat_cutter(d, 2.0, 0.5, clearance=0.0)          # the library's cone and hole, with its record
        s.cutters[:] = [seats.place(seats.cq_to_manifold(cone), standing(f)), hollow(cam, face, line, k)]
        q = on.read(standing(f)[:3, 3])[None, :2]
        rim = [(0, -.3), (.25 * d + HOLE_ROUND + .3, -.3), (.25 * d, HOLE_ROUND), (0, HOLE_ROUND)]
        s.cutters.append(seats.place(m3d.Manifold.revolve(m3d.CrossSection([rim]), 96).translate([0, 0, float(under(q)[0])]), standing(f)))
        sets.append(s)
    if cast:
        pin = seats.cq_to_manifold(seats.bead_pin(CAST_D, OPEN_HIGH), *seats.bead_tess(CAST_D))
    else:
        pin = m3d.Manifold.revolve(m3d.CrossSection([pressed().tolist()]), 96)
    beads = [seats.place(pin, standing(f)) for f in bead_frames(cam, face, girdles, cast)]
    if cast:                                                          # the way in for the stones, this wider than the girdle, is cut from the pins alone
        beads[-2:] = [b + pin_foot(on, line, on.read(f[:3, 3])[:2]) for b, f in zip(beads[-2:], bead_frames(cam, face, girdles, cast)[-2:])]
        ways = m3d.Manifold.batch_boolean([seats.place(m3d.Manifold.cylinder(2.0, d / 2 + DROP, circular_segments=128), seats.frame_at(
            standing(f)[:3, 3] + standing(f)[:3, 2] * seats.girdle_height(d), standing(f)[:3, 2])) for d, f in zip(STONE_D, girdles)], m3d.OpType.Add)
        beads = [b - ways for b in beads]
    sets[0].retainers += beads
    return sets


def shared(distance, p: np.ndarray) -> np.ndarray:
    """`distance` of many points, worked out by all cores."""
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        return np.concatenate(list(pool.map(distance, np.array_split(p, max(len(p) // 20000, 1)))))


def finger_hole() -> m3d.Manifold:
    """As wires.finger_hole, but 1440 facets: 360 of them show as stripes in polished gold."""
    return m3d.Manifold.cylinder(60, BORE / 2, BORE / 2, 1440, True).rotate((90, 0, 0))


def castings(cam, step: float = STEP, light: bool = False):
    face = arch()
    arms = band(cam)
    body = Body((arms, ribbon(cam, face), brace(cam), loop(cam), Strut(np.array(FOOT)[:, :3], np.array(FOOT)[:, 3])))
    metal = wires.solid(HEAD, [], body, step=step)
    metal = facets.even(metal, wires._Skin(partial(shared, body.distance), step), rounds=3)     # the grid's zigzag shows on polished gold
    plain, hole = facets.thin(metal, 0.0002), finger_hole()
    if light:
        hole += channels(arms)
    gems = []
    for d, seat, _ in (one.stones[0] for one in settings(cam, face, False)):
        low = seat[:3, 3] + seat[:3, 2] * seats.girdle_height(d, 'seat')
        gems.append(export.Stone('round', (d,), tuple(low + seat[:3, 2] * 0.015 * d), tuple(seat[:3, 2]), 'bead', tuple(seat[:3, 0])))

    def finished(cast):
        man = seats.apply_settings(plain, settings(cam, face, cast), max_faces=None) - hole
        return seats.manifold_to_trimesh(solids.only_body(man, 'rg158'))
    return finished(True), gems, finished(False)


SETTER = ('The twelve beads are NOT closed: they are cast as short open pins, 0.36 mm across, their tops 0.18 to 0.35 mm over the stones\' edges. Put '
          'each stone in, press its pins over its edge, then round each with a beading tool of 0.35 mm (no. 2 where no. 0 is 0.25). '
          'The bead it leaves is drawn 0.38 mm wide at its foot with a rounded top of 0.25. Cut the seat into a pin no deeper than '
          '0.1 mm. The pictures named "as set" show the ring after this work, those named "as cast" the file you get.',
          'Start with the 1.30 and the 1.20 stone: their pins stand lowest, about 0.2 mm over the stone.',
          'The two 0.90 stones at the ends are held by three beads each, open on one side (about 143 degrees between the pressed metal, 150 is '
          'the most we allow): set them by hand and check both under the loupe.',
          'The stones lean 14 to 34 degrees along the ribbon: turn the ring for each.')
LIGHTER = ('This lighter weight saves only about 0.015 g of gold, about 1 % of the standard weight: a shallow channel on the side of the finger, which '
           'nobody sees when it is worn. The shoulders, where a ring bends, keep their full thickness, and nothing else can go without being seen.',)


def order_and_count() -> tuple[checklist.Order, list]:
    return (checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg158'),
            [ReadStones('centre', 'round', 1, 1.3), ReadStones('accent', 'round', 5, 1.1)])     # counted on the photo


def build(photo, light: bool = False) -> Piece:
    """The exam's contract: the camera is fitted already (CAMERA), so `photo` only names what it came from."""
    own_photo(photo, '2600x2600')
    cam = cam_from_photo()
    metal, gems, closed = castings(cam, light=light)
    order, counted = order_and_count()
    return Piece(metal, gems, order, cam, counted, remarks=SETTER + (LIGHTER if light else ()), as_set=closed)


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    over = look.outline(photo, piece.camera, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones, remarks=piece.remarks,
                             as_set=piece.as_set)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(piece.shown().metal, look.gems(piece.stones), piece.camera, out / 'views', 'rose')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
