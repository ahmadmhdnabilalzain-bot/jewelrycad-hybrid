"""rg173 from its one photo: a bypass ring, one arm ending in a small tube-set stone, the other in a round cup that
carries seven bead-set stones (1 + 6); a broad saddle ties the two heads (US 7).

    python agent/pieces/rg173/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo (rg173.input.png of the known set) or is a named trade rule; none comes from a file of
the piece. `build(photo)` is the contract of engine/bench/piece.py. `px` constants are photo pixels, all others mm. x to the photo's right, Y along the finger, Z out of the head.
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import shapely
from PIL import Image
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import final_check
import seats
from bench import camera, checklist, coil, look, solids, trace, wires
from bench.part_library import scallop
from bench.piece import Piece

BORE = 17.35                                    # US 7: the order gave no size
R_IN = BORE / 2

# The camera and the band's run were solved together: arms, cup and tube laid over the photo's outline until its 1200
# sample points lay within 2 px (outline overlap 0.984). bench.camera.fit_ring cannot do it: it expects one flat circle.
LENS_MM = 120.0                                 # lens to finger axis: best of 60, 100, 120, 180 and 400
FOCAL_PX, MIDDLE_PX = 11789.1, (1105.7, 1023.4)
TILT_DEG = 21.56                                # the lens looks this far down the finger from the head's axis
PHOTO_PX = (2209, 2209)
OUTLINE_FIT = 0.984                             # that solution's overlap with the photo
MIN_OUTLINE = 0.93                              # below this the photo is not this piece (or the build is wrong)

# The arms' middle along the finger, mm, at each angle round it (0 = cup, + = photo's right): the same solution.
LEFT_ARM = {-180: 0.0, -100: 0.0, -75: -0.268, -50: -0.211, -25: -0.208, 0: -0.208}
RIGHT_ARM = {0: 3.599, 25: 1.335, 50: 0.168, 75: -0.221, 100: 0.0, 180: 0.0}
INSIDE = 0.15                                   # wire and link run this far into the heads
READ_W, READ_T = 0.755, 0.853                   # the outline's section at the heads, running on to
BACK_W, BACK_T = 1.33, 1.13                     # the far side, which is the heavier one
FRONT_W, FRONT_T = 0.82, 1.00                   # built beside the heads. 1.00 high for daily wear: the camera looks along that
SHANK = 0.88                                    # height, so the arms still show the photo's width; the least width all round
TAPER_DEG = (17.0, 35.5)                        # between these angles from the head
RIGHT_W, RIGHT_UP = 0.72, 0.03                  # the right arm thins further towards the cup, and lies this much nearer to it
BACK_W_LIGHT, BACK_T_LIGHT = 1.28, 1.08         # the light version's far side: no skin moves by more than 0.05, which nobody sees
ROLL, COMFORT = 2.3, 6.0                        # the section is one soft roll: 2 is an ellipse, more is squarer. Outside, and at
                                                # the finger. The photo's shine fades out over the sides: no flat face, no edge
WAIST = 0.46                                    # the roll is widest at this part of its height

# The cup: a straight wall, a wider rim that slopes up to its inside edge, the stones in the flat floor behind it.
CUP_Y = 3.57                                    # outline solution
WALL_R = 2.14                                   # outline solution
# The rim and the dish behind it. Edges of the photo were traced and each fitted as a level circle (middle, radius, height): the
# lip (2.314 at 10.56 from its far side, 2.255 at 10.51 from its near one), the fine groove (2.204 at 10.68), the edge that hides
# the floor on the far side (1.982 at 11.21) and the bright line at the foot of the dish's wall (1.852 at 10.74), all within 1.7 px.
# From the groove to that edge the photo shows one broad soft roll. Two sight lines, over its far side and under its near one, would
# hold its top at 11.04; the judges, looking at the whole, wanted it full, round and clearly higher than the inside: 11.13.
DISH_X = -0.045                                 # the five middles: 0.02 to 0.07 left of the wall's
RIM = [(2.14, 10.14), (2.165, 10.20), (2.225, 10.30), (2.270, 10.39), (2.285, 10.46), (2.275, 10.51), (2.255, 10.555), (2.230, 10.60),
       (2.200, 10.635)]                         # radius, height: the lip, up to the groove
GROOVE = (2.165, 10.655)
FLANK = [(2.186, 10.69), (2.175, 10.80), (2.165, 10.90)]      # from the groove up to it, under the near line
CREST_R, CREST_TOP = 2.04, 11.13                # the ridge's top line; outside it a quarter of an ellipse down to the flank
FLOOR = 10.78                                   # the ditch's foot; the photo's bright line there, 1.852 at 10.74
SLOPE = [(1.68, FLOOR), (1.74, 10.785), (1.80, 10.83), (1.86, 10.935), (1.92, 11.045), (1.98, 11.11), (CREST_R, CREST_TOP)]
                                                # radius, height: ONE surface turned round the dish, from the ditch up to the ridge.
                                                # Photo: ridge and lip 0.43 wide, inner edge at 1.905; the stones reach 1.65 on
                                                # the far side and 1.89 on the near one, so the ditch is 0.25 wide there and closes here
ARM_LOW = 0.12                                  # the beads' arms cross the ditch this far under the collars: it reads as one ditch
HOLLOW_R, HOLLOW_TOP = 1.50, 10.0               # hidden: light and polish reach the stones' backs from the finger. It stands under
HOLLOW_LIGHT = (1.50, 10.25)                    # the flower's middle, so that no light hole nicks its wall; 0.47 of wall is left

CENTRE_PX = (1092.5, 1118.5)                    # photo px: the middle stone's centre,
PETAL_PX = [(1062.5, 995), (1189, 1029), (1221.5, 1145), (1127.5, 1232.5), (1001, 1197.5), (968.5, 1080)]   # and the six
STONE = 1.15                                    # 121.5 px across at 107 px/mm = 1.13: the trade's 1.15
FLOWER_Y = -0.12                                # one photo cannot tell lower from nearer to the tube. Here the girdles lie 0.12
                                                # under the ridge and the tables 0.06 over it; lower, the outer stones run into the wall
SEAT_CONE_DEG = 47.0                            # seats' low angle: 50 matches the pavilion and leaves a metal sliver
INNER_BEAD, INNER_R = 0.40, 0.705                # beads round the middle stone: 0.37 on the photo, 0.40 the least in 18k
OUTER_BEAD, OUTER_R = 0.50, 1.46                # beads in the notches: 0.42 at 1.53 on the photo, where they do not hold: a stone may be
                                                # bare of metal over its girdle on 150 degrees at most (cad.quality.STONE). Here 149; 0.46 at 1.48: 166
BEAD_H = 0.42                                   # over the seat: low and tight on the stones; 0.55 stood 7 px too low on the photo's
                                                # chart, which is too tall
BEAD_FINE = 0.08                                # radians a facet: coarser domes fail the detail grade, or are taken for nicks

# The tube.
TUBE_X, TUBE_Y = -0.204, -0.237                 # outline solution
TUBE_R, TUBE_TOP = 0.985, 10.70                 # 211 px across its rim; outline solution 10.51, and 0.19 for a lip that is tall enough to push over
TUBE_STONE = 1.3                                # 139 px across inside the lip at 107 px/mm
TUBE_BORE, SLEEVE = 0.95, (9.35, 9.45)          # its light hole at the finger, hidden: a sleeve inside the collet's 1.10, up to these heights
                                                # (the stone's point hangs at 9.9). Its lower edge was only 0.23 broad between two rollings
LIP_OUT, LIP_IN = (0.13, 0.13), (0.19, 0.11)    # the lip rolls over outside, px 1178 to 1188, and slopes down inwards on to the stone
LIP_STEP = (0.012, 0.16)                         # inside it the wall goes down to the girdle all but upright: no shelf beside the stone
ROLL_FOOT, ROLL_HOLLOW = 0.12, 0.08             # the heads' lower edges at the finger are rolled: outside, and round the hollow
LINK_CUP = 1.45                                 # the bridge: upright straight sides that leave the bezel's drum without a seam (its own
                                                # tangents) and stand this far apart at the cup: photo 1.4 to 1.5
LINK_LOW = 9.55                                 # the hollow between the heads: its lowest line,
LINK_SWEEP = (0.58, 1.20)                       # its way up the drum to the foot of the bezel's lip: reach, height
LINK_FLARE = (0.24, 0.32)                       # and its small lip at the cup
LINK_EDGE = 0.17                                # its two upper edges are rolled over this much

FLARE = 0.22                                    # the right arm swells into the cup;
LEFT_FLARE = 0.12                               # the left one meets the tube crisply, px (985, 1343) to (985, 1437);
KARAT = 18
FACETS = 360


BENCH = ('Setting the seven stones of the disc. As cast, the six inner beads lean 0.07 mm over the stones, the six outer ones 0.08 to '
         '0.09 mm: no stone goes in before its seat is cut, and none may be forced. Cut each of the seven seats once, with a bur of the stone\'s '
         'own size (1.15 mm), no wider, straight down to the ledge: that leaves a notch of about 0.1 mm in each bead. Then lay the stone in and press the bead down.',
         'After that cut a core of about 0.22 mm is left of each of the six inner beads and 0.35 mm of the six outer ones, at the height '
         'where they hold. The inner ones are slender: push them down gently.',
         'Order: the middle stone first; then the six outer stones, let in from the rim side; then push all twelve beads down on to the '
         'stones. The single stone comes last. Its seat has only 0.005 mm of room round the girdle as drawn, before '
         'shrinkage: try the real stone before anything else, open the seat if it does not drop in, then rub the lip over all round.',
         'Then look at the six inner beads under a loupe: each must lie on its three stones, with no crack at its foot.',
         'Polish the rim and the field by hand, no hard wheel over the rim: take at most 0.03 to 0.05 mm off. The lower left of the rim '
         'is the thinnest place (0.23 to 0.25 mm just under its crest): polish it lightly.',
         'Beside the two bottom stones the rim itself is the wall of the seat: 0.24 and 0.26 mm at the girdle, 0.22 to 0.23 mm just above, '
         'over a height of about 0.13 mm. Never widen those two seats outward, and leave that spot out when polishing.',
         'The wall of the small bezel round its light hole is 0.43 mm thick under the stone. It is meant: the bezel is as wide as in the '
         'photo, and the hole lets light in and lets the stone be cleaned.',
         'The band is 1.00 mm high and 0.72 mm wide beside the disc. The width is the photo\'s, and slimmer than usual for a ring worn '
         'daily: it can bend. Ask the caster for a yes to it, and tell the wearer to take the ring off for sport, housework and sleep.')


def make_camera() -> camera.Camera:
    a = np.radians(TILT_DEG)
    rot = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    return camera.Camera(rot, LENS_MM, FOCAL_PX, *MIDDLE_PX, *PHOTO_PX, overlap=OUTLINE_FIT)


# ---------------------------------------------------------------- the band

def flare(gap, size: float = FLARE) -> np.ndarray:
    """How much a part swells `gap` mm before the head it runs into: a quarter round, tangent to the part."""
    u = np.clip(1 - (np.asarray(gap, float) + 0.03) / size, 0, 1)        # it meets the wall at a small angle: a clean line
    return size * (1 - np.sqrt(1 - u ** 2))


def way_to(points: np.ndarray, ahead: np.ndarray, middle: tuple, radius: float) -> np.ndarray:
    """How far each point is from an upright round wall, going `ahead`; negative inside it."""
    v, d = points[:, :2] - np.asarray(middle), ahead[:2]
    half = v @ d / (d @ d)
    return -half - np.sqrt(np.maximum(half ** 2 - ((v ** 2).sum(1) - radius ** 2) / (d @ d), 0.0))


def larger(a: float, b: float, k: float = 0.04) -> float:
    """The larger of two sizes, passing from one to the other without a corner."""
    return max(a, b) + max(k - abs(a - b), 0) ** 2 / (4 * k)


def _roll(a: np.ndarray) -> np.ndarray:
    """The unit section at the angles a, -1 to 1 both ways: ROLL above, COMFORT at the finger."""
    bend = np.where(a >= 0, 2 / ROLL, 2 / COMFORT)
    return np.stack([np.sign(np.cos(a)) * np.abs(np.cos(a)) ** bend, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** bend], 1)


def _even(n: int = 224) -> np.ndarray:
    """n points of it, close together where it bends, so that no facet turns by more than about 3 degrees."""
    a = np.linspace(-np.pi, np.pi, 40001)
    step = np.diff(_roll(a), axis=0)
    turn = np.unwrap(np.arctan2(step[:, 1], step[:, 0]))
    way = np.concatenate([[0], np.cumsum(np.hypot(*step.T) / 8 + np.abs(np.diff(turn, prepend=turn[0])) / (2 * np.pi))])
    return _roll(np.interp(np.linspace(0, way[-1], n, endpoint=False), way, a))


UNIT = _even()


def section(w: float, t: float, more: float) -> np.ndarray:
    """(across, out of the bore) points of the wire: a full roll outside, a flatter comfort roll at the finger. It swells
    sideways and outwards by `more`, never into the finger hole."""
    waist = WAIST * t
    high = np.where(UNIT[:, 1] >= 0, t + more - waist, waist)
    return np.stack([(w / 2 + more) * UNIT[:, 0], waist + high * UNIT[:, 1]], 1)


def band(light: bool = False) -> m3d.Manifold:
    """The wire in one sweep, from inside the tube round the back into the cup. Each head's own wall is exact."""
    back_w, back_t = (BACK_W_LIGHT, BACK_T_LIGHT) if light else (BACK_W, BACK_T)
    left, right = (PchipInterpolator(np.radians(list(run)), list(run.values())) for run in (LEFT_ARM, RIGHT_ARM))
    ends = np.concatenate([np.linspace(0, np.radians(30), 520)[:-1], np.linspace(np.radians(30), np.pi, 260)])
    turns = np.concatenate([-ends[1:-1], ends[:0:-1]])
    rings = []
    for q in turns:
        line = left if q < 0 else right
        away = abs(np.degrees(q))
        near_cup = RIGHT_UP * float(np.clip((60 - away) / 30, 0, 1)) if q > 0 else 0.0
        y, slope = float(line(q)) + near_cup, float(line.derivative()(q)) / (R_IN + 0.5)
        near = np.clip((away - TAPER_DEG[0]) / (TAPER_DEG[1] - TAPER_DEG[0]), 0, 1)
        near, front = near * near * (3 - 2 * near), (1 + np.cos(q)) / 2
        w, t = (float(larger(f + (r - f) * front, least + (max(SHANK, least) - least) * near))
                for f, r, least in ((back_w, READ_W, FRONT_W), (back_t, READ_T, FRONT_T)))
        x = (R_IN + t / 2) * np.sin(q)
        across = np.array([-slope * np.cos(q), 1.0, slope * np.sin(q)]) / np.hypot(1, slope)
        out = np.array([np.sin(q), 0.0, np.cos(q)])
        ahead = np.cross(across, out) * (1 if q < 0 else -1)   # along the wire, towards its head
        head = ((TUBE_X, TUBE_Y), TUBE_R) if q < 0 else ((0.0, CUP_Y), WALL_R)
        middle = np.array([x, y, (R_IN + t / 2) * np.cos(q)])
        gap = float(way_to(middle[None], ahead, *head)[0]) if away < 60 else 9.0
        if gap < -INSIDE:
            continue
        k = (1 - float(np.clip((away - 22) / 16, 0, 1))) if q > 0 else 0.0
        s = section(w + min(RIGHT_W - w, 0.0) * k, t, float(flare(max(gap, 0.0), LEFT_FLARE if q < 0 else FLARE)))
        ring = np.array([0, y, 0]) + (R_IN + s[:, 1:]) * out + s[:, :1] * across
        if gap < 1.0:                                         # near the head the wire's end bends to the head's round wall
            ring += (way_to(ring, ahead, *head) - gap)[:, None] * ahead * (1 - max(gap, 0.0)) ** 2
        rings.append(ring)
    return coil.loft(rings)


