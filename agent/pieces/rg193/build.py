"""rg193 from its one photo: seven stones on one scalloped cup, over a wavy openwork sheet with a round rim, thin band.

    python agent/pieces/rg193/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo (rg193.input.png of the known set) or is a named trade rule. The head is the same
after half a turn about its axis (rim and windows, checked on the photo), so one photo shows it from two sides: a rim or
window edge and its twin give the edge's place in space. That is how the sheet's waves were measured. With the waves known,
the photo is unrolled on to the sheet, and the windows are traced there, in mm, on a true top view.
"""
from __future__ import annotations

import sys
from functools import cached_property
from pathlib import Path

import manifold3d as m3d
import numpy as np
import shapely
from scipy.interpolate import CubicSpline, RBFInterpolator, UnivariateSpline, splev, splprep
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates, spline_filter
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, facets, look, trace, wires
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
LIFT, LIFT_READ = 0.25, 0.39                    # the middle stone above them: as built (NOTES) and as read
CLAW_HANGS = 0.12                               # so far below the cup two outer claws end, in the air (read 0.3)
CUP_FOOT = 11.21                                # the cup's flat lower edge
FOOT_PLANE = 0.025                              # its foot is planed so much over the open windows: one clean line, no toothed one
CUP_WALL = 0.08                                 # the cup stands this far out past a stone's girdle
CUP_IN, CUP_LIP = 0.12, 0.25                    # from this far under the girdles it draws in to its foot: 0.4 stays round the light
                                                # holes
CUP_FRONT = 0.09                                # so much less over the front window: the wall's foot stands 0.04 over the window's lip
FRONT_CLEAR = 0.0                               # the front window keeps so far off the outline of the cup, 0.03 off its foot
CUP_CLEAR = 0.15                                # over an open window nothing is left standing further out from the cup's wall
CUP_UNDER, CUP_EDGE = 0.045, 0.05               # its top lies so far under the girdles, its edge so round: neither a shelf shows round a
                                                # stone nor a dark slit under it
SCALLOP = 0.50                                  # radius that runs one scallop into the next
PRONG_D, PRONG_WAIST, PRONG_END = 0.57, 0.53, 0.51               # read 0.42 to 0.34; as cast, with 0.05 to polish off (NOTES)
PRONG_TIP = 0.44                                # above the seat plane: level with the stone's table (0.45); read 0.3 to 0.45
PRONG_DOME, PRONG_FLAT = 0.17, 2.2              # height of its end, a low soft dome, and how flat that is on top (2 is an ellipse)
HOLE_D = 0.72                                   # the light hole under each stone (0.45 x stone), the middle one's through the post
HUB_R = 0.98                                    # the round post, from the band up into the cup: read 0.90

BAND_HEAD, BAND_BACK, BAND_T = 0.80, 1.43, 1.00 # width at the head (read 0.61, floor 0.80), at the back (1.43, and what the rolls hide), thickness (0.88)
BAND_SWAY = 0.14                                # its middle runs this far off the finger's square plane, left and right
BAND_BEND = 0.20, -38, 18                       # and on the right, seen so on the photo, so far the other way: mm, degrees from the head, spread
# its section, from the lines of light on the photo: a flat outer face, a crisp edge, a straight flank down to the side, the side,
# a small roll in to the finger. The outer face is so wide near the head and from the side on; the flank ends so deep; both its
# edges are so round; the inner roll takes this share of the width and is so high
BAND_FACE, FLANK, FLANK_EDGE, BAND_IN, ROLL_IN = (0.45, 0.60), 0.28, 0.15, 0.15, 0.16
BAND_SOFT = 0.15                                # the post's edge towards the finger, rounded: it is felt
SHEET = 0.50                                    # the sheet's thickness: read 0.3 to 0.5, floor 0.5
SHEET_EDGE = 0.08                               # the bars are flat ribbons: their edges only broken
CORNER_ROUND = 0.075                            # the upper right one ends in a soft arch
CORNER, CORNER_SIDE = 0.055, 0.03               # (the small five-sided one's are crisper) mm along a window's outline over which its corners are evened out: about 0.15 round
CORNER_TIP = 0.12                               # the corner window's own corner in the tip: rounder than the edge it runs out on, or it puckers
CUT_DEEP = 0.55                                 # the windows are cut square to the sheet's face, upright from about this depth on
RIM_W, RIM_H = 0.46, 0.66                       # the rim's section, leaning with the sheet
RIM_DOME, RIM_EDGE = 0.08, 0.06                 # its outer face swells so much; its edges are broken so much
RIM_OUT = 0.03                                  # the rim's middle lies this far outside the read line
RIM_FRONT_PX, RIM_BACK_PX = 32, 25              # from the outline to its middle, seen edge on in front, from above at the back
TIP = (-0.33, -5.46, 11.54)                     # where the rim's two halves meet: the far corner and the near one, both seen
TIP_CORNER, TIP_UNDER, TIP_SOFT = 0.12, 0.80, 0.30               # the fold there: crisp on top, below it as round as the rim's end on the
                                                # photo; it changes from one to the other this far over and under the rim's middle
