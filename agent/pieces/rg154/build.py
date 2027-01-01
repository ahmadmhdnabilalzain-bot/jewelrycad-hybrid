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
import trimesh
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import rays
import seats
from bench import camera, checklist, look, trace, wires
from bench.coil import loft
from bench.piece import Piece
from final_check import ReadStones

PHOTO_PX = 2052                                 # the photo's side: every px reading below is on it
BORE = 17.35                                    # US 7: the order gave no size
KARAT = 18                                      # the order's
BEAD_D = 0.36                                   # the photo's are 32 to 33 px, 0.32; 0.35 is the smallest bead designers cast
                                                # (knowledge vs_designer_files.csv VS-22), 0.37 to 0.45 x stone (PV-040)
BAND_T = 1.08                                   # the arm's side wall seen from above at x = 400 px: 32 px = 1.1
BEAD_HIGH = 0.40                                # over the seat: low and tight on the stones, as the photo has them; the least
                                                # that still holds (seats.RULES bead_height_min)
RECESS, RECESS_FLOOR = (0.67, 0.965), 0.025     # each stone lies in a recess of its own with a crisp step round it: mm round the finger and
                                                # across, and deep. The photo: a thin flat line just past the stone, a round corner,
                                                # and it dies into the beads. At 0.06 deep the step showed as a black frame
RECESS_CORNER, RECESS_SLOPE = 0.10, 0.0125      # its corners seen from above; its walls lean out by 45 degrees
BETWEEN, BETWEEN_FLOOR = 0.50, 0.06             # between two stones a channel, its edges hidden under the beads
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
PETAL_T = 1.0                                   # measured upright, so 0.82 across on the legs
SLIM = 0.05                                     # `light`: so much less, square to the skin, under the petals and the arm and all round the
                                                # outside of the band behind the row. No view shows it (bench.shown_loss: from 0.06 on)
SLIM_FROM = {1: (48, 75), -1: (100, 118)}       # degrees from the head, right and left: from the row's end, and behind the split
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
PETAL_SLOPE = [(1.04, 0), (1.25, 37), (2.2, 34.5), (2.58, 32.8), (2.77, 30.5), (2.95, 28.1), (3.16, 25.4), (3.33, 23.3),
               (3.51, 20.3), (3.70, 16.5), (3.80, 12.8), (3.90, 10.4), (4.19, 0), (4.64, -14), (5.4, -30)]  # mm out, degrees
# Edges, mm across and down: flat polished planes between two sharp lines, as the photo draws them. 7 to 8 px wide round the
# petals, 10 to 12 round the openings, 20 beside the stone; the lower petal's tip turns down in a small
# second face, whose inner line stands 28 px from the point.
CRISP, BROAD, OPENING = 0.065, 0.20, 0.09
TIP_FACE = {'bottom': 0.27}                     # the second face at the lower petal's tip: 28 px long
ROOT_EASE, ROOT_SLOPE = (0.62, 1.42), 0.10      # from here on the petals' upper faces are as the shine tells; nearer to the stone they
                                                # run on under it in one long hollow curve that ends this steep: no bend beside the stone
ARM_DIP, ARM_DIP_FROM = 0.08, (0.60, 3.2)       # the other arm's face sinks this much under the stone: mm deep, mm from its axis
UNDER_DIES = 0.46                               # the lower plane of the inner sides starts this far along them, outside the hub
PETAL_FILLET, HUB_FILLET = 0.17, 0.60           # the hollow corners between two petals, and on the left between petals and claws; core and
                                                # claws have one line round them, so the outline swings only once on each side
CORNER = 0.10                                   # the petals' corners seen from above; the openings' are 0.15
HUB_ROUND, HUB_ROUND_FROM = 0.08, (0.80, 0.50)   # the hub's upper edge on the left, over the arm, is rolled: radius, growing to it along this way
BEVEL_STARTS_DEG = 12.0                         # how steeply that opening's bevel grows out of the side
ROOT_CLOSED = 1.305                             # the right petal's opening starts straight behind the prong, as in the photo, whose foot stands wholly
                                                # on the plate: this side of the opening has no bevel, or the bevel cuts under the claw
PETALS = {'top': 90.0, 'right': 0.0, 'bottom': 270.0}
PRONG_D = 0.53                                  # tapering to 0.46: the photo's are 0.42, the least for a claw is 0.53
                                                # (knowledge/decisions/settings.yaml)
PRONG_OUT = 0.07                                # further out than the rule's place: the photo's claws hardly reach over the stone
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
ARM_PLANES_FROM = (-20.7, -8.5)                 # arc mm: the band's round edge turns into the two planes, slowly: a short turn shows as a ripple
ARM_END = (-3.2, -1.2)                          # arc mm: its underside comes level with the head's plate here, no step
ARM_BACK_DEG = -150.0                           # hidden: the arm ends inside the back of the band
ARM_LEAVES = -20.7                              # hidden, arc mm: its outer side leaves the band's side here without a corner
ARM_RISE = (-10.5, 0.0)                          # arc mm: it leaves the finger here. Its shine, read like the petals', gives
                                                # a climb of 12 degrees over the finger's round at 510 to 650 px, 5 at 830
ARM_SUNK = 0.0008                               # so little that no crease shows where the arm comes out of the band
SLOT_ROOT = 0.20                                # the split goes right through where it is this wide; from its fine point to
                                                # there its floor falls away in a quarter round (SLOT_FLOOR under the face)
