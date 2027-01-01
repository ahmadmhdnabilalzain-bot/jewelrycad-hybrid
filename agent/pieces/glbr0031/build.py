"""glbr0031 from its photo: a princess line bracelet in rose gold, 28 linked box settings and a three-stone box clasp.

Run from the repo root:  python agent/pieces/glbr0031/build.py photo.png out_dir [all|look] [light]

Flat working frame (s, y, r): s along the bracelet as an arc at radius R0, y across it (the photo's up), r the distance
from the wrist's axis. `flow` bends it round the wrist. Joints, stones and seats are placed after the bend, unbent.
Every size is read on the photo through `CAMERA` unless its comment names a rule. The photo gives no scale: `K` makes
the bracelet as long as ordered (`TAUT`) when it is pulled straight with its clasp shut, measured along its joints.
"""
from __future__ import annotations

import functools
import math
import sys
import time
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))

import export
import seats
import stone_policy
from bench import checklist, closures, look, stone_plan
from bench import claws as setters
from bench.camera import Camera
from bench.live import Part
from bench.piece import Piece, own_photo
from cad import heads
from cad.bracelets import model
from final_check import ReadStones
from joints.base import HEAD_T, Motion, rotation_about, union

LENGTH = 180.0                   # ordered
PULLED = 180.8                   # what the solids measure pulled until they touch (test_parts.py)
TAUT = 180.9                     # pulled straight, clasp shut; lying closed it measures 178.9 round the links' middles:
                                 # both ways of measuring stay within 1.5 mm of the order
R0 = LENGTH / (2 * math.pi)
UNITS = 31.2253                  # round the loop in link pitches: 28 links, the clasp takes the other 3.2253
LINKS, FIRST = 28, -14           # links lie in pitches -14 .. 14, the front seam of the photo at 0
PITCH = LENGTH / UNITS           # as an arc at R0, like every s
STEP = 2 * math.pi / UNITS
CLASP = LENGTH - LINKS * PITCH

RUN_OF, CURL = 14, 2.0           # links in one casting (28 would meet their own tail), each joint degrees tighter than worn
STRAP, RUN, BAR = 0.48, 0.32, 0.65   # joint: strap metal, running gap (findings.MIN_CLEARANCE is 0.3), the bar it goes round
EYE_R = STRAP + RUN + BAR / 2        # the strap's outer radius round the bar
DEEP = 0.87                          # metal between that and the back face, where the strap lies flush. The nearer the joints
                                     # are to the front, the less the claws of two links part when the line closes: 0.34
                                     # here, 0.54 with the joint in the back face. The slot must stay under the stone's ledge.
LATCH, KEY = 0.14, 0.26              # play of the shut clasp: shoulder to catch tab, key to the short half's end wall
SCALE_BACK = 25.94                   # radius of the back face at the photo's scale K = 1
_CHORDS = 2 * (LINKS * math.sin(STEP / 2) + math.sin((UNITS - LINKS) * STEP / 2))
JOINT = (TAUT - (LINKS + 1) * RUN - LATCH - KEY) / _CHORDS     # radius of the joints: chords + every joint's play = TAUT
BACK = JOINT - EYE_R - DEEP
K = BACK / SCALE_BACK                # 0.977

# fitted on 32 corners of the photo with the links' taper free, about 2 px off
CAMERA = dict(turn=(0.27736, -0.03246, -0.00429), dist=170.491, focal=170.491 * 45.0986, cx=1684.255, cy=1617.418)
PHOTO_PX = 3367

STONE = 5.5                      # princess: 0.95 of a link's front in the photo, read between the gold lines beside it; here 0.948
KIND, KARAT, COLOUR = 'cz', 18, 'rose'
# The stones are set after casting (rose gold with stones in the mould cracks them): the fit of the seat is the policy's
SEAT = stone_policy.construction_rules(KIND, 'princess', STONE, KARAT, 'prong', False, gold_colour=COLOUR)['seat_params']
GIRDLE = 30.6 * K                # radius of the girdle plane
CULET = GIRDLE - heads.CUTS['princess'][3] * STONE - heads.CUTS['princess'][2] * STONE / 2    # the stone's lowest point
FRONT = 31.22 * K                # claw faces, 0.04 under the table: lower, their tips over the crown run out to nothing
END_TOP = GIRDLE - 0.06          # the end walls stand right under the stone's edge
RAIL_TOP = 30.04 * K             # the rungs' flat front, 1.15 mm behind the claw faces: each claw stands free
LEDGE = 29.35 * K                # the rooms under the stones end here; a smaller bore goes on up to the stone, so that
DRAFT = 0.14
BORE = 1.98                      # the ledge that carries it ends in an upright face and not in a knife edge
SIDE_WIN = (27.05 * K, 28.75 * K)            # the window in each side: r, r. It runs from upright to upright
ROOMY = 0.32                     # its round corners, and those of the notch before the rung
RAIL_IN = 0.20                   # the rung before it lies this much lower than the uprights
EDGE = 0.15                      # the radius of every outside corner
CROWN_R = 2.6                    # the claw tops are cushions, 0.07 mm higher in the middle
FINE = 1e-5                      # mm: what a clean-up may move; at 3e-5 three of them lost a strip of a rounding here and there

BACK_S, BACK_Y, FRONT_Y = 2.465, 2.95 * K, 3.295 * K       # half a link: its back frame, and the claw faces
FLAT_X = 2.90                    # half a link's front in mm: at 5.80 the links lie side by side when the line is straight
FLAT_FROM = 30.65 * K            # where the end faces turn: at 30.15 two links as worn came within 0.23 mm, 1 mm behind the claw
#                                  faces; now 0.31. The front edge itself moved 0.01 mm
WIDEST = FLAT_X * R0 / FLAT_FROM
WIN_S, WIN_Y = 1.785, 2.01 * K   # half the window of the back frame
PAD_S, PAD_IN = 1.09, 2.395 * K  # claw pads: their length, and how near the middle they reach over the stone
EYE_HALF, SIDE_GAP = 0.49, 0.33  # link strap, 0.98 wide; beside it in the slot
BAR_IN = 0.35                    # the bar's middle from the end face
THIN = 0.05                      # what the light version takes off every inner wall: they show through the windows, and an
#                                  eye sees 0.06 (bench.shown_loss). 0.14 showed in four views
UNSEEN = 0.5                     # and under the stones' ledge its end walls stay whole for this far

BOX_S, BOX_Y, SEAM = 9.08, 3.57 * K, (3.18, 3.30)          # clasp: outer ends, half width, the seam between its halves
BOX_WIN, BOX_WIN_Y = (-8.33, 2.55), 2.78 * K               # long window
SHORT_WIN = (4.08, 8.32)
FLARE = 0.10
GEMS = (-6.09, 0.0, 6.09)        # its stones: four equal steps from the last link's stone to the first one's
BORDER = 0.43                    # thickness of the long half's back border where the tongue runs over it
SPRING = BACK + BORDER + 0.18    # the tongue's back face
BLADE, THICK = 0.45, 1.5         # its thickness: it passes under the stones' points when drawn out; its root and neck
TAB, TAB_LOW = (0.36, 1.84), 1.62        # the catch tab, and how far down it reaches
SHOULDER, LOW_ARM = 1.96, 1.30           # top of the tongue behind the tab, and under it
# the pull does not go through the spring: its free end is keyed behind the short half's end wall and slides there
WALL_IN = 3.78                           # inner face of the short half's end wall, where the key stands behind it
KEY_BAR = (2.37, WALL_IN + KEY + 0.4, 0.45, 1.25, SPRING, SPRING + 0.55)            # s, s, y, y, r, r
KEY_HEAD = (WALL_IN + KEY, WALL_IN + KEY + 0.5, 0.10, 1.95, *KEY_BAR[4:])
APART = 0.24                             # between two places of one casting: under 0.2 mm the slit fills with metal
ARM_END = 3.0                            # the spring's free arm ends this far before the short half's wall at 3.30
PRESS = 0.38                             # travel of the button that frees it
GUIDE = -2.24                            # the lower arm's guide: less play than the tab's hold
POCKET, SHELL = 0.60, 0.45                # the short half's pocket: its depth before the stone's point, and the thickness of the shell
#                                          that follows the stone from there, so that the pocket is 2 to 3 mm deep at its walls
SUNK, STEM, SILL = 0.80, (1.45, 0.80), 0.45     # the thumb piece's recess, half the stem that fills it, the wall left under it
SLIT, BUTTON_UP = 0.12, 0.08                         # round what is cast apart; how high the thumb piece's foot stands
STRAP_S = (-4.91, -1.75)                 # safety strap
NEAR, HINGE = 0.23, 0.125                # between parts that are cast apart: strap over the box; the joints of the hinge, as in the
#                                          photo a line and no pin to be seen (0.11 when bent round the wrist, 0.10 is the least)
KNUCKLES = ((-6.26, STRAP_S[0] - HINGE), (STRAP_S[1] + HINGE, -0.40))
PIN_D, PIN_HOLE, KNUCKLE_R = 0.8, 0.86, 0.95    # a 0.8 mm pin, close in its bore: play there would let the catch go
HEAD_ROOM = 0.44                                # round its welded end: 0.51 of metal stays beside it
AXIS = (4.55 * K, BACK + 0.1)            # (y, r) of the safety's hinge
PLATE, PLATE_DONE = 0.48, 0.40           # the safety strap as cast and finished: it is the spring of its own catch
NIB_UP, NIB_R, NIB_HALF = 3.02, 0.25, 0.75       # the nib on its hook: height over the hinge's level, radius, half length. So high
#                                          the hook is a long spring, and the groove lies in the solid metal under the stones
GROOVE = 0.12                            # room round the nib in its groove
GOLD_E = 85000.0                         # N/mm2, as joints/box_clasp.py has it
SNAP, BITE = 0.27, 0.15                  # what the nib stands behind the groove's rim as cast, and after polishing: it needs no file
HOOK_END = 1.8                           # width of the hook at its end: narrower where it bends less