TIP_REACH, TIP_CAP, TIP_LEAST = 0.30, 0.42, 0.15  # the metal ends so far past TIP; over the cap its lower side rounds up, to this share
# the left point, TIP itself, is a crisp corner on the photo and stands off the half turn of the other: mm it is moved, all of it
# within the first of TIP_AREA and nothing past the second, along its longer arm so that no wall is lost, and down; the window
# beside it follows by the share TIP_WINDOW. Its outer face is flat, not domed, and its edge even, so far round it
TIP_LEFT, TIP_MOVE, TIP_AREA, TIP_WINDOW = (0.12, 0.20), (0.125, -0.035, -0.18), (0.35, 1.8), 0.4
TIP_FLAT, TIP_EDGE, TIP_CRISP = 0.0, 0.08, (0.4, 1.4)
TIP_UPRIGHT = 1.4                               # mm from a tip over which the rim's section stands up
TIP_FREE = 0.7                                  # readings this near a tip are the corner's own and are left out
RIM_IN = {'round': 0.26, 'side': 0.185, 'tip': 0.215, 'long': 0.27, None: 0.28}    # a window's wall, inside the rim's middle
SHEET_RIM = 0.415                               # upright, where it runs into the rim that carries it
BARS, BAR_SHEET = [(-1.05, -4.00), (-3.13, -1.83), (-2.70, -2.40), (-3.68, -1.22)], 0.085    # narrow bars, so much thicker from below: 0.45
SLIT_SHEET = 0.44                                # so much more under the blind slit
SPUR, SPUR_UP = (-2.60, -2.43), 0.18            # the long window's spur turns up at its point: with its 0.4 gap it shows as on the photo
ROLL, ROLL_REACH = 0.24, 1.05                   # the sheet ends this far over the rim's middle, climbing over this width,
LAND, LEVEL = 0.26, 0.75                        # and lies level along the rim: a window's edge there is square, not a knife
# the bar between the corner window and the small front one is one slanted facet, as on the photo: it starts in the small window's
# corner and falls towards the cluster from this one soft fold, mm in plan, read on the photo's upper left. So steep, at most so
# deep (that is over the window). It runs out between these x, where the stones hide it, and these y, in the open window.
# Its underside follows in a broad soft swell, so much of the depth, so wide
FOLD = [(-0.48, 2.00), (-0.48, 2.70), (-0.475, 3.07), (-0.39, 3.21), (-0.24, 3.35), (0.00, 3.46), (0.30, 3.56), (0.70, 3.66), (1.30, 3.74)]
FOLD_FALL, FOLD_DEEP, FOLD_ON, FOLD_UNDER, FOLD_SOFT = 0.70, 0.30, (0.20, 1.05), (3.00, 2.50), 0.03
SWELL, SWELL_WIDE = 1.5, 0.30
FILLET = 0.13
FOOT_FILLET = 0.20                              # where the cup's wall stands on the web
# the fine line between the rim's roll and the web: a step this deep, this far inside the rim's middle, that has run out this far on
LINE, LINE_AT, LINE_ON = 0.05, -0.03, 0.15
COVE = 0.18                                     # the hollow where the sheet runs up into the rim
# the lighter version, all of it hidden under the stones or at the finger: every light hole opens as a funnel,
# alike under all seven (a stone would else sit unlike the others), and the hole up the post is wider, 0.51 of wall
# round it. The band's sides and its inner roll come in by less than the 0.06 an eye tells apart (bench.shown_loss): it stays as thick, and as wide at the head
LIGHT_BACK, LIGHT_IN, LIGHT_ROLL, CORE, CORE_EDGE = 1.35, 0.19, 0.20, 0.47, 0.15
# (half its width, depth under the girdle): 0.45 of the cup's wall stays round it, and no edge moves further than the stones'
# clear facets hide (0.06). In the post it keeps the width it has at 0.63 down to WELL_LOW
FUNNEL, WELL_LOW = [(0.36, 0.93), (0.38, 0.86), (0.412, 0.73), (0.42, 0.63)], 1.80
STEP = 0.025                                    # at 0.035 the edges, 0.05 to 0.09 round, came out toothed
SKIN_OFF = 0.0002                                # thinning may move the skin this far: at 0.0004 a face turned 5.16 degrees, over the 5 allowed
POST = 'round post that carries the head on the band'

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

# Corners of windows seen twice, px: on one side of the head and on the other. Those next to the rim are left out: the sheet
# climbs there. The surface runs smoothly past them, within 0.07: held to each one it would show a dent at each.
TWINS = [((832, 545), (1457, 533)), ((850, 382), (1415, 640)), ((912, 385), (1365, 612)), ((850, 605), (1432, 471)),
         ((835, 612), (1440, 443)), ((808, 609), (1468, 428))]
UNDERSIDE = [(2.0, 3.2, 11.75), (1.0, 4.2, 11.8)]       # mm: the high side from the sheet's lower edge under the rim

# The windows, mm in plan: traced on the photo unrolled on to the built face, on its left and on its right; the two agree
# within 0.1. One of each pair, the other is half a turn away. Straight sides, real corners. Those at the rim end at its
# inner wall. 'long' reads 0.28 at its narrow end: held at the 0.4 a caster asks. 0.40 of web is left between neighbours. 'front' is the small one over the
# front rim, under the claw; its twin shows at the back left. The photo's lies 0.38 further out: 0.45 of bar is kept to 'tip'. Only
# 'east' runs on under the stones, as the photo's daylight does; there it takes in the whole light hole of its stone, so
# that no lip is left between the two. The other four outer stones have one round hole each, straight through.
AT_RIM = {
    'tip': [(-0.92, -4.40), (-0.54, -3.64), (-0.40, -3.56), (0.20, -3.47), (0.31, -3.55), (0.46, -4.15)],
    'long': [(-1.55, -4.00), (-1.36, -4.02), (-1.02, -3.52), (-1.02, -3.34), (-1.11, -3.16), (-1.41, -2.78), (-1.80, -2.56),
             (-2.64, -2.44), (-3.16, -1.63), (-3.26, -1.53), (-3.58, -1.52), (-3.67, -1.62), (-3.64, -1.72)],
    'round': [(-4.30, -0.90), (-3.80, -1.06), (-3.52, -1.09), (-3.17, -0.72), (-3.17, 0.00), (-3.30, 0.92), (-3.40, 1.00), (-4.30, 0.94)],
    'side': [(1.14, -3.86), (0.77, -3.61), (0.97, -2.74), (1.10, -2.625), (2.45, -2.375), (2.62, -2.50)]}
LONG_RIM = [(-3.51, -2.05), (-3.28, -2.43), (-2.99, -2.73), (-2.61, -3.11), (-2.21, -3.45), (-1.82, -3.79)]
INSIDE = {
    'east': [(2.15, 0.52), (2.66, 0.42), (2.73, 0.25), (2.875, -1.10), (2.39, -1.93), (1.50, -2.08), (1.20, -2.13), (0.69, -2.11),
             (0.79, -1.78), (0.98, -1.30), (1.02, -0.80), (1.12, -0.50), (1.45, -0.36), (1.72, -0.10), (1.98, 0.30)],
    'front': [(-0.24, 2.42), (0.00, 2.46), (0.28, 2.40), (0.44, 2.31), (0.56, 2.22), (1.04, 2.34), (0.87, 2.70),
              (0.58, 2.99), (-0.48, 3.105), (-0.46, 2.48)]}
SLIT = [(-3.36, 1.455), (-3.02, 1.94)]           # the small slit: its middle line, read 0.20 wide on both sides of the photo,
SLIT_WIDE, SLIT_DEEP = (0.24, 0.20), (0.32, 0.14)               # under the 0.4 a casting keeps open: so a clean blind one, 1.5 times as deep as wide
BLIND = ('The two smallest slits of the openwork are 0.2 mm wide on the photo; casting cannot keep that open, and cut through '
         f'they would leave a wall of only 0.25 mm. They are clean drops {SLIT_DEEP[0]} mm deep, their floor sloped and round.')