def link_plan() -> shapely.Polygon:
    """The bridge from above: the drum's round and its two tangents to the cup."""
    end = CUP_Y - np.sqrt(WALL_R ** 2 - (LINK_CUP / 2 + abs(TUBE_X)) ** 2) + 0.1
    return shapely.convex_hull(shapely.MultiPoint([*circle(TUBE_X, TUBE_Y, TUBE_R), (TUBE_X - LINK_CUP / 2, end), (TUBE_X + LINK_CUP / 2, end)]))


def link() -> m3d.Manifold:
    """The broad saddle between the heads: one face over that plan, sweeping up to both, its sides upright. Its net runs along the
    sweep, from the drum's round to the cup's, close where it is steep or rolled."""
    drum, near = np.array([TUBE_X, TUBE_Y]), np.array(link_plan().exterior.coords)[:-1]
    ends = near[near[:, 1] > TUBE_Y + TUBE_R + 0.2]
    ends = ends[np.argsort(ends[:, 0])]
    starts = []                                                  # where each side touches the drum
    for end, turn in zip(ends, (1, -1)):
        to = end - drum
        q = np.arctan2(to[1], to[0]) + turn * np.arccos(TUBE_R / np.hypot(*to))
        starts.append(q)
    even = lambda n: (1 - np.cos(np.linspace(0, np.pi, n))) / 2  # noqa: E731
    v, u = even(110), np.concatenate([[0, 0], even(110), [1, 1]])
    q = starts[0] + (starts[1] - starts[0]) * v
    a = drum + TUBE_R * np.stack([np.cos(q), np.sin(q)], 1)
    b = ends[0] + (ends[1] - ends[0]) * v[:, None]
    b[:, 1] = CUP_Y - np.sqrt(WALL_R ** 2 - b[:, 0] ** 2)
    p = (a[None] + (b - a)[None] * u[:, None, None])
    for i, deep in ((0, 0.07), (1, 0.02)):                       # on through both walls, so that it meets them at an angle
        p[i], p[-1 - i] = drum + (a - drum) * (1 - deep / TUBE_R), b + np.array([0.0, deep])

    def sweep(gap, size):
        return size[1] * (1 - np.sqrt(1 - np.clip(0.95 - (np.maximum(gap, -0.02) + 0.02) / size[0], 0, 1) ** 2))

    def off(point, i):                                           # from the straight side i
        way = b[i] - a[i]
        return np.abs((point[..., 0] - a[i][0]) * way[1] - (point[..., 1] - a[i][1]) * way[0]) / np.hypot(*way)
    side = np.clip(1 - np.minimum(off(p, 0), off(p, -1)) / LINK_EDGE, 0, 1)
    z = (LINK_LOW + sweep(np.hypot(*np.moveaxis(p - drum, -1, 0)) - TUBE_R, LINK_SWEEP)
         + sweep(np.hypot(p[..., 0], p[..., 1] - CUP_Y) - WALL_R, LINK_FLARE) - LINK_EDGE * (1 - np.sqrt(1 - side ** 2)))
    n, m = z.shape
    k = np.arange(n * m).reshape(n, m)
    c, d, e, f = (w.ravel() for w in (k[:-1, :-1], k[1:, :-1], k[1:, 1:], k[:-1, 1:]))
    top = np.vstack([np.stack([c, e, d], 1), np.stack([c, f, e], 1)])
    ring = np.concatenate([k[0, :-1], k[:-1, -1], k[-1, :0:-1], k[:0:-1, 0]])
    after = np.roll(ring, -1)
    points = np.vstack([np.dstack([p, z]).reshape(-1, 3), np.dstack([p, np.full((n, m), R_IN - 0.8)]).reshape(-1, 3)])
    face = np.vstack([top, top[:, ::-1] + n * m, np.stack([ring, ring + n * m, after + n * m], 1), np.stack([ring, after + n * m, after], 1)])
    for way in (1, -1):
        man = m3d.Manifold(m3d.Mesh64(points, face[:, ::way].astype(np.uint64)))
        if man.status() == m3d.Error.NoError and man.volume() > 0:
            return man
    raise ValueError(f'the bridge is not a solid ({man.status()})')


