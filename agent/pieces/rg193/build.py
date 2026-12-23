"""rg193 from its one photo: seven stones on one scalloped wall, over a wavy pierced sheet with a pointed rim, thin band.

    python agent/pieces/rg193/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo (rg193.input.png of the known set) or is a named trade rule. The head is the same
after half a turn about its axis (rim and windows, checked on the photo), so one photo shows it from two sides: a rim or
window edge and its twin give the edge's place in space. That is how the sheet's waves were measured.
"""
from __future__ import annotations

import sys
from functools import cached_property
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy.interpolate import CubicSpline, RBFInterpolator, splev, splprep
from scipy.ndimage import distance_transform_edt, gaussian_filter1d, map_coordinates, spline_filter
from scipy.optimize import least_squares
from scipy.spatial import ConvexHull, cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, look, trace, wires
from bench.piece import Piece
from final_check import ReadStones

BORE = 17.35                                    # US 7: the order gave no size
# The camera: solved once on the band's outline together with the seven stones standing upright over the finger. Lean of
# the finger axis, its screen angle, turn on it (rad); lens distance (mm); px per mm; the finger axis' middle (px).
CAMERA = {'lean': 0.9518, 'angle': -0.6857, 'turn': 0.9619, 'dist': 83.93, 'scale': 91.139, 'middle': (1151.5, 1338.4)}

CENTRE_PX = (1145, 383)                         # photo px: the middle stone's centre,
PETAL_PX = [(1039, 337), (1206, 325), (1302, 400), (1246, 496), (1086, 508), (983, 432)]     # and the six round it
STONE = 1.6                                     # read 1.54 to 1.57; the calibrated melee size (seats.MELEE_MM)
PITCH = 1.65                                    # read 1.635; stone + the melee gap (seats.pave_pitch)
PETAL_TURN = 29.6                               # degrees: the first petal
PETAL_Z = 12.28                                 # the six outer girdles
LIFT, LIFT_READ = 0.25, 0.39                    # the middle stone above them: as built (NOTES 5) and as read
WALL_FOOT = 11.32                               # the seat wall's flat lower edge
GALLERY = 0.2                                   # the wall is this much wider than a stone
SCALLOP = 0.50                                  # radius that runs one scallop into the next
PRONG_D = 0.53                                  # read 0.42; seats' designer floor
PRONG_TIP = 0.6                                 # above the seat: read 0.45; seats' lowest
SEAT_CONE_DEG = 47.0                            # seats' low-RI angle: 50 matches the pavilion and leaves a metal sliver
AZURE = (0.6, 10.3)                             # mm across and floor z of the open back under each outer stone
CORE_R = 1.35                                   # the wall stands on the sheet with this core: hidden

BAND_HEAD, BAND_BACK, BAND_T = 1.03, 1.40, 1.02         # width at the head (photo 0.70) and back, thickness (photo 0.94)
BAND_ROUND = 0.46                               # corner radius over width: the outside is nearly half round
POST_R = 0.90                                   # the round post under the head
SHEET = 0.55                                    # the sheet's thickness: read 0.3 to 0.5, floor 0.5
SHEET_LEAST = 0.40                              # narrower scraps between a window and the rim go; corners are rounded to it
SHEET_EDGE = 0.12                               # its edges are rounded by this
WEB = 0.45                                      # least metal between two windows: read 0.35 and up, wire floor 0.25
CORNER = 0.18                                   # the windows' corner radius
RIM_W, RIM_H = 0.50, 0.66                       # the rim's section, leaning with the sheet: seen edge on in front (65 px),
RIM_FRONT_PX, RIM_BACK_PX = 32, 25              # from above at the back (49 px): half of each, px
RIM_REACH = 0.36                                # its outer edge from its middle, in plan
RIM_ENDS = (0.20, 0.02)                         # past the last readings: the blunt lower-right end, the end it passes
TUCK = 0.15                                     # the sheet rises this much at the rim, so that it does not hang below it
TIP_SOLID = 0.45                                # the sheet is whole this far in from each tip: a sliver would stand there
RIM_TRIM = 8                                    # readings left off the end that the other passes (the corner's own px)
UNDER_RIM = 0.25                                # a window's outer edge runs on this far, under the rim: no sheet beside it
RIM_SHAPE = 2.4                                 # 2 = ellipse, higher = squarer
FILLET = 0.12

