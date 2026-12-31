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
from PIL import Image
from scipy.ndimage import gaussian_filter, grey_closing
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import final_check
import seats
from bench import camera, checklist, coil, look, solids, wires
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
LEFT_ARM = {-180: 0.0, -100: 0.0, -75: -0.298, -50: -0.256, -25: -0.253, 0: -0.253}
RIGHT_ARM = {0: 3.599, 25: 1.335, 50: 0.168, 75: -0.221, 100: 0.0, 180: 0.0}
INSIDE = 0.15                                   # wire and link run this far into the heads
READ_W, READ_T = 0.755, 0.853                   # the outline's section at the heads, running on to
BACK_W, BACK_T = 1.33, 1.13                     # the far side, which is the heavier one
FRONT_W, FRONT_T = 0.82, 0.87                   # built beside the heads: a cast shank fails under 0.80, and 0.86 is the thinnest
SHANK = 0.88                                    # that a designer's file proves; so also all round the rest
TAPER_DEG = (17.0, 35.5)                        # between these angles from the head
RIGHT_W, RIGHT_UP = 0.72, 0.03                  # the right arm thins further towards the cup, and lies this much nearer to it
BACK_W_LIGHT, BACK_T_LIGHT = 1.28, 1.08         # the light version's far side: no skin moves by more than 0.05, which nobody sees
ROLL, COMFORT = 2.3, 6.0                        # the section is one soft roll: 2 is an ellipse, more is squarer. Outside, and at
                                                # the finger. The photo's shine fades out over the sides: no flat face, no edge
WAIST = 0.46                                    # the roll is widest at this part of its height

# The cup: a straight wall, a wider rim that slopes up to its inside edge, the stones on a scalloped seat above it.
CUP_Y = 3.57                                    # outline solution
WALL_R = 2.14                                   # outline solution
# The rim and the dish behind it. Edges of the photo were traced and each fitted as a level circle (middle, radius, height): the
# lip (2.314 at 10.56 from its far side, 2.255 at 10.51 from its near one), the fine groove (2.204 at 10.68), the edge that hides
# the floor on the far side (1.982 at 11.21) and the bright line at the foot of the dish's wall (1.852 at 10.74), all within 1.7 px.
# From the groove to that edge the photo shows ONE broad soft roll without a line of its own. Two sight lines, over its far
# side and under its near one, touch it: they set its middle for every radius (ROLL_R), and leave the more height the thinner it is.
DISH_X = -0.045                                 # the five middles: 0.02 to 0.07 left of the wall's
RIM = [(2.14, 10.14), (2.165, 10.20), (2.225, 10.30), (2.270, 10.39), (2.285, 10.46), (2.275, 10.51), (2.255, 10.555), (2.230, 10.60),
       (2.200, 10.635)]                         # radius, height: the lip, up to the groove
GROOVE = (2.165, 10.655)
ROLL_R = 0.14                                   # the roll's radius: 0.34 from the groove to the dish, as wide as the photo's
ROLL_AT = (2.005, 11.248 - 2.72 * ROLL_R)       # its middle, from the two sight lines
FLANK = [(2.186, 10.69), (2.170, 10.76)]        # from the groove up to it
WALL_IN = [(1.862, 10.855), (1.856, 10.845), (1.850, 10.835)]       # and down to the floor, which meets it in a hollow
DISH_R, FLOOR = 1.85, 10.835
HOLLOW_R, HOLLOW_TOP = 1.50, 10.0               # hidden: light and polish reach the stones' backs from the finger. It stands under
HOLLOW_LIGHT = (1.55, 10.25)                    # the flower's middle, so that no light hole nicks its wall; 0.47 of wall is left

CENTRE_PX = (1092.5, 1118.5)                    # photo px: the middle stone's centre,
PETAL_PX = [(1062.5, 995), (1189, 1029), (1221.5, 1145), (1127.5, 1232.5), (1001, 1197.5), (968.5, 1080)]   # and the six
SLOPE = 0.30                                    # the bed round the stones falls to the floor over this width
FOOT = 0.10                                     # hollow round between floor and wall
SOFT = 0.05                                     # the whole surface is smoothed over this much: no fold or pit behind the beads
NOOK, NARROW = 0.40, (0.24, 0.40)                # where the bed comes this near to the wall (all, none) a ball of NOOK's radius fills
                                                # the gap: no printer draws a V so fine, and no brush polishes it
GRID = 0.02                                     # mm between the points of the dish's surface
STONE = 1.15                                    # 121.5 px across at 107 px/mm = 1.13: the trade's 1.15
FLOWER_Y = -0.12                                # one photo cannot tell lower from nearer to the tube. Here the girdles lie 0.12
                                                # under the ridge and the tables 0.06 over it; lower, the outer stones run into the wall