WALL = 0.35                                     # declared to the checks: nothing of the cup's wall is thinner, both weights measured
SEAT_SAYS = ('For the caster, to agree before casting: under the stones the cup is thinner than the general 0.5 mm. It is about '
             '0.41 mm round the light holes and 0.35 to 0.37 mm at the lips beside the outer seats, where the stone and its claws '
             'back it; the last 0.1 mm of a lip tapers to its edge. Most of the cup\'s wall is 0.40 to 0.50 mm: a service that asks for '
             '0.5 mm may refuse it.')
POST_SAYS = ('For the caster: where the hole up the post opens at the finger its wall narrows to 0.37 mm in the last 0.2 mm, and is 0.51 mm '
             'above that.')
SETTER_SAYS = ('For the setter: notch the twelve outer claws once, no deeper than 0.17 mm. After setting slim them to 0.47 mm, not under. '
               'The six round the middle stone stay as they are: one light notch for each stone, no second cut. The core '
               'left at the slimmest is about 0.30 mm in these six and 0.25 mm in the six between two outer stones.')
POLISH_SAYS = ('For the polisher: polish the openwork by hand. Where the wall is under 0.4 mm, beside the two slits and on the cup, '
               'take no more than about 0.05 mm.')
CLEAN_SAYS = ('For the customer too: the hole under the middle stone, open at the finger, collects soap and dust. Clean it now and then with '
              'warm water and a soft brush.')
BAND_SAYS = (f'The band is {BAND_T:.2f} mm thick, {BAND_HEAD:.2f} mm wide at the head and {BAND_BACK:.2f} mm at the back. On the '
             'photo it reads about 0.9 thick and 0.6 wide at the head: made a little stronger, for a ring worn every day.')
GRID, FACE, HALF = 0.0125, 0.05, 7.0            # mm: the plan's step for outlines, for heights, and its half size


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
        points = np.vstack([rim, [twin_point(cam, *t) for t in TWINS], UNDERSIDE])
        points = np.vstack([points, turned(points)])
        fit = RBFInterpolator(points[:, :2], points[:, 2], smoothing=0.5, kernel='cubic')
        g = np.arange(-HALF, HALF + 0.05, 0.1)
        self.z = fit(np.stack(np.meshgrid(g, g, indexing='ij'), -1).reshape(-1, 2)).reshape(len(g), len(g))
        self.z = spline_filter(self.z)

    def at(self, x, y) -> np.ndarray:
        q = [(np.asarray(x) + HALF) / 0.1, (np.asarray(y) + HALF) / 0.1]
        return map_coordinates(self.z, q, order=3, mode='nearest', prefilter=False)

    def under_pixels(self, cam: camera.Camera, pixels) -> np.ndarray:
        """Photo pixels → (x, y) where the line of sight meets the sheet."""
        o, d = cam.rays(np.array(pixels, float))
        p = o + d * ((11.4 - o[2]) / d[:, 2])[:, None]
        for _ in range(80):
            p = p + 0.6 * d * ((self.at(p[:, 0], p[:, 1]) - p[:, 2]) / d[:, 2])[:, None]
        return p[:, :2]


# ------------------------------------------------------------------------------ the openwork, in plan

def biggest(shape) -> Polygon:
    return max(shape.geoms, key=lambda g: g.area) if hasattr(shape, 'geoms') else shape


def rounded_corners(points, soft: float = CORNER) -> Polygon:
    """The closed outline with every corner evened out over `soft`: one smooth curve, so that the wall has no facets."""
    edge = Polygon(points).exterior
    c = np.array([edge.interpolate(t).coords[0] for t in np.linspace(0, edge.length, int(edge.length / 0.01), endpoint=False)])
    return biggest(Polygon(gaussian_filter1d(c, soft / 0.01, axis=0, mode='wrap')).buffer(0))


def half_turn(shape):
    return shapely.affinity.rotate(shape, 180, origin=(0, 0))


def rim_halves(rim: np.ndarray) -> list[np.ndarray]:
    """Both halves of the rim's middle line (x, y, z) in mm. They meet at the same height at the two tips (TIP)."""
    out = np.gradient(rim[:, :2], axis=0)
    out = np.stack([out[:, 1], -out[:, 0]], 1) / np.linalg.norm(out, axis=1, keepdims=True)
    out *= np.sign((out * rim[:, :2]).sum(1).mean())
    line = rim + np.column_stack([RIM_OUT * out, np.zeros(len(rim))])
    tip = np.array(TIP)
    free = np.minimum(np.linalg.norm(line[:, :2] - tip[:2], axis=1), np.linalg.norm(line[:, :2] + tip[:2], axis=1)) > TIP_FREE
    line = np.vstack([turned(tip), line[free], tip])
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    weight = np.r_[50, np.ones(free.sum()), 50]
    t = np.linspace(0, along[-1], 2000)
    one = np.stack([UnivariateSpline(along, line[:, k], weight, s=len(line) * 0.01 ** 2)(t) for k in range(3)], 1)
    return [one, turned(one)]


def windows(rim_area: Polygon) -> dict[str, Polygon]:
    """Every window by name, the half turned ones with a prime. The rim's inner wall bounds those that reach it."""
    found = {}
    for name, points in AT_RIM.items():
        first, last = np.array(points[0]), np.array(points[-1])
        free = rim_area.buffer(-RIM_IN.get(name, RIM_IN[None]), quad_segs=48)
        beyond = LONG_RIM if name == 'long' else [last * 1.25, (first + last) / 2 * 1.5, first * 1.25]
        found[name] = rounded_corners(biggest(Polygon([*points, *beyond]).intersection(free)).exterior.coords,
                                      {'side': CORNER_SIDE, 'round': CORNER_ROUND}.get(name, CORNER))
    soft = found['tip'].buffer(-CORNER_TIP, quad_segs=64).buffer(CORNER_TIP, quad_segs=64)
    at = Point(found['tip'].exterior.coords[int(np.argmin(np.array(found['tip'].exterior.coords)[:, 1]))]).buffer(0.35)
    found['tip'] = rounded_corners(biggest(found['tip'].difference(at).union(soft.intersection(at)).buffer(1e-5)).exterior.coords, 0.02)
    for name, points in INSIDE.items():
        shape = Polygon(points)
        if name == 'front':                                     # clear of the wall's foot: wall and web meet in one fillet
            shape = biggest(shape.difference(cup_plan(stone_places()).buffer(FRONT_CLEAR)))
        found[name] = rounded_corners(shape.exterior.coords, {'front': CORNER_SIDE}.get(name, CORNER))
    return found | {name + "'": half_turn(shape) for name, shape in found.items()}