# ---------------------------------------------------------------- the cup

def turned(profile, x: float, y: float) -> m3d.Manifold:
    """A lathe part: (radius, height) points anticlockwise, on a vertical axis at x, y."""
    return m3d.Manifold.revolve(m3d.CrossSection([profile]), FACETS).translate((x, y, 0.0))


def soft_line(points, step: float = 0.012) -> np.ndarray:
    """A profile drawn through its points without corners, a point every `step` mm."""
    q = np.asarray(points, float)
    way = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    return CubicSpline(way, q)(np.linspace(0, way[-1], max(int(way[-1] / step), 4)))


def rise(radius) -> np.ndarray:
    """The height of the turned slope inside the ridge."""
    r, h = np.array(SLOPE).T
    return CubicSpline(r, h, bc_type='clamped')(np.clip(radius, r[0], r[-1]))


def cup_wall() -> m3d.Manifold:
    """Solid body and rim: a lip steps out over the wall, a fine groove runs over it, and a broad cushion rises out of the
    groove. `carved` cuts the field inside the cushion's top line."""
    q = np.radians(np.linspace(8, 90, 15))
    (r, h), up = FLANK[-1], CREST_TOP - FLANK[-1][1]
    roll = np.stack([CREST_R + (r - CREST_R) * np.cos(q), h + up * np.sin(q)], 1)
    lip, ridge = soft_line(RIM), soft_line([*FLANK, *roll])
    rim = turned([(0, RIM[0][1]), *lip, GROOVE, *ridge, (0, ridge[-1][1])], DISH_X, CUP_Y)
    return rim + m3d.Manifold.cylinder(RIM[0][1] + 0.05, WALL_R, WALL_R, FACETS).translate((0.0, CUP_Y, 0.0))