# --- for the bench ----------------------------------------------------------------------------------------------------

def remarks() -> tuple:
    return (
        f'Stones: 31 cubic zirconias, princess {STONE} mm, set after casting, link by link. The claws are cast upright and stand over '
        "the stone's edge: cut each bearing as the line BEARINGS says and no wider, for on the links half of the claw goes and about "
        "0.35 mm is left once polished. Keep the stone's corner free in the cut. Seat the stone, push the four claws over its "
        'corners, then file them flat and square as in the pictures.',
        'Do not cast the stones in place: rose gold needs an early quench that cracks them.',
        f'Length: {PULLED} mm pulled straight with the clasp shut, measured along the joints; each of the 29 joints gives 0.32 mm.',
        'Castings: two equal runs of 14 links, each cast in one, curled a little tighter than worn so that 0.3 mm is between its '
        'links; clasp box, short half with its tongue, and safety strap, one each. The links of a run are 14 separate bodies in the '
        'tree: give each link its own sprue.',
        'Before the stones are set, flush the investment out of the room behind each: on the links by the side windows, on the short clasp '
        'half from above, through the seat, for its pocket is closed as in the photo.',
        "Polish the casting seams out of the claws' outer faces: they are what the customer sees first.",
        f'Three joints are put together after casting: the bar in the clasp box and in the first link of each run is {BAR} mm hard '
        'wire, 2.2 mm long: put it through the eye of the neighbour, lay it into its groove in the end face, laser weld both ends and file flush.',
        'Order of work on the short clasp half and the safety strap: cast, laser weld and solder all that is near, then AGE HARDEN both, '
        'then polish. No heat afterwards. They are the springs of the clasp: left as cast they would stay bent.',
        f'Hinge of the safety strap: {PIN_D} mm straight hard wire in {PIN_HOLE} mm straight bores, joints 0.11 mm. Put it in with the clasp '
        'OPEN, from the side of the seam. Stone the strap to fit between the knuckles, do not open them. Weld the head of the pin '
        'flush with a laser; its other end stands in a blind bore.',
        f'Clasp: press the thumb piece {PRESS + 0.2:.1f} mm to open. The tongue is one casting with the short half; {APART:.2f} mm is free round its '
        'spring everywhere but at its root, so nothing has to be sawn free.',
        f'Tell the customer: the clasp spring gives {100 * spring_strain():.2f} % at every opening. That is inside what aged gold bears, but it '
        'wears: have the clasp looked at once a year, and keep the safety shut.',
        f'Safety: fold the strap over the back. The round nib inside its hook snaps into the groove in the lower side of the box. '
        f'It works as cast; do not file it. Polishing takes the strap to {PLATE_DONE:.2f} mm and the bite from {SNAP:.2f} to about {BITE:.2f} mm: leave no less '
        f'than 0.10. The hook then springs at {100 * catch_spring()[0]:.2f} % strain and lets go at about {catch_spring()[1]:.0f} N; push the lip away from the box to open it.',
    )


# --- shapes ------------------------------------------------------------------------------------------------------

def block(s, y, r, edge: float = EDGE) -> m3d.Manifold:
    """A sharp block already `edge` smaller all round; `soften` brings it back to size."""
    lo, hi = np.array([s[0], y[0], r[0]]) + edge, np.array([s[1], y[1], r[1]]) - edge
    if np.any(hi <= lo):
        raise ValueError(f'glbr0031 block: no room for {edge} mm edges in s {s}, y {y}, r {r}')
    return m3d.Manifold.cube(hi - lo).translate(lo)


@functools.cache
def ball(r: float, turn: int = 5) -> m3d.Manifold:
    """What rounds every edge by r: a ball that turns 5 degrees a facet all over; less where a bend is added to it."""
    q = np.radians(np.arange(0, 360, turn))
    arcs = [np.roll(np.c_[np.cos(q), np.sin(q), 0 * q], k, 1) for k in range(3)]
    f, h = (g.ravel() for g in np.meshgrid(np.radians(np.arange(0, 360, turn)), np.radians(np.arange(turn - 90, 90, turn))))
    return m3d.Manifold.hull_points(r * np.vstack([*arcs, np.c_[np.cos(f) * np.cos(h), np.sin(f) * np.cos(h), np.sin(h)]]))


def puck(r: float) -> m3d.Manifold:
    """The same for a flat strip with curved sides: 72 sides in plan, its rims turned in 18 degree steps."""
    return m3d.Manifold.batch_hull([m3d.Manifold.cylinder(2 * r * math.sin(q), r * math.cos(q), r * math.cos(q), 72, True)
                                    for q in np.radians((9, 27, 45, 63, 81))])


def gap(s, y, r) -> m3d.Manifold:
    """A square cut that `soften` leaves at the given size."""
    lo, hi = np.array([s[0], y[0], r[0]]) - EDGE, np.array([s[1], y[1], r[1]]) + EDGE
    return m3d.Manifold.cube(hi - lo).translate(lo)


def sorted_step(at, way, one, two, round_) -> tuple:
    """One ring of a round rim, from the lower end up: (z, radius, z, radius). It begins EDGE inside the face."""
    ends = [(at + way * (up - EDGE), round_ + out) for up, out in (one, two)]
    (z0, r0), (z1, r1) = sorted(ends)
    return z0, r0, z1, r1


def window(s, y, r, through: str, round_: float, faces: tuple = ()) -> m3d.Manifold:
    """A cut with round corners through a finished body along one axis; its rims are broken at `faces`, (place on that
    axis, +1 or -1: the way out)."""
    k = 'syr'.index(through)
    lo, hi = np.array([s[0], y[0], r[0]]), np.array([s[1], y[1], r[1]])
    u, v = ((1, 2), (2, 0), (0, 1))[k]
    spots = [(a, b) for a in (lo[u] + round_, hi[u] - round_) for b in (lo[v] + round_, hi[v] - round_)]

    def prism(z0, r0, z1, r1):
        return m3d.Manifold.batch_hull([m3d.Manifold.cylinder(z1 - z0, r0, r1, 72).translate([a, b, z0]) for a, b in spots])
    cut = [prism(lo[k], round_, hi[k], round_)]
    for at, way in faces:
        flare = [(EDGE * math.sin(q), EDGE * (1 - math.cos(q))) for q in np.radians(np.arange(0, 91, 5))]   # up, out
        steps = [prism(*sorted_step(at, way, one, two, round_)) for one, two in zip(flare, flare[1:])]
        cut += [*steps, prism(min(at, at + way * 0.03), round_ + EDGE, max(at, at + way * 0.03), round_ + EDGE)]
    frame = np.zeros((3, 4))
    frame[u, 0] = frame[v, 1] = frame[k, 2] = 1            # the prism's own axes on (u, v, through)
    return union(cut).transform(frame)


def soften(solid: m3d.Manifold, edge: float = EDGE, turn: int = 5) -> m3d.Manifold:
    return solid.minkowski_sum(ball(edge, turn)).as_original().simplify(FINE)


def softbox(s, y, r) -> m3d.Manifold:
    return soften(block(s, y, r))


def finer(solid: m3d.Manifold, step: tuple) -> m3d.Manifold:
    """Its triangles cut to `step` mm along s, y and r: only as far as the bend after it needs."""
    step = np.array(step)
    return solid.as_original().simplify(FINE).scale(1 / step).refine_to_length(1.0).scale(step)


def flow(solid: m3d.Manifold, angle: float, fine: float = 1.3) -> m3d.Manifold:
    """The flat part bent round the wrist, its s = 0 at `angle`."""
    def bend(p):
        q = np.array(p)
        a = p[:, 0] / R0 + angle
        q[:, 0], q[:, 2] = p[:, 2] * np.sin(a), p[:, 2] * np.cos(a)
        return q
    return finer(solid, (fine, 13.0, 13.0)).warp_batch(bend)


def tapered(solid: m3d.Manifold, taper) -> m3d.Manifold:
    """The flat part with s and y shrunk to taper(r), still flat."""
    def shrink(p):
        q = np.array(p)
        in_s, in_y = taper(p[:, 2])
        q[:, 0], q[:, 1] = p[:, 0] * in_s, p[:, 1] * in_y
        return q
    return finer(solid, (2.0, 13.0, 0.8)).warp_batch(shrink)


def upright(solid: m3d.Manifold, angle: float) -> m3d.Manifold:
    """A rigid part drawn with x along the bracelet, y across, z its radius, turned to `angle`."""
    return solid.rotate([0, math.degrees(angle), 0])


def stone_at(s: float, angle: float) -> export.Stone:
    a = s / R0 + angle
    return export.Stone('princess', (STONE, STONE), (GIRDLE * math.sin(a), 0.0, GIRDLE * math.cos(a)),
                        (math.sin(a), 0.0, math.cos(a)), 'prong', (math.cos(a), 0.0, -math.sin(a)))