SCALLOP = 0.12                                  # the bed's edge shows 0.06 all round each stone, and still a dish behind the upper ones
BED = 0.0                                       # the bed comes up to the girdles' lower edge, also between the stones
BED_FIT = 0.02                                  # and stands this far off them (on the diameter)
SEAT_CONE_DEG = 47.0                            # seats' low angle: 50 matches the pavilion and leaves a metal sliver
INNER_BEAD, INNER_R = 0.40, 0.70                # beads round the middle stone: 0.37 on the photo, 0.40 the least in 18k
OUTER_BEAD, OUTER_R = 0.50, 1.45                # beads in the notches: 0.42 at 1.53 on the photo, where they do not hold: a stone may be
                                                # bare of metal over its girdle on 150 degrees at most (cad.quality.STONE). Here 149; 0.46 at 1.48: 166
BEAD_H = 0.42                                   # over the seat: low and tight on the stones; 0.55 stood 7 px too low on the photo's
                                                # chart, which is too tall
BEAD_FINE = 0.08                                # radians a facet: coarser domes fail the detail grade, or are taken for nicks

# The tube.
TUBE_X, TUBE_Y = -0.204, -0.237                 # outline solution
TUBE_R, TUBE_TOP = 0.985, 10.63                 # 211 px across its rim; outline solution 10.51, and 0.12 for the rounded lip
TUBE_STONE = 1.3                                # 139 px across inside the lip at 107 px/mm
LIP_OUT, LIP_IN = (0.17, 0.17), (0.09, 0.09)    # the lip rounds over: (across, down) outside, px 1178 to 1188, and inside
LIP_STEP = (0.07, 0.13)                         # the bevel inside it, down to the stone: (across, down); a stepped one leaves a nook
ROLL_FOOT, ROLL_HOLLOW = 0.12, 0.08             # the heads' lower edges at the finger are rolled: outside, and round the hollow
JOIN_FADE = 0.35                                 # the rolling dies out over this way before an arm or the bridge
CUP_JOINS = ((-32.8, 0.62), (-95.0, 0.68))        # where the right arm and the bridge run into the cup, and into the tube
TUBE_JOINS = ((180.0, 0.50), (90.0, 0.90))
LINK_SQUARE = 0.45                              # its section between a round (1) and a square (0): broad and nearly flat on top
LINK_W, LINK_UP, LINK_Z = 1.22, 0.42, 9.15       # the bridge between the heads: 380 of 900 px in a crop of 300, and its height over
                                                # LINK_Z. The round shoulders beside it are the bezel's own foot, not the bridge
LINK_DOWN = 0.62                                 # it runs down into the finger hole, which cuts it flush with both heads: no slit