# The head's outline on the photo, px. FRONT runs from the lower-right tip along the front and up the left side to the
# upper-left tip; BACK runs on over the top and down the right side. Half a turn carries one to the other.
FRONT = [(1470, 777), (1440, 765), (1400, 747), (1360, 733), (1335, 724), (1300, 716), (1280, 712), (1240, 709),
         (1200, 708), (1160, 709), (1100, 712), (1050, 716), (1000, 718), (950, 718), (900, 717), (860, 716), (820, 708),
         (800, 702), (780, 692), (760, 678), (745, 660), (735, 635), (731, 610), (733, 585), (738, 560), (748, 525),
         (760, 490), (773, 450), (785, 410), (795, 375), (802, 335), (807, 300), (808, 260), (807, 206)]
BACK = [(807, 206), (820, 200), (850, 187), (880, 177), (920, 167), (960, 160), (1000, 156), (1060, 154), (1100, 156),
        (1160, 161), (1200, 167), (1240, 175), (1280, 185), (1320, 199), (1360, 216), (1400, 237), (1440, 264),
        (1480, 300), (1500, 324), (1520, 356), (1535, 395), (1543, 440), (1548, 480), (1547, 520), (1543, 560),
        (1535, 590), (1527, 620), (1517, 655), (1508, 680), (1500, 705), (1497, 720)]

# Corners of windows seen twice, px: on one side of the head and on the other.
TWINS = [((790, 567), (1489, 472)), ((832, 545), (1457, 533)), ((788, 610), (1490, 393)), ((797, 505), (1485, 552)),
         ((850, 382), (1415, 640)), ((835, 345), (1452, 668)), ((912, 385), (1365, 612)), ((850, 605), (1432, 471)),
         ((885, 622), (1400, 469)), ((835, 612), (1440, 443)), ((808, 609), (1468, 428))]
UNDERSIDE = [(2.0, 3.2, 11.75), (1.0, 4.2, 11.8)]       # mm: the high side from the sheet's lower edge under the rim

# Six windows, px along their upper edges; the other six are these after half a turn. 'twin': read on the other side,
# where that part shows. The long window's notch (photo y 229) and tongue are opened to 0.4 mm under the cast rim. The 'under' window is hidden but for one corner: its other sides, in mm, are a decision.
WINDOWS = {
    'tip': [(845, 222), (838, 235), (836, 300), (832, 340), (845, 348), (880, 360), (900, 352), (930, 325), (960, 300),
            (969, 280), (965, 230), (958, 205), (945, 200), (900, 206), (865, 215)],
    'long': [(1002, 200), (1030, 191), (1080, 190), (1160, 196), (1230, 211), (1300, 232), (1325, 242), (1333, 258),
             (1322, 285), (1305, 300), (1285, 297), (1240, 277), (1200, 247), (1190, 247), (1174, 257), (1133, 298),
             (1085, 320), (1040, 302), (1020, 292), (1003, 280), (997, 240), (997, 210)],
    'round': [(1388, 277), (1376, 281), (1340, 318), (1334, 340), (1335, 365), (1350, 420), (1400, 444), (1440, 443),
              (1465, 430), (1488, 405), (1491, 393), (1480, 360), (1450, 318), (1410, 288)],
    'left': [(825, 392), (835, 384), (855, 385), (872, 397), (878, 415), (880, 488), (840, 500), (803, 512), (794, 505),
             (797, 480), (810, 430), (820, 400)],
    'east': [(1322, 595), (1365, 592), (1400, 578), (1445, 550), (1459, 533)],
}
TWIN_WINDOWS = {'east': [(838, 585), (860, 607), (920, 632), (950, 640), (1000, 630), (1022, 618)]}
UNDER = [(0.60, -2.95), (0.00, -3.05), (-0.55, -3.05), (-0.75, -2.50), (-0.60, -1.80), (0.30, -1.75), (0.75, -2.20)]
SLOT = ((1487, 466), (1498, 494), 0.40)         # px: its two ends' middles; mm: its width (photo 0.25, least opening 0.4)
# The rim stands over the outer side of the slot and of the 'left' windows: what is left clear was under 0.4 mm.
INWARD = {'slot': 0.24, 'left': 0.14}            # mm towards the middle: the slot moves, the windows grow
GRID, HALF = 0.02, 7.0                          # mm: step and half size of the plan the head is laid out on