SLOT_FLOOR = 0.17
SEAT_CONE_DEG = 47.0                            # seats' low angle: 50 matches the pavilion and leaves a metal sliver
# Two hidden legs hold the head off the stones. Each swells out of the band's flank, flush all round, and rises in one sweep
# under a leg of the top petal. They stand here so that a setter gets in: every small stone goes in from above, and a 0.5 mm
# beading tool reaches every bead (NOTES.md 9). 0.6 thick is the least metal under a head.
LEG_AT = (-0.92, 0.92)                          # arc mm of their middles
BENCH = ('Cast only the two files named PART 1 OF 2 ring and PART 2 OF 2 flower, set the row, then join them. The file named '
         'JOINED - NOT FOR CASTING shows the finished ring. Reason: with the flower on, 10 of the 28 beads of the row cannot be reached.',
         'Before casting, look at the wax under a loupe along both sides of the row: the wall beside each small stone is 0.37 mm, and '
         'thins to 0.11 mm at its upper edge. A wall that is torn, bent or not filled there means a new wax.',
         'The beads of the row are 0.36 mm thick, under the 0.5 mm that some casting services ask: cast only when the caster has '
         'confirmed them in writing.',
         'First set and tighten the 13 stones of the row: without the flower a 0.5 mm pusher reaches all 28 beads with '
         '0.29 mm or more to spare, in both weights. The two stones behind the legs (sixth and eighth from the left) go in leaning, with 0.1 mm to spare.',
         'Before the dry fit run a 0.45 drill through each peg hole by hand, no deeper than drawn (about 0.45 mm): such small holes often '
         'do not cast clean. At the outer side of the left and right petal keep the laser low, 0.27 to 0.30 mm of wall there.',
         'Then put the flower on, straight down, dry first. It goes on in one place only: the 0.40 mm pegs on the two legs slide into the '
         '0.45 mm blind holes under the upper petal, and the tongue on the end of the arm rises into the notch in the core. It is home when the '
         'shoulders of both legs lie against the petal. Do not force it, and do not cut the pegs.',
         'Weld by laser, no flame: the row is set. First three tacks, in this order: underneath where the arm meets the core, the outer '
         'side of the left leg, the outer side of the right leg. Look again that the flower sits level and home. Then close the seam at the arm, '
         'then go round each leg with a fillet 0.2 mm high and 0.2 mm wide, so that no sharp corner is left under the petal; where the petal '
         'ends sooner, up to its edge. Fill the seam at the arm and polish it away. The beam reaches the seams\' outer lines only, not the pegs.',
         'The faces that meet measure about 1.8 mm2 together, pegs and tongue included. Only the shoulders of the legs touch (0.35 mm2); '
         'everywhere else a gap of 0.005 to 0.05 mm is left.',
         'Set the centre stone last.',
         'For the wearer: the petals are fine and can bend if they catch on cloth. A pull of about 3.8 N at the tip of a petal (light '
         'version 3.4 N) starts to bend it: a sum, not a test. Take the ring off for sport and sleep.',
         'How much, for scale. All three by the same sum, 18k as cast at 90 MPa: a pull at a petal\'s tip starts to bend it at 3.8 N '
         '(light version 3.4 N); a push at the tip of a round claw 1.0 mm thick and 3 mm high at 2.9 N; a sideways pull on the stone of a '
         'solitaire, 5 mm over a shoulder of 1.7 x 1.7 mm, at 14.7 N. The yield value is unproven, so these compare and promise nothing.',
         'Recommended, not a promise: age harden the flower before it is joined.')
LEG_R = 0.31                                   # half its thickness
LEG_LOW = -0.95                                # so far under the band's face it has sunk wholly into the flank: no end stands proud
LEG_FACE = 0.83                                # where its middle passes the face, along the finger
LEG_RUN_OUT = 0.65                             # how steeply it leaves the flank at that point
LEG_TOP = (1.6, 1.22)                          # from this height on it stands upright, so far along the finger
LEG_FILLET, LEG_SUNK = 0.10, 0.015             # radius of the fillet to the flank, which it meets at 32 degrees: one clean line
# The seam of the two castings, all of it hidden: a peg on each leg goes into a blind hole in the petal, the leg's shoulder round it
# stops against the petal's underside; the arm's end carries a tongue that rises into a notch in the hub, open only downwards.
PEG_R, PEG_LONG = 0.20, 0.42                   # a thicker one leaves the petal under 0.24 mm beside its hole
PEG_OFF = 0.08                                 # it stands this much off the leg's middle, to the low side of the sloping shoulder: on the
                                               # high side the corner between them is then wide enough for every printer
PEG_ROOM, PEG_DEEPER = 0.025, 0.05             # room round peg and tongue, and over the peg: the shoulder touches first
HUB_FACE = -0.86                                # x of the hub's flat side where the arm ends
TONGUE_X = 0.10                                # mm the tongue goes into the hub: over 0.3 of the hub's wall stays. All its sides slope, so
                                               # no square corner is there to fill in the casting and jam it. (along the finger, height):
TONGUE_FOOT, TONGUE_TIP = ((-2.04, -1.48), (11.00, 11.55)), ((-1.92, -1.60), (11.08, 11.45))   # the arm's end shows all round it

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
    tilt = np.convolve(np.pad(np.tan(np.radians(np.interp(r, at, slope))), 40, 'edge'), np.ones(81) / 81, 'valid')
    return PETAL_RISE * np.interp(out, r, np.r_[0, np.cumsum((tilt[1:] + tilt[:-1]) / 2 * np.diff(r))])


# ---------------------------------------------------------------- the metal, exact CAD