def distance_map(shape) -> np.ndarray:
    """mm from the outline over the plan's grid, negative inside: measured to the line itself, so the walls stay smooth."""
    g = np.arange(-HALF, HALF + GRID / 2, GRID)
    x, y = (a.ravel() for a in np.meshgrid(g, g, indexing='ij'))
    edge = shapely.segmentize(shapely.boundary(shape), 0.004)
    # to the line between the points, not to the nearest of them: that is 0.002 off on the wall itself, a ripple in the polish
    d = np.full(len(x), np.inf)
    for ring in getattr(edge, 'geoms', [edge]):
        c = shapely.get_coordinates(ring)[:-1]
        i = cKDTree(c).query(np.stack([x, y], 1), workers=-1)[1]
        for a, b in ((c[i], np.roll(c, -1, 0)[i]), (c[i - 1], c[i])):
            way, here = b - a, np.stack([x, y], 1) - a
            t = np.clip((here * way).sum(1) / (way * way).sum(1), 0, 1)
            d = np.minimum(d, np.linalg.norm(here - t[:, None] * way, axis=1))
    shapely.prepare(shape)
    return spline_filter(np.where(shapely.contains_xy(shape, x, y), -d, d).reshape(len(g), len(g)))


def smooth(t) -> np.ndarray:
    """0 to 1 with level ends."""
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def on_plan(table: np.ndarray, x, y, grid: float = GRID) -> np.ndarray:
    return map_coordinates(table, [(x + HALF) / grid, (y + HALF) / grid], order=3, mode='nearest', prefilter=False)


def fold(x, y) -> np.ndarray:
    """How far the face falls beside FOLD, on the cluster's side of it: one plane slope from one smooth line, with no second crease."""
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(FOLD, axis=0), axis=1))]
    line = CubicSpline(t, FOLD)(np.linspace(0, t[-1], 2000))
    line = LineString(gaussian_filter1d(line, 30, axis=0, mode='nearest'))
    area = Polygon([*line.coords, (1.3, 2.0)])                  # below it and to its right
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    near, fall = (x > -0.6) & (x < 1.3) & (y > 2.0) & (y < 3.8), np.zeros(x.shape)
    at = shapely.points(x[near], y[near])
    shapely.prepare(area)
    far = shapely.distance(at, line) * shapely.contains(area, at)
    fall[near] = (FOLD_DEEP * np.tanh((FOLD_FALL * far / FOLD_DEEP) ** 3) ** (1 / 3)
                  * (1 - smooth((x[near] - FOLD_ON[0]) / (FOLD_ON[1] - FOLD_ON[0])))
                  * (1 - smooth((y[near] - FOLD_UNDER[0]) / (FOLD_UNDER[1] - FOLD_UNDER[0]))))
    return fall


def slit_plan() -> Polygon:
    return shapely.union_all([Point(p).buffer(w / 2, quad_segs=32) for p, w in zip(SLIT, SLIT_WIDE)]).convex_hull


def cup_plan(places: np.ndarray) -> Polygon:
    """The scalloped outline round the six outer stones."""
    discs = shapely.union_all([Point(x, y).buffer(STONE / 2 + CUP_WALL, quad_segs=64) for x, y, _ in places])
    return biggest(discs.buffer(SCALLOP, quad_segs=64).buffer(-SCALLOP, quad_segs=64))


# ------------------------------------------------------------------------------ the metal as one filleted field

def rounded(a, b, c: float):
    """Distance to a slab-like solid from its distances across (a) and up (b), edges rounded by c."""
    a, b = a + c, b + c
    return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - c


def rolled(a, b, wide, high):
    """`rounded` with an ellipse for its edge: it takes `wide` of the way across and `high` of the way up."""
    p, q = np.maximum(a / wide + 1, 0), np.maximum(b / high + 1, 0)
    far = np.maximum(np.hypot(p, q), 1e-9)
    edge = (far - 1) * far / np.maximum(np.hypot(p / wide, q / high), 1e-9)
    return np.where((p > 0) & (q > 0), edge, np.maximum(a, b))


def bevelled(a, b, wide, high, c: float):
    """Distance to a solid from its distances across (a) and up (b), its edge cut off straight, `wide` across and `high` down, and
    both edges that leaves rounded by c."""
    a, b = a + c, b + c
    long = np.hypot(wide, high)
    # the same section, c smaller all round: where its flank meets the top and the side
    first, last = c * (long - high) / wide - wide, c * (long - wide) / high - high      # (first, 0) and (0, last)
    flank = ((a - first) * high + b * wide) / long
    length = np.hypot(first, last)
    t = np.clip(((a - first) * -first + b * last) / length ** 2, 0, 1)
    off = np.hypot(a - first * (1 - t), b - last * t)
    off = np.minimum(off, np.hypot(np.maximum(a - first, 0), b))
    off = np.minimum(off, np.hypot(a, np.maximum(b - last, 0)))
    within = np.maximum(np.maximum(a, b), flank)
    return np.where(within > 0, off, within) - c