def solve_flower(cam) -> tuple[float, float, float, float]:
    """(x, girdle height, pitch, turn) of the seven stones from their centres. bench.cluster.fit_flower pulls a flower to
    the finger's middle plane, and this one sits 3.6 mm along the finger, so its place along it comes from the cup.
    One photo cannot tell a flower that is higher from one that is further along the finger: FLOWER_Y settles it."""
    seen = np.vstack([CENTRE_PX, PETAL_PX])

    def miss(q):
        turn = q[3] - np.arange(6) * np.pi / 3   # the readings run clockwise from the top
        ring = np.stack([q[0] + q[2] * np.cos(turn), CUP_Y + FLOWER_Y + q[2] * np.sin(turn), np.full(6, q[1])], 1)
        return (cam.project(np.vstack([[q[0], CUP_Y + FLOWER_Y, q[1]], ring]))[0] - seen).ravel()
    fit = least_squares(miss, [0.0, 11.0, 1.2, np.radians(100)])
    rms = float(np.sqrt(np.mean(fit.fun ** 2)))
    if rms > 4:
        raise ValueError(f'the seven stones are {rms:.1f} px off their readings: is this the photo of rg173?')
    return tuple(fit.x)


def around(radius: float, turn: float) -> np.ndarray:
    a = turn + np.arange(6) * np.pi / 3
    return radius * np.stack([np.cos(a), np.sin(a)], 1)