# ------------------------------------------------------------------------------ reading the photo

def solved_camera(photo: Path) -> camera.Camera:
    """CAMERA as a camera. Raises when the stones it was solved on do not stand where the photo shows them."""
    c = CAMERA
    size = camera.photo_mask(photo).shape
    cam = camera.Camera(camera._rotation(c['lean'], c['angle'], c['turn']), c['dist'], c['scale'] * c['dist'],
                        *c['middle'], size[1], size[0])
    a = np.radians(PETAL_TURN + 60 * np.arange(6))
    stones = np.vstack([[0, 0, PETAL_Z + LIFT_READ],
                        np.stack([PITCH * np.cos(a), PITCH * np.sin(a), np.full(6, PETAL_Z)], 1)])
    miss = cKDTree(cam.project(stones)[0]).query(np.array([CENTRE_PX, *PETAL_PX], float))[0].max()
    if miss > 12:
        raise ValueError(f'the camera puts a stone {miss:.0f} px from its place: is this the photo of rg193?')
    return cam


def turned(p: np.ndarray) -> np.ndarray:
    """Half a turn about the head's axis (x = y = 0)."""
    return np.asarray(p) * ([-1, -1, 1] if np.shape(p)[-1] == 3 else [-1, -1])


def inset(outline: list, by_px: float, n: int = 300) -> np.ndarray:
    """A smooth line `by_px` inside a photo outline: the middle of the rim that draws it."""
    tck, _ = splprep(np.array(outline, float).T, s=30)
    t = np.linspace(0, 1, n)
    c, d = np.array(splev(t, tck)).T, np.array(splev(t, tck, der=1)).T
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return c + by_px * np.stack([-d[:, 1], d[:, 0]], 1)