class Metal:
    """Band, post, wavy openwork, rim and cup as one distance, for wires.solid (its `base`)."""

    def __init__(self, cam: camera.Camera, light: bool = False):
        self.back, self.inner = (LIGHT_BACK, (LIGHT_IN, LIGHT_ROLL)) if light else (BAND_BACK, (BAND_IN, ROLL_IN))
        self.halves = rim_halves(rim_line(cam))
        self.sheet = Sheet(cam, self.halves[0][::83])
        self.outline = Polygon(np.vstack([h[:, :2] for h in self.halves])).buffer(0)
        self.windows = windows(self.outline)
        self.plate = distance_map(self.outline)
        self.top, self.lean, self.roll, self.swell, self.rise_x, self.rise_y = self.upper_face()
        self.open = distance_map(shapely.union_all(list(self.windows.values())))
        self.front = distance_map(shapely.union_all([self.windows['front'], self.windows["front'"]]))
        self.slits = distance_map(shapely.union_all([slit_plan(), half_turn(slit_plan())]))
        self.cup = distance_map(cup_plan(stone_places()))

    def upper_face(self) -> tuple:
        """Tables over FACE: the sheet's upper face as built, its slope as a length factor, how near the rim it is (0..1),
        what the fold leaves over or short of its thickness, and the way a window's wall runs sideways per mm of depth (x, y)."""
        g = np.arange(-HALF, HALF + FACE / 2, FACE)
        x, y = np.meshgrid(g, g, indexing='ij')
        line = np.vstack(self.halves)
        rim = line[cKDTree(line[:, :2]).query(np.stack([x, y], -1))[1], 2]
        roll = gaussian_filter(smooth((on_plan(self.plate, x, y) + ROLL_REACH) / (ROLL_REACH - LAND)), 1)
        z = self.sheet.at(x, y)
        for sx, sy in (SPUR, (-SPUR[0], -SPUR[1])):
            z = z + SPUR_UP * np.exp(-((x - sx) ** 2 + (y - sy) ** 2) / (2 * 0.5 ** 2))
        z = gaussian_filter(z + roll * (LEVEL * (rim - z) + ROLL), 3.5)
        steep = 1 + np.sum(np.square(np.gradient(z, FACE)), 0)
        # the way a cut square to the face runs sideways per mm of height; taken on the broad form, so that a wall stays plain
        broad = np.gradient(gaussian_filter(z, 6), FACE)
        tip = np.minimum(np.hypot(x - TIP[0], y - TIP[1]), np.hypot(x + TIP[0], y + TIP[1]))
        rise = [t / (1 + broad[0] ** 2 + broad[1] ** 2) * smooth(tip / TIP_UPRIGHT - 0.3) for t in broad]
        # the fold is finer than this table: it and the face that carries it go on the plan's own grid
        g = np.arange(-HALF, HALF + GRID / 2, GRID)
        x, y = np.meshgrid(g, g, indexing='ij')
        fall = gaussian_filter(sum(fold(s * x, s * y) for s in (1, -1)), FOLD_SOFT / GRID)
        swell = SWELL * gaussian_filter(fall, SWELL_WIDE / GRID) - fall
        face = on_plan(spline_filter(z), x, y, FACE) - fall
        return tuple(spline_filter(t) for t in (face, np.sqrt(steep), roll, swell, *rise))

    @cached_property
    def tubes(self) -> list[np.ndarray]:
        """The rim's two halves: x, y, z, the way outwards (2), how far the section leans with the sheet (rad),
        how its height rises outwards near a tip, and what keeps it as thick there."""
        one = self.halves[0]
        out = np.gradient(one[:, :2], axis=0)
        out = np.stack([out[:, 1], -out[:, 0]], 1) / np.linalg.norm(out, axis=1, keepdims=True)
        out *= np.sign((out * one[:, :2]).sum(1).mean())
        rise = (self.sheet.at(*one[:, :2].T) - self.sheet.at(*(one[:, :2] - 0.4 * out).T)) / 0.4
        lean = gaussian_filter1d(np.arctan(np.clip(rise, -0.8, 0.8)), 67, mode='nearest')
        # upright at the two tips, so that both halves meet there in one height and one section
        ends = np.minimum(np.linalg.norm(one[:, :2] - TIP[:2], axis=1), np.linalg.norm(one[:, :2] + TIP[:2], axis=1))
        lean = lean * smooth(ends / TIP_UPRIGHT)
        # one plane through both halves' slopes at a tip: they climb through it, so without it one half stands proud of the other
        first, last = one[1] - one[0], one[-1] - one[-2]
        plane = np.linalg.solve([last[:2], -first[:2]], [last[2], first[2]])       # the other half leaves TIP as this one starts
        away = [np.linalg.norm(one[:, :2] - end[:2], axis=1) for end in (one[0], one[-1])]
        tilt = sum(sign * (out @ plane) * (1 - smooth(a / TIP_UPRIGHT)) for sign, a in zip((-1, 1), away))
        full = np.prod([1 / np.sqrt(1 + (plane @ plane) * (1 - smooth(a / TIP_UPRIGHT)) ** 2) for a in away], axis=0)
        one = np.column_stack([one, out, lean, tilt, full])
        return [one, one * [-1, -1, 1, -1, -1, 1, 1, 1]]

    def beside(self, line: np.ndarray, x, y, z) -> tuple:
        """How far a point lies outside one half's middle line, and over it, in the plane of its leaning section."""
        far, i = cKDTree(line[:, :2]).query(np.stack([x, y], -1), distance_upper_bound=0.8)
        near = np.isfinite(far)
        i, here = i[near], np.stack([x[near], y[near]], -1)
        # the foot of the perpendicular on the line, not the nearest of its points nor one step from it: on a bend that jumps
        # from point to point, which shows as flecks and ragged edges in the polish
        ways, along = np.gradient(line[:, :2], axis=0), i.astype(float)
        for _ in range(5):
            k = np.clip(along, 0, len(line) - 1.0)
            low = np.minimum(k.astype(int), len(line) - 2)
            at, way = (t[low] + (k - low)[:, None] * (t[low + 1] - t[low]) for t in (line, ways))
            along = k + ((here - at[:, :2]) * way).sum(-1) / (way * way).sum(-1)
        # past its end a half runs on straight: the two are cut on one another, a mitre
        u = ((here - at[:, :2]) * at[:, 3:5]).sum(-1)
        on = (along - k) * np.gradient(line[:, 2])[i]
        dz, c, s = z[near] - at[:, 2] - on - u * at[:, 6], np.cos(at[:, 5]), np.sin(at[:, 5])
        across, over = np.full(x.shape, -9.0), np.zeros(x.shape)
        across[near], over[near] = u * c + dz * s, (dz * c - u * s) * at[:, 7]
        return across, over

    def rim(self, x, y, z) -> np.ndarray:
        """Distance to the rim, one closed line with a clean mitre at each of its two tips."""
        (a, over_a), (b, over_b) = (self.beside(line, x, y, z) for line in self.tubes)
        share = smooth((a - b) / 0.5 + 0.5)
        over = share * over_a + (1 - share) * over_b
        # the fold is crisp above and dies away into the round end below
        left_one = smooth(0.5 - y)                                   # 0 on the right half of the ring's length, 1 on the left
        top, under = (r + (q - r) * left_one for r, q in zip((TIP_CORNER, TIP_UNDER), TIP_LEFT))
        across = np.abs(wires.blend(-a, -b, top + (under - top) * smooth((TIP_SOFT - over) / (2 * TIP_SOFT))))
        # the points end in a round cap from below, crisp from above
        at_left = 1 - smooth((np.hypot(x - TIP[0], y - TIP[1]) - TIP_CRISP[0]) / (TIP_CRISP[1] - TIP_CRISP[0]))
        across = across + (RIM_DOME + (TIP_FLAT - RIM_DOME) * at_left) * np.minimum(over / (RIM_H / 2), 1.5) ** 2      # flat faces, the outer one a little domed
        reach = np.hypot(*TIP[:2]) + TIP_REACH
        left = np.clip((reach - np.abs(x * TIP[0] + y * TIP[1]) / np.hypot(*TIP[:2])) / TIP_CAP, 0, 1)
        over = np.where(over < 0, -over / np.maximum(np.sqrt(1 - (1 - left) ** 2), TIP_LEAST), over)
        # flat faces and an edge line all along, as the photo's light shows
        return rounded(across - RIM_W / 2, over - RIM_H / 2, RIM_EDGE + (TIP_EDGE - RIM_EDGE) * at_left)

    @property
    def bounds(self) -> np.ndarray:
        r = BORE / 2 + BAND_T + 0.2
        return np.array([[-r, -6.8, -r], [r, 6.8, 13.2]])

    def band(self, p) -> np.ndarray:
        rr, r_in = np.hypot(p[..., 0], p[..., 2]), BORE / 2
        f = (1 + p[..., 2] / np.maximum(rr, 1e-6)) / 2
        w = BAND_HEAD + (self.back - BAND_HEAD) * (1 - f) ** 1.2
        far, at, spread = BAND_BEND
        bend = far * np.exp(-((np.degrees(np.arctan2(p[..., 0], p[..., 2])) - at) / spread) ** 2 / 2)
        side = np.abs(p[..., 1] - BAND_SWAY * p[..., 0] / np.maximum(rr, 1e-6) - bend) - w / 2
        out, into = rr - r_in - BAND_T, r_in - rr
        face = BAND_FACE[0] + (BAND_FACE[1] - BAND_FACE[0]) * smooth((1 - f) / 0.35)
        outer = bevelled(side, out, (w - face) / 2, FLANK, FLANK_EDGE)
        return np.maximum(outer, rolled(side, into, self.inner[0] * w, self.inner[1]))

    def head(self, p) -> np.ndarray:
        near = 1 - smooth((np.linalg.norm(p - TIP, axis=-1) - TIP_AREA[0]) / (TIP_AREA[1] - TIP_AREA[0]))
        x, y = p[..., 0] - near * TIP_MOVE[0], p[..., 1] - near * TIP_MOVE[1]
        z = p[..., 2] - near * TIP_MOVE[2] * smooth((p[..., 2] - TIP[2]) / 1.0 + 0.5)      # its lower side stays, and the window
        lean, roll = on_plan(self.lean, x, y, FACE), on_plan(self.roll, x, y, FACE)
        plate, cup = on_plan(self.plate, x, y), on_plan(self.cup, x, y)
        low = PETAL_Z - CUP_LIP
        away = smooth(cup / 0.3)                                     # under the cup the windows are cut upright
        in_front = on_plan(self.front, x, y)
        cup = cup + (CUP_IN - CUP_FRONT * (1 - smooth(in_front / 0.4))) * smooth((low - z) / (low - CUP_FOOT))
        # one skin: the sheet climbs to the rim, then the windows are cut through sheet and rim together
        slit = on_plan(self.slits, x, y)
        thick = SHEET + (SHEET_RIM - SHEET) * roll + SLIT_SHEET * (1 - smooth(slit / 0.9))      # it swells softly from below
        for bx, by in BARS:
            thick = thick + BAR_SHEET * sum(np.exp(-((x - s * bx) ** 2 + (y - s * by) ** 2) / (2 * 0.35 ** 2)) for s in (1, -1))
        thick = thick + on_plan(self.swell, x, y) / lean
        top = on_plan(self.top, x, y)
        mid = top - thick * lean / 2
        d = rounded(plate, np.abs(z - mid) / lean - thick / 2, 0.18)         # its round end lies inside the rim
        d = wires.blend(d, self.rim(x, y, z), COVE)
        inside = LINE_AT - plate
        d = d + LINE * smooth(inside / 0.10 + 0.5) * np.exp(-np.maximum(inside, 0) / LINE_ON) * smooth((z - mid) / 0.1)
        # the cup's wall runs down into the web in one piece; over an open window it ends level, at its foot
        d = wires.blend(d, rounded(cup, np.maximum(mid - z, z - PETAL_Z + CUP_UNDER), CUP_EDGE),
                        0.04 + (FOOT_FILLET - 0.04) * smooth(in_front / 0.5))
        deep = CUT_DEEP * np.tanh((top - z) / CUT_DEEP) * away
        cut = [q - deep * on_plan(rise, x, y, FACE) for q, rise in
               ((p[..., 0] - TIP_WINDOW * near * TIP_MOVE[0], self.rise_x), (p[..., 1] - TIP_WINDOW * near * TIP_MOVE[1], self.rise_y))]
        clear = CUP_CLEAR * smooth(in_front / 0.3) - cup
        d = rounded(-np.maximum(on_plan(self.open, *cut), np.minimum(z - CUP_FOOT, clear)), d, SHEET_EDGE)
        centre = np.hypot(x, y)
        post = np.maximum(rounded(centre - HUB_R, BORE / 2 - np.hypot(x, z), BAND_SOFT), z - CUP_FOOT - 0.15)
        return wires.blend(d, post, FILLET)

    def distance(self, p) -> np.ndarray:
        d = self.band(p)
        near = (p[..., 2] > BORE / 2 - 0.6) & (np.abs(p[..., 0]) < 5.6)
        if near.any():
            d[near] = wires.blend(d[near], self.head(p[near]), FILLET)
        # the finger hole belongs to the form: cut afterwards, its shallow edge against the soft roll would be ragged
        return np.maximum(d, BORE / 2 - np.hypot(p[..., 0], p[..., 2]))