def pave(cam, hollow_top: float) -> tuple[seats.Setting, m3d.Manifold, scallop.Field]:
    """Seven seats, six beads round the middle stone and six in the notches outside, their posts, and the carved field
    they stand in: sunk floor, a soft rim round every stone, an arm from every outer bead into the cushion."""
    x, girdle_z, pitch, turn = solve_flower(cam)
    seat_z = girdle_z - seats.girdle_height(STONE)
    middle = np.array([x, FLOWER_Y])
    places = np.vstack([[0, 0], around(pitch, turn)]) + middle
    frames = [seats.frame_at((px, py + CUP_Y, seat_z), (0, 0, 1)) for px, py in places]
    cuts = [seats.seat_only(STONE, f, seat_z - hollow_top + 0.2, cone_half_angle_deg=SEAT_CONE_DEG) for f in frames]
    between = turn + np.pi / 6
    spots = [(d, *(p + middle)) for d, r in ((INNER_BEAD, INNER_R), (OUTER_BEAD, OUTER_R)) for p in around(r, between)]
    beads = [seats.place(seats.cq_to_manifold(seats.bead_pin(d, BEAD_H), seats.bead_tess(d)[0], BEAD_FINE),
                         seats.frame_at((bx, by + CUP_Y, seat_z), (0, 0, 1))) for d, bx, by in spots]
    posts = [m3d.Manifold.cylinder(seat_z - FLOOR + 0.3, d / 2, d / 2, 60)
             .translate((float(bx), float(by + CUP_Y), FLOOR - 0.3)) for d, bx, by in spots]
    setting = seats.Setting(kind='pave', stone_d=STONE, cutters=[c for s in cuts for c in s.cutters], retainers=beads,
                            stones=[s for c in cuts for s in c.stones], meta={'seat_frames': frames, 'middle': (float(middle[0]), float(middle[1] + CUP_Y))})
    field = scallop.carve(trace.Flat(seat_z), [(px, py + CUP_Y, STONE) for px, py in places],
                          [(bx, by + CUP_Y, d) for d, bx, by in spots], circle(DISH_X, CUP_Y, CREST_R), karat=KARAT,
                          under=hollow_top - seat_z, lip=CREST_TOP - seat_z, sunk=girdle_z - FLOOR, roll=0.4, arm_low=ARM_LOW,
                          slope=lambda p: rise(np.hypot(p[:, 0] - DISH_X, p[:, 1] - CUP_Y)) - seat_z)
    return setting, sum(posts, m3d.Manifold()), field


