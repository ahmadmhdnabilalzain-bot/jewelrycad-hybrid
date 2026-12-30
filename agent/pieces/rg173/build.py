"""rg173 from its one photo: a bypass ring, one arm ending in a small tube-set stone, the other in a round cup that
carries seven bead-set stones (1 + 6); a short bar ties the two heads (US 7).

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
from scipy.interpolate import PchipInterpolator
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
INSIDE = 0.15                                   # wire and bar run this far into the heads
READ_W, READ_T = 0.755, 0.853                   # the outline's section at the heads, running on to
BACK_W, BACK_T = 1.33, 1.13                     # the far side, which is the heavier one
FRONT_W, FRONT_T = 0.85, 0.90                   # built beside the heads: 0.9 thick is the least under a head,
SHANK = 1.02                                    # and 1.0 all round the rest of a cast 18k shank; so the arms taper late,
TAPER_DEG = (17.0, 35.5)                        # between these angles from the head
BACK_W_LIGHT, BACK_T_LIGHT = 1.28, 1.02         # the light version's far side
ROUND_OUT, ROUND_IN = 0.48, 0.18                # corners as a part of the smaller side: the shine rolls over the outside
                                                # without a flat; inside a small one, or the opening shows larger than the photo's

# The cup: a straight wall, a wider rim that slopes up to its inside edge, the stones on a scalloped seat above it.
CUP_Y = 3.57                                    # outline solution
WALL_R, RIM_R = 2.14, 2.325                     # outline solution: the wall, and the rim's widest place
RIM_FOOT, RIM_WIDEST = 10.12, 10.45             # the rim steps out of the wall at px (874, 978), and its widest height
RIM_BREAK = (2.12, 10.88)                       # the line all round the rim, px 874 at the left: the round side ends there
RIM_IN_R, RIM_TOP = 1.89, 10.95                 # the rim's inside edge: px (900, 1095), (1307, 1095), (1104, 910)
HOLLOW_R, HOLLOW_TOP = 1.55, 10.0               # hidden: light and polish reach the stones' backs from the finger
HOLLOW_LIGHT = (1.64, 10.25)                    # the light version's: 0.5 of wall and 0.75 of metal under the seats
POCKET_FLOOR = 10.45                            # the dark pockets between the scallops and the rim
FILL_DROP = 0.12                                # where a pocket is closed, the floor still lies this far under the rim
POCKET_MIN = 0.4                                # clearance rule: a narrower gap is closed on purpose

CENTRE_PX = (1092.5, 1118.5)                    # photo px: the middle stone's centre,
PETAL_PX = [(1062.5, 995), (1189, 1029), (1221.5, 1145), (1127.5, 1232.5), (1001, 1197.5), (968.5, 1080)]   # and the six
STONE = 1.15                                    # 121.5 px across at 107 px/mm = 1.13: the trade's 1.15
FLOWER_Y = -0.07                                # the flower sits 0.10 left of the cup's middle; this far down it still clears
                                                # the rim, and the stones come 0.18 lower into the cup for the same photo
SCALLOP = 0.20                                  # the seat's edge shows about 0.1 all round each stone
BED = 0.0                                       # the bed comes up to the girdles' lower edge, also between the stones
BED_FIT = 0.02                                  # and stands this far off them (on the diameter)
SEAT_CONE_DEG = 47.0                            # seats' low angle: 50 matches the pavilion and leaves a metal sliver
INNER_BEAD, INNER_R = 0.40, 0.70                # beads round the middle stone: 0.37 on the photo, 0.40 the least in 18k
OUTER_BEAD, OUTER_R = 0.46, 1.48                # beads in the notches: 0.42 at 1.53 on the photo, where it hardly holds
BEAD_H = 0.62                                   # over the seat: just over the crown, as the photo's round tops
BEAD_FINE = 0.08                                # radians a facet: coarser domes fail the detail grade, or are taken for nicks

# The tube.
TUBE_X, TUBE_Y = -0.204, -0.237                 # outline solution
TUBE_R, TUBE_TOP = 0.985, 10.63                 # 211 px across its rim; outline solution 10.51, and 0.12 for the rounded lip
TUBE_STONE = 1.3                                # 139 px across inside the lip at 107 px/mm
LIP_OUT, LIP_IN = (0.13, 0.20), (0.07, 0.05)    # the lip rounds over: (across, down) outside, px 1178 to 1188, and inside
BAR_D, BAR_Z = 0.75, 9.15                       # the bar's foot on the tube: px x 1046 to 1126, its upper edge at y 1322

FLARE = 0.22                                    # arms and bar swell into the heads: px (985, 1343) to (1005, 1335)
FACETS = 360


def make_camera() -> camera.Camera:
    a = np.radians(TILT_DEG)
    rot = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    return camera.Camera(rot, LENS_MM, FOCAL_PX, *MIDDLE_PX, *PHOTO_PX, overlap=OUTLINE_FIT)


# ---------------------------------------------------------------- the band

def flare(gap) -> np.ndarray:
    """How much a part swells `gap` mm before the head it runs into: a quarter round, tangent to the part."""
    u = np.clip(1 - np.asarray(gap, float) / FLARE, 0, 1)
    return FLARE * (1 - np.sqrt(1 - u ** 2))


def way_to(points: np.ndarray, ahead: np.ndarray, middle: tuple, radius: float) -> np.ndarray:
    """How far each point is from an upright round wall, going `ahead`; negative inside it."""
    v, d = points[:, :2] - np.asarray(middle), ahead[:2]
    half = v @ d / (d @ d)
    return -half - np.sqrt(np.maximum(half ** 2 - ((v ** 2).sum(1) - radius ** 2) / (d @ d), 0.0))


def larger(a: float, b: float, k: float = 0.04) -> float:
    """The larger of two sizes, passing from one to the other without a corner."""
    return max(a, b) + max(k - abs(a - b), 0) ** 2 / (4 * k)


def corner(rx: float, ry: float, n: int = 24) -> np.ndarray:
    """A quarter of an ellipse."""
    a = np.linspace(0, np.pi / 2, n)
    return np.stack([rx * np.cos(a), ry * np.sin(a)], 1)


def section(w: float, t: float, more: float) -> np.ndarray:
    """(across, out of the bore) corners of the wire: rounder outside, softly rounded at the finger. It swells sideways
    and outwards by `more`, never into the finger hole."""
    h, top, side = w / 2 + more, t + more, min(w, t)
    ro, ri = ROUND_OUT * side, ROUND_IN * side
    out, inn = corner(ro, ro), corner(ri, ri)
    return np.vstack([out + [h - ro, top - ro], (out * [-1, 1])[::-1] + [ro - h, top - ro],
                      inn * [-1, -1] + [ri - h, ri], (inn * [1, -1])[::-1] + [h - ri, ri]])


def band(light: bool = False) -> m3d.Manifold:
    """The wire in one sweep, from inside the tube round the back into the cup. Each head's own wall is exact."""
    back_w, back_t = (BACK_W_LIGHT, BACK_T_LIGHT) if light else (BACK_W, BACK_T)
    left, right = (PchipInterpolator(np.radians(list(run)), list(run.values())) for run in (LEFT_ARM, RIGHT_ARM))
    ends = np.concatenate([np.linspace(0, np.radians(30), 260)[:-1], np.linspace(np.radians(30), np.pi, 260)])
    turns = np.concatenate([-ends[1:-1], ends[:0:-1]])
    rings = []
    for q in turns:
        line = left if q < 0 else right
        away = abs(np.degrees(q))
        y, slope = float(line(q)), float(line.derivative()(q)) / (R_IN + 0.5)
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
        s = section(w, t, float(flare(max(gap, 0.0))))
        ring = np.array([0, y, 0]) + (R_IN + s[:, 1:]) * out + s[:, :1] * across
        if gap < 1.0:                                         # near the head the wire's end bends to the head's round wall
            ring += (way_to(ring, ahead, *head) - gap)[:, None] * ahead * (1 - max(gap, 0.0)) ** 2
        rings.append(ring)
    return coil.loft(rings)