def root_face(out) -> np.ndarray:
    """How the petals' upper faces lie beside the stone, on the same scale as petal_rise and one with it from ROOT_EASE on."""
    a, b = ROOT_EASE
    r = np.linspace(0, 5.4, 1101)
    steep = np.gradient(petal_rise(r), r)
    k = np.clip((r - a) / (b - a), 0, 1)
    steep = np.where(r < b, np.where(r < a, 0, ROOT_SLOPE + (np.interp(b, r, steep) - ROOT_SLOPE) * k), steep)
    z = np.r_[0, np.cumsum((steep[1:] + steep[:-1]) / 2 * np.diff(r))]
    return np.interp(out, r, z + petal_rise(b) - np.interp(b, r, z))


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
    """The arm's middle over the band's middle radius; ARM_SUNK under the band where both run together."""
    a, b = ARM_RISE
    k = np.clip((np.asarray(s, float) - a) / (b - a), 0, 1)
    return (PETAL_TOP - 0.02 - BAND_T / 2 - MID_R) * k ** 3 * (10 - 15 * k + 6 * k * k) - ARM_SUNK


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
    hidden = -(width - ARM_W) / 2 + 0.001                              # both outer sides in one
    s = np.linspace(back, head[0], 420)
    v = PchipInterpolator([back, ARM_LEAVES, *pts[:, 0], head[0]], [hidden, hidden, *pts[:, 1], pts[-1, 1] - 0.02])(s)
    clean = UnivariateSpline(s, v, s=len(s) * 0.004 ** 2, k=3)(s)             # one clean curve within 0.004 mm of the trace
    return s, np.where(s < ARM_LEAVES, np.maximum(clean, hidden), clean)     # its hidden end never pokes out of the band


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
    under += (plate - 0.065 - under) * smooth(s, *ARM_END)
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
    dip = ARM_DIP * (1 - smooth(np.abs(s[-1] - s), *ARM_DIP_FROM))
    for i, (sx, sy, t, q) in enumerate(corners):
        if sy > 0:                                                    # from the side (q = 0) to the flat (q = 1)
            w = planes[1 if sx > 0 else 0][:, None]
            x = sx * (ARM_W / 2 - w * ((1 - np.cos(t)) * (1 - flat) + q * flat))
            y = BAND_T / 2 - np.minimum(deep, np.maximum(w, 0.05)) * ((1 - np.sin(t)) * (1 - flat) + (1 - q) * flat) - dip[:, None]
        else:
            x = sx * (ARM_W / 2 - r + r * np.cos(t))
            y = -(under - r + r * np.sin(t)) - spare
        rings[:, i] = mid + side * x + up * y
    try:
        return loft(rings)
    except ValueError:
        return loft(rings[:, ::-1])


def slimmer(ring: m3d.Manifold, width: float) -> m3d.Manifold:
    """The light version's band: its outside drawn in by SLIM behind the row, fading in over some 20 degrees."""
    def draw_in(p):
        a, rad, y = np.degrees(np.arctan2(p[:, 0], p[:, 2])), np.hypot(p[:, 0], p[:, 2]), p[:, 1]
        k = np.where(a > 0, smooth(a, *SLIM_FROM[1]), smooth(-a, *SLIM_FROM[-1]))
        up, side = rad - (R_OUT - ROUND), np.abs(y) - (width / 2 - ROUND)          # over the rounding's middle
        n = np.stack([np.maximum(up, 0), np.maximum(side, 0)], 1)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), ROUND / 2)            # inside the metal nothing moves far
        new = (rad - SLIM * k * n[:, 0]) / np.maximum(rad, 1e-9)
        return np.stack([p[:, 0] * new, y - np.sign(y) * SLIM * k * n[:, 1], p[:, 2] * new], 1)
    return ring.refine_to_length(0.25).warp_batch(draw_in)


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
        deep = full * k ** 4 / (1 - k * k) * 2.21 if k > 0 else 0.0   # shallow as long as the slot is too narrow to cast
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


def in_strips(man: m3d.Manifold, at) -> m3d.Manifold:
    """The same body with the faces of each petal cut straight across at every `at` mm out: bent afterwards, every strip
    stays straight. Triangles laid at random tip sideways instead, and a polished face shows it as a wavy line."""
    mesh = man.to_mesh64()
    v, f = np.array(mesh.vert_properties[:, :3]), np.array(mesh.tri_verts, np.int64)
    for axis in (0, 1):
        for level in np.r_[-np.array(at)[::-1], at]:
            h = v[:, axis] - level
            h[np.abs(h) < 0.004] = 0                                  # a corner this near: the cut goes through it, no sliver beside it
            s = np.sign(h).astype(int)
            cut = (s[f].min(1) < 0) & (s[f].max(1) > 0)
            new, pts = {}, []

            def middle(a, b):
                """The new corner on this edge; None where the edge does not cross here, or only on another petal's side."""
                if s[a] * s[b] >= 0:
                    return None
                key = (min(a, b), max(a, b))
                if key not in new:
                    a, b = key
                    q = v[a] + (v[b] - v[a]) * (h[a] / (h[a] - h[b]))
                    q[axis] = level
                    new[key] = None if abs(q[1 - axis]) > abs(level) else len(v) + len(pts)
                    if new[key] is not None:
                        pts.append(q)
                return new[key]
            out = [f[~cut]]
            for tri in f[cut]:
                mids = [middle(tri[k], tri[(k + 1) % 3]) for k in range(3)]
                have = [k for k in range(3) if mids[k] is not None]
                if not have:
                    out.append(tri[None])
                elif len(have) == 1:                                  # from the opposite corner: two halves
                    a, b, c = np.roll(tri, -have[0])
                    out.append([[a, mids[have[0]], c], [mids[have[0]], b, c]])
                else:                                                 # one corner cut off
                    k = have[1] if (have[0] + 1) % 3 == have[1] else have[0]      # the corner between the two cut edges
                    a, b, c = np.roll(tri, -k)
                    m, n = mids[k], mids[k - 1]
                    out.append([[a, m, n], [m, b, c], [m, c, n]])
            v, f = np.vstack([v, *[q[None] for q in pts]]), np.vstack(out)
    got = m3d.Manifold(m3d.Mesh64(vert_properties=v, tri_verts=f.astype(np.uint64)))
    if got.status() != m3d.Error.NoError or abs(got.volume() - man.volume()) > 1e-4:
        raise ValueError(f'the cut into strips changed the body: {got.status()}')
    return got