def rim_line(cam: camera.Camera) -> np.ndarray:
    """The front half of the rim's middle line, mm: the heights at which its half turn falls on the back half."""
    front, back = inset(FRONT, RIM_FRONT_PX), inset(BACK, RIM_BACK_PX)
    o, d = cam.rays(front)
    along = np.gradient(back, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    tree, knots, t = cKDTree(back), np.linspace(0, 1, 12), np.linspace(0, 1, len(front))

    def place(z):
        return o + d * ((CubicSpline(knots, z)(t) - o[2]) / d[:, 2])[:, None]

    def miss(z):
        m = cam.project(turned(place(z)))[0]
        i = np.clip(tree.query(m)[1], 1, len(back) - 2)
        e = m - back[i]
        return np.r_[e[:, 1] * along[i, 0] - e[:, 0] * along[i, 1], 30 * np.diff(z, 2)]
    best = min((least_squares(miss, np.full(12, z0)) for z0 in (11.0, 12.0)), key=lambda r: r.cost)
    rms = float(np.sqrt(np.mean(best.fun[:len(front)] ** 2)))
    if rms > 2:
        raise ValueError(f'rim: its half turn misses the photo by {rms:.1f} px; a point of FRONT or BACK is misread')
    return place(best.x)


def twin_point(cam: camera.Camera, here, there) -> np.ndarray:
    """The place in mm seen at `here`, whose half turn is seen at `there`."""
    r = least_squares(lambda p: np.r_[cam.project(p)[0] - here, cam.project(turned(p))[0] - there], [0, 0, 11.4])
    if np.abs(r.fun).max() > 25:
        raise ValueError(f'{here} and {there} are not the same corner after half a turn')
    return r.x


class Sheet:
    """The sheet's upper face, z over (x, y): a smooth surface through the rim and the window corners seen twice."""

    def __init__(self, cam: camera.Camera, rim: np.ndarray):
        points = np.vstack([rim[::12], [twin_point(cam, *t) for t in TWINS], UNDERSIDE])
        points = np.vstack([points, turned(points)])
        fit = RBFInterpolator(points[:, :2], points[:, 2], smoothing=0.02, kernel='thin_plate_spline')
        g = np.arange(-HALF, HALF + 0.05, 0.1)
        self.z = fit(np.stack(np.meshgrid(g, g, indexing='ij'), -1).reshape(-1, 2)).reshape(len(g), len(g))
        self.slope = spline_filter(np.hypot(*np.gradient(self.z, 0.1)))
        self.z = spline_filter(self.z)

    def at(self, x, y, table=None) -> np.ndarray:
        q = [(np.asarray(x) + HALF) / 0.1, (np.asarray(y) + HALF) / 0.1]
        return map_coordinates(self.z if table is None else table, q, order=3, mode='nearest', prefilter=False)

    def under_pixels(self, cam: camera.Camera, pixels) -> np.ndarray:
        """Photo pixels → (x, y) where the line of sight meets the sheet."""
        o, d = cam.rays(np.array(pixels, float))
        p = o + d * ((11.4 - o[2]) / d[:, 2])[:, None]
        for _ in range(80):
            p = p + 0.6 * d * ((self.at(p[:, 0], p[:, 1]) - p[:, 2]) / d[:, 2])[:, None]
        return p[:, :2]


# ------------------------------------------------------------------------------ the pierced head, in plan

def polygon(points) -> m3d.CrossSection:
    return m3d.CrossSection([np.asarray(points, float)], m3d.FillRule.NonZero)


def both(cs: m3d.CrossSection) -> m3d.CrossSection:
    return cs + cs.rotate(180)


def offset(cs: m3d.CrossSection, by: float) -> m3d.CrossSection:
    return cs.offset(by, m3d.JoinType.Round, circular_segments=48)


def extended(line: np.ndarray, by: float = 0.9) -> np.ndarray:
    """The line run on straight past both ends."""
    a, b = line[0] - line[8], line[-1] - line[-9]
    return np.vstack([line[0] + by * a / np.linalg.norm(a), line, line[-1] + by * b / np.linalg.norm(b)])


def rim_outline(rim: np.ndarray) -> m3d.CrossSection:
    """The head's outer edge: both halves of the rim, half its width outwards, cut off where they cross (the two tips)."""
    half = extended(rim[:, :2])
    side = np.gradient(half, axis=0)
    side = np.stack([side[:, 1], -side[:, 0]], 1) / np.linalg.norm(side, axis=1, keepdims=True)
    if (side[len(side) // 2] @ half[len(half) // 2]) < 0:
        side = -side
    outer = half + side * RIM_REACH
    # each half bounds the head on its own side: closed far off on the other, the two overlap in the head
    far = -20 * outer[len(outer) // 2] / np.linalg.norm(outer[len(outer) // 2])
    one = polygon(np.vstack([outer, outer[-1] + far, outer[0] + far]))
    return one ^ one.rotate(180)


def windows(cam: camera.Camera, sheet: Sheet, rim: np.ndarray) -> m3d.CrossSection:
    """All windows as read, the slots at their least width, drawn back from each other until WEB of metal stands."""
    read = {n: sheet.under_pixels(cam, px) for n, px in WINDOWS.items()}
    for n, px in TWIN_WINDOWS.items():
        seen = np.vstack([read[n], turned(sheet.under_pixels(cam, px))])
        read[n] = seen[ConvexHull(seen).vertices]         # two part readings of one window, which is convex
    read = {n: under_the_rim(p, rim) for n, p in read.items()}
    a, b = (p - INWARD['slot'] * p / np.linalg.norm(p) for p in sheet.under_pixels(cam, SLOT[:2]))
    dot = m3d.CrossSection.circle(SLOT[2] / 2, 48)
    slot = both(m3d.CrossSection.batch_hull([dot.translate(tuple(a)), dot.translate(tuple(b))]))
    shapes = [s for one in map(polygon, read.values()) for s in (one, one.rotate(180))]
    solid_from = m3d.CrossSection.circle(np.linalg.norm(rim[0, :2]) - TIP_SOLID, 96)
    shapes = [s ^ solid_from for s in shapes]
    for _ in range(4):                                      # a side drawn back can leave the next corner too near
        shapes = [apart(s, shapes[:i] + shapes[i + 1:], slot.decompose()) for i, s in enumerate(shapes)]
    first = 2 * list(read).index('left')
    for i in (first, first + 1):
        middle = np.mean(np.vstack(shapes[i].to_polygons()), axis=0)
        grown = (shapes[i] + shapes[i].translate(tuple(-INWARD['left'] * middle / np.linalg.norm(middle)))).hull()
        shapes[i] = grown - offset(sum(shapes[:i] + shapes[i + 1:], slot), WEB)
    out = sum((offset(offset(s, -CORNER), CORNER) for s in shapes), m3d.CrossSection())        # rounds the corners
    under = both(polygon(UNDER)) - offset(out + slot, WEB)
    return out + slot + offset(offset(under, -CORNER), CORNER)

def apart(one: m3d.CrossSection, others: list, slots: list) -> m3d.CrossSection:
    """One window with WEB of metal to every other: two windows share what is missing, a slot gives nothing."""
    cut = one
    for other in others:
        cut = drawn_back(cut, one, other, 0.5)
    for piece in slots:
        cut = drawn_back(cut, one, piece, 1.0)
    return cut


def under_the_rim(points: np.ndarray, rim: np.ndarray) -> np.ndarray:
    """The points that lie beside the rim's inner edge, moved out under it."""
    line = np.vstack([rim[:, :2], turned(rim[:, :2])])
    far, i = cKDTree(line).query(points)
    way = (line[i] - points) / np.maximum(far, 1e-6)[:, None]
    return points + way * (UNDER_RIM * ((far > 0.02) & (far < 0.42)))[:, None]


def drawn_back(cut: m3d.CrossSection, one: m3d.CrossSection, other: m3d.CrossSection, share: float) -> m3d.CrossSection:
    """`cut` with a straight side where `one` comes nearer to `other` than WEB; it gives `share` of what is missing."""
    p, q = (np.vstack([np.linspace(u, v, 30) for c in s.to_polygons() for u, v in zip(c, np.roll(c, -1, 0))])
            for s in (one, other))
    far, i = cKDTree(q).query(p)
    k = far.argmin()
    if far[k] >= WEB:
        return cut
    # the web runs square to the mean direction of the near stretch, not to one corner of it
    near = far < far[k] + 0.12
    way = (p[near] - q[i[near]]).mean(0)
    way /= np.linalg.norm(way)
    face = p[k] + way * share * (WEB - far[k])
    along = np.array([-way[1], way[0]])
    block = [face - 1.3 * along, face + 1.3 * along, face + 1.3 * along - 1.2 * way, face - 1.3 * along - 1.2 * way]
    return cut - offset(polygon(block), 1e-4)


def distance_map(cs: m3d.CrossSection) -> np.ndarray:
    """mm from the outline over the plan's grid, negative inside."""
    from PIL import Image, ImageDraw
    n = round(2 * HALF / GRID) + 1
    k = 4
    im = Image.new('L', (n * k, n * k))
    d = ImageDraw.Draw(im)
    for c in sorted(cs.to_polygons(), key=lambda c: -abs(m3d.CrossSection([c], m3d.FillRule.NonZero).area())):
        turn = np.sum(c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1])
        d.polygon([tuple(q) for q in ((c + HALF) / GRID + 0.5) * k], fill=255 if turn > 0 else 0)
    inside = np.asarray(im) > 127
    dist = (distance_transform_edt(~inside) - distance_transform_edt(inside)) * GRID / k
    return dist.reshape(n, k, n, k).mean((1, 3)).T


def on_plan(table: np.ndarray, x, y) -> np.ndarray:
    return map_coordinates(table, [(x + HALF) / GRID, (y + HALF) / GRID], order=1, mode='nearest')


# ------------------------------------------------------------------------------ the metal as one filleted field

def rounded(a, b, c: float):
    """Distance to a slab-like solid from its distances across (a) and up (b), edges rounded by c."""
    a, b = a + c, b + c
    return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - c


class Metal:
    """Band, post, wavy pierced sheet, rim and core as one distance, for wires.solid (its `base`)."""

    def __init__(self, cam: camera.Camera):
        self.rim = rim_line(cam)
        self.sheet = Sheet(cam, self.rim)
        self.outline = rim_outline(self.rim)
        self.windows = windows(cam, self.sheet, self.rim)
        self.outer = distance_map(self.outline)
        inside = offset(self.outline, -RIM_REACH) ^ m3d.CrossSection.circle(np.linalg.norm(self.rim[0, :2]) - 0.15, 96)
        rim = self.outline - offset(self.outline, -RIM_REACH - RIM_W / 2)
        cut = inside - self.windows
        whole = offset(offset(cut + rim, -SHEET_LEAST / 2), SHEET_LEAST / 2)      # no scrap, no spike
        self.plate = distance_map(whole ^ cut)

    @cached_property
    def halves(self) -> list[np.ndarray]:
        """The rim's two halves: x, y, z, the way outwards (2), and how far the section leans with the sheet (rad)."""
        t = np.linspace(0, len(self.rim) - 1 - RIM_TRIM, 1500)
        one = np.stack([np.interp(t, np.arange(len(self.rim)), self.rim[:, k]) for k in range(3)], 1)
        out = np.gradient(one[:, :2], axis=0)
        out = gaussian_filter1d(np.stack([out[:, 1], -out[:, 0]], 1), 15, axis=0)
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        out *= np.sign((out * one[:, :2]).sum(1).mean())
        rise = (self.sheet.at(*one[:, :2].T) - self.sheet.at(*(one[:, :2] - 0.4 * out).T)) / 0.4
        lean = gaussian_filter1d(np.arctan(np.clip(rise, -0.8, 0.8)), 60)
        one = np.column_stack([one, out, lean])
        return [one, one * [-1, -1, 1, -1, -1, 1]]

    def tube(self, line: np.ndarray, x, y, z) -> np.ndarray:
        """Distance to one half of the rim, its ends cut blunt with rounded edges."""
        far, i = cKDTree(line[:, :2]).query(np.stack([x, y], -1), distance_upper_bound=1.2)
        near = np.isfinite(far)
        i, at = i[near], line[i[near]]
        u = np.stack([x[near], y[near]], -1) - at[:, :2]
        u, past = (u * at[:, 3:5]).sum(-1), np.abs(u[:, 0] * at[:, 4] - u[:, 1] * at[:, 3])
        dz, c, s = z[near] - at[:, 2], np.cos(at[:, 5]), np.sin(at[:, 5])
        across, over = np.abs(u * c + dz * s), np.abs(dz * c - u * s)
        g = ((across / (RIM_W / 2)) ** RIM_SHAPE + (over / (RIM_H / 2)) ** RIM_SHAPE) ** (1 / RIM_SHAPE)
        end = np.where(i < len(line) // 2, RIM_ENDS[0], RIM_ENDS[1])
        past = np.where((i == 0) | (i == len(line) - 1), past, -1.0)         # only the ends are cut
        out = np.full(x.shape, 9.0)
        out[near] = rounded((g - 1) * RIM_W / 2, past - end, 0.12)
        return out

    @property
    def bounds(self) -> np.ndarray:
        r = BORE / 2 + BAND_T + 0.2
        return np.array([[-r, -6.6, -r], [r, 6.6, self.rim[:, 2].max() + RIM_H]])

    def band(self, p) -> np.ndarray:
        rr, r_in = np.hypot(p[..., 0], p[..., 2]), BORE / 2
        f = (1 + p[..., 2] / np.maximum(rr, 1e-6)) / 2
        w = BAND_BACK * (1 - f) + BAND_HEAD * f
        half = (BAND_T + wires.BORE_SPARE) / 2
        c = BAND_ROUND * w
        a, b = np.abs(p[..., 1]) - w / 2, np.abs(rr - (r_in - wires.BORE_SPARE + half)) - half
        return rounded(a, b, c)

    def head(self, p) -> np.ndarray:
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        top = self.sheet.at(x, y) + TUCK * np.clip(1 + (on_plan(self.outer, x, y) + RIM_REACH) / 0.8, 0, 1)
        lean = np.sqrt(1 + self.sheet.at(x, y, self.sheet.slope) ** 2)
        up = np.abs(z - top + SHEET * lean / 2) / lean - SHEET / 2
        d = rounded(on_plan(self.plate, x, y), up, SHEET_EDGE)
        for line in self.halves:
            d = wires.blend(d, self.tube(line, x, y, z), FILLET)
        centre = np.hypot(x, y)
        post = np.maximum(centre - POST_R, np.maximum(BORE / 2 - 0.3 - z, z - (top - 0.2)))
        core = rounded(centre - CORE_R, np.maximum(top - 0.3 - z, z - WALL_FOOT - 0.2), 0.05)
        return wires.blend(wires.blend(d, post, FILLET), core, FILLET)

    def distance(self, p) -> np.ndarray:
        d = self.band(p)
        near = (p[..., 2] > BORE / 2 - 0.6) & (np.abs(p[..., 0]) < 5.6)
        if near.any():
            d[near] = wires.blend(d[near], self.head(p[near]), FILLET)
        return d


# ------------------------------------------------------------------------------ the seven stones

def stone_places() -> np.ndarray:
    """(x, y, girdle z) of the middle stone and the six round it."""
    a = np.radians(PETAL_TURN + 60 * np.arange(6))
    petals = np.stack([PITCH * np.cos(a), PITCH * np.sin(a), np.full(6, PETAL_Z)], 1)
    return np.vstack([[0, 0, PETAL_Z + LIFT], petals])


def notch_prongs(setting: seats.Setting, places: np.ndarray, seat_z: float) -> None:
    """The six prongs in the notches of the wall, each held by two petals: cluster_head leaves them out."""
    reach = STONE / 2 + PRONG_D / 2 - seats.RULES['prong_girdle_overlap'] * PRONG_D
    r = PITCH * np.sqrt(0.75) + np.sqrt(reach ** 2 - (PITCH / 2) ** 2)
    one = seats.cq_to_manifold(seats.prong(PRONG_D, PRONG_TIP, seat_z - WALL_FOOT + 0.1), *seats.bead_tess(PRONG_D))
    for a in np.radians(PETAL_TURN + 30 + 60 * np.arange(6)):
        setting.retainers.append(one.translate((r * np.cos(a), r * np.sin(a), seat_z)))


def setting_of(places: np.ndarray) -> tuple[seats.Setting, list[export.Stone]]:
    rise = seats.girdle_height(STONE, 'seat')
    seat_z = PETAL_Z - rise
    frames = [seats.frame_at((x, y, z - rise), (0.0, 0.0, 1.0)) for x, y, z in places]
    setting = seats.cluster_head([(STONE, f) for f in frames], cup_height=seat_z - WALL_FOOT, prong_d=PRONG_D,
                                 prong_height=PRONG_TIP, cone_half_angle_deg=SEAT_CONE_DEG)
    notch_prongs(setting, places, seat_z)
    half = seats.GEM['girdle'] * STONE / 2                       # export places a stone by its girdle's middle
    gems = [export.Stone('round', (STONE,), (float(x), float(y), float(z + half)), (0.0, 0.0, 1.0), 'prong')
            for x, y, z in places]
    return setting, gems


def seat_wall(places: np.ndarray) -> m3d.Manifold:
    """One scalloped wall round the six petals, flat below, with the middle stone's boss standing out of it."""
    rise = seats.girdle_height(STONE, 'seat')
    disc = m3d.CrossSection.circle((STONE + GALLERY) / 2, 96)
    plan = sum((disc.translate((float(x), float(y))) for x, y, _ in places[1:]), disc)
    plan = offset(offset(plan, SCALLOP), -SCALLOP)
    wall = m3d.Manifold.extrude(plan, PETAL_Z - rise - WALL_FOOT)
    boss = m3d.Manifold.extrude(disc, places[0, 2] - rise - WALL_FOOT)
    return (wall + boss).translate((0.0, 0.0, WALL_FOOT))


def casting(cam: camera.Camera, step: float = 0.04):
    """(the finished metal, its stones): one body, seats cut, the finger hole last."""
    body = wires.solid(trace.Flat(0.0), [], Metal(cam), fillet=FILLET, step=step)
    places = stone_places()
    setting, gems = setting_of(places)
    man = seats.trimesh_to_manifold(body).simplify(0.0004) + seat_wall(places)
    man = seats.apply_settings(man, [setting], max_faces=None)
    # the back is pierced under each outer stone, as a setter's work is; the middle one sits on the post
    across, floor = AZURE
    hole = m3d.Manifold.cylinder(WALL_FOOT + 0.2 - floor, across / 2, circular_segments=96)
    for x, y, _ in places[1:]:
        man -= hole.translate((float(x), float(y), floor))
    bodies = (man - wires.finger_hole(BORE)).decompose()
    if len(bodies) != 1:
        raise ValueError(f'{len(bodies)} separate bodies, volumes {[round(b.volume(), 2) for b in bodies]}')
    return wires.one_body(seats.manifold_to_trimesh(bodies[0])), gems


def build(photo: Path) -> Piece:
    """The ring from its photo alone. Writes nothing, renders nothing."""
    cam = solved_camera(photo)
    metal, gems = casting(cam)
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg193')
    counted = [ReadStones('centre', 'round', 1, STONE), ReadStones('accent', 'round', 6, STONE)]     # on the photo
    return Piece(metal, gems, order, cam, counted)


def drawn_over(photo: str, cam: camera.Camera, metal: Metal):
    """The rim's middle and every window as built, on the photo: the windows' upper edges must run on the photo's."""
    from PIL import ImageDraw
    im = trace._photo(photo)
    d = ImageDraw.Draw(im)
    for c in metal.windows.to_polygons():
        c = np.vstack([c, c[:1]])
        d.line([tuple(q) for q in cam.project(np.column_stack([c, metal.sheet.at(c[:, 0], c[:, 1])]))[0]],
               fill=(230, 0, 0), width=3)
    for line in (metal.rim, turned(metal.rim)):
        d.line([tuple(q) for q in cam.project(line)[0]], fill=(0, 160, 0), width=3)
    return im


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(Path(photo))
    drawn_over(photo, piece.camera, Metal(piece.camera)).save(out / 'windows.png')
    over = look.outline(photo, piece.camera, piece.metal)
    over['image'].save(out / 'outline.png')
    print('outline', over['overlap'], flush=True)
    views = look.render(piece.metal, look.gems(piece.stones), piece.camera, out / 'views', 'rose')
    look.sheet(photo, views).save(out / 'sheet.png')
    if '--look' in sys.argv:
        return 0
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones)
    print('castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'], '| grams', rep['grams'])
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