def bar() -> m3d.Manifold:
    """The short round bar between the heads, swelling into both and ending on their round walls."""
    q = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    length = CUP_Y - WALL_R - TUBE_Y - TUBE_R
    rings = []
    for u in np.concatenate([[-INSIDE], length * (1 - np.cos(np.linspace(0, np.pi, 80))) / 2, [length + INSIDE]]):
        k = BAR_D / 2 + float(flare(max(min(u, length - u), 0.0)))
        x = TUBE_X + k * np.cos(q)
        a = TUBE_Y + np.sqrt(TUBE_R ** 2 - (x - TUBE_X) ** 2)
        b = CUP_Y - np.sqrt(WALL_R ** 2 - x ** 2)
        rings.append(np.stack([x, a + (b - a) * u / length, BAR_Z + k * np.sin(q)], 1))
    return coil.loft(rings)


# ---------------------------------------------------------------- the cup

def turned(profile, x: float, y: float) -> m3d.Manifold:
    """A lathe part: (radius, height) points anticlockwise, on a vertical axis at x, y."""
    return m3d.Manifold.revolve(m3d.CrossSection([profile]), FACETS).translate((x, y, 0.0))


def cup_wall() -> m3d.Manifold:
    """Solid body and rim: the rim steps out over the wall, rounds up to a fine line and goes on nearly flat to its inside
    edge."""
    (br, bz), a = RIM_BREAK, np.radians(np.linspace(0, 78, 16))
    over = np.stack([np.cos(a), np.sin(a)], 1)
    over = [(br + (RIM_R - br) * (c - over[-1, 0]) / (1 - over[-1, 0]), RIM_WIDEST + (bz - RIM_WIDEST) * s / over[-1, 1])
            for c, s in over]
    soft = [(RIM_IN_R + 0.05 - 0.05 * np.sin(q), RIM_TOP - 0.06 + 0.06 * np.cos(q)) for q in np.radians(np.linspace(0, 90, 8))]
    foot = [(WALL_R, RIM_FOOT), (WALL_R + 0.03, RIM_FOOT + 0.05), (RIM_R - 0.05, RIM_FOOT + 0.10), (RIM_R, RIM_FOOT + 0.16)]
    return turned([(0, 0), (WALL_R, 0), *foot, *over, *soft, (RIM_IN_R, POCKET_FLOOR), (0, POCKET_FLOOR)], 0.0, CUP_Y)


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