# ---------------------------------------------------------------- the tube, and the whole

def tube() -> seats.Setting:
    """The small collet, straight-walled as photographed: both walls follow from its 1.97 outside."""
    lip = TUBE_R - TUBE_STONE / 2
    base = TUBE_R - (TUBE_STONE - 0.2) / 2       # seats.collet: its bore is the stone less 0.2
    frame = seats.frame_at((TUBE_X, TUBE_Y, 0.0), (0, 0, 1))
    return seats.collet_setting(TUBE_STONE, frame, height=TUBE_TOP - 7.0, sink=-7.0, host_depth=1.5, base_wall=base,
                                lip_wall=lip)


def sleeve() -> m3d.Manifold:
    r, wide = TUBE_BORE / 2, (TUBE_STONE - 0.2) / 2
    return turned([(r, 7.8), (wide + 0.1, 7.8), (wide + 0.1, SLEEVE[1]), (wide, SLEEVE[1]), (r, SLEEVE[0])], TUBE_X, TUBE_Y)


def lip_rounding() -> m3d.Manifold:
    """What is turned off the tube's flat lip, outside and inside, so that it stands as a soft round rim."""
    q = np.radians(np.linspace(0, 90, 13))
    top = TUBE_TOP + seats.collet_lip(TUBE_STONE) - seats.RULES['collet_seat_below_lip']
    (a, h), (b, k) = LIP_OUT, LIP_IN
    r = TUBE_STONE / 2
    outer = np.stack([TUBE_R - a + a * np.cos(q), top - h + h * np.sin(q)], 1)
    wide, deep = LIP_STEP                                         # the bevel, then the lip's rounded inner edge
    inner = np.stack([r + wide + b - b * np.cos(q), top - k + k * np.sin(q)], 1)
    return (turned([(TUBE_R + 0.2, top - h), (TUBE_R + 0.2, top + 0.2), (TUBE_R - a, top + 0.2), *outer[::-1]], TUBE_X, TUBE_Y)
            + turned([(r - 0.1, top - deep), (r, top - deep), *inner, (r + wide + b, top + 0.2),
                      (r - 0.1, top + 0.2)], TUBE_X, TUBE_Y))