# ------------------------------------------------------------------------------ the seven stones

def stone_places() -> np.ndarray:
    """(x, y, girdle z) of the middle stone and the six round it."""
    a = np.radians(PETAL_TURN + 60 * np.arange(6))
    petals = np.stack([PITCH * np.cos(a), PITCH * np.sin(a), np.full(6, PETAL_Z)], 1)
    return np.vstack([[0, 0, PETAL_Z + LIFT], petals])


def turned_body(profile) -> m3d.Manifold:
    """A closed (r, z) profile turned round z."""
    return m3d.Manifold.revolve(m3d.CrossSection([np.asarray(profile, float)]), 96)


def claw(tip: float, foot: float, heel: float = 0.08, draws_in: bool = False) -> m3d.Manifold:
    """One claw round z: thinner towards its end, the end softly domed, the foot rounded off. One that `draws_in` narrows down
    to its foot as the cup's wall does behind it, so that it dies into the wall."""
    r0, r1 = PRONG_D / 2, PRONG_END / 2
    a = np.linspace(0, np.pi / 2, 25)
    n = 2 / PRONG_FLAT
    dome = np.stack([r1 * np.cos(a).clip(0) ** n, tip - PRONG_DOME + PRONG_DOME * np.sin(a) ** n], 1)
    round_foot = np.stack([r0 - heel + heel * np.sin(a), foot + heel - heel * np.cos(a)], 1)
    if draws_in:
        z = np.linspace(foot, PETAL_Z - CUP_LIP, 25)
        round_foot = np.stack([np.maximum(r0 - (CUP_IN + 0.08) * smooth((z[-1] - z) / (z[-1] - CUP_FOOT)), 0.02), z], 1)
    # half way up to the dome's foot, never over it: the outline would fold back and leave a paper-thin skin round the claw
    waist = [PRONG_WAIST / 2, (round_foot[-1, 1] + tip - PRONG_DOME) / 2]
    return turned_body(np.vstack([[0, foot], round_foot, waist, dome]))