def scallops(places: np.ndarray, seat_z: float) -> m3d.Manifold:
    """The raised seat: a round boss under each stone, run together; gaps to the rim under POCKET_MIN are closed."""
    bosses = m3d.CrossSection()
    for x, y in places:
        bosses += m3d.CrossSection.circle((STONE + SCALLOP) / 2, FACETS).translate((float(x), float(y)))
    inside = m3d.CrossSection.circle(RIM_IN_R, FACETS)
    pocket = (inside - bosses).offset(-POCKET_MIN / 2, m3d.JoinType.Round, circular_segments=48)
    pocket = pocket.offset(POCKET_MIN / 2, m3d.JoinType.Round, circular_segments=48)
    up_to_rim = m3d.Manifold.extrude(inside.offset(0.02, m3d.JoinType.Round) - pocket, RIM_TOP - FILL_DROP - POCKET_FLOOR + 0.1)
    raised = m3d.Manifold.extrude(bosses, seat_z - POCKET_FLOOR + 0.1)
    return (up_to_rim + raised).translate((0.0, CUP_Y, POCKET_FLOOR - 0.1))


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
    posts = [m3d.Manifold.cylinder(seat_z - POCKET_FLOOR + 0.1, d / 2, d / 2, 60)
             .translate((float(bx), float(by + CUP_Y), POCKET_FLOOR - 0.1)) for d, bx, by in spots]
    setting = seats.Setting(kind='pave', stone_d=STONE, cutters=[c for s in cuts for c in s.cutters], retainers=beads,
                            stones=[s for c in cuts for s in c.stones], meta={'seat_frames': frames})
    top = girdle_z - BED
    bed = sum((m3d.Manifold.cylinder(top - seat_z + 0.05, (STONE + SCALLOP) / 2, (STONE + SCALLOP) / 2, FACETS)
               .translate((float(px), float(py + CUP_Y), seat_z - 0.05)) for px, py in places), m3d.Manifold())
    room = seats.stone_cutter(STONE, 0.3, seats.RULES['hole_ratio'], BED_FIT)
    for f in frames:
        bed -= seats.place(seats.cq_to_manifold(room), f)
    return setting, sum(posts, scallops(places, seat_z)), bed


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
    inner = np.stack([r + b - b * np.cos(q), top - k + k * np.sin(q)], 1)
    return (turned([(TUBE_R + 0.2, top - h), (TUBE_R + 0.2, top + 0.2), (TUBE_R - a, top + 0.2), *outer[::-1]], TUBE_X, TUBE_Y)
            + turned([(r - 0.1, top - k), *inner, (r + b, top + 0.2), (r - 0.1, top + 0.2)], TUBE_X, TUBE_Y))


def gem(slot) -> export.Stone:
    d, frame, kind = slot
    middle = frame[:3, 3] + frame[:3, 2] * (seats.girdle_height(d, kind) + seats.GEM['girdle'] * d / 2)
    return export.Stone('round', (d,), tuple(middle), tuple(frame[:3, 2]), 'bezel' if kind == 'collet' else 'pave',
                        tuple(frame[:3, 0]))


def solid(cam: camera.Camera, light: bool = False):
    hollow_r, hollow_top = HOLLOW_LIGHT if light else (HOLLOW_R, HOLLOW_TOP)
    setting, seat, bed = pave(cam, hollow_top)
    small = tube()
    heads = cup_wall() + seat + m3d.Manifold.cylinder(TUBE_TOP - 0.5, TUBE_R, TUBE_R, FACETS).translate((TUBE_X, TUBE_Y, 0)) + bar()
    man = heads - wires.finger_hole(BORE) + band(light)
    man -= m3d.Manifold.cylinder(hollow_top, hollow_r, hollow_r, FACETS).translate((0.0, CUP_Y, 0.0))
    man = seats.apply_settings(man, [setting, small], max_faces=None) + bed - lip_rounding() - wires.finger_hole(BORE - 0.004)
    man = solids.only_body(man, 'rg173')
    return wires.one_body(seats.manifold_to_trimesh(man)), [gem(s) for q in (setting, small) for s in q.stones]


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