def circle(x: float, y: float, radius: float) -> np.ndarray:
    q = np.linspace(0, 2 * np.pi, FACETS, endpoint=False)
    return np.stack([x + radius * np.cos(q), y + radius * np.sin(q)], 1)


def rolled_edge(line: np.ndarray, size: float, inner: bool = False) -> m3d.Manifold:
    """What a quarter round of `size` takes off the edge where upright walls meet the finger hole. `line`: the walls' plan,
    anticlockwise; `inner` for the wall of a hollow, whose metal lies outside it."""
    a = np.radians(np.linspace(0, 90, 13))
    deep = np.concatenate([size * (1 - np.sin(a)), [-0.05, -0.05, size]])     # into the metal from the wall,
    over = np.concatenate([size * (1 - np.cos(a)), [size, -0.1, -0.1]])       # and from the finger hole
    edge = np.roll(line, -1, 0) - line
    edge /= np.hypot(*edge.T)[:, None]
    ahead = edge + np.roll(edge, 1, 0)
    ahead /= np.hypot(*ahead.T)[:, None]
    into = np.stack([-ahead[:, 1], ahead[:, 0]], 1) * (-1 if inner else 1)
    flat = line[:, None] + into[:, None] * deep[:, None]
    v = np.dstack([flat, np.sqrt((R_IN + over) ** 2 - flat[..., 0] ** 2)])
    n, m = v.shape[:2]
    i, j = (k.ravel() for k in np.meshgrid(np.arange(n), np.arange(m), indexing='ij'))
    p, q, r, s = i * m + j, i * m + (j + 1) % m, (i + 1) % n * m + j, (i + 1) % n * m + (j + 1) % m
    face = np.vstack([np.stack([p, q, s], 1), np.stack([p, s, r], 1)])
    t = v.reshape(-1, 3)[face]
    if np.einsum('ij,ij->', t[:, 0], np.cross(t[:, 1], t[:, 2])) < 0:
        face = face[:, ::-1]
    man = m3d.Manifold(m3d.Mesh64(v.reshape(-1, 3), face.astype(np.uint64)))
    if man.status() != m3d.Error.NoError:
        raise ValueError(f'rolled edge: not a solid ({man.status()})')
    return man