def claw_places(places: np.ndarray) -> list[tuple]:
    """(x, y, girdle z it reaches over) of the 18: six between the middle and two outer stones, six in the notches, six out."""
    reach = STONE / 2 + PRONG_END / 2 - seats.RULES['prong_girdle_overlap'] * PRONG_END
    notch = PITCH * np.sqrt(0.75) + np.sqrt(reach ** 2 - (PITCH / 2) ** 2)
    out = []
    for k in range(6):
        a, b = np.radians(PETAL_TURN + 60 * k), np.radians(PETAL_TURN + 30 + 60 * k)
        for r, t, z in ((PITCH / np.sqrt(3), b, places[0, 2]), (notch, b, PETAL_Z), (PITCH + reach, a, PETAL_Z)):
            out.append((r * np.cos(t), r * np.sin(t), z))
    return out


def at_finger(r: float) -> list:
    """The outline of a hole of radius r from the finger up, z = 0 at the middle girdle, its edge there rounded. It meets the
    finger's side 9 degrees short of level: a clean line, not a feathered one."""
    low, lean = BORE / 2 - PETAL_Z - LIFT, 0.15
    a = np.linspace(lean, np.pi / 2, 13)
    edge = np.stack([r + CORE_EDGE * (1 - np.sin(a)), low + CORE_EDGE * (1 - np.cos(a))], 1)
    return [(0, low - 0.1), (edge[0, 0] + (edge[0, 1] - low + 0.1) / np.tan(lean), low - 0.1), *edge]


def on_finger(hole: m3d.Manifold) -> m3d.Manifold:
    """A cutter's lower end laid on the round of the finger hole: cut level, its rounded edge ended in a sharp step at both sides."""
    low = BORE / 2 - PETAL_Z - LIFT

    def lay(p):
        drop = np.sqrt((BORE / 2) ** 2 - p[:, 0] ** 2) - BORE / 2
        return np.column_stack([p[:, :2], p[:, 2] + drop * (1 - smooth((p[:, 2] - low - CORE_EDGE) / 0.6))])
    return hole.warp_batch(lay)


def funnel(middle: bool) -> m3d.Manifold:
    """What the lighter ring leaves out under one stone, z = 0 at the girdle: from the seat's cone down, no undercut."""
    slope, r = np.tan(np.radians(90 - seats.GEM['pavilion_deg'])), FUNNEL[-1][0]
    top = (r - seats.RULES['cone_rim_ratio'] * STONE / 2) / slope
    steps = [(q, -low) for q, low in FUNNEL]
    side = [(0, -FUNNEL[0][1]), *steps]
    if middle:                                                  # wider down the post
        side = [*at_finger(CORE), (CORE, -WELL_LOW), (FUNNEL[-1][0], 0.1 - WELL_LOW), steps[-1]]
    hole = turned_body([*side, (r, top), (0, top)])
    return on_finger(hole) if middle else hole


def slit(metal: Metal, shape: Polygon) -> m3d.Manifold:
    """What a blind slit takes out: a drop cut into the finished face. Its floor climbs from the wide end to the slim one and is
    round across, so that no dirt or polish sits in a corner."""
    rings = m3d.CrossSection([np.array(shapely.segmentize(shapely.geometry.polygon.orient(shape), 0.05).exterior.coords)[:-1]])
    ends = np.array(SLIT) * np.sign(np.dot(shape.centroid.coords[0], SLIT[0]))
    way = ends[1] - ends[0]

    def on_face(p):
        along = np.clip((p[:, :2] - ends[0]) @ way / (way @ way), 0, 1)
        middle, t = ends[0] + along[:, None] * way, np.clip(-p[:, 2], 0, 1)
        flat = middle + (p[:, :2] - middle) * np.sqrt(1 - 0.8 * t ** 2)[:, None]
        up = np.maximum(p[:, 2], 0) - t * (SLIT_DEEP[0] + (SLIT_DEEP[1] - SLIT_DEEP[0]) * along)
        return np.column_stack([flat, on_plan(metal.top, *flat.T) + up])
    return m3d.Manifold.extrude(rings, 1.5, 24).translate((0, 0, -1)).refine_to_length(0.06).warp_batch(on_face)


def seat(bottom: float) -> m3d.Manifold:
    """What a stone's seat takes out, z = 0 at the girdle: a cone at the pavilion's own angle, and the light hole."""
    r, h, slope = STONE / 2, HOLE_D / 2, np.tan(np.radians(90 - seats.GEM['pavilion_deg']))
    rim, rise = seats.RULES['cone_rim_ratio'] * r, seats.girdle_height(STONE, 'seat')
    top = rim + rise * slope                                     # the stone rests on the cone
    cutter = turned_body([(0, -bottom), (h, -bottom), (h, (h - rim) / slope - rise), (top, 0), (top, 1.2), (0, 1.2)])
    # recorded as the shop's round seat, whose plane lies `rise` lower: bench.gem_fit holds the metal against it
    return seats.tag_seat(cutter.translate((0, 0, rise)), 'round', 'round', STONE, STONE).translate((0, 0, -rise))