def head_plate(head, thick: float, rolled_hub: bool = True) -> m3d.Manifold:
    """Three open petals and the core under the stone as one plate, built flat from convex bodies, then risen."""
    import shapely
    from shapely.affinity import rotate

    def rounded(half, corner, closed=None):
        """The whole outline from its upper half (root, corner, tip), its corners rounded."""
        half = np.array(half)
        shape = shapely.Polygon(np.vstack([half, (half * [1, -1])[::-1]])).buffer(0)
        if closed is not None:
            shape = shape.intersection(shapely.box(closed, -9, 9, 9))
        return shape.buffer(-corner, join_style='mitre').buffer(corner, 16)

    def block(outline, low, high):
        ring = np.array(outline.exterior.coords)[:-1]
        return m3d.Manifold.extrude(m3d.CrossSection([ring], m3d.FillRule.EvenOdd), high - low).translate((0, 0, low))

    def plane(solid, across, at, wide):
        """A filed plane at 45 degrees along one side; `across` points into the metal, `at` lies on the side."""
        normal = np.array([*across, -1])
        size = np.linalg.norm(normal)
        return solid.trim_by_plane(tuple(normal / size), float((np.dot(across, at) + wide) / size))

    def lower_face(outline, root, mid, tip):
        """The petal's lower face: its outline less the edge plane, its corners round as well, so that no sharp point is
        left under a corner. Beside the stone the plane dies away before the hub: no notch in it."""
        away = root + (mid - root) * UNDER_DIES
        inside = lambda a, b: np.array([(b - a)[1], -(b - a)[0]]) / np.hypot(*(b - a))
        side = mid + inside(mid, tip) * CRISP
        far = away + (mid + inside(root, mid) * CRISP - away) * 9
        for sign in (1, -1):
            for a, b in ((away - (far - away), far), (side - (tip - mid) * 9, side + (tip - mid) * 9)):
                inner = inside(a, b) * 9
                outline = outline.intersection(shapely.Polygon(np.array([a, b, b + inner, a + inner]) * [1, sign]))
        return outline.buffer(-0.06).buffer(0.06, 16)

    def body(levels):                                             # levels: (z, outline), convex
        return m3d.Manifold.hull_points(np.vstack([np.c_[np.array(o.exterior.coords)[:-1], np.full(len(o.exterior.coords) - 1, z)]
                                                   for z, o in levels]))
    plan, plate, cuts, lobes = [], [], [], []
    for name, turn in PETALS.items():
        outline = rounded(PETAL, CORNER)
        root, mid, tip = np.array(PETAL)
        solid = body([(0.0, outline.buffer(-CRISP, 16)), (-CRISP, outline), (CRISP - thick, outline),
                      (-thick, lower_face(outline, root, mid, tip))])
        across = np.array([(mid - root)[1], -(mid - root)[0]]) / np.hypot(*(mid - root))
        for mirror in ([1, 1], [1, -1]):
            solid = plane(solid, across * mirror, root * mirror, BROAD)
        if name in TIP_FACE:
            solid = plane(solid, np.array([-1.0, 0.0]), np.array([outline.bounds[2], 0.0]), TIP_FACE[name])
        plate.append(solid.rotate((0, 0, turn)))
        plan.append(rotate(outline, turn, origin=(0, 0)))
        hole = rounded(WINDOW, 0.15, ROOT_CLOSED if name == 'right' else None)
        cut = [block(hole, -thick - 0.2, 0.2)]
        for wide, z, way in ((OPENING, 0.0, 1), (CRISP, -thick, -1)):
            wider = hole.buffer(wide + 0.05, 16)
            if name == 'right':
                # its bevel starts at nothing where the straight side starts and grows from there: none goes round the corners or
                # under the prong's foot
                side = np.array(WINDOW[1]) - WINDOW[0]
                square, rim = np.arctan2(side[0], -side[1]), np.array(hole.exterior.coords)     # the side's normal, for y > 0
                for a in np.radians(np.arange(0, np.degrees(np.pi - square) - BEVEL_STARTS_DEG, 3.0)).tolist() + [np.pi - square - np.radians(BEVEL_STARTS_DEG)]:
                    for sign in (1, -1):
                        n = np.array([-np.cos(a), sign * np.sin(a)])
                        n9, along = n * 9, np.array([-n[1], n[0]]) * 9
                        at = rim[np.argmax(rim @ n)]
                        wider = wider.intersection(shapely.Polygon([at + along, at - along, at - along - n9, at + along - n9]))
            cut.append(body([(z - way * wide, hole), (z + way * 0.05, wider)]))
        cuts += [c.rotate((0, 0, turn)) for c in cut]
    core = shapely.Point(0, 0).buffer(STONE_D / 2, 48)
    far = STONE_D / 2 + PRONG_D / 6 + PRONG_OUT                    # the claws stand in lobes of the plate, flush below
    for a in np.radians(PRONG_START_DEG + np.array([120, 240])):
        claw = shapely.Point(far * np.cos(a), far * np.sin(a)).buffer(PRONG_D / 2 + 0.012, 48)
        lobe = shapely.union(claw, shapely.Point(0, 0).buffer(STONE_D / 4)).convex_hull
        lobes.append(lobe)
    # the hub is cut out of one outline of the whole flower, its hollow corners filled: hub and petals have the same walls
    whole = shapely.union_all([*plan, core, *lobes])
    closed = lambda by: whole.buffer(by, 48).buffer(-by, 48)
    whole = shapely.union(whole, shapely.union_all([core, *lobes]).convex_hull)
    claws_side = closed(HUB_FILLET).intersection(shapely.box(-9, -9, 0, 9))
    whole = shapely.union_all([whole, closed(PETAL_FILLET), claws_side])
    reach = PETAL[0][0] + (PETAL[1][0] - PETAL[0][0]) * UNDER_DIES
    hub = whole.intersection(shapely.box(-reach, -reach, reach, reach))
    hub = max(getattr(hub, 'geoms', [hub]), key=lambda g: g.area)
    # On the left its crisp upper edge would run out over the arm's sloping side in a sharp point: it is rolled there. The
    # roll grows from nothing beside the claw and ends inside the arm.
    side = max((s for s in zip(hub.exterior.coords[:-1], hub.exterior.coords[1:]) if min(s[0][1], s[1][1]) > 0.02 and max(s[0][0], s[1][0]) < -0.7),
               key=lambda s: np.hypot(*np.subtract(*s)))
    low, high = sorted((np.array(s) for s in side), key=lambda s: s[1])
    q, rings = np.radians(np.linspace(0, 90, 13)), []
    for y in np.linspace(HUB_ROUND_FROM[0], low[1], 40):
        x, big = np.interp(y, [low[1], high[1]], [low[0], high[0]]), max(HUB_ROUND * float(smooth(HUB_ROUND_FROM[0] - y, 0, HUB_ROUND_FROM[0] - HUB_ROUND_FROM[1])), 1e-4)
        rings.append(np.vstack([np.c_[x + big * (1 - np.cos(q)), np.full(13, y), -BROAD - big * (1 - np.sin(q))],
                                [[x + big, y, 0.05 - BROAD], [x - 0.05, y, 0.05 - BROAD], [x - 0.05, y, -BROAD - big]]]))
    rolled = loft(np.array(rings)) if rolled_hub else m3d.Manifold()
    plate.append(block(hub, -thick, -BROAD) - rolled)
    flat = (m3d.Manifold.batch_boolean(plate, m3d.OpType.Add) - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add))
    flat = in_strips(flat.simplify(0.0005), np.r_[np.arange(0.55, 5.35, 0.04)])

    def dish(p):
        out = np.maximum(np.abs(p[:, 0]), np.abs(p[:, 1]))            # along whichever petal the point belongs to
        low, k = petal_rise(out), 1 + p[:, 2] / thick                 # the underside stays level round the hub
        return np.stack([p[:, 0] + head[0], p[:, 1] + head[1], p[:, 2] + PETAL_TOP + low + (root_face(out) - low) * k], 1)
    return flat.warp_batch(dish)


