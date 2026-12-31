"""rg154 from its one photo: a split ring, one arm a pave row of 13, the other rising to three open petals round a
three-prong stone (US 7).

    python agent/pieces/rg154/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo (rg154.input.png of the known set) or is a named trade rule; none comes from a file of
the piece. `px` constants are photo pixels, all others mm. Z points from the finger through the head, Y along the finger.
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import ConvexHull

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, look, trace, wires
from bench.coil import loft
from bench.piece import Piece
from final_check import ReadStones

PHOTO_PX = 2052                                 # the photo's side: every px reading below is on it
BORE = 17.35                                    # US 7: the order gave no size
BEAD_D = 0.36                                   # the photo's are 32 to 33 px, 0.32; 0.35 is the smallest bead designers cast
                                                # (knowledge vs_designer_files.csv VS-22), 0.37 to 0.45 x stone (PV-040)
BAND_T = 1.08                                   # the arm's side wall seen from above at x = 400 px: 32 px = 1.1
BEAD_HIGH = 0.40                                # over the seat: low and tight on the stones, as the photo has them; the least
                                                # that still holds (seats.RULES bead_height_min)
PAVE_SUNK = 0.10                                # the small stones' girdles stand level with the band's face, not over it
BEAD_APART = 0.50                               # the two beads of a pair: 45 to 53 px between their middles
BEAD_END_IN = 0.03                              # the end pairs stand this much closer to their stones: 424 and 1600 px
PAVE_D, PAVE_N = 0.9, 13                        # 92 px across at pitch 97.5 px: the trade's 0.9 at stone + 0.05
STONE_D = 1.75                                  # 187 px across at 107 px/mm, a calibrated size
LENS_MM = 80.0                                  # lens to finger axis: where the pave pitch reads 0.95. The band's edges alone
                                                # fit 70 to 130 about equally well
ROUND = 0.12                                    # rounding of the outside edges: 13 px between outline and flat
TURN = 96                                       # facets round a full turn of an edge rounding: under 4 degrees each

# The plain band's edges, px. (outer face?, +1 upper / -1 lower side, +1 front / -1 back): points
EDGES = {
    (0, 1, 1): [(1220, 738.5), (1380, 739.5), (1560, 734), (1640, 730), (1700, 726), (1760, 720), (300, 712), (340, 716),
                (400, 721), (480, 728)],
    (1, 1, 1): [(1220, 747), (1380, 745.5), (1560, 741), (1640, 739), (1700, 736), (240, 721.5), (300, 725), (400, 731),
                (480, 735)],
    (0, 1, -1): [(1160, 664), (1300, 667), (1380, 670.5), (1560, 675), (1640, 679), (1700, 683), (400, 672), (480, 667)],
    (1, 1, -1): [(700, 650), (600, 653), (500, 656), (400, 660), (1200, 650), (1300, 653), (1500, 660), (1600, 665)],
    (1, -1, 1): [(1500, 858), (1390, 861), (1600, 853), (1700, 847), (1800, 837), (400, 843), (500, 850), (700, 858),
                 (1200, 864)]}
ROUNDED = {(0, 1, -1), (1, 1, 1)}               # these two are drawn where the rounding starts, inside the true edge
SIDES = (141, 1910)                             # px: the ring's left and right ends
GAPS = (424, 501, 583.5, 671, 764, 857, 957.5, 1055, 1156.5, 1250.5, 1344.5, 1436, 1521, 1600)   # px: x of the bead pairs

HEAD = (1002, 1026.5)                           # px: the middle of the stone's girdle
GIRDLE_Z = 12.2                                 # height over the finger's axis, from the climb of the arm (ARM_RISE); the
                                                # stone's 187 px are 1.75 to 1.77 mm for every height between 12 and 13
PETAL_T = 1.0                                   # measured upright, so 0.82 across on the legs; `light` PETAL_T_LIGHT
PETAL_T_LIGHT, ARM_T_LIGHT = 0.75, 0.85         # taken off the undersides: what the photo shows stays
# The petals, mm out from the head's axis and across: fitted all at once to 16 corners of the three kites and their openings
# (lines laid through the photo's edges and the build's alike, 1.0 px left), with one more unknown, how high they stand.
PETAL = [(0.30, 0.184), (2.609, 1.943), (5.098, 0.0)]     # half outline before rounding
WINDOW = [(0.711, 0.0), (2.209, 0.851), (3.302, 0.0)]     # half outline of the opening
# How the petals stand. Their shine gives the shape: the prong heads are mirror balls, whose brightness tells the tilt of any
# face in the same room. Every petal is brightest (the ball's middle) 430 to 457 px out, where it is level, and passes the
# ball's dark horizon towards the stone. They RISE from the stone: only then does a lens that leans 3.5 degrees find the level
# place 24 px further out on the top petal than on the bottom one. The corners give the height: 1.15 mm from root to crest
# (0.64 to 0.69 +- 0.04 of what the shine alone says, whose scale hangs on how round the prong heads are).
PETAL_RISE = 0.66
PETAL_SLOPE = [(0.95, 0), (1.25, 35), (2.2, 34.5), (2.58, 32.8), (2.77, 30.5), (2.95, 28.1), (3.16, 25.4), (3.33, 23.3),
               (3.51, 20.3), (3.70, 16.5), (3.80, 12.8), (3.90, 10.4), (4.19, 0), (4.64, -14), (5.4, -30)]  # mm out, degrees
# Edges, (across, down) mm. Far from the stone they are crisp, 4 to 5 px from outline to flat; towards it they are broad:
CRISP, BROAD, OPENING = (0.07, 0.07), (0.20, 0.25), (0.12, 0.20)     # 20 px on the petals, 13 px round the openings
CORNER = 0.10                                   # the petals' corners seen from above; the openings' are 0.15
ROOT_CLOSED = 1.27                              # the right petal's opening starts at x = 1140 px, straight behind the prong
PETALS = {'top': 90.0, 'right': 0.0, 'bottom': 270.0}
PRONG_D = 0.53                                  # tapering to 0.46: the photo's are 0.42, the least for a claw is 0.53
                                                # (knowledge/decisions/settings.yaml)
PRONG_START_DEG = 0.0                           # prongs at (1112,1027), (948,928), (947,1116) px: 0, 120, 240 degrees

ARM_LOW = [(170, 900), (200, 921), (240, 941), (280, 956), (320, 969), (400, 989), (500, 1009), (600, 1023), (700, 1033),
           (850, 1043)]                         # px: the arm's lower outline
ARM_W = 0.79                                    # 85 px high at x = 880, and its two rims to the pixel of the outline
# The two sharp lines on the arm's front, px: between them it is flat, outside them two planes fall away to its sides. The
# flat is 64 px high at x = 340 and 40 at 860, its upper plane grows to 26 px and its lower one to 19.
ARM_UPPER_LINE = [(300, 886), (340, 901), (380, 913), (420, 924), (460, 934), (500, 943), (540, 952), (580, 959.5), (620, 965),
                  (650, 968), (700, 973), (740, 977), (780, 980), (820, 982.5), (860, 984)]
ARM_LOWER_LINE = [(220, 919), (260, 939), (300, 954), (340, 965), (380, 974), (420, 981), (460, 988), (500, 993), (540, 998),
                  (580, 1002), (620, 1006), (660, 1010), (700, 1014), (740, 1017.5), (780, 1020), (820, 1023), (860, 1024.5)]
ARM_PLANE_DEEP = 0.20                           # how far these planes fall, never steeper than 45 degrees: hidden from the lens
ARM_ROUND = 0.20                                # the arm's hidden lower edges at the head; ROUND at the back
ARM_PLANES_FROM = (-15.5, -12.5)                # arc mm: the band's round edge turns into the two planes here
ARM_END = (-3.2, -1.2)                          # arc mm: its underside comes level with the head's plate here, no step
ARM_BACK_DEG = -150.0                           # hidden: the arm ends inside the back of the band
ARM_LEAVES = -20.7                              # hidden, arc mm: its outer side leaves the band's side here without a corner
ARM_RISE = (-10.5, 0.0)                          # arc mm: it leaves the finger here. Its shine, read like the petals', gives
                                                # a climb of 12 degrees over the finger's round at 510 to 650 px, 5 at 830
SLOT_ROOT = 0.20                                # the split goes right through where it is this wide; from its fine point to
                                                # there its floor falls away in a quarter round (SLOT_FLOOR under the face)
SLOT_FLOOR = 0.17
SEAT_CONE_DEG = 47.0                            # seats' low angle: 50 matches the pavilion and leaves a metal sliver
# Two hidden posts hold the head off the stones. Arc mm of their middles, and their line: (mm along the finger, over the
# band's face, radius). Each leaves the band's side square to it, below the stones, and turns up under a leg of the top
# petal. They stand here so that a setter gets in: every small stone goes in from above, and a 0.5 mm beading tool reaches
# every bead (NOTES.md 9). 0.6 thick is the least metal under a head.
TIE_AT = (-0.90, 0.90)
TIE = [(0.50, -0.44, 0.36), (0.68, -0.42, 0.33), (0.92, -0.26, 0.30), (1.13, 0.02, 0.30), (1.20, 0.40, 0.30), (1.20, 2.2, 0.30)]

R_OUT = BORE / 2 + BAND_T
PAVE_R = R_OUT - PAVE_SUNK                      # the seats' own radius
MID_R = (BORE + BAND_T) / 2
SEAT_Z = GIRDLE_Z - seats.girdle_height(STONE_D)
PETAL_TOP = SEAT_Z - 0.1                         # the petals' upper face at their roots: the cup's rim clears it by 0.1


# ---------------------------------------------------------------- the camera

def fit_camera(size: int) -> tuple[camera.Camera, float, float]:
    """(camera, band width, rms px). bench.camera.fit_ring needs to see through the finger hole; here the front of the
    band hides it, so the camera is solved from the band's drawn edges and the 14 bead pairs instead."""
    th = np.linspace(0, 2 * np.pi, 1441)
    pitch = seats.pave_pitch(PAVE_D) / PAVE_R
    gaps = (np.arange(PAVE_N + 1) - PAVE_N / 2) * pitch

    def make(p):
        return camera._camera([p[0], p[1], np.log(LENS_MM), p[2], p[3], p[4]], size, p[5])

    def miss(p):
        cam, out = make(p), []
        for key, pts in EDGES.items():
            outer, side, front = key
            r = BORE / 2 + outer * BAND_T
            u, depth = cam.project(np.stack([r * np.sin(th), 0 * th + side * p[6] / 2, r * np.cos(th)], 1))
            u = u[depth * front > 0]
            u, q = u[np.argsort(u[:, 0])], np.array(pts, float)
            true_y = q[:, 1] - (p[7] * cam.px_per_mm if key in ROUNDED else 0)
            out.append(true_y - np.interp(q[:, 0], u[:, 0], u[:, 1]))
        ring = cam.project(np.stack([R_OUT * np.sin(th), 0 * th, R_OUT * np.cos(th)], 1))[0][:, 0]
        r = p[8]                                 # the beads' height: free
        beads = cam.project(np.stack([r * np.sin(gaps), 0 * gaps, r * np.cos(gaps)], 1))[0][:, 0]
        return np.concatenate([*out, [ring.min() - SIDES[0], ring.max() - SIDES[1]], beads - GAPS])
    start = [np.radians(86), np.pi / 2, 90, 1026, 747, np.pi, 1.12, 0.05, R_OUT + 0.3]
    tries = [least_squares(miss, [*start[:5], turn, *start[6:]], loss='soft_l1',
                           x_scale=[.01, .01, 1, 3, 3, .02, .1, .05, .1]) for turn in np.radians([-90, 90])]
    best = min((t for t in tries if make(t.x).rot[2, 2] > 0), key=lambda t: t.cost)      # the pave faces the lens
    rms = float(np.sqrt(np.mean(miss(best.x) ** 2)))
    if rms > 3:
        raise ValueError(f'the camera misses the band by {rms:.1f} px: is this the photo of rg154?')
    return make(best.x), float(best.x[6]), rms


