"""The clasp of the Met armlet 57.88a-c: two hollow sleeves with their roundels, granulated bosses and cups, and the
hinge between them with its removable pin. Read off wb-57.88c (front), h and i (heights), b and g (back). Lengths in mm.

Each half's `panel` frame: x to the picture's right, y up, z out of the clasp's face, the origin between its two discs.
The front pin is a bayonet: two lugs at its foot and two at its middle pass the keyways of the knuckles, and a quarter
turn of the finial locks them, the lower ones under the lowest knuckle (left half), the others inside the fourth (right).
The foot is slit: one of its lugs stands on a leaf that has to spring past a rib in the lugs' chamber, and snaps in behind it.
It is delivered locked. How the original's pin came out is not visible.

Coarser than the original, so that it casts: granules 0.488 (about 0.42), sheet 0.8 and discs 0.7 (about 0.2 to
0.4), filigree wire 0.45 (about 0.25), cup walls 0.6 (about 0.2). Every mass is hollow with one wall, 0.8, so that the
sleeve can feed it while the gold sets: knuckles, their webs, the lower finial, the metal behind the collar and the strap.
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import shapely
import trimesh
from clasp_forms import (GRAIN, Bulb, Frame, Solid, along, axis_frame, blunt_all, circle_row, cylinder, grains, loft, loop,
                         on_barrel, one_body, pear_outline, prism, ring_wire, rod, rope_ring, sides, union)
from clasp_roundel import LIP, Roundel, gusset, knob, rim, roundel
from frame import (CLASP_DEG, CLASP_TILT_DEG, CLEAR, COLLAR_OVERLAP, FRONT_HINGE_Z, INTO_COLLAR, TUBE_R, WALL, hoop_point,
                   hoop_tangent, skin_wall)

RIM_OFF, RIM_Y = 0.7, {1: 8.7, -1: 10.8}     # the discs' rims stop this far from the hem, and at this height beside
                                                   # the sleeve: cut along its round they would end in a blade
STRAP_X, STRAP_HALF = -3.6, 1.5                     # the strap over the sleeve's back, on the panel, and half its width
GROOVE_HALF = 0.9                                  # of the groove under it: a wider one leaves 0.33 mm at the strap's edges
SIDES = {'right': 1, 'left': -1}
PANEL_X, PANEL_Z, PANEL_DEG = 16.3, 30.5, 16.5     # middle of a half's face, and its turn away from the other half
DISC_Y, SPLAY_DEG = {1: 18.5, -1: 20.2}, {1: 8.5, -1: 4.0}        # the discs also lean apart, the upper and the lower
SLEEVE_R = 7.0                                     # 6.6 on DT485, 7.3 on the front view
BOSS_SCALE, BOSS_H = 1.06, 4.3                     # the bosses' plan sizes below, and their height, as the front view asks
SLEEVE_IN = (3.9, 35.0)                            # x, z of the sleeve's middle at the hinge
SLEEVE_AXIS = 2.8                                  # height of the sleeve's middle over the discs' front
COLLAR_R, COLLAR_W = 8.3, 2.7
COLLAR_FLOOR, COLLAR_ROOM = 0.4 - COLLAR_W, 0.4        # where the hollow begins, and the least height it keeps under the hoop's end
COLLAR_IN = 0.25                                   # the collar's hollow stays this far inside the hoop's skin: it is tilted to the
                                                   # hoop, and past that skin it left a wedge of 0.02 to 0.1 mm between the two
CUP_R, CUP_DEEP, CUP_FULL = 2.9, 3.4, 5.0          # a bowl open to the viewer: radius and depth outside; 2 = half a ball,
CUP_WALL, CUP_FOOT = 0.48, 0.6                     # more = steeper walls on a flatter floor. CUP_FOOT: its stem's radius
CUP_SIDES = 112
CUP_LIP = 0.3                                      # the lip's outer edge is rounded by this, so that it looks as thin as sheet
WIRE = 0.45                                        # filigree
LOOPS = 5                                          # oval loops round a knuckle, two in sight from the front
ROPE, ROPE_LEAD, ROPE_OUT = 0.6, 1.2, 0.05         # the twisted wires along a knuckle's edges, as on the hoop; their middle over it

PITCH_Y, KNUCKLES = 5.83, 7                        # the odd knuckles, from the top, belong to the picture's left half
KNUCKLE_R, BORE_R, KEY_R, KEY_W = 3.0, 1.45, 2.15, 1.7
HINGE_X = 0.6                                      # the hinge stands this far to the picture's right of the middle
HEM_X, HEM_Y = 3.9, (-26.2, 25.6)                  # the upright sheet along the hinge: its inner face, its two ends
HEM_Z, HEM_ROUND, HEM_BREAK = (30.4, 36.7), 2.9, 0.2   # its depth, the round of its corners, and how far its edges are broken
RIM_ROUND = 5.0                                      # a disc's rim sinks into the disc over this length at its two ends, round like a leaf
NECK_R, FINIAL_R, FINIAL_H = 2.9, 3.4, 3.7
LUG_H, LUG_W = 1.2, 1.1                             # height and width of the pin's lugs
PIN_PLAY, LUG_R = 0.1, 1.95                        # the pin is cast apart and polished in: its play all round; the lugs' reach
SLIT, LEAF, LEAF_LONG = 0.5, 0.8, 12.0             # the slit up the pin's foot, and the leaf it parts from it: thickness, length
RIB_BITE, RIB_AT = 0.25, (112.0, 118.0, 124.0, 142.0)    # the rib stands this far into the leaf lug's way. Degrees round the chamber: its
                                                   # steep side, which holds, its top, and its soft side, over which the pin is closed
STOP_R, STOP_AT = 1.55, (222.0, 250.0)             # and the stop that the other lug runs onto: no turning past the locked place
MIDDLE = 4                                         # the pin has lugs in the hollow of this knuckle of the right half too
WEB = 1.7                                          # half the width of the box between a knuckle and the hem
HINGE = Frame(np.array([HINGE_X, 0.0, FRONT_HINGE_Z]), np.array([[0.0, 1, 0], [0, 0, 1], [1, 0, 0]]))   # x: to the viewer
# the three large granules on the first and last knuckle: (degrees round from the front, height)
TRIO_D, TRIO_OUT, TRIO_BORE = 2.0, 0.5, 0.4         # their size, their middles' height over the barrel, and the hole that
                                                   # opens them to the knuckle's room, or they would set last
BESIDE_WEB = -45                                 # degrees round the barrel: from here on a trio granule stands beside the web
TRIOS = {1: ((-24, 1.4), (-47, -0.9), (5, -0.8)), 7: ((-52, 0.6), (-6, 0.9), (-28, -1.3))}


@dataclass(frozen=True)
class Boss:
    """A granulated boss on the sleeve: its middle on the panel, width, length and picture angle of its tip."""
    x: float
    y: float
    z: float
    width: float
    length: float
    tip_deg: float


@dataclass(frozen=True)
class Cup:
    """One of the four open cups: the middle of its mouth on the panel, and how far it looks up and to the right."""
    x: float
    y: float
    z: float
    up_deg: float
    right_deg: float


@dataclass(frozen=True)
class Half:
    bosses: tuple[Boss, ...]
    cups: tuple[Cup, Cup]                          # upper, lower
    roundels: tuple[Roundel, Roundel]              # upper, lower


HALVES = {
    'left': Half(
        (Boss(11.7, 12.0, 5.6, 7.0, 9.6, -58), Boss(2.0, 6.6, 7.6, 6.8, 6.9, 0), Boss(-2.0, 0.9, 10.4, 7.2, 9.8, 8),
         Boss(11.2, 3.7, 9.2, 7.4, 9.2, 178), Boss(4.4, -3.0, 8.8, 6.6, 7.6, 88), Boss(11.8, -4.9, 6.8, 7.0, 9.6, 60)),
        (Cup(-5.4, 9.9, 10.5, -6, 12), Cup(-6.9, -9.3, 6.4, -10, -4)),
        (Roundel('upper left roundel', 12.8, -0.9, 78, (0.0, 0.0), 'right'),
         Roundel('lower left roundel', 12.4, -0.1, 85, (3.5, 1.2), 'right'))),
    'right': Half(
        (Boss(-10.1, 10.9, 5.6, 7.4, 9.4, -96), Boss(-1.5, 6.7, 7.6, 6.8, 6.9, 0), Boss(3.4, 2.4, 10.4, 7.2, 10.2, 175),
         Boss(-9.4, 2.1, 9.2, 7.6, 9.4, 0), Boss(-1.9, -3.0, 8.8, 6.6, 7.7, 90),
         Boss(-10.8, -6.8, 6.8, 7.2, 10.0, 118)),
        (Cup(8.9, 12.3, 7.0, 12, 24), Cup(7.8, -9.8, 6.4, 10, 6)),
        (Roundel('upper right roundel', 12.7, 0.2, 71, (0.0, 0.0), 'left'),
         Roundel('lower right roundel', 12.4, -0.4, 75, (-2.0, 1.2), 'left')))}


def panel(side: int) -> Frame:
    c, s = np.cos(np.radians(PANEL_DEG)), side * np.sin(np.radians(PANEL_DEG))
    return Frame(np.array([side * PANEL_X, 0, PANEL_Z]), np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]))


def collar_frame(side: int) -> Frame:
    """z along the hoop away from the clasp, x out of the armlet; the origin where the hoop begins."""
    z = side * hoop_tangent(side * CLASP_DEG)
    x = np.array([-z[2], 0, z[0]]) * side
    return Frame(hoop_point(side * CLASP_DEG), np.column_stack([x, np.cross(z, x), z]))


# ---------------------------------------------------------------- sleeve and collar

def _sweep(side: int, radius: float, from_t: float, to_t: float, step: float, name: str) -> Solid:
    """A round bar along the sleeve's middle line, a cubic from the hinge (t = 0) to the hoop's end (t = 1)."""
    a, b = np.array([SLEEVE_IN[0] + side * HINGE_X, 0, SLEEVE_IN[1]]), hoop_point(CLASP_DEG)
    reach = np.linalg.norm(b - a)
    da, db = reach * np.array([1.0, 0, 0]), reach * hoop_tangent(CLASP_DEG)
    t = np.linspace(from_t, to_t, 32)[:, None]
    line = (2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * da + (3 * t**2 - 2 * t**3) * b + (t**3 - t**2) * db
    along_it = np.gradient(line, axis=0)
    along_it /= np.linalg.norm(along_it, axis=1, keepdims=True)
    along_it[0] = (1, 0, 0) if from_t == 0 else along_it[0]
    turn = np.linspace(0, 2 * np.pi, sides(radius, step), endpoint=False)[None, :, None]
    out = np.cross(along_it, (0, 1.0, 0))[:, None]
    rings = line[:, None] + radius * (np.cos(turn) * out + np.sin(turn) * np.array([0, 1.0, 0]))
    return loft(rings * (side, 1, 1), name)


def _under_hoop(collar: Frame) -> Solid:
    """The side of the collar's hollow where the hoop's end stands COLLAR_ROOM or more over its floor. The clasp is tilted to the
    hoop: on the other side floor and end met in a wedge that ran out to nothing."""
    t = np.radians(CLASP_TILT_DEG)
    turn = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    a, b, c = collar.axes[:, 2] @ turn @ collar.axes                 # height along the hoop of a point of the collar's frame
    way, slope = np.degrees(np.arctan2(-b, -a)), np.hypot(a, b)
    first = (INTO_COLLAR + (COLLAR_FLOOR + COLLAR_ROOM) * c) / slope
    return Solid.cube((50, 50, 50), True).translate((first + 25, 0, 0)).rotate((0, 0, way))


def _collar(side: int, step: float, name: str) -> tuple[list[Solid], list[Solid]]:
    frame, wide = collar_frame(side), COLLAR_W + COLLAR_OVERLAP
    barrel = on_barrel(COLLAR_R)
    metal = [cylinder(COLLAR_R, -COLLAR_W, COLLAR_OVERLAP, step, name)]
    around = along([(0.0, 0.0), (2 * np.pi * COLLAR_R, 0.0)])[:-1, 0]
    for z in (-COLLAR_W + 0.3, -COLLAR_W + 0.75, COLLAR_OVERLAP - 0.75, COLLAR_OVERLAP - 0.3):
        metal += grains(*barrel(around, np.full_like(around, z)), GRAIN)
    middle, reach = COLLAR_OVERLAP - wide / 2, np.radians(118) * COLLAR_R
    beads = along([(-reach, 0.0), (reach, 0.0)], 1.45)[:, 0]
    metal += grains(*barrel(beads, np.full_like(beads, middle)), 1.3, -0.2)
    rest = 2 * np.pi * COLLAR_R - 2 * reach
    count = round(rest / 1.9)
    for i in range(count):
        s = reach + (i + 0.5) * rest / count
        metal += loop(lambda a, b: barrel(a, b + middle), s, 1.8 - WIRE, 1.8, WIRE, i % 2 == 0, f'{name} filigree {i + 1}')
    air = [cylinder(TUBE_R - skin_wall(), -INTO_COLLAR, COLLAR_OVERLAP + 1, step, name + ' bore'),
           cylinder(TUBE_R - COLLAR_IN, COLLAR_FLOOR, -1.5, step, name + ' core') ^ _under_hoop(frame)]
    # both end clear of the hoop's end (z = 0), which stands askew to the tilted collar: a floor 0.2 mm before it left a slit
    return [frame.place(m) for m in metal], [frame.place(a) for a in air]


# ---------------------------------------------------------------- bosses and cups

def _boss(b: Boss, at: Frame, step: float, name: str) -> tuple[list[Solid], list[Solid]]:
    """Metal and air. Its point faces the viewer, not along the panel. The cavity opens into the sleeve where the two meet,
    and through a stem where the ball stands beside the sleeve."""
    body = Bulb(pear_outline(b.width * BOSS_SCALE, b.length * BOSS_SCALE, b.tip_deg), BOSS_H, below_deg=155)
    middle, sleeve = at.points((b.x, b.y, b.z)), at.points((b.x, 0, SLEEVE_AXIS))
    ball, bore = knob(BOSS_H, step, name)
    metal = [body.body(name), *body.granulated(), ball]
    return ([m.translate(middle) for m in metal] + [rod(middle, sleeve, 2.2, step, name + ' stem')],
            [body.inside(skin_wall(), name).translate(middle), bore.translate(middle),
             rod(middle, sleeve, 1.3, step, name + ' drain')])


def _cup(c: Cup, step: float, name: str) -> tuple[Solid, Solid]:
    """A cup on its stem, and its hollow: the hollow is cut last, or the disc's rim would stand in it."""
    lean = np.tan(np.radians([c.right_deg, c.up_deg]))
    mouth = axis_frame((c.x, c.y, c.z), (*lean, 1.0))

    def bowl(less: float, rise: float, lip: float) -> Solid:
        size = np.array([CUP_R - less, CUP_DEEP - less])
        a = np.linspace(0, np.pi / 2, CUP_SIDES // 4 + 1)               # the way the skin looks: rows of equal turn
        way = np.c_[np.cos(a), np.sin(a)] * size
        full = CUP_FULL / (CUP_FULL - 1)
        reach = (way ** full).sum(axis=1, keepdims=True) ** (1 / full)
        side = size * (1, -1) * (way / reach) ** (full - 1)
        r = np.linspace(0, np.pi / 2, 16 if lip else 1)[:, None]           # the lip's round, then the flat top to the middle
        top = [CUP_R - less - lip, rise - lip] + lip * np.c_[np.cos(r), np.sin(r)]
        outline = np.r_[side[side[:, 1] < rise - lip][::-1], top, [[0, rise]]]
        return Solid.revolve(m3d.CrossSection([outline], m3d.FillRule.NonZero), CUP_SIDES)
    floor = mouth.points((0, 0, -CUP_DEEP + CUP_WALL / 2))
    stem = rod((0.85 * c.x, c.y + 2 * np.sign(c.y), -0.3), floor, CUP_FOOT, step, name + ' stem')
    return mouth.place(bowl(0, 0, CUP_LIP)) + stem, mouth.place(bowl(CUP_WALL, 0.5, 0))


def _strap(side: int, step: float) -> tuple[Solid, Solid]:
    """The ridged strip over the sleeve's back, from one disc's rim to the other's, and the groove inside the sleeve that
    keeps the metal behind it one wall thick."""
    foot, sheet = [(10.8, -1.4), (5.0, -0.4), (-5.0, -0.4), (-10.8, -1.4)], 0.6
    below = [(-20, -20), (20, -20), (20, -1.0), (-20, -1.0)]
    out = []
    for x0, x1, more in ((-STRAP_HALF, STRAP_HALF, 0.0), (-STRAP_HALF, -0.7, 0.25), (0.7, STRAP_HALF, 0.25)):
        arch = cylinder(SLEEVE_R + 0.4 + more, x0, x1, step, 'back strap').translate((0, SLEEVE_AXIS, 0))
        arch = arch ^ prism(below, x0, x1)
        flat = prism([*foot, *((y, z - sheet - more) for y, z in reversed(foot))], x0, x1)
        out.append(union([arch, flat]))
    groove = cylinder(SLEEVE_R + 0.4 - skin_wall(), -GROOVE_HALF, GROOVE_HALF, step, 'strap groove').translate((0, SLEEVE_AXIS, 0))
    groove = groove ^ prism(below, -GROOVE_HALF, GROOVE_HALF)
    upright = np.array([[0.0, 0, 1, STRAP_X * side], [1, 0, 0, 0], [0, 1, 0, 0]])
    return union(out).transform(upright), groove.transform(upright)


# ---------------------------------------------------------------- hinge

def _knuckle_y(number: int) -> float:
    return PITCH_Y * ((KNUCKLES + 1) / 2 - number)


def _knuckle(number: int, side: int, step: float) -> list[Solid]:
    name, half = f'knuckle {number}', (PITCH_Y - CLEAR) / 2
    barrel, raised = on_barrel(KNUCKLE_R), on_barrel(KNUCKLE_R + 0.12)
    metal = [cylinder(KNUCKLE_R, -half, half, step, name)]
    for z, hand in ((half - 0.32, 1), (half - 0.87, -1)):
        metal += [rope_ring(KNUCKLE_R + ROPE_OUT, way * z, ROPE, ROPE_LEAD, way * hand, f'{name} rope') for way in (1, -1)]
    trio = TRIOS.get(number, ())
    for i in range(LOOPS):
        turn = 360 / LOOPS * (i - 0.5)
        if all(abs((turn - t + 180) % 360 - 180) > 38 for t, _ in trio):
            s = np.radians(turn) * (KNUCKLE_R + 0.12)
            metal += loop(raised, s, 2 * np.pi * (KNUCKLE_R + 0.12) / LOOPS, 2.85, WIRE, i % 2 == 0, f'{name} filigree {i + 1}')
    for turn, z in trio:
        s = np.radians(turn) * KNUCKLE_R
        metal += loop(lambda a, b, z=z: barrel(a, b + z), s, 2.8 - WIRE, 2.8, WIRE, True, f'{name} collet')[:1]
        metal += grains(*barrel(np.array([s]), np.array([z])), TRIO_D, -TRIO_OUT)
    return [HINGE.place(m.translate((0, 0, _knuckle_y(number)))) for m in [*metal, _web(WEB, HEM_X + 0.4, half, side)]]


def _web(wide: float, reach: float, half: float, side: int) -> Solid:
    """The block from the pin's axis towards the hem: 2 x wide across, 2 x half high."""
    return prism(np.array([(-wide, 0), (wide, 0), (wide, reach), (-wide, reach)]) * (1, side), -half, half)


def _knuckle_room(number: int, side: int, step: float) -> Solid:
    """The hollow of a knuckle and its web: the pin bears on the lips at both ends, and the bore drains it."""
    half = (PITCH_Y - CLEAR) / 2 - WALL
    room = cylinder(KNUCKLE_R - WALL, -half, half, step, f'knuckle {number} room') + _web(WEB - WALL, HEM_X, half, side)
    out = on_barrel(KNUCKLE_R + TRIO_OUT + TRIO_BORE)
    for turn, z in TRIOS.get(number, ()):
        end = out(np.radians(turn) * (KNUCKLE_R + TRIO_OUT + TRIO_BORE), z)[0]
        start = (0, 0, z)
        if turn < BESIDE_WEB:                       # from deeper in the web's room, or the bore leaves its flat wall in a 38 degree blade
            a = np.radians(turn - 30)
            start = (1.2 * np.cos(a), 1.2 * np.sin(a), z)
        room += rod(start, end, TRIO_BORE, step, f'knuckle {number} granule bore')
    return HINGE.place(room.translate((0, 0, _knuckle_y(number))))


def _keyway(z0: float, z1: float) -> Solid:
    return prism([(-KEY_R, -KEY_W / 2), (KEY_R, -KEY_W / 2), (KEY_R, KEY_W / 2), (-KEY_R, KEY_W / 2)], z0, z1)


def _finial_dome() -> Bulb:
    return Bulb(pear_outline(2 * FINIAL_R, 2 * FINIAL_R, 0), FINIAL_H, below_deg=90)


def _finial(step: float, name: str) -> list[Solid]:
    """The granulated cap of the pin, its flat side at z = 0."""
    dome = _finial_dome()
    a = np.linspace(0, 2 * np.pi, 80, endpoint=False)
    edge = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    return [dome.body(name), *dome.granulated(end_deg=79),
            ring_wire(edge * FINIAL_R + (0, 0, 0.25), edge, 0.5, name + ' edge'),
            knob(FINIAL_H, step, name)[0]]


ENDS = PITCH_Y * KNUCKLES / 2 - CLEAR / 2                       # the outer faces of the first and last knuckle
LEDGE = 0.2                                                     # metal between the last knuckle and the lugs' chamber
CHAMBER = (-ENDS - LEDGE, -ENDS - LEDGE - LUG_H - 2 * CLEAR)    # where the lugs turn, under the last knuckle
FOOT_Y, HEAD_Y = -ENDS - 3.4, ENDS + 2.8                        # flat sides of the lower and the upper finial


def _pin_seat(step: float) -> tuple[list[Solid], list[Solid]]:
    """The lower finial, fixed under the last knuckle, and the room in it for the pin's lugs. The bore
    drains it; it ends close under the worn pin, or the pin would shut a hollow off."""
    over = np.column_stack([np.diag([1.0, -1, -1]), (0, 0, FOOT_Y)])
    cap = [m.transform(over) for m in _finial(step, 'lower finial')]
    neck = cylinder(NECK_R, FOOT_Y - 0.5, -ENDS + 0.3, step, 'lower neck')
    room = _chamber(FOOT_Y - WALL - 0.1, CHAMBER[0])
    return [HINGE.place(m) for m in [neck, *cap]], [HINGE.place(room)]


def _chamber(z0: float, z1: float) -> Solid:
    """The round room the lower lugs turn in, with the rib that the sprung lug snaps behind and the other lug's stop."""
    deg = np.arange(0, 360, 1.5)
    a, b, c, d = RIB_AT
    up = np.interp(deg, (a, b, c, d), (0, 1, 1, 0))
    r = KEY_R - (KEY_R - LUG_R + RIB_BITE) * up * up * (3 - 2 * up)
    lo, hi = STOP_AT
    r = np.minimum(r, KEY_R - (KEY_R - STOP_R) * np.clip(np.minimum(deg - lo + 4, hi + 2 - deg) / 4, 0, 1))
    t = np.radians(deg)
    return prism(np.stack([r * np.cos(t), r * np.sin(t)], 1), z0, z1)


def _lugs(z: float, step: float) -> Solid:
    """Two lugs of the pin, from height z up, turned across the keyways; every edge is broken."""
    flat = shapely.box(-LUG_W / 2, -KEY_R, LUG_W / 2, KEY_R) & shapely.Point(0, 0).buffer(LUG_R, sides(LUG_R, step) // 4)
    less = flat.buffer(-LUG_BREAK)
    return Solid.batch_hull([prism(less.exterior.coords[:-1], z, z + LUG_H),
                             prism(less.buffer(LUG_BREAK, 24).exterior.coords[:-1], z + LUG_BREAK, z + LUG_H - LUG_BREAK)])


PIN_R = BORE_R - PIN_PLAY
LUG_BREAK = 0.1                                                 # mm: no sharp edge on what runs in the gold
PIN_FOOT = CHAMBER[1] + CLEAR
LEAF_FROM = PIN_R - LEAF                                        # the leaf's flat side, from the pin's middle; the slit lies before it


def pin_front(step: float) -> trimesh.Trimesh:
    """Locked: its lugs lie across the keyways."""
    solids = [cylinder(PIN_R, PIN_FOOT, HEAD_Y, step, 'pin'), _lugs(PIN_FOOT, step), _lugs(_knuckle_y(MIDDLE) - LUG_H / 2, step),
              cylinder(NECK_R, ENDS + CLEAR + 0.03, HEAD_Y + 0.4, step, 'pin neck'),       # 0.03: the knuckle's rope
              *(m.translate((0, 0, HEAD_Y)) for m in _finial(step, 'upper finial'))]
    top = PIN_FOOT + LEAF_LONG
    slit = prism([(-9, LEAF_FROM - SLIT), (9, LEAF_FROM - SLIT), (9, LEAF_FROM), (-9, LEAF_FROM)], PIN_FOOT - 1, top)
    end = Solid.cylinder(18, SLIT / 2, SLIT / 2, 120, True).rotate((0, 90, 0)).translate((0, LEAF_FROM - SLIT / 2, top))   # round: no crack starts there
    return one_body(HINGE.place(union(solids) - slit - end), 'pin_front')


def click() -> dict[str, np.ndarray]:
    """The leaf on the closed clasp, for bench.closures: its root and tip, the way it gives, and a box round its lug alone."""
    middle = LEAF_FROM + LEAF / 2
    low = HINGE.points((0, LEAF_FROM - 0.05, PIN_FOOT - 1))
    return {'root': HINGE.points((0, middle, PIN_FOOT + LEAF_LONG)), 'tip': HINGE.points((0, middle, PIN_FOOT + 0.1)),
            'bend': -HINGE.axes[:, 1], 'lug': np.array([low - (0, 0, 3), HINGE.points((3, KEY_R, PIN_FOOT + LUG_H + 0.1))])}


# ---------------------------------------------------------------- one half

def _hem(side: int, step: float) -> tuple[list[Solid], list[Solid]]:
    """The upright sheet along the hinge, the beads on the sleeve's edge, and the drain behind the knuckles."""
    turn = np.linspace(0, 2 * np.pi, 120, endpoint=False) + np.pi / 120       # round ends, as the photo's thin leaf
    way = np.stack([np.cos(turn), np.sin(turn)], 1)
    middle = np.where(way > 0, [HEM_Y[1] - HEM_ROUND, HEM_Z[1] - HEM_ROUND], [HEM_Y[0] + HEM_ROUND, HEM_Z[0] + HEM_ROUND])
    sheet = loft(np.stack([np.c_[np.full(120, HEM_X + x), middle + (HEM_ROUND - less) * way]
                           for x, less in ((0, HEM_BREAK), (HEM_BREAK, 0), (WALL - HEM_BREAK, 0), (WALL, HEM_BREAK))]), 'hem')
    end = axis_frame((SLEEVE_IN[0] + 0.3, 0, SLEEVE_IN[1]), (1, 0, 0))
    beads = [end.place(g) for g in circle_row(SLEEVE_R, 0, GRAIN)]
    drain = Solid.cube((3, 4.4, 1.2)).translate((HEM_X - 1, -2.2, 28.7))
    turn = np.column_stack([np.diag([side, 1.0, 1.0]), (HINGE_X, 0, 0)])
    return [m.transform(turn) for m in [sheet, *beads]], [drain.transform(turn)]


def _up_to(x: float, side: int) -> Solid:
    """All the room from the hinge to x on one half's side."""
    deep = 100.0
    return Solid.cube((deep, deep, deep), True).translate((HINGE_X + side * (x - deep / 2), 0, 0))


def _rim_arc(at: Frame, side: int, up: int, radius: float) -> Solid:
    """Where a disc's rim stands, clear of the hem and the sleeve: a sector of its round, so that its ends are cut square.
    Cut along the hem or the sleeve they tapered to a blade."""
    t = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    free = np.ones(len(t), bool)
    for r in (radius, radius - WALL):
        for z in (0, -LIP):
            p = at.points(np.stack([r * np.cos(t), r * np.sin(t), np.full_like(t, z)], 1))
            height = (p - panel(side).origin) @ panel(side).axes[:, 1]
            free &= (side * (p[:, 0] - HINGE_X) > HEM_X + WALL + RIM_OFF) & (up * height > RIM_Y[up])
    turn = int(np.flatnonzero(~free)[0])
    free, t = np.roll(free, -turn), np.roll(t, -turn)
    edges = np.flatnonzero(np.diff(np.r_[False, free, False].astype(int))).reshape(-1, 2)
    a, b = max(edges, key=lambda e: e[1] - e[0])
    ends = np.unwrap(t[a:b])[[0, -1]]
    turn = np.linspace(*ends, 400)
    far = np.clip(np.minimum(turn - ends[0], ends[1] - turn) * radius / RIM_ROUND, 0, 1)
    deep = np.maximum((LIP + 1) * np.sqrt(1 - (1 - far) ** 2), 0.3)
    way = np.stack([np.cos(turn), np.sin(turn), 0 * turn], 1)
    corners = [(0.5 * radius, 1.0), (2 * radius, 1.0), (2 * radius, None), (0.5 * radius, None)]
    return loft(np.stack([q * way + np.array([0, 0, 1.0]) * (-deep if z is None else z + 0 * deep)[:, None] for q, z in corners], 1), 'rim arc')


def _roundel_on(side: int, up: int, r: Roundel, step: float) -> tuple[list[Solid], list[Solid]]:
    """Metal and air of one roundel in its place, with its gusset. Its disc ends in the hem's sheet, its rim stops before
    the hem and the sleeve, and the gusset makes way for the strap: where two sheets lay on each other the gold would set
    last."""
    at = panel(side).turned(-up * SPLAY_DEG[up], (r.x, up * DISC_Y[up], 0))
    metal, air = roundel(r, step)
    under_strap = Solid.cube((2 * STRAP_HALF - 0.2, 60, 60), True).translate((STRAP_X * side, 0, 0))
    return ([*(at.place(m) - _up_to(HEM_X + WALL / 2, side) for m in metal),
             at.place(rim(r, step) ^ _rim_arc(at, side, up, r.radius)),
             at.place(gusset(side, up)) - panel(side).place(under_strap) - _up_to(HEM_X + WALL / 2, side)], [at.place(a) for a in air])


BLUNT_FROM = 4.45                                               # mm from the hinge's middle: its own wall ends at 4.56


def half(which: str, step: float) -> trimesh.Trimesh:
    side, plan = SIDES[which], HALVES[which]
    face = panel(side)
    metal, air = _collar(side, step, f'{which} collar')
    sleeve = _sweep(side, SLEEVE_R, 0.0, 1.0, step, f'{which} sleeve')
    carrier = sleeve + collar_frame(side).place(cylinder(COLLAR_R, -COLLAR_W, COLLAR_OVERLAP, step, f'{which} collar'))
    metal.append(sleeve)
    bosses = [_boss(b, face, step, f'{which} boss {i + 1}') for i, b in enumerate(plan.bosses)]
    tube = _sweep(side, SLEEVE_R - skin_wall(), WALL / 28, 1.0, step, f'{which} sleeve inside')
    air.append(tube)
    wall = Solid.cube((2 * BLUNT_FROM, 200, 200), True).translate((HINGE_X, 0, 0))         # at the hinge the channels would bite .45 mm into a wall of .7
    air += [ch - wall for ch in blunt_all([pair for _, (room, _, drain) in bosses for pair in ((room, tube), (drain, tube), (room, drain))])]
    for made in (_hem(side, step), *bosses):
        metal += made[0]
        air += made[1]
    for i, c in enumerate(plan.cups):
        cup, hollow = _cup(c, step, f'{which} cup {i + 1}')
        metal.append(face.place(cup))
        air.append(face.place(hollow) - carrier)             # or it would thin the wall under the cup
    strap, groove = _strap(side, step)
    metal.append(face.place(strap))
    air.append(face.place(groove))
    for up, r in zip((1, -1), plan.roundels):
        made = _roundel_on(side, up, r, step)
        metal += made[0]
        air += made[1]
    first = 1 if which == 'left' else 2
    for number in range(first, KNUCKLES + 1, 2):
        metal += _knuckle(number, side, step)
        air.append(_knuckle_room(number, side, step))
    air += [HINGE.place(cylinder(BORE_R, CHAMBER[0] - 0.1, ENDS + 2, step, 'bore')),
            HINGE.place(_keyway(CHAMBER[0] - 0.1, ENDS + 2))]
    if which == 'left':
        seat, room = _pin_seat(step)
        metal, air = metal + seat, air + room
    return one_body(union(metal) - union(air), which)


def parts(step: float) -> dict[str, trimesh.Trimesh]:
    """The clasp's castings, closed and locked. step: mm, sets the facets of round walls."""
    if not 0 < step <= 0.5:
        raise ValueError(f'step {step} mm: between 0 and 0.5')
    return {'right': half('right', step), 'left': half('left', step), 'pin_front': pin_front(step)}