# ---------------------------------------------------------------- settings, exact CAD

def centre(head, thick: float) -> seats.Setting:
    under = PETAL_TOP - thick                # the core's underside: cup and prongs end level with it
    cup = SEAT_Z - under
    setting = seats.prong_head(STONE_D, seats.frame_at((*head, under), (0, 0, 1)), n_prongs=3, sink=0.0, style='tapered', prong_d=PRONG_D,
                               cup_height=cup, start_deg=PRONG_START_DEG, cone_half_angle_deg=SEAT_CONE_DEG)
    bore = seats.RULES['hole_ratio'] * STONE_D / 2                # the light hole right through: the core is dished below
    setting.cutters.append(m3d.Manifold.cylinder(1.0, bore, bore, 128).translate((*head, under - 0.5)))
    claws = []
    for claw in (c for part in setting.retainers for c in part.decompose()):
        box = np.array(claw.bounding_box()).reshape(2, 3)
        out = box.mean(0)[:2] - head
        out = out / np.hypot(*out)
        claw = claw.translate((*(out * PRONG_OUT), 0)).trim_by_plane((0, 0, 1), under + 0.30)
        claws.append(claw)
    setting.retainers = claws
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
                            clearance=0.5, cone_half_angle_deg=SEAT_CONE_DEG, bead_d=BEAD_D, karat=KARAT)
    # pave_field mills the whole row down to the seats: here only a round pocket for each stone goes under the band's face
    wide = PAVE_D / 2 + 0.005                                          # it fits the stone: no nook is left beside the beads
    low = PAVE_D / 2 - seats.girdle_height(PAVE_D) * np.tan(np.radians(SEAT_CONE_DEG))      # the seat's own cone, carried up
    over = 0.004                                                       # past the cone's own rim: two equal rims leave a pinch
    pocket = (m3d.Manifold.cylinder(PAVE_SUNK + over, low, wide, 96).translate((0, 0, -over))
              + m3d.Manifold.cylinder(0.5, wide, circular_segments=96).translate((0, 0, PAVE_SUNK)))
    last = max(abs(np.arctan2(f[0, 3], f[2, 3])) for f in field.meta['seat_frames'])
    low, high = R_OUT - BETWEEN_FLOOR, R_OUT + 0.03
    channel = m3d.Manifold.revolve(m3d.CrossSection([[(low, -BETWEEN / 2), (high, -BETWEEN / 2), (high, BETWEEN / 2), (low, BETWEEN / 2)]],
                                                    m3d.FillRule.NonZero), 1440, 2 * np.degrees(last))
    channel = channel.rotate((0, 0, 90 - np.degrees(last))).rotate((90, 0, 0))            # from the first stone to the last

    def outline(more, z):
        half, c, a = np.array(RECESS) / 2 + more, RECESS_CORNER, np.linspace(0, np.pi / 2, 17)
        q = np.concatenate([np.c_[sx * (half[0] - c + c * np.cos(a)), sy * (half[1] - c + c * np.sin(a))] for sx in (1, -1) for sy in (1, -1)])
        return np.c_[q, np.full(len(q), z)]
    over_face = 0.03
    recess = m3d.Manifold.hull_points(np.vstack([outline(-RECESS_SLOPE, -RECESS_FLOOR), outline(RECESS_SLOPE * over_face / RECESS_FLOOR, over_face)]))
    recesses = []
    for f in field.meta['seat_frames']:                               # laid square to the band, whichever way the seat's own axes lie
        turn = np.arctan2(f[0, 3], f[2, 3])
        g = np.eye(4)
        g[:3, :3] = m3d_turn(turn)
        g[:3, 3] = [R_OUT * np.sin(turn), 0, R_OUT * np.cos(turn)]
        recesses.append(seats.place(recess, g))
    field.cutters[0] = m3d.Manifold.batch_boolean([seats.place(pocket, f) for f in field.meta['seat_frames']]
                                                  + recesses + [channel], m3d.OpType.Add)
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