FLARE = 0.22                                    # the right arm swells into the cup;
LEFT_FLARE = 0.05                               # the left one meets the tube crisply, px (985, 1343) to (985, 1437);
LINK_FLARE = 0.30                               # the bridge meets both heads in a small hollow
FACETS = 360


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
        w, t = (float(larger(f + (r - f) * front, least + (SHANK - least) * near))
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


def link() -> m3d.Manifold:
    """The broad saddle between the heads, swelling into both and ending on their round walls."""
    q = np.linspace(0, 2 * np.pi, 192, endpoint=False)
    length = CUP_Y - WALL_R - TUBE_Y - TUBE_R
    rings = []
    for u in np.concatenate([[-INSIDE], length * (1 - np.cos(np.linspace(0, np.pi, 80))) / 2, [length + INSIDE]]):
        k = float(flare(max(min(u, length - u), 0.0), LINK_FLARE))
        x = TUBE_X + (LINK_W / 2 + k) * np.sign(np.cos(q)) * np.abs(np.cos(q)) ** LINK_SQUARE
        a = TUBE_Y + np.sqrt(TUBE_R ** 2 - (x - TUBE_X) ** 2)
        b = CUP_Y - np.sqrt(WALL_R ** 2 - x ** 2)
        rings.append(np.stack([x, a + (b - a) * u / length, LINK_Z + np.where(np.sin(q) > 0, LINK_UP + k, LINK_DOWN) * np.sign(np.sin(q)) * np.abs(np.sin(q)) ** LINK_SQUARE], 1))
    return coil.loft(rings)


# ---------------------------------------------------------------- the cup

def turned(profile, x: float, y: float) -> m3d.Manifold:
    """A lathe part: (radius, height) points anticlockwise, on a vertical axis at x, y."""
    return m3d.Manifold.revolve(m3d.CrossSection([profile]), FACETS).translate((x, y, 0.0))


def soft_line(points, step: float = 0.012) -> np.ndarray:
    """A profile drawn through its points without corners, a point every `step` mm."""
    q = np.asarray(points, float)
    way = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    return CubicSpline(way, q)(np.linspace(0, way[-1], max(int(way[-1] / step), 4)))


def cup_wall() -> m3d.Manifold:
    """Solid body and rim: a lip steps out over the wall, a fine groove runs over it, and a broad roll rises out of the groove.
    Behind the roll the cup is hollowed as a dish."""
    q = np.radians(np.linspace(20, 180, 17))
    roll = np.array(ROLL_AT) + ROLL_R * np.stack([np.cos(q), np.sin(q)], 1)
    lip, ridge = soft_line(RIM), soft_line([*FLANK, *roll, *WALL_IN])
    rim = turned([(0, RIM[0][1]), *lip, GROOVE, *ridge, (0, FLOOR)], DISH_X, CUP_Y)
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


def bed_surface(places: np.ndarray, middle: np.ndarray, top: float) -> m3d.Manifold:
    """The metal in the dish as one soft surface: level with the girdles between and round the stones, falling softly to
    the floor, which runs up into the wall."""
    g = np.arange(-2.0, 2.0 + GRID / 2, GRID)
    x, y = np.meshgrid(g + DISH_X, g, indexing='ij')
    out = np.hypot(x - middle[0], y - middle[1]) - np.hypot(*(places[1] - places[0]))
    for px, py in places:
        out = np.minimum(out, np.hypot(x - px, y - py) - (STONE + SCALLOP) / 2)
    fall = np.clip(out / SLOPE, 0, 1)
    z = FLOOR + (top - FLOOR) * (1 - fall * fall * (3 - 2 * fall))
    near = np.clip(1 - (DISH_R - np.hypot(x - DISH_X, y)) / FOOT, 0, 1)
    z = np.maximum(z, FLOOR + FOOT * (1 - np.sqrt(1 - near ** 2)))
    from_middle, wall = np.hypot(x - DISH_X, y), np.array(WALL_IN)[::-1]
    walled = np.where(from_middle < DISH_R, z, np.maximum(z, np.interp(from_middle, wall[:, 0], wall[:, 1], right=ROLL_AT[1])))
    ball = np.hypot(*np.meshgrid(*[np.arange(-int(NOOK / GRID), int(NOOK / GRID) + 1) * GRID] * 2))
    closed = grey_closing(walled, footprint=ball <= NOOK, structure=np.sqrt(np.maximum(NOOK ** 2 - ball ** 2, 0)))
    closed = np.minimum(np.maximum(z, closed), top + 2 * np.maximum(out + 0.02, 0))
    room = out + WALL_IN[0][0] - from_middle                  # from the bed's edge across to the wall
    tight = np.clip((NARROW[1] - room) / (NARROW[1] - NARROW[0]), 0, 1)
    z = gaussian_filter(z + (closed - z) * tight * tight * (3 - 2 * tight), SOFT / GRID)
    n, low = len(g), FLOOR - 0.3
    upper = np.stack([x, y + CUP_Y, z], -1).reshape(-1, 3)
    i = (np.arange(n - 1)[:, None] * n + np.arange(n - 1)).ravel()
    face = np.vstack([np.stack([i, i + n, i + n + 1], 1), np.stack([i, i + n + 1, i + 1], 1)])
    rim = np.concatenate([np.arange(n) * n, (n - 1) * n + np.arange(1, n), np.arange(n - 2, -1, -1) * n + n - 1, np.arange(n - 2, 0, -1)])
    k, m = np.arange(len(rim)), len(rim)
    foot = upper[rim] * [1, 1, 0] + [0, 0, low]
    points = np.vstack([upper, foot, [[DISH_X, CUP_Y, low]]])
    a, b, c, d = rim, rim[(k + 1) % m], n * n + k, n * n + (k + 1) % m
    face = np.vstack([face, np.stack([a, c, d], 1), np.stack([a, d, b], 1), np.stack([np.full(m, n * n + m), d, c], 1)])
    man = m3d.Manifold(m3d.Mesh64(points, face.astype(np.uint64)))
    if man.status() != m3d.Error.NoError or man.volume() <= 0:
        raise ValueError(f'the dish is not a solid ({man.status()}, {man.volume():.2f})')
    return man ^ m3d.Manifold.cylinder(2.0, 2.0, 2.0, FACETS).translate((DISH_X, CUP_Y, low))


def pave(cam, hollow_top: float) -> tuple[seats.Setting, m3d.Manifold, m3d.Manifold]:
    """Seven seats cut into the scalloped seat, six beads round the middle stone and six in the notches outside. Last the
    bed: metal that comes up round every stone to its girdle, to be added after the seats are cut."""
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
    surface = bed_surface(places, middle, girdle_z - BED)
    bed = surface.trim_by_plane((0.0, 0.0, 1.0), seat_z - 0.05)
    room = seats.stone_cutter(STONE, 0.3, seats.RULES['hole_ratio'], BED_FIT)
    for f in frames:
        bed -= seats.place(seats.cq_to_manifold(room), f)
    return setting, sum(posts, surface.trim_by_plane((0.0, 0.0, -1.0), -seat_z)), bed


# ---------------------------------------------------------------- the tube, and the whole

def tube() -> seats.Setting:
    """The small collet, straight-walled as photographed: both walls follow from its 1.97 outside."""
    lip = TUBE_R - TUBE_STONE / 2
    base = TUBE_R - (TUBE_STONE - 0.2) / 2       # seats.collet: its bore is the stone less 0.2
    frame = seats.frame_at((TUBE_X, TUBE_Y, 0.0), (0, 0, 1))
    return seats.collet_setting(TUBE_STONE, frame, height=TUBE_TOP - 7.0, sink=-7.0, host_depth=1.5, base_wall=base,
                                lip_wall=lip)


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


def rolled_edge(x0: float, y0: float, radius: float, size: float, inner: bool = False, joins: tuple = ()) -> m3d.Manifold:
    """What a quarter round of `size` takes off the edge where an upright round wall meets the finger hole; `inner` for the
    wall of a hollow, whose metal lies outside it. `joins`: (degrees round the wall, mm to each side) where an arm or the
    bridge runs in; there the edge stays whole, or a slit or a small spur is left under the part."""
    side, a = (-1 if inner else 1), np.radians(np.linspace(0, 90, 13))
    deep = np.concatenate([size * (1 - np.sin(a)), [-0.05, -0.05, size]])     # into the metal from the wall,
    over = np.concatenate([size * (1 - np.cos(a)), [size, -0.1, -0.1]])       # and from the finger hole
    rings = []
    for q in np.linspace(0, 2 * np.pi, FACETS, endpoint=False):
        whole = 1.0                                               # 0 where a part runs in: the tool shrinks away and leaves the metal
        for at, half in joins:
            way = radius * abs((q - np.radians(at) + np.pi) % (2 * np.pi) - np.pi) - half
            k = float(np.clip(way / JOIN_FADE, 0, 1))
            whole = min(whole, k * k * (3 - 2 * k))
        less, clear = max(whole, 0.02), 0.01 * (1 - whole)
        r = radius - side * (deep * less - clear)
        x = x0 + r * np.cos(q)
        rings.append(np.stack([x, y0 + r * np.sin(q), np.sqrt((R_IN + over * less - clear) ** 2 - x ** 2)], 1))
    v = np.array(rings)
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


def gem(slot) -> export.Stone:
    d, frame, kind = slot
    middle = frame[:3, 3] + frame[:3, 2] * (seats.girdle_height(d, kind) + seats.GEM['girdle'] * d / 2)
    return export.Stone('round', (d,), tuple(middle), tuple(frame[:3, 2]), 'bezel' if kind == 'collet' else 'pave',
                        tuple(frame[:3, 0]))


def solid(cam: camera.Camera, light: bool = False):
    hollow_r, hollow_top = HOLLOW_LIGHT if light else (HOLLOW_R, HOLLOW_TOP)
    setting, seat, bed = pave(cam, hollow_top)
    small = tube()
    heads = cup_wall() + seat + m3d.Manifold.cylinder(TUBE_TOP - 0.5, TUBE_R, TUBE_R, FACETS).translate((TUBE_X, TUBE_Y, 0))
    man = heads - rolled_edge(0.0, CUP_Y, WALL_R, ROLL_FOOT, joins=CUP_JOINS)
    man = man + link() - rolled_edge(TUBE_X, TUBE_Y, TUBE_R, ROLL_FOOT, joins=TUBE_JOINS) - wires.finger_hole(BORE)
    man += band(light)
    man -= m3d.Manifold.cylinder(hollow_top, hollow_r, hollow_r, FACETS).translate((*setting.meta['middle'], 0.0))
    man -= rolled_edge(*setting.meta['middle'], hollow_r, ROLL_HOLLOW, inner=True)
    man = seats.apply_settings(man, [setting, small], max_faces=None) + bed - lip_rounding() - wires.finger_hole(BORE - 0.004)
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
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg173')
    return Piece(metal, gems, order, cam, counted())


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(Path(photo))
    over = look.outline(photo, piece.camera, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'],
          '| grams', rep['grams'])
    views = look.render(piece.metal, look.gems(piece.stones), piece.camera, out / 'views', piece.order.colour)
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: build.py photo.png out/')
    raise SystemExit(main(*sys.argv[1:]))