def heads_plan() -> np.ndarray:
    """The outline of cup, tube and bridge at the finger, one closed line without a corner."""
    whole = shapely.union_all([shapely.Polygon(circle(0.0, CUP_Y, WALL_R)), shapely.Polygon(circle(TUBE_X, TUBE_Y, TUBE_R)), link_plan()])
    if whole.geom_type != 'Polygon' or whole.interiors:
        raise ValueError('cup, tube and bridge do not stand in one outline')
    whole = whole.buffer(0.1, 64).buffer(-0.1, 64)             # rounds the corners beside the bridge
    line = np.array(shapely.geometry.polygon.orient(whole).exterior.coords)[:-1]
    return line[np.hypot(*(line - np.roll(line, 1, 0)).T) > 1e-3]


def gem(slot) -> export.Stone:
    d, frame, kind = slot
    middle = frame[:3, 3] + frame[:3, 2] * (seats.girdle_height(d, kind) + seats.GEM['girdle'] * d / 2)
    return export.Stone('round', (d,), tuple(middle), tuple(frame[:3, 2]), 'bezel' if kind == 'collet' else 'pave',
                        tuple(frame[:3, 0]))


def solid(cam: camera.Camera, light: bool = False):
    hollow_r, hollow_top = HOLLOW_LIGHT if light else (HOLLOW_R, HOLLOW_TOP)
    setting, posts, field = pave(cam, hollow_top)
    small = tube()
    heads = cup_wall() - field.cut + field.add + posts + m3d.Manifold.cylinder(TUBE_TOP - 0.5, TUBE_R, TUBE_R, FACETS).translate((TUBE_X, TUBE_Y, 0))
    man = heads + link() - wires.finger_hole(BORE)
    man -= m3d.Manifold.cylinder(hollow_top, hollow_r, hollow_r, FACETS).translate((*setting.meta['middle'], 0.0))
    man -= rolled_edge(circle(*setting.meta['middle'], hollow_r), ROLL_HOLLOW, inner=True)
    man = seats.apply_settings(man, [setting, small], max_faces=None) + field.bed + sleeve() - lip_rounding() - wires.finger_hole(BORE - 0.004)
    man -= rolled_edge(circle(TUBE_X, TUBE_Y, TUBE_BORE / 2), ROLL_HOLLOW, inner=True)     # the collet's own bore
    man -= rolled_edge(heads_plan(), ROLL_FOOT)          # all round the heads; the arms come after it and fill their own places
    man += band(light) - wires.finger_hole(BORE - 0.004)
    man = solids.only_body(man, 'rg173')
    metal = seats.trimesh_to_manifold(wires.one_body(seats.manifold_to_trimesh(man)))
    metal = seats.manifold_to_trimesh(metal.simplify(0.0002))        # needles on the finger hole's wall turn when the file is cleaned
    return metal, [gem(s) for q in (setting, small) for s in q.stones]


def counted() -> list:
    """The stones counted on the photo: one in the tube, seven in the cup."""
    return [final_check.ReadStones('centre', 'round', 1, TUBE_STONE), final_check.ReadStones('accent', 'round', 7, STONE)]


def build(photo: Path, light: bool = False) -> Piece:
    """The piece from its photo alone; writes and renders nothing. The camera is solved already, so a photo that is not
    this one is refused by its size and by the outline of the finished ring. `light` takes gold off the back of the band and
    the hidden hollow of the cup; front, stones and settings are the same."""
    size = Image.open(photo).size
    if size != PHOTO_PX:
        raise ValueError(f'{photo} is {size} px, not {PHOTO_PX}: every reading is in its pixels')
    cam = make_camera()
    metal, gems = solid(cam, light)
    overlap = look.outline(photo, cam, metal)['overlap']
    if overlap < MIN_OUTLINE:
        raise ValueError(f'the ring covers {overlap} of the photo\'s outline, under {MIN_OUTLINE}: is this the photo of rg173?')
    # The small bezel's wall round its light hole is 0.435 mm, and meant (NOTES 15). Order.wall_mm does not say so, on purpose: it
    # would hold the whole ring to that figure, and final_check.check_wall reads the open groove outside the disc's rim as a hollow.
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg173')
    return Piece(metal, gems, order, cam, counted(), remarks=BENCH)


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(Path(photo))
    over = look.outline(photo, piece.camera, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones, remarks=piece.remarks)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'],
          '| grams', rep['grams'])
    views = look.render(piece.metal, look.gems(piece.stones), piece.camera, out / 'views', piece.order.colour)
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: build.py photo.png out/')
    raise SystemExit(main(*sys.argv[1:]))