def elements(man: m3d.Manifold) -> tuple:
    """(name in reading.yaml, its own metal) in the finished casting."""
    def part(shape, low, high):
        rings = m3d.CrossSection([np.array(shape.exterior.coords)[:-1]])
        return m3d.Manifold.extrude(rings, high - low).translate((0, 0, low))
    top = BORE / 2 + BAND_T
    cup, post = part(cup_plan(stone_places()).buffer(PRONG_D), CUP_FOOT, 14), part(Point(0, 0).buffer(HUB_R - 0.08), top, CUP_FOOT)
    band = m3d.Manifold.cylinder(4, top, circular_segments=256, center=True).rotate((90, 0, 0))
    return tuple((name, seats.manifold_to_trimesh(max((man ^ body).decompose(), key=lambda b: b.volume()))) for name, body in (
        ('head.flower_cluster', cup), ('openwork.pierced_sheet', part(Point(0, 0).buffer(7), top, 14) - cup - post),
        (POST, post), ('shank.tapered', band)))


def casting(cam: camera.Camera, light: bool = False):
    """(the finished metal, its stones, its elements): one body, its seats cut."""
    metal = Metal(cam, light)
    body = wires.solid(trace.Flat(0.0), [], metal, fillet=FILLET, step=STEP)
    body = facets.even(body, wires._Skin(metal.distance, STEP))
    man = facets.thin(body, SKIN_OFF)
    places = stone_places()
    # the cup's top: level under the six girdles, one step higher round the middle stone
    high = PETAL_Z + LIFT - CUP_UNDER
    a, wide = np.linspace(0, np.pi / 2, 9), STONE / 2 + CUP_WALL - CUP_EDGE
    edge = np.stack([wide + CUP_EDGE * np.cos(a), high - CUP_EDGE + CUP_EDGE * np.sin(a)], 1)
    man += turned_body([(0, CUP_FOOT + 0.3), (wide + CUP_EDGE, CUP_FOOT + 0.3), *edge, (0, high)])
    under = cup_plan(places).buffer(CUP_CLEAR)
    for name in ('east', "east'", 'front', "front'"):
        flat = biggest(metal.windows[name].buffer(-0.02).intersection(under))
        ring = m3d.CrossSection([np.array(shapely.geometry.polygon.orient(flat).exterior.coords)[:-1]])
        man -= m3d.Manifold.extrude(ring, 0.1 + FOOT_PLANE).translate((0, 0, CUP_FOOT - 0.1))
    claws = []
    rise = seats.girdle_height(STONE, 'seat')
    for x, y, z in claw_places(places):
        out = np.hypot(x, y)
        inside = False
        foot, heel = CUP_FOOT - 0.05 if out > 1.5 else CUP_FOOT + 0.1, 0.08
        over = on_plan(metal.open, np.array([x]), np.array([y]))[0]
        if out > PITCH + 0.5 and (over < -0.24 or on_plan(metal.front, np.array([x]), np.array([y]))[0] < 0.1):    # over an open window: it ends in the air, as on the photo
            foot, heel = CUP_FOOT - CLAW_HANGS, 0.16
            if on_plan(metal.front, np.array([x]), np.array([y]))[0] < 0.1:      # a narrow one: more room to its outer lip
                foot, heel = CUP_FOOT - 0.10, 0.20
        elif 1.5 < out < PITCH + 0.5:                            # in a notch: it dies into the cup's wall, no stub below it
            foot, inside = CUP_FOOT + 0.20, True
        elif out > PITCH + 0.5:                                  # the other outermost stand in the web, not a hair above it
            foot = min(foot, float(on_plan(metal.top, np.array([x]), np.array([y]))[0]) - 0.25)
        claws.append(claw(z - rise + PRONG_TIP, foot, heel, inside).translate((x, y, 0)))
    cuts = [slit(metal, slit_plan()), slit(metal, half_turn(slit_plan()))]
    cuts += [seat(3.0).translate(tuple(p)) for p in places]
    out = turned_body([*at_finger(HOLE_D / 2), (HOLE_D / 2, -1.0), (0, -1.0)])                 # out at the finger
    cuts.append(on_finger(out).translate(tuple(places[0])))
    man = m3d.Manifold.batch_boolean([man, *cuts], m3d.OpType.Subtract)
    man = m3d.Manifold.batch_boolean([man, *claws], m3d.OpType.Add)
    if light:
        man -= m3d.Manifold.batch_boolean([funnel(i == 0).translate(tuple(p)) for i, p in enumerate(places)],
                                          m3d.OpType.Add)
    bodies = man.decompose()
    if len(bodies) != 1:
        raise ValueError(f'{len(bodies)} separate bodies, volumes {[round(b.volume(), 2) for b in bodies]}')
    half = seats.GEM['girdle'] * STONE / 2                       # export places a stone by its girdle's middle
    gems = [export.Stone('round', (STONE,), (float(x), float(y), float(z + half)), (0.0, 0.0, 1.0), 'prong')
            for x, y, z in places]
    return wires.one_body(seats.manifold_to_trimesh(bodies[0])), gems, elements(bodies[0])


def build(photo: Path, light: bool = False) -> Piece:
    """The ring from its photo alone. Writes nothing, renders nothing."""
    cam = solved_camera(photo)
    metal, gems, own = casting(cam, light)
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg193', wall_mm=WALL)
    remarks = (SEAT_SAYS, SETTER_SAYS, POLISH_SAYS, CLEAN_SAYS, BLIND, BAND_SAYS)
    if light:
        remarks += (POST_SAYS,)
        # the customer reads what the lighter ring saves, in plain figures
        whole = casting(cam)[0].volume
        saved = (whole - metal.volume) * export.DENSITY[order.metal] / 1000
        remarks += (f'This lighter ring saves {saved:.2f} g of gold, {100 * (1 - metal.volume / whole):.1f} percent. It is '
                    'taken out under the seven stones and by a wider hole up the post, and the band is '
                    f'{LIGHT_BACK:.2f} mm wide at the back, not {BAND_BACK:.2f}. It is as thick as the other.',)
    counted = [ReadStones('centre', 'round', 1, STONE), ReadStones('accent', 'round', 6, STONE)]     # on the photo
    return Piece(metal, gems, order, cam, counted, built=tuple((name, 1) for name, _ in own), element_metal=own,
                 remarks=remarks)


def drawn_over(photo: str, cam: camera.Camera, metal: Metal):
    """The rim's middle and every window as built, on the photo: the windows' upper edges must run on the photo's."""
    from PIL import ImageDraw
    im = trace._photo(photo)
    d = ImageDraw.Draw(im)
    for shape in metal.windows.values():
        c = np.array(shape.exterior.coords)
        d.line([tuple(q) for q in cam.project(np.column_stack([c, metal.sheet.at(c[:, 0], c[:, 1])]))[0]],
               fill=(230, 0, 0), width=3)
    for line in metal.halves:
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