def ties(clear: list, width: float) -> m3d.Manifold:
    """Two hidden legs from the band's flank into the top petal: the head cannot bend down on the stones. A round leg sinks
    into the flank and runs out there in a point; at every height an exact fillet joins it to the flank.
    `clear`: the small stones' seats, which they may not fill."""
    from scipy.interpolate import CubicSpline
    flank, r = width / 2 - LEG_SUNK, LEG_R
    middle = CubicSpline((LEG_LOW, 0, LEG_TOP[0]), (-r, LEG_FACE - flank, LEG_TOP[1] - flank), bc_type=((1, LEG_RUN_OUT), (1, 0)))
    part = np.linspace(0, 1, 11)[:, None]                       # even faces, 20 to 40 thousandths: finer ones ripple when cleaned

    def ring(up):
        c = float(middle(min(up, LEG_TOP[0])))             # the leg's middle over the flank
        f = LEG_FILLET * float(1 - smooth(up, -0.80, -0.02)) + 1e-4
        low = min(c, LEG_FACE - flank)                                         # over the face: a full circle, split as at the face
        side = np.sqrt(max((r + f) ** 2 - (low - f) ** 2, 1e-10))                 # the fillet's middle, across
        touch = np.array([side, f - low]) * r / (r + f)                           # where leg and fillet meet, from the leg's middle
        a = np.arctan2(touch[1], touch[0])
        arc = a + (np.pi - 2 * a) * np.linspace(0, 1, 49)
        front = r * np.c_[np.cos(arc), np.sin(arc)] + [0, c]
        shift = np.array([0, c - low])
        b = np.arctan2(touch[1] + low - f, touch[0] - side)
        b = b % (2 * np.pi)
        turn = 1.5 * np.pi + (b - 1.5 * np.pi) * part[:-1]
        web = np.hstack([side + f * np.cos(turn), f + f * np.sin(turn)]) + shift
        back = np.linspace(np.pi, 2 * np.pi, 41)[1:-1]
        deep = min(r - low, 0.15)
        rear = np.c_[side * np.cos(back), deep * np.sin(back)]
        if up > -0.02:                                                            # the rest of the circle itself
            back = np.pi - a + (np.pi + 2 * a) * np.linspace(0, 1, 41)[1:-1]
            rear = r * np.c_[np.cos(back), np.sin(back)] + [0, c]
        return np.vstack([web, front, web[::-1] * [-1, 1], rear]) + [0, flank]

    ups = np.r_[np.linspace(LEG_LOW + 0.012, -0.045, 32), np.linspace(-0.015, 2.5, 72)]
    legs = []
    for arc in LEG_AT:
        a = arc / R_OUT
        out, along = np.array([np.sin(a), 0, np.cos(a)]), np.array([np.cos(a), 0, -np.sin(a)])
        rings = []
        for up in ups:
            upright = np.array([-max(up, 0.0) * np.sin(a) * float(smooth(up, 0.3, 1.8)), 0, 0])     # or it leans out of the petal
            q = ring(up)
            rings.append((R_OUT + up) * out + upright + q[:, :1] * along + q[:, 1:] * [0, 1, 0])
        rings = np.array(rings)
        try:
            legs.append(loft(rings))
        except ValueError:
            legs.append(loft(rings[:, ::-1]))
    return m3d.Manifold.batch_boolean(legs, m3d.OpType.Add) - m3d.Manifold.batch_boolean(clear, m3d.OpType.Add)


def gems(settings) -> list[export.Stone]:
    out = []
    for setting in settings:
        for d, f, kind in setting.stones:
            up = seats.girdle_height(d, kind) + seats.GEM['girdle'] * d / 2     # export places a stone by its girdle's middle
            out.append(export.Stone('round', (d,), tuple(f[:3, 3] + f[:3, 2] * up), tuple(f[:3, 2]), 'prong' if d > 1 else 'pave'))
    return out