def seat_cut(stone: export.Stone) -> m3d.Manifold:
    """The library's seat for this stone: it carries the record the gate reads size, height and tilt from."""
    cut = heads.seat_cutter('princess', STONE, STONE, 3.0, SEAT['fit_mm'], None)
    n, x = np.array(stone.direction), np.array(stone.x_axis)
    sunk = np.array(stone.position) - seats.seat_level(('head', 'princess', STONE, STONE, ())) * n
    return seats.place(cut, np.column_stack([x, np.cross(n, x), n, sunk]))


# --- the joint -----------------------------------------------------------------------------------------------------

def half_link(r: float) -> float:
    """Half a link's length at radius r, as an arc at R0: it widens to the front, then keeps FLAT_X."""
    rise = (WIDEST - BACK_S) / (FLAT_FROM - BACK - 0.5)     # it starts square to the back face, over the first mm
    x = np.clip(r - BACK, 0, None)
    fall = -FLAT_X * R0 / FLAT_FROM ** 2
    a = np.clip(r - FLAT_FROM + 1.0, 0, 2.0)               # the turn is spread over 2 mm: no crease across the end face
    bent = WIDEST - rise + rise * a + (fall - rise) * a * a / 4
    return np.where(r < FLAT_FROM - 1.0, BACK_S + rise * np.where(x < 1, x * x / 2, x - 0.5), np.minimum(bent, FLAT_X * R0 / r))


def link_taper(r) -> tuple:
    """A link is drawn as a box as large as its back frame; this is how much it grows to r."""
    return half_link(r) / BACK_S, (BACK_Y + (FRONT_Y - BACK_Y) * np.clip((r - BACK) / (FRONT - BACK), 0, 1)) / BACK_Y


def joint_angle(half: float) -> float:
    """Of the bar in a part whose end face is `half` from its middle: how far before the middle it lies."""
    return half / R0 - BAR_IN / JOINT


def bar(angle: float) -> m3d.Manifold:
    reach = EYE_HALF + SIDE_GAP + 0.45
    rod = m3d.Manifold.cylinder(2 * reach, BAR / 2, BAR / 2, 72, True).rotate([90, 0, 0]).translate([0, 0, JOINT])
    return upright(rod, angle)


def slot(half: float) -> m3d.Manifold:
    """What the neighbour's strap needs of the end wall at s = -half: a slot, open to the back."""
    w = EYE_HALF + SIDE_GAP
    mouth = np.array([(s, a * (w + d), z) for s in (-half - 2, -half + 1.6) for a in (-1, 1)
                      for d, z in ((0, BACK + EDGE), (EDGE, BACK), (EDGE, BACK - 0.03))])
    return (window((-half - 2, -half + 1.6), (-w, w), (BACK - 2, JOINT + EYE_R + RUN), 's', 0.15, ((-half, -1),))
            + m3d.Manifold.hull_points(mouth))


def eye(angle: float, face: float, wall: float) -> m3d.Manifold:
    """The strap round the bar at `angle`, flat: rooted `wall` deep in the end face that lies `face` mm before the bar. One
    outline seen from the side, as wide as the strap; its back is the link's own back face, and it is bent with the link, so no step is left between them."""
    e, back, root = 0.18, -(EYE_R + DEEP), -face - wall
    side = m3d.CrossSection.batch_hull([m3d.CrossSection.circle(EYE_R - e, 72),
                                        m3d.CrossSection([[(root + e, 0), (0, 0), (0, EYE_R - e), (root + e, EYE_R - e)]])])
    curl = [((EYE_R - e) * math.sin(q) ** 0.9, (back + e) * math.cos(q) ** 0.9) for q in np.radians(np.arange(0, 91, 3))]     # its tip rolls in
    side = side + m3d.CrossSection([[(root + e, 0), (root + e, back + e), *curl]])
    plan = m3d.CrossSection([[(root + e, e - EYE_HALF), (EYE_R + 1, e - EYE_HALF), (EYE_R + 1, EYE_HALF - e), (root + e, EYE_HALF - e)]])
    stand = side.extrude(4.0).rotate([90, 0, 0]).translate([0, 2.0, 0])                # x, z of the outline on x, r
    body = (stand ^ plan.extrude(8.0).translate([0, 0, -4.0])).minkowski_sum(ball(e))
    hole = m3d.Manifold.cylinder(4.0, BAR / 2 + RUN, BAR / 2 + RUN, 72, True).rotate([90, 0, 0])
    k = R0 / JOINT
    return (body - hole).scale([k, 1, 1]).translate([angle * R0, 0, JOINT])


def bar_blocks(half: float) -> list:
    """The wall is thicker round both ends of the bar, so that the whole bar ends inside metal and no stub shows."""
    k, w = R0 / JOINT, EYE_HALF + SIDE_GAP
    s = (-half + 0.2, -half + (BAR_IN + BAR / 2 + 0.17) * k)
    return [softbox(s, sorted((j * (w + 0.02), j * (w + 0.75))), (JOINT - 0.62, JOINT + 0.62)) for j in (-1, 1)]


# --- a link ----------------------------------------------------------------------------------------------------------

def notches(s: tuple, inner_y: float, long: float = PAD_S) -> list:
    """What stands between four claw pads that end at s[0] and s[1] and reach in to inner_y."""
    return [gap((s[0] + long, s[1] - long), (-9, 9), (RAIL_TOP, 40)),
            gap((s[0] - 1, s[1] + 1), (-inner_y, inner_y), (END_TOP, 40))]


def pillow(at: list) -> m3d.Manifold:
    """What stands above the softly crowned claw tops, each a dome PILLOW high at its middle in `at`; before `soften`."""
    top = FRONT - EDGE
    slab = m3d.Manifold.cube([1.3, 1.3, 1.0], True)
    ball_ = m3d.Manifold.sphere(CROWN_R, 144).translate([0, 0, -CROWN_R])
    one = slab.translate([0, 0, -0.2]) - ball_
    return union([one.translate([s, y, top]) for s, y in at])


def between(half: float) -> list:
    """What stands between the uprights in front of the back frame: window and rail, open to the front; before `soften`."""
    c = ROOMY + EDGE
    low = SIDE_WIN[0] - EDGE + c
    plan = m3d.CrossSection.batch_hull([*[m3d.CrossSection.circle(c, 72).translate([i * (half + EDGE - c), low]) for i in (-1, 1)],
                                        m3d.CrossSection.square([2 * (half + EDGE), 1]).translate([-half - EDGE, 40])])
    return [plan.extrude(8).rotate([90, 0, 0]).translate([0, y, 0]) for y in (-1.6, 9.6)]


def rung(half: float) -> m3d.Manifold:
    """One rung of the ladder at +y: a flat bar between the uprights, its corners with them round. Before the taper."""
    reach, tall, past = half + ROOMY + 0.3, 1.0, ROOMY + 0.35              # past the round corners, inside the uprights
    room = lambda lo, hi: m3d.CrossSection.square([2 * (half - ROOMY), hi - lo - 2 * ROOMY]).translate(
        [ROOMY - half, lo + ROOMY]).offset(ROOMY, m3d.JoinType.Round, 2.0, 72)
    side = m3d.CrossSection.square([2 * reach, RAIL_TOP - SIDE_WIN[1] + 2 * tall]).translate([-reach, SIDE_WIN[1] - tall])
    side = side - room(SIDE_WIN[1] - 3, SIDE_WIN[1]) - room(RAIL_TOP, RAIL_TOP + 3)
    side = side ^ m3d.CrossSection.square([2 * reach, RAIL_TOP - SIDE_WIN[1] + 2 * past]).translate([-reach, SIDE_WIN[1] - past])
    core = side.offset(-EDGE, m3d.JoinType.Round, 2.0, 72).simplify(5e-4)
    return core.extrude(BACK_Y - 1.6 - 2 * EDGE).rotate([90, 0, 0]).translate([0, BACK_Y - EDGE, 0]).minkowski_sum(ball(EDGE))


def rails(half: float) -> list:
    """The two rungs, before the taper. They lie RAIL_IN lower than the uprights and widen with them."""
    def inside(z):
        full = link_taper(z)[1]
        return np.ones_like(z), (full * BACK_Y - RAIL_IN) / (full * BACK_Y)
    one = tapered(rung(half), inside)
    return [one, one.mirror([0, 1, 0])]