def head_place(cam) -> tuple[float, float]:
    """(x, y) of the head's axis, read at the height of the stone's girdle."""
    return tuple(trace.to_chart(cam, trace.Flat(GIRDLE_Z), [HEAD])[0])


def petal_rise(out) -> np.ndarray:
    """How much higher the petals stand than their roots, `out` mm from the stone's axis."""
    at, slope = np.array(PETAL_SLOPE, float).T
    r = np.linspace(0, at[-1], 1101)
    tilt = np.convolve(np.pad(np.tan(np.radians(np.interp(r, at, slope))), 20, 'edge'), np.ones(41) / 41, 'valid')
    return PETAL_RISE * np.interp(out, r, np.r_[0, np.cumsum((tilt[1:] + tilt[:-1]) / 2 * np.diff(r))])


# ---------------------------------------------------------------- the metal, exact CAD

def about_finger(man: m3d.Manifold) -> m3d.Manifold:
    """From (arc mm at the band's middle radius, along the finger, radius) to the ring."""
    def bend(p):
        a = p[:, 0] / MID_R
        return np.stack([p[:, 2] * np.sin(a), p[:, 1], p[:, 2] * np.cos(a)], 1)
    return man.warp_batch(bend)


def band(width: float) -> m3d.Manifold:
    """The first arm: flat outside, its outside edges rounded; the inside is left for the exact finger hole."""
    low, c = BORE / 2 - wires.BORE_SPARE, ROUND
    a = np.radians(np.linspace(0, 90, TURN // 4 + 1))
    corner = np.stack([R_OUT - c + c * np.cos(a), width / 2 - c + c * np.sin(a)], 1)
    outline = np.vstack([[low, -width / 2], corner[::-1] * [1, -1], corner, [low, width / 2]])
    return m3d.Manifold.revolve(m3d.CrossSection([outline]), 360).rotate((90, 0, 0))


def arm_rise(s):
    """The arm's middle over the band's middle radius; 0.003 under the band where both run together."""
    a, b = ARM_RISE
    k = np.clip((np.asarray(s, float) - a) / (b - a), 0, 1)
    return (PETAL_TOP - 0.02 - BAND_T / 2 - MID_R) * k ** 3 * (10 - 15 * k + 6 * k * k) - 0.003


def arm_line(cam, head, width) -> tuple[np.ndarray, np.ndarray]:
    """(arc mm, middle along the finger). The photo's lower outline is the lower edge of the arm's outer face: read at
    that edge's own height, which rises towards the head."""
    pts = []
    for px in ARM_LOW:
        s = -6.0
        for _ in range(12):
            r = MID_R + float(arm_rise(s)) + BAND_T / 2
            got = trace.to_chart(cam, trace.Finger(r), [px])[0]
            s = got[0] / r * MID_R
        pts.append((s, got[1]))
    pts = np.array(pts)
    pts[:, 1] += ARM_W / 2 * np.hypot(1, np.gradient(pts[:, 1], pts[:, 0]))
    back = np.radians(ARM_BACK_DEG) * MID_R
    from scipy.interpolate import PchipInterpolator, UnivariateSpline
    hidden = -(width - ARM_W) / 2 + 0.01                               # both outer sides in one
    s = np.linspace(back, head[0], 300)
    v = PchipInterpolator([back, ARM_LEAVES, *pts[:, 0], head[0]], [hidden, hidden, *pts[:, 1], pts[-1, 1] - 0.02])(s)
    return s, UnivariateSpline(s, v, s=len(s) * 0.004 ** 2, k=3)(s)          # one clean curve within 0.004 mm of the trace


def smooth(x, a: float, b: float):
    """0 at a, 1 at b, level at both."""
    k = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return k ** 3 * (10 - 15 * k + 6 * k * k)


def arm_planes(cam, s: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Widths of the plane below and above the arm's flat, mm, at every s: from the two lines on the photo."""
    out = []
    half = ARM_W / 2 * np.hypot(1, np.gradient(v, s))
    for line, sign in ((ARM_LOWER_LINE, -1), (ARM_UPPER_LINE, 1)):
        at = []
        for px in line:
            where = -6.0
            for _ in range(12):
                r = MID_R + float(arm_rise(where)) + BAND_T / 2
                got = trace.to_chart(cam, trace.Finger(r), [px])[0]
                where = got[0] / r * MID_R
            at.append((where, (np.interp(where, s, v) + sign * np.interp(where, s, half) - got[1]) * sign))
        at = np.array(at)
        fit = np.polynomial.Polynomial.fit(at[:, 0], at[:, 1], 3)      # one quiet line through the readings
        w = fit(np.clip(s, at[0, 0], at[-1, 0]))
        k = smooth(s, *ARM_PLANES_FROM)
        out.append(np.maximum(ROUND + (w - ROUND) * k, 0.05))
    return out[0], out[1]


def arm(s: np.ndarray, v: np.ndarray, thick: float, planes, plate: float) -> m3d.Manifold:
    """The second arm: a strip that leaves the band at the side and rises to the head, flat in front between two planes."""
    rise = arm_rise(s)
    mid = np.stack([(MID_R + rise) * np.sin(s / MID_R), v, (MID_R + rise) * np.cos(s / MID_R)], 1)
    along = np.gradient(mid, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    up = np.stack([-along[:, 2], 0 * s, along[:, 0]], 1)
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    up *= np.sign((up * mid).sum(1, keepdims=True))
    side = np.cross(up, along)
    side *= np.sign(side[:, 1:2])                                     # towards +y: the upper plane's side
    # `thick` on the way up, the band's own thickness where the two run together, just inside the head's plate at its end
    k = np.clip(rise / rise.max(), 0, 1)
    under = BAND_T - (BAND_T - thick) * k
    under += (plate - 0.05 - under) * smooth(s, *ARM_END)
    under = (under - BAND_T / 2)[:, None]
    r = (0.03 + (ARM_ROUND - 0.03) * smooth(s, ARM_RISE[0], -5.0))[:, None]    # square where the finger hole cuts it: no notch
    spare = 0.05 * (1 - smooth(s, ARM_RISE[0], -5.0))[:, None]          # just inside the finger hole, cut off exactly
    flat = smooth(s, *ARM_PLANES_FROM)[:, None]
    deep = ROUND + (ARM_PLANE_DEEP - ROUND) * flat
    a = np.radians(np.linspace(0, 90, TURN // 4 + 1))
    line = a / a[-1]
    corners = [(sx, sy, t, q) for sx, sy, back in ((1, 1, 0), (-1, 1, 1), (-1, -1, 0), (1, -1, 1))
               for t, q in list(zip(a, line))[::-1 if back else 1]]
    rings = np.empty((len(s), len(corners), 3))
    for i, (sx, sy, t, q) in enumerate(corners):
        if sy > 0:                                                    # from the side (q = 0) to the flat (q = 1)
            w = planes[1 if sx > 0 else 0][:, None]
            x = sx * (ARM_W / 2 - w * ((1 - np.cos(t)) * (1 - flat) + q * flat))
            y = BAND_T / 2 - np.minimum(deep, np.maximum(w, 0.05)) * ((1 - np.sin(t)) * (1 - flat) + (1 - q) * flat)
        else:
            x = sx * (ARM_W / 2 - r + r * np.cos(t))
            y = -(under - r + r * np.sin(t)) - spare
        rings[:, i] = mid + side * x + up * y
    try:
        return loft(rings)
    except ValueError:
        return loft(rings[:, ::-1])


def crotch(width: float, s: np.ndarray, v: np.ndarray) -> m3d.Manifold:
    """The floor of the split: a hollow that starts as a fine point, breaks through to the finger where the slot is wide
    enough to cast and polish, and there runs out into the slot's two walls. No step, no edge across the slot."""
    top_edge = v + ARM_W / 2 * np.hypot(1, np.gradient(v, s))
    slot = -width / 2 - top_edge
    way = np.flatnonzero(s < ARM_RISE[1] - 2)
    start, end = np.interp((0.0, SLOT_ROOT), slot[way], s[way])
    if not start < end < ARM_RISE[1]:
        raise ValueError('the two arms never part: check ARM_LOW')
    high = R_OUT - SLOT_FLOOR
    full, low = high - BORE / 2, BORE / 2 - 0.2                        # cut off exactly by the finger hole
    turn = np.linspace(-np.pi / 2, np.pi / 2, 49)
    rings = []
    for k in np.linspace(-1.0, 0.995, 120):                           # 0: the fine point; 0.7: through; 1: nothing left
        x = start + (end - start) * k / 0.7
        deep = full * k * k / (1 - k * k) * 1.04 if k > 0 else 0.0
        a, b = np.interp(x, s, top_edge), -width / 2                  # the slot's two walls
        half = max((b - a) / 2, 0.0)
        across = np.r_[-half - 0.05, half * np.sin(turn), half + 0.05] + (a + b) / 2
        h = np.r_[high, np.maximum(high - deep * (1 - np.sin(turn) ** 4) ** 0.25, low), high]                # a full round: the slot is as wide below as above
        rings.append([[x, across[0], low - 0.1], [x, across[-1], low - 0.1], *np.c_[np.full(51, x), across, h][::-1]])
    rings = np.array(rings)
    try:
        man = loft(rings)
    except ValueError:
        man = loft(rings[:, ::-1])
    return about_finger(man)


def head_plate(head, thick: float) -> m3d.Manifold:
    """Three open petals and the core under the stone as one plate, built flat from convex bodies, then risen."""
    import shapely
    from shapely.affinity import rotate

    def fall(edge, depth):                                        # how far an edge stands back at this depth: a quarter round
        across, down = edge
        return across * (1 - np.sqrt(1 - (1 - np.clip(depth / down, 0, 1)) ** 2))

    def kite(half, near, far, corner, grow, closed=None):
        """The outline (root, corner, tip) with its two near and two far edges moved in, or out for an opening."""
        root, mid, tip = np.array(half)
        lines = []
        for a, b, d0, d1 in ((root, mid, near[0], near[1]), (mid, tip, far, far)):
            across = np.array([-(b - a)[1], (b - a)[0]]) / np.hypot(*(b - a)) * grow
            lines.append((a + across * d0, b + across * d1))
        (a, b), (c, d) = lines
        corner_at = a + (b - a) * np.linalg.solve(np.stack([b - a, c - d], 1), c - a)[0]
        start = a - (b - a) * (a[1] / (b - a)[1]) if closed is not None or not root[1] else a
        end = c + (d - c) * (c[1] / (c - d)[1])
        shape = shapely.Polygon([start, corner_at, end, corner_at * [1, -1], start * [1, -1]] if start[1] > 1e-9
                                else [start, corner_at, end, corner_at * [1, -1]])
        if closed is not None:
            shape = shape.intersection(shapely.box(closed - near[0], -9, 9, 9))
        return shape.buffer(-corner, join_style='mitre').buffer(corner, 12)

    def body(levels):                                             # levels: (z, outline), convex
        return m3d.Manifold.hull_points(np.vstack([np.c_[np.array(o.exterior.coords)[:-1], np.full(len(o.exterior.coords) - 1, z)]
                                                   for z, o in levels]))
    turns = np.linspace(0, np.pi / 2, 9)
    top = np.unique(np.round(np.concatenate([e[1] * (1 - np.cos(turns)) for e in (CRISP, BROAD, OPENING)]), 4))
    low = thick - CRISP[1] * (1 - np.cos(turns))
    plan, plate, cuts = [], [], []
    for name, turn in PETALS.items():
        def at(outline):
            return rotate(outline, turn, origin=(0, 0))
        def petal(depth, under=False):
            crisp = fall(CRISP, thick - depth if under else depth)
            near = crisp if under else fall(BROAD, depth)
            return at(kite(PETAL, (near, crisp + (near - crisp) * 0.6), crisp, CORNER, -1))

        def opening(depth, under=False):
            crisp = fall(CRISP, thick - depth if under else depth)
            near = crisp if under else fall(OPENING, depth)
            return at(kite(WINDOW, (near, near), crisp, 0.15, 1, ROOT_CLOSED if name == 'right' else None))
        plan.append(petal(thick / 2))
        plate.append(body([(-d, petal(d)) for d in top] + [(-d, petal(d, True)) for d in low]))
        levels = [(0.2, opening(0))] + [(-d, opening(d)) for d in top] + [(-d, opening(d, True)) for d in low[::-1]]
        levels += [(-thick - 0.2, opening(thick, True))]
        cuts += [body(levels[k:k + 2]) for k in range(len(levels) - 1)]
    core = shapely.Point(0, 0).buffer(STONE_D / 2, 48)
    plan = shapely.union_all([*plan, core])
    roots = plan.buffer(0.17, 16).buffer(-0.17, 16).difference(plan)      # small fillets where the petals meet
    plate.append(body([(-0.05, core.buffer(-0.05)), (-0.10, core), (-thick, core)]))
    for piece in getattr(roots, 'geoms', [roots]):
        if piece.area > 1e-3:
            ring = np.array(piece.buffer(0.01).exterior.coords)[:-1]
            plate.append(m3d.Manifold.extrude(m3d.CrossSection([ring], m3d.FillRule.EvenOdd), thick - BROAD[1]).translate((0, 0, -thick)))
    flat = (m3d.Manifold.batch_boolean(plate, m3d.OpType.Add) - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add))
    flat = flat.simplify(0.0005).refine_to_length(0.10)

    def dish(p):
        out = np.maximum(np.abs(p[:, 0]), np.abs(p[:, 1]))            # along whichever petal the point belongs to
        return np.stack([p[:, 0] + head[0], p[:, 1] + head[1], p[:, 2] + PETAL_TOP + petal_rise(out)], 1)
    return flat.warp_batch(dish)


# ---------------------------------------------------------------- settings, exact CAD

def centre(head, thick: float) -> seats.Setting:
    under = PETAL_TOP - thick                # the core's underside: cup and prongs end level with it
    cup = SEAT_Z - under
    setting = seats.prong_head(STONE_D, seats.frame_at((*head, under), (0, 0, 1)), n_prongs=3, sink=0.0, style='tapered', prong_d=PRONG_D,
                               cup_height=cup, start_deg=PRONG_START_DEG, cone_half_angle_deg=SEAT_CONE_DEG)
    bore = seats.RULES['hole_ratio'] * STONE_D / 2                # the light hole right through: the core is dished below
    setting.cutters.append(m3d.Manifold.cylinder(1.0, bore, bore, 128).translate((*head, under - 0.5)))
    setting.retainers = [r.trim_by_plane((0, 0, 1), under + 0.02) for r in setting.retainers]
    return setting


def m3d_turn(angle: float) -> np.ndarray:
    """3 x 3: a turn about the finger that adds `angle` to arctan2(x, z)."""
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def pave() -> seats.Setting:
    frame = np.eye(4)
    frame[:3, :3] = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]]).T        # u runs round the finger from the head
    patch = seats.SurfacePatch('cylinder', frame, PAVE_N * seats.pave_pitch(PAVE_D), PAVE_D, PAVE_R)
    field = seats.pave_field(patch, PAVE_D, layout='rail', plate=None, bead_height=seats.pave_bead_height(PAVE_D),
                            clearance=0.5, karat=18, cone_half_angle_deg=SEAT_CONE_DEG)
    # pave_field mills the whole row down to the seats: here only a round pocket for each stone goes under the band's face
    wide = PAVE_D / 2 + 0.005                                          # it fits the stone: no nook is left beside the beads
    low = PAVE_D / 2 - seats.girdle_height(PAVE_D) * np.tan(np.radians(SEAT_CONE_DEG))      # the seat's own cone, carried up
    pocket = (m3d.Manifold.cylinder(PAVE_SUNK, low, wide, 96)
              + m3d.Manifold.cylinder(0.5, wide, circular_segments=96).translate((0, 0, PAVE_SUNK)))
    field.cutters[0] = m3d.Manifold.batch_boolean([seats.place(pocket, f) for f in field.meta['seat_frames']], m3d.OpType.Add)
    # pave_field has one bead for every stone of a size, 0.45 here: the photo's own size goes on the same places
    pin = seats.cq_to_manifold(seats.bead_pin(BEAD_D, BEAD_HIGH, seats.RULES['bead_embed']),
                               seats.bead_tess(BEAD_D)[0], 0.1)          # 6 degrees a facet: a round dome
    turns = [np.arctan2(f[0, 3], f[2, 3]) for f in field.meta['bead_frames']]
    for f, turn in zip(field.meta['bead_frames'], turns):
        f[1, 3] = np.sign(f[1, 3]) * BEAD_APART / 2
        if abs(turn) > max(turns) - 1e-6:                             # an end pair, turned a little about the finger
            f[:3] = m3d_turn(-np.sign(turn) * BEAD_END_IN / PAVE_R) @ f[:3]
    field.retainers = [m3d.Manifold.batch_boolean([seats.place(pin, f) for f in field.meta['bead_frames']], m3d.OpType.Add)]
    field.meta['bead_d'] = BEAD_D
    return field


def _hull(points) -> m3d.Manifold:
    """The convex hull on one thread (Qhull): Manifold's own orders its faces differently from run to run, and the
    posts built of it then differed by a vertex, so the same order did not give the same file."""
    hull = ConvexHull(points)
    faces = hull.simplices.copy()
    a, b, c = (points[faces[:, k]] for k in range(3))
    inward = np.einsum('ij,ij->i', np.cross(b - a, c - a), hull.equations[:, :3]) < 0
    faces[inward] = faces[inward, ::-1]
    used, faces = np.unique(faces, return_inverse=True)
    return m3d.Manifold(m3d.Mesh64(points[used], faces.reshape(-1, 3).astype(np.uint64)))


def ties(clear: list) -> m3d.Manifold:
    """Two hidden round posts from the band's side into the top petal's legs: the head cannot bend down on the stones.
    `clear`: the small stones' seats, which the posts' feet may not fill."""
    from scipy.interpolate import PchipInterpolator
    line = np.array(TIE)
    way = np.r_[0, np.cumsum(np.hypot(*np.diff(line[:, :2], axis=0).T))]
    line = np.vstack([PchipInterpolator(way, line)(np.linspace(0, way[-2], 49)), line[-1]])     # one smooth curve
    posts = []
    for arc in TIE_AT:
        a = arc / R_OUT
        out = np.array([np.sin(a), 0, np.cos(a)])
        foot = R_OUT * out
        balls = []
        for y, up, r in line:                                         # square to the band while low, then straight up
            at = foot + out * min(up, 0) + [0, y, max(up, 0)]
            balls.append(np.asarray(m3d.Manifold.sphere(r, 96).translate(tuple(at)).to_mesh64().vert_properties)[:, :3])
        posts += [_hull(np.vstack(balls[k:k + 2])) for k in range(len(balls) - 1)]
    return m3d.Manifold.batch_boolean(posts, m3d.OpType.Add) - m3d.Manifold.batch_boolean(clear, m3d.OpType.Add)


def gems(settings) -> list[export.Stone]:
    out = []
    for setting in settings:
        for d, f, kind in setting.stones:
            up = seats.girdle_height(d, kind) + seats.GEM['girdle'] * d / 2     # export places a stone by its girdle's middle
            out.append(export.Stone('round', (d,), tuple(f[:3, 3] + f[:3, 2] * up), tuple(f[:3, 2]), 'prong' if d > 1 else 'pave'))
    return out


def solid(cam, width: float, light: bool = False) -> tuple:
    """(the finished metal, its stones)."""
    head = head_place(cam)
    s, v = arm_line(cam, head, width)
    petal_t, arm_t = (PETAL_T_LIGHT, ARM_T_LIGHT) if light else (PETAL_T, BAND_T)
    settings = [centre(head, petal_t), pave()]
    man = m3d.Manifold.batch_boolean([band(width), arm(s, v, arm_t, arm_planes(cam, s, v), petal_t), crotch(width, s, v), head_plate(head, petal_t)], m3d.OpType.Add)
    man = seats.apply_settings(man, settings, max_faces=None)
    bodies = (man + ties(settings[1].cutters) - wires.finger_hole(BORE)).simplify(0.0002).decompose()
    metal = seats.manifold_to_trimesh(sum(bodies[1:], bodies[0]))
    metal = seats.manifold_to_trimesh(seats.trimesh_to_manifold(metal).simplify(0.0001))   # welded again: no needle is left
    return wires.one_body(metal), gems(settings)


# Counted on the photo, apart from PAVE_N: one stone in the head; in the band 5 small ones left of the top petal, 3 in its
# opening (one whole, two cut by the petal's legs) and 5 right of it. The 14 pairs of beads in GAPS agree.
PHOTO_STONES = [ReadStones('centre', 'round', 1, STONE_D), ReadStones('accent', 'round', 5 + 3 + 5, PAVE_D)]


def build(photo: Path, light: bool = False) -> Piece:
    """The piece from its photo alone (engine/bench/piece.py): writes and renders nothing."""
    size = camera.photo_mask(photo).shape
    if tuple(size) != (PHOTO_PX, PHOTO_PX):
        raise ValueError(f'the px readings are of the {PHOTO_PX} px photo of rg154; this one is {size[1]} x {size[0]}')
    cam, width, _ = fit_camera(PHOTO_PX)
    metal, stones = solid(cam, width, light)
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg154')
    return Piece(metal, stones, order, cam, list(PHOTO_STONES))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(Path(photo))
    cam = piece.camera
    cam.save(out / 'camera.json')
    over = look.outline(photo, cam, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(piece.metal, look.gems(piece.stones), cam, out / 'views', 'rose')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit('usage: build.py photo.png out/')
    raise SystemExit(main(*sys.argv[1:3]))