CRUMB_MM3, CRUMB_CLEAR = 1e-6, 0.05            # a boolean's sliver: less metal than this, and this far off every peg and stone


def drop_crumbs(man: m3d.Manifold, pegs: m3d.Manifold, stones: list) -> tuple[m3d.Manifold, int]:
    """(man without the crumbs a cut left beside it, how many). Without AVX-512 the seam leaves 4 triangles of 3e-21 mm3
    against the tongue's face, and the ring read as two bodies. `stones`: (centre, reach) of each."""
    main, *rest = sorted(man.decompose(), key=lambda m: -m.volume())

    def crumb(m):
        box = np.asarray(m.bounding_box()).reshape(2, 3)
        return (abs(m.volume()) < CRUMB_MM3 and m.min_gap(pegs, 1.0) > CRUMB_CLEAR
                and all(np.linalg.norm(np.clip(at, *box) - at) > reach + CRUMB_CLEAR for at, reach in stones))

    kept = [m for m in rest if not crumb(m)]
    return m3d.Manifold.compose([main, *kept]) if kept else main, len(rest) - len(kept)


def solid(cam, width: float, light: bool = False) -> tuple:
    """(the finished ring as one body, its stones, its two castings: the ring and the flower, both in place).
    The flower is cast on its own: with it on, a setter's pusher has 0.02 mm of room at two beads of the row. It is joined when
    the row is set, against three faces that nobody sees: the tops of the two legs and the end of the arm."""
    head = head_place(cam)
    s, v = arm_line(cam, head, width)
    petal_t, arm_t = (PETAL_T - SLIM, BAND_T - SLIM) if light else (PETAL_T, BAND_T)
    middle, row = centre(head, petal_t), pave()
    plate, legs, hole = head_plate(head, petal_t), ties(row.cutters, width), wires.finger_hole(BORE)
    ring = m3d.Manifold.batch_boolean([band(width), arm(s, v, arm_t, arm_planes(cam, s, v), petal_t), crotch(width, s, v)], m3d.OpType.Add)
    if light:
        ring = slimmer(ring, width)
    bodies = (seats.apply_settings(ring + plate, [middle, row], max_faces=None) + legs - hole).simplify(0.0002).decompose()
    joined = _clean(sum(bodies[1:], bodies[0]), head)

    ring = seats.apply_settings(ring, [row], max_faces=None) + legs - hole
    under_stone = m3d.Manifold.cylinder(6.0, STONE_D / 2, STONE_D / 2, 192).translate((*head, PETAL_TOP - petal_t - 0.5))
    for taken in (head_plate(head, petal_t, rolled_hub=False), *middle.retainers, *middle.cutters, under_stone):     # the arm ends square, no thin flag over the core
        ring -= taken
    pieces = sorted(ring.decompose(), key=lambda m: -m.volume())
    lost = sum(m.volume() for m in pieces[1:])                    # ends of the arm and legs past the joint
    if lost > 0.5:
        raise ValueError(f'the joint cuts {lost:.2f} mm3 off the ring')
    flower = seats.apply_settings(plate, [middle], max_faces=None)
    down = np.array([[R_OUT * np.sin(LEG_AT[0] / R_OUT), LEG_TOP[1], R_OUT]])
    under = R_OUT + float(rays.first_hit(seats.manifold_to_trimesh(flower), down, np.array([[0.0, 0.0, 1.0]]))[0][0])
    gets, loses = seam(under)
    outside = (gets - seats.trimesh_to_manifold(joined)).volume()
    if outside > 1e-3:
        raise ValueError(f'the seam: {outside:.4f} mm3 of pegs or tongue stand outside the finished ring')
    # the hub's side is not quite upright: the arm's end keeps out of all it passes on the way down, by 0.005
    hub = flower ^ m3d.Manifold.cube((1.0, 1.2, 1.4)).translate((-1.2, TONGUE_FOOT[0][0] - 0.36, 10.4))
    ring = pieces[0] - hub.project().extrude(2.0).translate((-0.005, 0.0, 10.4)) + gets
    flower -= loses
    stones = gems([middle, row])
    pegs = m3d.Manifold.batch_boolean([gets ^ m3d.Manifold.cylinder(9.0, PEG_R + PEG_ROOM, PEG_R + PEG_ROOM, 64).translate(
        (R_OUT * np.sin(x / R_OUT), LEG_TOP[1] - PEG_OFF, under - 1.0)) for x in LEG_AT], m3d.OpType.Add)
    ring, dropped = drop_crumbs(ring, pegs, [(np.asarray(g.position), g.dims[0] / 2) for g in stones])
    if dropped:
        print(f'seam: dropped {dropped} crumb(s) under {CRUMB_MM3:g} mm3 beside the ring')
    if len(ring.decompose()) != 1:
        raise ValueError('the seam: the way down cuts something off the ring')
    return joined, gems([middle, row]), (_clean(ring, head), _clean(flower, head))