def link(light: bool = False) -> m3d.Manifold:
    """One link round the wrist with its middle at angle 0, its seat not yet cut."""
    thin = THIN if light else 0.0
    wall, floor = 0.76 - thin, BACK + 0.8 - thin
    in_s, in_y = link_taper(29.0 * K)                      # sizes given at the rooms' height, then at the claws
    pad_s, pad_y = link_taper(FRONT)
    room = (max(half_link(29.0 * K) - wall, WIN_S * in_s) / in_s, (3.18 * K - wall) / in_y)      # behind the back frame
    shows = max(half_link(29.0 * K) - 0.76, WIN_S * in_s) / in_s        # the end wall's top is seen through the stone: never thinned
    under = LEDGE - (UNSEEN if light else 0.0)
    half = BACK_S - PAD_S / pad_s                          # between the uprights
    body = soften(block((-BACK_S, BACK_S), (-BACK_Y, BACK_Y), (BACK, FRONT))
                  - union([*between(half), gap((-9, 9), (-PAD_IN / pad_y, PAD_IN / pad_y), (END_TOP, 40))])
                  - pillow([(i * (BACK_S - PAD_S / pad_s / 2), j * (BACK_Y + PAD_IN / pad_y) / 2) for i in (-1, 1) for j in (-1, 1)]))
    body = union([body, *rails(half)]) - union([
        window((-WIN_S, WIN_S), (-WIN_Y, WIN_Y), (BACK - 2, floor + 0.05), 'r', 0.25, ((BACK, -1),)),
        m3d.Manifold.cube([2 * room[0], 2 * room[1], under - floor]).translate([-room[0], -room[1], floor]),
        m3d.Manifold.cube([2 * shows, 2 * room[1], LEDGE - floor]).translate([-shows, -room[1], floor]),
        bore(0.0, BORE / in_s, BORE / in_y),
        slot(BACK_S)])
    here = float(half_link(JOINT))
    back = joint_angle(here)
    ahead = STEP - back                                    # the bar in the next link
    face = (ahead - here / R0) * JOINT
    rooted = (here - room[0] * link_taper(JOINT)[0]) * JOINT / R0 - 0.17          # inside the end wall, not through it
    grown = tapered(body, link_taper) + union([*bar_blocks(here), eye(ahead, face, rooted)])
    return flow(grown, 0.0) + bar(-back)


# --- the clasp, flat, s = 0 at its middle ----------------------------------------------------------------------------

def bore(at: float, half_s: float, half_y: float) -> m3d.Manifold:
    """Narrows by DRAFT towards the stone: straight, its edge with the 40 degree pavilion is neither an edge nor a curve."""
    low, high = LEDGE - 0.1, 30.6 * K
    wide, slim = DRAFT * (30.0 * K - low), DRAFT * (high - 30.0 * K)                  # the sizes hold where the stone is
    return m3d.Manifold.hull_points([(at + i * (half_s + d), j * (half_y + d), z) for d, z in ((wide, low), (-slim, high))
                                     for i in (-1, 1) for j in (-1, 1)])


def stone_rooms(which) -> list:
    """The openings under the stones: a ledge all round carries each pavilion."""
    return [m3d.Manifold.cube([4.4, 4.7, LEDGE - 28.4 * K]).translate([c - 2.2, -2.35, 28.4 * K]) for c in which] \
        + [bore(c, BORE, BORE) for c in which]


def clasp_box(light: bool = False) -> m3d.Manifold:
    """The long half: two stones, the window over the spring, the catch tab, the button's slot, the safety's hinge."""
    s0, s1 = -BOX_S, SEAM[0]
    a, b = GEMS[:2]
    wall = THIN if light else 0.0
    ends = ((s0, a + 2.75), (b - 2.75, s1))
    lap = KNUCKLE_R + NEAR + 0.02
    square = [*[c for e in ends for c in notches(e, PAD_IN)], gap((a + 2.75, b - 2.75), (-9, 9), (RAIL_TOP, 40)),
              gap((BOX_WIN[1] - 0.40, 6), (GUIDE, BOX_WIN_Y), (BACK + BORDER, SPRING + THICK + 0.3)),
              gap((KEY_BAR[0] - SLIT, 6), (0, 9), (SPRING - SLIT, SPRING + THICK + SLIT))]          # above, no wider than the button's neck
    cuts = [window(BOX_WIN, (-BOX_WIN_Y, BOX_WIN_Y), (BACK - 2, 28.8 * K), 'r', 0.25, ((BACK, -1),)), *stone_rooms((a, b)),
            slot(BOX_S), along(STRAP_S[0] - NEAR, STRAP_S[1] + NEAR, lap)]
    if light:
        cuts.insert(0, window((BOX_WIN[0], BUTTON_S - 2.45 - 0.5), (-BOX_WIN_Y, BOX_WIN_Y + wall), (SPRING + 0.1, 28.8 * K), 'r', 0.2))    # over the tab's foot
    body = soften(block((s0, s1), (-BOX_Y, BOX_Y), (BACK, FRONT)) - union(square))
    sill = m3d.Manifold.cube([s1 - BUTTON_S + STEM[0] + 0.6, 1.0, THICK + 0.95]).translate(
        [BUTTON_S - STEM[0] - 0.6, BOX_Y - SUNK - SILL, SPRING - 0.15])                      # the wall under the thumb piece, up into the metal over it
    slide = gap((KEY_BAR[0] - SLIT, 6), (0, 9), (SPRING - SLIT, SPRING + THICK + SLIT))
    body = flared(body - union(cuts) + (sill ^ body) - button_recess(SLIT) - slide)
    tab = union([m3d.Manifold.batch_hull([m3d.Manifold.cylinder(h, r - e, r - e, 72).translate([s, y, SPRING - 0.05 + e])
                                          for s, y, r in ((TAB[0] + 0.16, TAB_LOW + 0.16, 0.16), (TAB[1] - 0.6, TAB_LOW + 0.6, 0.6),
                                                          (TAB[0] + 0.36, 2.9, 0.16), (TAB[1] - 0.16, 2.9, 0.16))])
                 for e in (0.06,) for h in (1.05 - 2 * e,)]).minkowski_sum(puck(0.06)) - button_recess(SLIT)
    return one_body(flow(union([body, tab, *knuckles(), *bar_blocks(BOX_S)]) - nib(NEAR), 0.0) - pin_bores(), 'clasp box') + bar(-joint_angle(BOX_S))


def flared(solid: m3d.Manifold) -> m3d.Manifold:
    """The clasp's outer ends lean out in front, so that the gap to the next link is the one between two links."""
    def lean(p):
        q = np.array(p)
        up = np.clip((p[:, 2] - JOINT - 0.3) / (FLAT_FROM - JOINT - 0.3), 0, 1)
        end = np.clip((np.abs(p[:, 0]) - 8.0) / (BOX_S - 8.0), 0, None)
        q[:, 0] += np.sign(p[:, 0]) * FLARE * up * up * (3 - 2 * up) * end
        return q
    return finer(solid, (0.8, 13.0, 0.4)).warp_batch(lean)


def disc(s: float, y: float, w: float) -> m3d.CrossSection:
    return m3d.CrossSection.circle(w / 2, 72).translate([s, y])


def ribbon(path) -> m3d.CrossSection:
    """A flat strip through (s, y, width) points."""
    rows = [disc(*p) for p in path]
    return m3d.CrossSection.batch_boolean([m3d.CrossSection.batch_hull([p, q]) for p, q in zip(rows, rows[1:])],
                                          m3d.OpType.Add)


SPRING_END, ARM = -8.2, 1.0              # the bend runs to the end of the window, as in the photo
RISE = 0.38                              # near the bend the arm gives less, so it lies lower there to pass under the tab
HIDDEN = 0.55                            # narrower under the safety, where nobody sees it: there the spring gives
EYE_END, EYE_Y = -7.33, 0.64             # the strap of the last link reaches into the bend, here when the line is rolled up 14 degrees
NECK = 0.65                              # what is left of the bend beside it


def spring_line(pressed: float = 0.0, whole: bool = False) -> list:
    """(s, y, width) along the middle of the spring, from its root round the bend to under the button. pressed: the
    button's travel, shared out as the spring bends (`bent`). whole: the bend as if no link reached into it."""
    low, high = -1.52, SHOULDER - 0.09 - ARM / 2             # the shoulder alone stands 0.09 higher
    bow = high - RISE
    h, a, mid = (bow - low) / 2, 1.3, (bow + low) / 2
    inner = EYE_END + NECK
    apex, full = (SPRING_END + inner) / 2, inner - SPRING_END
    c = apex + a
    turn = []
    for q in np.linspace(-np.pi / 2 + 1e-9, np.pi / 2 - 1e-9, 61):
        s, y = c - a * math.cos(q) ** 0.72, mid + h * math.copysign(abs(math.sin(q)) ** 0.72, q)
        w = ARM + (full - ARM) * math.cos(q) ** 2
        turn.append((EYE_END + NECK / 2, y, NECK) if abs(y) < EYE_Y and not whole else (s, y, w))
    def wide(s: float) -> float:
        k = float(np.interp(s, [-5.9, -4.4, -2.4, -1.2], [1, 0, 0, 1]))
        return HIDDEN + (ARM - HIDDEN) * k * k * (3 - 2 * k)
    lower = [(s, low, wide(s)) for s in np.linspace(4.4, c, 60)][:-1]
    upper = [(s, y, wide(s)) for s, y in zip(np.linspace(c, -1.4, 40), np.linspace(bow, high, 40))][1:]
    drop = high - (LOW_ARM - ARM / 2)
    ease = [(s, high - drop * (3 * t * t - 2 * t ** 3), ARM) for t, s in zip(np.linspace(0, 1, 16), np.linspace(-1.4, 0.5, 16))][1:]
    line = [*lower, *turn, *upper, *ease, (ARM_END - ARM / 2, LOW_ARM - ARM / 2, ARM)]
    return bent(line, pressed) if pressed else line


def spring_bend(line) -> tuple:
    """(arc, deflection per unit load/EI along the strip in y, bending strain per unit): a clamped curved beam from the
    mouth of the short half, loaded in -y under the button."""
    p = np.array(line)
    k = p[:, 0] < SEAM[1]
    p = p[k]
    q = np.vstack([[SEAM[1], p[0, 1], p[0, 2]], p])
    d = np.hypot(*np.diff(q[:, :2], axis=0).T)
    mid = (q[1:] + q[:-1]) / 2
    arm = q[-1, 0] - mid[:, 0]                             # lever of a load along y
    curve = arm / (BLADE * mid[:, 2] ** 3 / 12)
    slope = np.r_[0, np.cumsum(curve * d)]
    dy, ds = np.zeros(len(q)), np.zeros(len(q))
    for i in range(len(d)):                                # small rotations carried along the strip
        t = (slope[i] + slope[i + 1]) / 2
        step = q[i + 1, :2] - q[i, :2]
        dy[i + 1], ds[i + 1] = dy[i] - t * step[0], ds[i] + t * step[1]
    return q, dy, ds, curve * mid[:, 2] / 2


def spring_strain(travel: float = PRESS) -> float:
    q, dy, _, strain = spring_bend(spring_line())
    at = np.interp(TAB[0] - LATCH, q[len(q) // 2:, 0], np.abs(dy[len(q) // 2:]))      # the travel is needed at the shoulder
    return float(np.abs(strain).max() * travel / at)


def bent(line, travel: float) -> list:
    q, dy, ds, _ = spring_bend(spring_line())
    half = len(q) // 2
    scale = travel / np.interp(TAB[0] - LATCH, q[half:, 0], np.abs(dy[half:]))
    fixed = [p for p in line if p[0] >= SEAM[1]]
    sign = -np.sign(dy[-1])
    return [*fixed, *[(s + sign * scale * a, y + sign * scale * b, w) for (s, y, w), a, b in zip(q[1:], ds[1:], dy[1:])]]


def tongue(pressed: float = 0.0) -> m3d.Manifold:
    """The U-shaped spring: rooted in the short half (lower arm), round, and back past the catch tab to the button."""
    e, line = 0.16, spring_line(pressed, whole=True)
    down = LOW_ARM - ARM / 2 - line[-1][1]                 # how far the end has gone down
    sinks = max(line, key=lambda p: -p[0])[1] - max(spring_line(whole=True), key=lambda p: -p[0])[1]
    link_end = m3d.CrossSection.square([3, 2 * EYE_Y - 0.4]).translate([EYE_END - 3.2, 0.2 - EYE_Y + sinks]).offset(
        0.2, m3d.JoinType.Round, 2.0, 72)
    flat = ribbon(line) - link_end
    shoulder = m3d.CrossSection([[(-1.4, SHOULDER - 0.6), (TAB[0] - LATCH - 0.12, SHOULDER - 0.8), (TAB[0] - LATCH, SHOULDER),
                                  (-0.75, SHOULDER), (-1.6, SHOULDER - 0.12)]]).translate([0, -pressed])
    flat = (flat + shoulder).offset(-0.1, m3d.JoinType.Round, 2.0, 72).offset(0.2, m3d.JoinType.Round, 2.0, 72).offset(
        -0.1 - e, m3d.JoinType.Round, 2.0, 72).simplify(5e-4)
    whole = flat.extrude(BLADE - 2 * e).translate([0, 0, SPRING + e])
    neck = m3d.Manifold.cube([0.65 - 2 * e, BOX_Y + 0.05 - LOW_ARM + 0.7, THICK - 2 * e]).translate(
        [KEY_BAR[0] + e, LOW_ARM - 0.7 - down, SPRING + e])
    key = [m3d.Manifold.cube([b[1] - b[0] - 2 * e, b[3] - b[2] - 2 * e, b[5] - b[4] - 2 * e]).translate(
        [b[0] + e, b[2] + e - down, b[4] + e]) for b in (KEY_BAR, KEY_HEAD)]
    blade = whole.minkowski_sum(puck(e)) + union([neck, *key]).minkowski_sum(ball(e))
    return union([blade, button().translate([0, -down, 0])])


BUTTON_S, BUTTON_R = (SEAM[0] + SEAM[1]) / 2, SPRING + THICK / 2 + 0.15


def button() -> m3d.Manifold:
    """The thumb piece over the seam: a ribbed shell on a bowed foot, and the stem that fills its slot in the box."""
    z, y = BUTTON_R, BOX_Y + BUTTON_UP
    knob = m3d.Manifold.sphere(1.0, 72)
    up = lambda s: 0.10 + 0.22 * s * s
    fan = ((0.0, 0.36, 1.36, 0.88, 0), (0.70, 0.50, 1.72, 0.86, 8), (1.46, 0.58, 1.02, 0.78, 26))      # five bold lobes, as in the photo
    rows = [(i * s, w, h, deep, -i * lean, up(s) + 0.006 * lean) for s, w, h, deep, lean in fan for i in ((1, -1) if s else (1,))]

    def lobe(row, k: float) -> m3d.Manifold:
        s, w, h, deep, lean, rise = row
        return knob.scale([w * k, h / 2 * k, deep * k]).translate([0, h / 2, 0]).rotate([0, 0, lean]).translate([s, rise, 0])
    rows.sort()
    shell = [m3d.Manifold.batch_hull([lobe(p, 0.70), lobe(q, 0.70)]) for p, q in zip(rows, rows[1:])]     # the ribs stand on one shell
    arc = [knob.scale([0.3, 0.25, 0.85 - 0.05 * s * s]).translate([s, up(s) + 0.27, 0]) for s in np.linspace(-1.75, 1.75, 29)]
    foot = [m3d.Manifold.batch_hull([p, q]) for p, q in zip(arc, arc[1:])]
    e = 0.1
    low = travel_of_button() - SUNK + 0.17 - BUTTON_UP         # over the floor of its recess when pressed
    stem = m3d.CrossSection.square([2 * STEM[0] - 0.8, 2 * STEM[1] - 0.8], True).offset(0.4 - e, m3d.JoinType.Round, 2.0, 72).extrude(
        0.40 - low - 2 * e).minkowski_sum(ball(e)).rotate([-90, 0, 0]).translate([0, low + e, 0])
    return union([*foot, *shell, *[lobe(p, 1.0) for p in rows], stem]).translate([BUTTON_S, y, z])


def travel_of_button() -> float:
    """How far the button goes down when the shoulder clears the tab."""
    return spring_line()[-1][1] - spring_line(PRESS)[-1][1]


def button_recess(free: float) -> m3d.Manifold:
    half, wide = STEM[0] + free + 0.12, STEM[1] + free                   # the pressed arm also draws the stem 0.1 mm along
    return window((BUTTON_S - half, BUTTON_S + half), (BOX_Y - SUNK, BOX_Y + 3), (BUTTON_R - wide, BUTTON_R + wide),
                  'y', 0.4 + free, ((BOX_Y, 1),))


def pocket_shell(c: float) -> m3d.Manifold:
    """The pocket's floor: a thin hipped shell that follows the stone's point, flat where the point stands nearest."""
    slope = heads.CUTS['princess'][3] * STONE / (STONE / 2)              # the pavilion's rise per mm from the middle
    lean = math.hypot(1, slope)
    e, free, near = 0.30, 0.30, 0.14                                     # the shell's edges; from it to the stone's sides, and its point

    def hip(tip: float, flat: float) -> m3d.Manifold:
        """What lies above four planes through `tip` and above `flat`."""
        rows = [(max(flat, tip), (max(flat, tip) - tip) / slope), (LEDGE + 0.4, (LEDGE + 0.4 - tip) / slope)]
        return m3d.Manifold.hull_points([(c + i * w, j * w, z) for z, w in rows for i in (-1, 1) for j in (-1, 1)])
    out = hip(CULET - (free + SHELL) * lean + e * lean, BACK + POCKET + e).minkowski_sum(ball(e))
    keep = m3d.Manifold.cube([SHORT_WIN[1] - SHORT_WIN[0] + 0.3, 2 * BOX_WIN_Y + 0.4, 9]).translate([SHORT_WIN[0] - 0.15, -BOX_WIN_Y - 0.2, BACK])
    return (out ^ keep) - hip(CULET - free * lean, CULET - near)


def clasp_short(light: bool = False) -> m3d.Manifold:
    """The short half: one stone over a deep pocket whose floor follows the stone; the tongue's root."""
    s0, s1 = SEAM[1], BOX_S
    c = GEMS[2]
    hollow = window(SHORT_WIN, (-BOX_WIN_Y, BOX_WIN_Y), (BACK - 2, LEDGE), 'r', 0.3, ((BACK, -1),))
    cuts = [bore(c, BORE, BORE), button_recess(APART),
            window((s0 - 1, SHORT_WIN[0] + 0.2), (KEY_BAR[2] - travel_of_button() - 0.3, KEY_BAR[3] + APART),
                   (KEY_BAR[4] - APART, KEY_BAR[5] + APART), 's', 0.1, ((s0, -1),)),
            m3d.Manifold.cube([0.8, KEY_HEAD[3] - KEY_HEAD[2] + 2 * APART + travel_of_button(), KEY_BAR[5] - KEY_BAR[4] + 2 * APART]).translate(
                [WALL_IN, KEY_HEAD[2] - APART - travel_of_button(), KEY_BAR[4] - APART])]                       # the key's room behind the wall
    body = soften(block((s0, s1), (-BOX_Y, BOX_Y), (BACK, FRONT)) - union(notches((s0, s1), PAD_IN)))
    sill = m3d.Manifold.cube([BUTTON_S + STEM[0] + 0.7 - s0, 1.0, THICK + 0.9]).translate([s0, BOX_Y - SUNK - SILL, SPRING - 0.45])
    body = flared(union([body - hollow, sill ^ body, pocket_shell(c)]) - union(cuts))
    block_ = softbox((s0 + 0.2, 4.98), (-2.02, -1.02), (SPRING, SPRING + 1.3))                 # the end of the spring, in the pocket's corner
    tab = softbox((SHORT_WIN[1] - 0.35, SHORT_WIN[1] + 0.4), (-EYE_HALF, EYE_HALF), (BACK, BACK + 0.62))     # the strap laps over the frame
    ahead = CLASP / R0 / 2 + (PITCH / 2 / R0 - joint_angle(half_link(JOINT)))      # the bar in the first link
    face = (ahead - BOX_S / R0) * JOINT
    return flow(union([body, block_, tab, eye(ahead, face, (BOX_S - SHORT_WIN[1]) * JOINT / R0 - 0.05)]), 0.0)


# --- the folding safety ----------------------------------------------------------------------------------------------

HINGE_S = (STRAP_S[0] + STRAP_S[1]) / 2


def along(s0: float, s1: float, r: float, seg: int = 72) -> m3d.Manifold:
    """A round body on the hinge, still flat: `straightened` and then bent, its middle line is straight."""
    return m3d.Manifold.cylinder(s1 - s0, r, r, seg).rotate([0, 90, 0]).translate([s0, *AXIS])


def straightened(solid: m3d.Manifold) -> m3d.Manifold:
    """What lies on the hinge moves outwards as much as a straight line does that touches the wrist's circle at the
    strap: the bend that follows leaves the hinge straight. What hugs the box stays."""
    def lift(p):
        q = np.array(p)
        on = np.clip((p[:, 1] - BOX_Y + 0.35) / 1.0, 0, 1)      # over 1 mm: in 0.5 the soft edge showed a kink
        q[:, 2] += AXIS[1] * (1 / np.cos((p[:, 0] - HINGE_S) / R0) - 1) * on * on * (3 - 2 * on)
        return q
    return finer(solid, (0.4, 0.1, 13.0)).warp_batch(lift)       # across too: whole triangles there folded into a comb of 0.05 mm teeth


def on_hinge(s0: float, s1: float, r: float) -> m3d.Manifold:
    """A true straight cylinder on the bent piece's hinge, between the places s0 and s1."""
    x0, x1 = (AXIS[1] * math.tan((s - HINGE_S) / R0) for s in (s0, s1))
    return upright(m3d.Manifold.cylinder(x1 - x0, r, r, 96).rotate([0, 90, 0]).translate([x0, *AXIS]), HINGE_S / R0)


def hinge_line() -> tuple:
    """(a point of the hinge, its way), the clasp's middle at angle 0."""
    a = HINGE_S / R0
    return (AXIS[1] * math.sin(a), AXIS[0], AXIS[1] * math.cos(a)), (math.cos(a), 0.0, -math.sin(a))


def pin_bores() -> m3d.Manifold:
    head, blind = pin_span()
    end = KNUCKLES[1][1] + 1
    return on_hinge(blind - 0.05, end, PIN_HOLE / 2) + on_hinge(head, end, HEAD_ROOM)


def foot(ends, top: float, inner: float, reach: float = 0.48) -> m3d.Manifold:
    """The hollow sweep by which a knuckle runs into the box, round the edge between its side and its back face.
    ends(d) -> (s0, s1) of the knuckle's foot, d wider; top: its upper end on the side; inner: its edge on the back."""
    rows = [(reach * (1 - math.sin(q)), reach * (1 - math.cos(q))) for q in np.linspace(0, np.pi / 2, 19)]     # wider by, high

    def leaf(d: float, long: float) -> m3d.CrossSection:
        """s across, `long` from the box's edge (at 0): square at the edge, round at its far corners."""
        s0, s1 = ends(d)
        c = min(0.10 + 0.6 * d, 0.45 * long, 0.45 * (s1 - s0))
        whole = m3d.CrossSection.square([s1 - s0 - 2 * c, 2 * long - 2 * c]).translate([s0 + c, c - long]).offset(c, m3d.JoinType.Round, 2.0, 72)
        return whole ^ m3d.CrossSection.square([20, 20]).translate([-10, 0])

    def step(d: float, h: float) -> list:
        side, back = leaf(d, top + d - BACK), leaf(d, BOX_Y - inner + d)
        return [side.extrude(1e-3).rotate([90, 0, 0]).translate([0, BOX_Y + h, BACK]),
                back.mirror([0, 1]).extrude(1e-3).translate([0, BOX_Y, BACK - h])]
    steps = [step(d, h) for d, h in [(reach, -0.3), *rows]]
    return union([m3d.Manifold.batch_hull([*a, *b]) for a, b in zip(steps, steps[1:])])


def knuckles() -> list:
    """Two round barrels whose feet run softly into the side and the back of the box. The pin enters the one by the seam,
    where its sunk head closes the bore; the other bore is blind, so no end of a pin shows."""
    out = []
    e = 0.18
    for s0, s1 in KNUCKLES:
        barrel = along(s0 + e, s1 - e, KNUCKLE_R - e)
        root = m3d.Manifold.cube([s1 - s0 - 2 * e, 0.4, 2 * (KNUCKLE_R - e)]).translate([s0 + e, BOX_Y - 0.12, AXIS[1] + e - KNUCKLE_R])
        out.append(m3d.Manifold.batch_hull([barrel, root]).minkowski_sum(ball(e)))
        first = s0 == KNUCKLES[0][0]                            # the foot spreads on the side away from the strap
        wide = lambda d: (s0 + 0.01 - d, s1 - 0.03) if first else (s0 + 0.03, s1 - 0.01 + d)
        out.append(foot(wide, AXIS[1] + KNUCKLE_R - 0.01, BOX_Y - 0.12 - e + 0.01))
    return [straightened(union(out))]


def pin_span() -> tuple:
    """(under its sunk head, its blind end), along s."""
    return KNUCKLES[1][1] - HEAD_T - 0.12, KNUCKLES[0][0] + 0.45


def nib(more: float = 0.0) -> m3d.Manifold:
    """The catch of the safety: a round nib across the inside of its hook, `more` larger all round for its groove. Its
    tip travels on a circle round the hinge; SNAP is by how much that circle cuts the groove's rim."""
    rim = NIB_UP - NIB_R - GROOVE
    out = (AXIS[0] + BOX_Y - SNAP) ** 2 + rim ** 2                       # the circle it travels on, squared
    tip = AXIS[0] - math.sqrt(out - NIB_UP ** 2)
    e = 0.15                                                             # its ends are rounded too
    core = m3d.Manifold.cylinder(2 * (NIB_HALF - e), NIB_R - e, NIB_R - e, 72, True).rotate([0, 90, 0])
    core = m3d.Manifold.batch_hull([core, core.translate([0, -0.6, 0])]).minkowski_sum(ball(e + more))
    return core.translate([(STRAP_S[0] + STRAP_S[1]) / 2, tip - NIB_R, AXIS[1] + NIB_UP])


def catch_spring() -> tuple:
    """(strain, sideways force in N) when the finished nib passes the rim. A hook of height h on a plate as long as the
    hinge is away; the hinge takes no bending, so the moment F x grows along both to the corner, and there it is worst."""
    thick, wide = PLATE_DONE, STRAP_S[1] - STRAP_S[0]
    h, long = AXIS[1] + NIB_UP - (BACK - NEAR - thick / 2), AXIS[0] + BOX_Y + NEAR + thick / 2
    x = np.linspace(0, 1, 201)
    hook = float(np.trapezoid(x * x / (HOOK_END / wide + (1 - HOOK_END / wide) * x), x))        # 1/3 were it as wide all along
    strain = BITE * thick / 2 / (h * long / 3 + h * h * hook)
    return strain, strain * GOLD_E * wide * thick ** 2 / 6 / h


def safety() -> tuple:
    """(strap, bought pin): it folds over the back and hooks under the lower side, where its nib snaps into a groove, with
    a lip for the thumb. Its peg stands inside the spring's bend, so a tongue whose spring has let go still cannot leave
    the box."""
    a, b = STRAP_S
    r, e = KNUCKLE_R, 0.18                                 # soft edges, as in the photo
    plate = (BACK - NEAR - PLATE, BACK - NEAR)
    low = -BOX_Y - NEAR - PLATE
    barrel = along(a + e, b - e, r - e)
    over = m3d.Manifold.hull_points([(s, y, z) for s in (a + e, b - e) for y, z in (
        (AXIS[0], AXIS[1] - r + e), (AXIS[0] + 0.45, AXIS[1] - r + e), (AXIS[0] - 1.4, plate[0] + e), (AXIS[0] - 1.4, plate[1] - e),
        (AXIS[0] - 0.4, plate[1] - e))])
    lip = m3d.Manifold.hull_points([(s, y, z) for s in (a + e, b - e) for y, z in (
        (low + 0.6, plate[0] + e), (low + 0.6, plate[1] - e), (low - 1.0, plate[0] + e), (low - 1.0, plate[1] - e))])
    top, slim = AXIS[1] + NIB_UP + NIB_R + 0.20, (b - a - HOOK_END) / 2
    hook = m3d.Manifold.batch_hull([block((a + d, b - d), (low, low + PLATE), z, e) for d, z in (
        (0.0, (plate[0], plate[1])), (slim, (top - 2 * e - 0.05, top)))])
    flat = union([block((a, b), (low, AXIS[0]), plate, e), hook, lip, over, barrel])
    strap = union([soften(flat, e, 3), softbox((a + 0.3, a + 1.2), (-0.62, 0.35), (plate[0] + 0.2, SPRING + 0.8)),
                   nib() ^ m3d.Manifold.cube([9, 3, 9]).translate([a - 3, -BOX_Y - NEAR - 0.3, BACK - 1])])
    head, blind = pin_span()
    pin = on_hinge(blind, head + 0.02, PIN_D / 2) + on_hinge(head, KNUCKLES[1][1] - 0.03, HEAD_ROOM - 0.015)
    return flow(straightened(strap), 0.0) - on_hinge(a - 1, b + 1, PIN_HOLE / 2), pin


# --- the piece -------------------------------------------------------------------------------------------------------

def one_body(solid: m3d.Manifold, name: str) -> m3d.Manifold:
    bodies = [b for b in solid.decompose() if b.volume() > 0.01]
    if len(bodies) != 1:
        raise ValueError(f'glbr0031 {name}: {len(bodies)} separate pieces {[round(b.volume(), 2) for b in bodies]}')
    return bodies[0]


def seated(solid: m3d.Manifold, stones: list, name: str) -> m3d.Manifold:
    """The seats are cut last: a later simplify would drop their record."""
    solid = one_body(solid.as_original().simplify(FINE), name)
    for s in stones:
        solid = solid - seat_cut(s)
    return one_body(solid, name)


def link_angle(i: int) -> float:
    return (FIRST + i + 0.5) * STEP


def clasp_angle() -> float:
    """The clasp's middle, opposite the front."""
    return math.pi + (UNITS / 2 - LINKS / 2 - CLASP / PITCH / 2) * STEP


def turned(solid: m3d.Manifold, angle: float) -> m3d.Manifold:
    return solid.rotate([0, math.degrees(angle), 0])


CLAW_UP, CLAW_EDGE = 0.90, 0.15          # a claw as cast: over the girdle (0.6 as drawn, 0.2 to file, 0.1 to spare), its rounding
FOOT_DEEP = 0.28                         # mm under its seat at most: the setter's bur may take 0.30
CLAW_FOOT = 0.55                         # and how far down it is one with the corner under it


def opened(solid: m3d.Manifold, stones: list) -> m3d.Manifold:
    """The part as cast, for a setter: each claw stands straight up as thick as it is on the finished piece, so it starts
    over the stone's corner and the setter cuts the bearing into it. Cast beside the stone it was only 0.4 mm thick."""
    for s in stones:
        turn = math.degrees(math.atan2(s.direction[0], s.direction[2]))
        flat = solid.rotate([0, -turn, 0]).translate([0, 0, -GIRDLE])
        pads = [flat.slice(z) ^ m3d.CrossSection.square([2 * (WIDEST + 0.3), 9], True) for z in (0.30, 0.50)]
        claws = []
        for i in (-1, 1):
            for j in (-1, 1):
                quarter = m3d.CrossSection.square([4, 5], True).translate([i * 3.65, j * (PAD_IN + 2.45)])
                section = m3d.CrossSection.batch_hull([(p ^ quarter) for p in pads]).offset(-CLAW_EDGE - 0.015, m3d.JoinType.Miter, 2.0)
                claws.append(section.simplify(0.01).extrude(CLAW_UP + 0.2 - 2 * CLAW_EDGE).translate([0, 0, CLAW_EDGE - 0.2]))
                claws.append((section ^ section.translate([-0.08 * i, -0.08 * j])).simplify(0.01).extrude(CLAW_FOOT).translate([0, 0, CLAW_EDGE - CLAW_FOOT]))
        up = union(claws).minkowski_sum(ball(CLAW_EDGE))
        # the foot fills only the seat, and stands 0.05 in the metal round it: ending on the seat's own face left bare edges
        room = seat_cut(stone_at(0.0, 0.0)).translate([0, 0, -GIRDLE]).as_original().minkowski_sum(ball(0.05))
        up = up - (m3d.Manifold.cube([20, 20, 10], True).translate([0, 0, -5.05]) - room)
        # and no deeper than a setter's bur takes: the stone, drawn 0.28 higher, is free of it (bench.stone_plan)
        up = up - stone_plan._body(stone_at(0.0, 0.0)).translate([0, 0, FOOT_DEEP - GIRDLE]).trim_by_plane([0, 0, -1], 0.05)
        worn = union(m3d.Manifold.cube([WIDEST - 1.6, 5, 3], True).translate([i * (WIDEST + 1.7) / 2, j * (PAD_IN + 2.45), 1.52])
                     for i in (-1, 1) for j in (-1, 1))                    # the claws as worn, and not the next stone's
        beyond = m3d.CrossSection.square([6.06, STONE + 0.04], True)       # nothing thin stays beside the stone
        flat = (flat - worn - beyond.extrude(3.0)) + up
        solid = flat.translate([0, 0, GIRDLE]).rotate([0, turn, 0])
    return one_body(solid, 'opened claws')


def pushed(cast: m3d.Manifold, worn: m3d.Manifold, stones: list) -> m3d.Manifold:
    """The part as worn, made of nothing but the metal that is cast: away from the stones the setter adds none."""
    room = [setters._prism(setters._round_stone(s), -0.05, 11).transform(setters._placement(s)) for s in stones]
    return one_body(worn ^ union([cast, *room]), 'worn')


def one_link(light: bool = False) -> m3d.Manifold:
    return seated(link(light), [stone_at(0.0, 0.0)], 'link')


def clasp_halves(light: bool = False) -> tuple:
    """(long half, short half, safety strap, pin), the clasp's middle at angle 0."""
    gems = [stone_at(s, 0.0) for s in GEMS]
    strap, pin = safety()
    return (seated(clasp_box(light), gems[:2], 'clasp box'),
            seated(clasp_short(light) + flow(tongue(), 0.0, 0.6), gems[2:], 'clasp tongue'),
            seated(strap, [], 'safety'), pin)


def joints() -> list:
    """(part, next part, the point they turn about), once round the shut loop."""
    on = lambda a: (JOINT * math.sin(a), 0.0, JOINT * math.cos(a))
    back = joint_angle(half_link(JOINT))                   # each link's bar lies this far before its middle
    names = [*[f'link_{i + 1:02d}' for i in range(LINKS)], 'clasp_box', 'clasp_tongue']
    out = [(a, b, on(link_angle(i + 1) - back)) for i, (a, b) in enumerate(zip(names[:LINKS], names[1:LINKS]))]
    out.append((names[LINKS - 1], 'clasp_box', on(clasp_angle() - joint_angle(BOX_S))))
    first = link_angle(0) - back
    last = clasp_angle() - joint_angle(BOX_S)
    mid = (np.array(on(first)) + np.array(on(last))) / 2
    out.append(('clasp_box', 'clasp_tongue', tuple(mid.tolist())))
    out.append(('clasp_tongue', names[0], on(first)))
    return out


def safety_catch(strap: m3d.Manifold) -> closures.Closure:
    """How the safety holds and opens, for the sign-off. The leaf is a hook on a plate: `size` is the straight leaf that
    strains as catch_spring has it."""
    at, way = hinge_line()
    turn = lambda v: tuple(np.asarray(rotation_about((0, 0, 0), (0, 1, 0), math.degrees(clasp_angle())))[:3, :3] @ np.array(v))
    box = np.reshape(strap.bounding_box(), (2, 3))
    long = math.sqrt(1.5 * PLATE_DONE * BITE / catch_spring()[0])
    return closures.Closure(
        'safety', ('safety',), path=(Motion('rotate', turn(way), 0.0, 15.0, turn(at)),), holds='undercut',
        catch=(tuple(box[0] - 0.1), (box[1][0] + 0.1, 0.0, box[1][2] + 0.1)), filed=SNAP - BITE,
        spring=closures.Spring('safety', bend=(0, -1.0, 0), size=(round(long, 2), PLATE_DONE), state='hardened',
                               steps=('solder', 'harden', 'polish')))


def clasp_catch(light: bool, cast: bool, safety: closures.Closure) -> closures.Closure:
    """How the clasp holds and opens, for the sign-off: the thumb piece pressed, the tongue drawn out on the line's own
    circle with the two links that hang on it, while the four beside them bend aside. Read with the safety swung open: its
    peg is a second lock, and the catch has to hold without it. `size` is the straight leaf that strains as spring_bend
    has it."""
    third, back = [stone_at(GEMS[2], 0.0)], clasp_angle()
    pressed = seated(clasp_short(light) + flow(tongue(PRESS + 0.03), 0.0, 0.6), third, 'pressed tongue')
    up = opened(pressed, third)
    pressed = turned(up if cast else pushed(up, pressed, third), back)
    a = BUTTON_S / R0 + back
    open_ = [*np.asarray(safety.path[0].matrix(100.0))[:3].tolist(), [0.0, 0.0, 0.0, 1.0]]
    long = math.sqrt(1.5 * ARM * PRESS / spring_strain())
    return closures.Closure(
        'clasp', ('clasp_tongue', 'link_01', 'link_02'), path=(Motion('rotate', (0, 1, 0), 0.0, math.degrees(11.5 / JOINT)),),
        pressed=(('clasp_tongue', pressed),), holds='undercut', pose=(('safety', open_),),
        touch=((BUTTON_R * math.sin(a), float(button().bounding_box()[4]), BUTTON_R * math.cos(a)), (0.0, 1.0, 0.0)),
        free=(('link_03', 'link_04'), ('link_05', 'link_06')),
        spring=closures.Spring('clasp_tongue', bend=(0, -1.0, 0), size=(round(long, 2), ARM), state='hardened',
                               steps=('solder', 'harden', 'polish')))


def bracelet(light: bool = False, cast: bool = False) -> model.Piece:
    """cast: its claws upright, as the caster gets it; else as worn, pushed over the stones."""
    one, back = one_link(light), clasp_angle()
    box, short, strap, pin = clasp_halves(light)
    gems = [stone_at(s, 0.0) for s in GEMS]
    sets = ((one, [stone_at(0.0, 0.0)]), (box, gems[:2]), (short, gems[2:]))
    up = [opened(*made) for made in sets]
    one, box, short = up if cast else [pushed(u, *made) for u, made in zip(up, sets)]
    box, short, strap, pin = (turned(m, back) for m in (box, short, strap, pin))
    parts = [(f'link_{i + 1:02d}', turned(one, link_angle(i))) for i in range(LINKS)]
    parts += [('clasp_box', box), ('clasp_tongue', short), ('safety', strap)]
    holds = safety_catch(strap)
    way = holds.path[0].axis                            # the pin goes in and out along the hinge, the clasp open
    names = [n for n, _ in parts[:LINKS + 2]]
    links = [*zip(names, names[1:]), (names[-1], names[0]), ('clasp_box', 'safety_pin'), ('clasp_box', 'safety')]
    return model.Piece('tennis', parts, pulled_length(), LENGTH, stones_part(), [('safety_pin', pin)], links,
                       [{'item': 'hinge pin wire', 'spec': f'{PIN_D} mm, pushed in flush, end laser welded', 'karat': 18, 'qty': 1},
                        {'item': 'joint bar wire', 'spec': f'{BAR} mm hard, laser welded', 'karat': 18, 'qty': 3}], joints=joints(),
                       closures=[clasp_catch(light, cast, holds), holds], pins=[closures.Pin('safety_pin', way, with_open='clasp')],
                       castings=(*[tuple(names[i:i + RUN_OF]) for i in range(0, LINKS, RUN_OF)], ('clasp_box',), ('clasp_tongue',), ('safety',)))


def castings(made: model.Piece) -> tuple:
    """The files as they are cast, (name, mesh[, times cast, what the bench adds]): the links hang in each other, so a run of them is one
    casting; every joint is curled CURL tighter than worn and 0.3 mm is between them. The bars that close the line are
    wires laid in at the bench, each named with the casting whose groove it fills."""
    solids, about = dict(made.parts), {(a, b): p for a, b, p in made.joints}
    names = [f'link_{i + 1:02d}' for i in range(RUN_OF)]
    run, pose = [], np.eye(4)
    for before, name in zip([None, *names], names):
        if before:
            pose = pose @ np.vstack([rotation_about(about[(before, name)], (0, 1, 0), CURL), [0, 0, 0, 1]])[:4]
        run.append((solids[name] if before else barless(solids[name], about[('clasp_tongue', name)])).transform(pose[:3]))
    mesh = seats.manifold_to_trimesh
    def bench(part: str, at) -> tuple:
        """What closes a joint after casting: the wire, and the weld that fills the rest of its groove (0.04 mm3)."""
        wire = bar_wire(at)
        return ('joint bar wire', mesh(wire)), ('its laser weld', mesh((solids[part] ^ groove(solids[part], at)) - wire))
    first, last = about[('clasp_tongue', names[0])], about[(f'link_{LINKS}', 'clasp_box')]
    return (('links', mesh(m3d.Manifold.compose(run)), LINKS // RUN_OF, bench(names[0], first)),
            ('clasp_box', mesh(barless(solids['clasp_box'], last)), 1, bench('clasp_box', last)),
            ('clasp_tongue', mesh(solids['clasp_tongue'])), ('safety', mesh(solids['safety'])))


def bar_wire(at, grow: float = 0.0) -> m3d.Manifold:
    """The straight wire of a joint at its place, long enough to end in the walls on both sides."""
    r = BAR / 2 + grow
    return m3d.Manifold.cylinder(2 * (EYE_HALF + SIDE_GAP + 0.30), r, r, 72, True).rotate([90, 0, 0]).translate(list(map(float, at)))


def groove(solid: m3d.Manifold, at) -> m3d.Manifold:
    """The open groove in the part's end face in which its bar is laid."""
    at, box = np.array(at), np.array(solid.bounding_box())
    along = np.array([at[2], 0.0, -at[0]]) / np.hypot(at[0], at[2])
    along *= np.sign(along @ (at - (box[:3] + box[3:]) / 2))                        # out of the part
    rod = bar_wire(at, 0.01)
    return m3d.Manifold.batch_hull([rod, rod.translate((1.5 * along).tolist())])


def barless(solid: m3d.Manifold, at) -> m3d.Manifold:
    """The part as it is cast, when its bar is a wire laid in afterwards."""
    return one_body(solid - groove(solid, at), 'part without its bar')


def pulled_length() -> float:
    """Along the joints of the straight line: the chords and every play. test_parts pulls the solids themselves."""
    return JOINT * _CHORDS + (LINKS + 1) * RUN + LATCH + KEY


def photo_camera() -> Camera:
    c = CAMERA                   # fitted at K = 1: the same picture of a piece K times as large
    return Camera(Rotation.from_rotvec(c['turn']).as_matrix(), c['dist'] * K, c['focal'], c['cx'], c['cy'],
                  PHOTO_PX, PHOTO_PX)


# --- the parts of the live bench: each is computed again only when what it is made of changes ------------------------

def links_part() -> m3d.Manifold:
    one = one_link()
    return m3d.Manifold.compose([turned(one, link_angle(i)) for i in range(LINKS)])


def clasp_box_part() -> m3d.Manifold:
    return turned(seated(clasp_box(), [stone_at(s, 0.0) for s in GEMS[:2]], 'clasp box'), clasp_angle())


def clasp_tongue_part() -> m3d.Manifold:
    return turned(seated(clasp_short() + flow(tongue(), 0.0), [stone_at(GEMS[2], 0.0)], 'clasp tongue'), clasp_angle())


def safety_part() -> m3d.Manifold:
    return turned(seated(safety()[0], [], 'safety'), clasp_angle())


def pin_part() -> m3d.Manifold:
    return turned(safety()[1], clasp_angle())


def stones_part() -> list:
    return [*[stone_at(0.0, link_angle(i)) for i in range(LINKS)], *[stone_at(s, clasp_angle()) for s in GEMS]]


def parts(photo) -> list[Part]:
    made = [('links', links_part), ('clasp_box', clasp_box_part), ('clasp_tongue', clasp_tongue_part),
            ('safety', safety_part), ('pin', pin_part)]
    return [*[Part(name, make, material=COLOUR) for name, make in made], Part('stones', stones_part)]


def camera_of(photo) -> Camera:
    return photo_camera()


def build(photo, light: bool = False) -> Piece:
    """light: the same outside, stones and joints; the inner walls THIN mm thinner."""
    own_photo(photo, '3367x3367:0000000000000000000000b803971c'
                   '473e030a4f025800000000000000000000000000000000000000001d00ec60e0b8c07cf4b03da000000000000000000000')
    made, worn = bracelet(light, cast=True), bracelet(light)
    order = checklist.Order('bracelet', f'{KARAT}k', COLOUR, bodies=len(made.parts), design='glbr0031',
                            length_mm=LENGTH, built_length_mm=made.size_mm, stone=KIND, before_casting=False)
    pins = tuple((n, seats.manifold_to_trimesh(m)) for n, m in made.hardware)
    cast, set_look = seats.manifold_to_trimesh(made.metal()), seats.manifold_to_trimesh(worn.metal())
    return Piece(cast, made.stones, order, photo_camera(),
                 [ReadStones('centre', 'princess', 31, STONE)], pins, made, as_set=set_look, remarks=remarks(),
                 castings=castings(made))


def pictures(photo, piece: Piece, out: Path) -> None:
    import trimesh
    piece = piece.shown()
    gems = look.gems(piece.stones)
    over = look.outline(photo, piece.camera, trimesh.util.concatenate([piece.metal, *gems]))
    over['image'].save(out / 'outline.png')
    print('outline', over['overlap'])
    shown = trimesh.util.concatenate([piece.metal, *[m for _, m in piece.findings]])
    views = look.render(shown, gems, piece.camera, out / 'views', 'rose', size=1500, samples=16)
    look.sheet(photo, views).save(out / 'sheet.jpg', quality=70, optimize=True)


def main(photo: str, out: str, what: str = 'all', weight: str = 'standard') -> int:
    out, t = Path(out), time.time()
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo, weight == 'light')
    print(f'built in {time.time() - t:.0f} s, {len(piece.metal.faces)} faces, {piece.metal.volume:.0f} mm3')
    if what in ('all', 'look'):
        pictures(photo, piece, out)
    if what == 'look':
        return 0
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones,
                             as_set=piece.as_set, findings=piece.findings, assembly=piece.assembly, remarks=piece.remarks)
    print('castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'], '| g', rep['grams'])
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:5]))