def seam(petal_under: float) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(what the ring gets, what the flower loses): pegs and tongue, holes and notch. The flower goes on straight down.
    `petal_under`: how high the petal's underside lies over the legs' middles."""
    gets, loses = [], []
    for x in LEG_AT:
        at = (R_OUT * np.sin(x / R_OUT), LEG_TOP[1] - PEG_OFF)
        tip = m3d.Manifold.cylinder(0.06, PEG_R, PEG_R - 0.05, 64).translate((*at, petal_under + PEG_LONG - 0.06))
        gets.append(m3d.Manifold.cylinder(PEG_LONG + 0.24, PEG_R, PEG_R, 64).translate((*at, petal_under - 0.3)) + tip)
        wide = PEG_R + PEG_ROOM
        loses.append(m3d.Manifold.cylinder(PEG_LONG + PEG_DEEPER + 0.3, wide, wide, 64).translate((*at, petal_under - 0.3)))
    def wedge(more: float, low: float | None = None) -> m3d.Manifold:
        points = []
        for x, ((a, b), (c, d)) in ((HUB_FACE - 0.3, TONGUE_FOOT), (HUB_FACE, TONGUE_FOOT), (HUB_FACE + TONGUE_X, TONGUE_TIP)):
            points += [(x + more, y, z) for y in (a - more, b + more) for z in (c if low is None else low, d + more)]
        return m3d.Manifold.hull_points(np.array(points))
    gets.append(wedge(0.0))
    loses.append(wedge(PEG_ROOM, low=9.0))
    return m3d.Manifold.batch_boolean(gets, m3d.OpType.Add), m3d.Manifold.batch_boolean(loses, m3d.OpType.Add)


def no_needles(metal: trimesh.Trimesh, head, high: float = 0.0008) -> trimesh.Trimesh:
    """Triangles lower than `high` mm go: each is turned over its long side into its neighbour's plane. Left across a sharp
    edge, one of them ties the two faces together and a mirror picture smears there. The skin moves by less than `high`.
    Only on the petals: the stones' seats keep their exact cones, which the sign-off reads."""
    v, f = np.asarray(metal.vertices), np.array(metal.faces)

    def shape(tri):
        """(height over the long side, the corner opposite it, unit normal)."""
        p = v[tri]
        side = [np.linalg.norm(p[(k + 2) % 3] - p[(k + 1) % 3]) for k in range(3)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        size = np.linalg.norm(n)
        k = int(np.argmax(side))
        return size / max(side[k], 1e-12), k, n / max(size, 1e-300)
    for _ in range(6):
        edge = {(int(a), int(b)): i for i, tri in enumerate(f) for a, b in zip(tri, np.roll(tri, -1))}
        p = v[f]
        middle = p.mean(1)
        petals = (middle[:, 2] > R_OUT + BEAD_HIGH + 0.3) & (np.hypot(*(middle[:, :2] - head).T) > STONE_D / 2 + PRONG_D)
        longest = np.linalg.norm(p - np.roll(p, 1, 1), axis=2).max(1)
        low = np.flatnonzero(petals & (np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) < high * longest))
        touched, done = set(), 0
        for i in low:
            h, k, _ = shape(f[i])
            c, a, b = (int(x) for x in np.roll(f[i], -k))              # a-b is the long side
            j = edge.get((b, a))
            if j is None or i in touched or j in touched:
                continue
            w = next(int(x) for x in f[j] if x not in (a, b))
            if w == c or (c, w) in edge or (w, c) in edge:
                continue
            one, two = np.array([a, w, c]), np.array([w, b, c])
            (h1, _, n1), (h2, _, n2), (_, _, n) = shape(one), shape(two), shape(f[j])
            if min(h1, h2) <= h or min(n1 @ n, n2 @ n) < 0.999:        # no better, or it would bend the neighbour's face
                continue
            f[i], f[j] = one, two
            edge.update({(c, w): i, (w, c): j})
            touched.update({i, j})
            done += 1
        if not done:
            break
    out = trimesh.Trimesh(v, f, process=False, metadata=metal.metadata)      # with the record of the seats: none was touched
    if not out.is_watertight or abs(out.volume - metal.volume) > 1e-3:
        raise ValueError('turning the needles over opened the metal')
    return out


def _clean(man, head) -> trimesh.Trimesh:
    metal = seats.manifold_to_trimesh(man.simplify(0.0002))
    return no_needles(wires.one_body(seats.manifold_to_trimesh(seats.trimesh_to_manifold(metal).simplify(0.0001))), head)


# Counted on the photo, apart from PAVE_N: one stone in the head; in the band 5 small ones left of the top petal, 3 in its
# opening (one whole, two cut by the petal's legs) and 5 right of it. The 14 pairs of beads in GAPS agree.
PHOTO_STONES = [ReadStones('centre', 'round', 1, STONE_D), ReadStones('accent', 'round', 5 + 3 + 5, PAVE_D)]


def build(photo: Path, light: bool = False) -> Piece:
    """The piece from its photo alone (engine/bench/piece.py): writes and renders nothing."""
    size = camera.photo_mask(photo).shape
    if tuple(size) != (PHOTO_PX, PHOTO_PX):
        raise ValueError(f'the px readings are of the {PHOTO_PX} px photo of rg154; this one is {size[1]} x {size[0]}')
    cam, width, _ = fit_camera(PHOTO_PX)
    metal, stones, castings = solid(cam, width, light)
    for s in stones[1:]:                                             # the row is set before the flower hides its beads
        s.extra['set_before'] = 'flower'
    order = checklist.Order('ring', f'{KARAT}k', 'rose', inner_diameter_mm=BORE, design='rg154', joint='laser welded')
    return Piece(metal, stones, order, cam, list(PHOTO_STONES), remarks=BENCH, parts=tuple(zip(('ring', 'flower'), castings)))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(Path(photo))
    cam = piece.camera
    cam.save(out / 'camera.json')
    over = look.outline(photo, cam, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones, remarks=piece.remarks,
                             parts=piece.parts)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(piece.metal, look.gems(piece.stones), cam, out / 'views', 'rose')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit('usage: build.py photo.png out/')
    raise SystemExit(main(*sys.argv[1:3]))
