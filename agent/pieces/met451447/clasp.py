"""The clasp of the Met armlet 57.88a-c: two hollow sleeves with their roundels, granulated bosses and cups, and the
hinge between them with its removable pin. Read off wb-57.88c (front), h and i (heights), b and g (back). Lengths in mm.

Each half's `panel` frame: x to the picture's right, y up, z out of the clasp's face, the origin between its two discs.
The front pin is a bayonet: two lugs at its foot pass the keyways of all seven knuckles, and a quarter turn of the
finial locks them under the lowest one. It is delivered locked. How the original's pin came out is not visible.

Coarser than the original, so that it casts: granules 0.52 (about 0.42), sheet 0.8 and discs 1.0 (about 0.2 to 0.4),
filigree wire 0.45 (about 0.25), cup walls 0.5 (about 0.2).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from clasp_forms import (GRAIN, Bulb, Frame, Solid, along, axis_frame, circle_row, curl, cylinder, grains, loft,
                         on_barrel, one_body, pear_outline, prism, ring_wire, rod, sides, union)
from clasp_roundel import KNOB, Roundel, gusset, roundel
from frame import CLASP_DEG, CLEAR, COLLAR_OVERLAP, FRONT_HINGE_Z, TUBE_R, WALL, hoop_point, hoop_tangent

SIDES = {'right': 1, 'left': -1}
PANEL_X, PANEL_Z, PANEL_DEG = 16.3, 30.5, 16.5     # middle of a half's face, and its turn away from the other half
DISC_Y, SPLAY_DEG = 19.1, 8.5                      # the discs also lean apart, up and down
SLEEVE_R = 8.0
BOSS_SCALE, BOSS_H = 1.18, 5.0                     # the bosses' plan sizes below, and their height, as the front picture asks
SLEEVE_IN = (3.9, 35.0)                            # x, z of the sleeve's middle at the hinge
SLEEVE_AXIS = 2.8                                  # height of the sleeve's middle over the discs' front
COLLAR_R, COLLAR_W = 8.6, 2.7
WIRE = 0.45                                        # filigree

PITCH_Y, KNUCKLES = 5.83, 7                        # the odd knuckles, from the top, belong to the picture's left half
KNUCKLE_R, BORE_R, KEY_R, KEY_W = 3.0, 1.5, 2.1, 1.4
HEM_X, HEM_Y = 3.9, 26.5                           # the upright sheet along the hinge: its inner face, half its length
NECK_R, FINIAL_R, FINIAL_H = 2.75, 3.3, 4.3
LUG_H = 1.2
HINGE = Frame(np.array([0.0, 0.0, FRONT_HINGE_Z]), np.array([[0.0, 1, 0], [0, 0, 1], [1, 0, 0]]))   # x: to the viewer
# the three large granules on the first and last knuckle: (degrees round from the front, height)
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
class Half:
    bosses: tuple[Boss, ...]
    cups: tuple[tuple[float, float], ...]
    roundels: tuple[Roundel, Roundel]              # upper, lower


HALVES = {
    'left': Half(
        (Boss(12.0, 10.6, 6.6, 7.0, 9.6, -58), Boss(2.0, 6.5, 8.6, 6.8, 6.9, 0), Boss(-2.0, 0.0, 10.2, 7.2, 9.8, 8),
         Boss(10.0, 2.2, 10.2, 7.4, 9.2, 178), Boss(4.4, -4.8, 8.6, 6.6, 7.6, 88), Boss(11.7, -7.4, 6.6, 7.0, 9.6, 60)),
        ((-8.3, 8.4), (-7.2, -9.4)),
        (Roundel('upper left roundel', 12.8, -0.3, 78, (0.0, 0.0), 'right'),
         Roundel('lower left roundel', 12.1, 0.6, 85, (3.5, 1.2), 'right'))),
    'right': Half(
        (Boss(-11.9, 10.0, 6.6, 7.4, 9.4, -96), Boss(-3.0, 6.2, 8.6, 6.8, 6.9, 0), Boss(2.6, 0.0, 10.2, 7.2, 10.2, 175),
         Boss(-10.4, 1.2, 10.2, 7.6, 9.4, 0), Boss(-3.3, -5.4, 8.6, 6.6, 7.7, 90),
         Boss(-12.2, -8.4, 6.6, 7.2, 10.0, 118)),
        ((8.6, 10.2), (7.3, -10.6)),
        (Roundel('upper right roundel', 12.7, 0.2, 71, (0.0, 0.0), 'left'),
         Roundel('lower right roundel', 12.1, -0.6, 75, (-2.0, 1.2), 'left')))}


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
    a, b = np.array([SLEEVE_IN[0], 0, SLEEVE_IN[1]]), hoop_point(CLASP_DEG)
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


def _collar(side: int, step: float, name: str) -> tuple[list[Solid], list[Solid]]:
    frame, wide = collar_frame(side), COLLAR_W + COLLAR_OVERLAP
    barrel = on_barrel(COLLAR_R)
    metal = [cylinder(COLLAR_R, -COLLAR_W, COLLAR_OVERLAP, step, name)]
    around = along([(0.0, 0.0), (2 * np.pi * COLLAR_R, 0.0)])[:-1, 0]
    for z in (-COLLAR_W + 0.3, -COLLAR_W + 0.75, COLLAR_OVERLAP - 0.75, COLLAR_OVERLAP - 0.3):
        metal += grains(*barrel(around, np.full_like(around, z)), GRAIN, step)
    middle, reach = COLLAR_OVERLAP - wide / 2, np.radians(118) * COLLAR_R
    beads = along([(-reach, 0.0), (reach, 0.0)], 1.45)[:, 0]
    metal += grains(*barrel(beads, np.full_like(beads, middle)), 1.3, step, -0.2)
    rest = 2 * np.pi * COLLAR_R - 2 * reach
    count = round(rest / 1.9)
    for i in range(count):
        s = reach + (i + 0.5) * rest / count
        metal += curl(barrel, s, middle, 1.8, WIRE, i % 2 == 0, f'{name} filigree {i + 1}')
    air = cylinder(TUBE_R - WALL, -0.2, COLLAR_OVERLAP + 1, step, name + ' bore')
    return [frame.place(m) for m in metal], [frame.place(air)]


# ---------------------------------------------------------------- bosses and cups

def _boss(b: Boss, at: Frame, step: float, name: str) -> tuple[list[Solid], list[Solid]]:
    """Metal, the plain ball first, and air. Its point faces the viewer, not along the panel. The cavity drains into the
    sleeve through a stem."""
    body = Bulb(pear_outline(b.width * BOSS_SCALE, b.length * BOSS_SCALE, b.tip_deg), BOSS_H, below_deg=155)
    middle, sleeve = at.points((b.x, b.y, b.z)), at.points((b.x, 0, SLEEVE_AXIS))
    metal = [body.body(name), *body.granulated(step), *grains((0, 0, BOSS_H + 0.6), (0, 0, 1), KNOB, step)]
    return ([m.translate(middle) for m in metal] + [rod(middle, sleeve, 2.2, step, name + ' stem')],
            [body.inside(WALL, name).translate(middle), rod(middle, sleeve, 1.3, step, name + ' drain')])


def _cup(x: float, y: float, step: float, name: str) -> tuple[Solid, Solid]:
    """A cup and its hollow: the hollow is cut last, or the disc's rim would stand in it."""
    cup, hollow = cylinder(3.1, 0.4, 6.2, step, name), cylinder(2.6, 3.0, 7, step, name)
    return cup.translate((x, y, 0)), hollow.translate((x, y, 0))


def _strap(side: int, step: float) -> Solid:
    """The ridged strip over the sleeve's back, from one disc's rim to the other's."""
    foot = [(10.8, -2.8), (10.8, -1.4), (5.0, -0.4), (-5.0, -0.4), (-10.8, -1.4), (-10.8, -2.8), (-5, -2.4), (5, -2.4)]
    out = []
    for x0, x1, more in ((-1.5, 1.5, 0.0), (-1.5, -0.7, 0.35), (0.7, 1.5, 0.35)):
        arch = cylinder(SLEEVE_R + 0.8 + more, x0, x1, step, 'back strap').translate((0, SLEEVE_AXIS, 0))
        arch = arch ^ prism([(-20, -20), (20, -20), (20, -1.0), (-20, -1.0)], x0, x1)
        flat = prism([(y, z - (more if z < -2 else 0)) for y, z in foot], x0, x1)
        out.append(union([arch, flat]))
    turned = union(out).transform(np.array([[0.0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]]))
    return turned.translate((-3.6 * side, 0, 0))


# ---------------------------------------------------------------- hinge

def _knuckle_y(number: int) -> float:
    return PITCH_Y * ((KNUCKLES + 1) / 2 - number)


def _knuckle(number: int, side: int, step: float) -> list[Solid]:
    name, half = f'knuckle {number}', (PITCH_Y - CLEAR) / 2
    barrel, raised = on_barrel(KNUCKLE_R), on_barrel(KNUCKLE_R + 0.12)
    metal = [cylinder(KNUCKLE_R, -half, half, step, name)]
    around = along([(0.0, 0.0), (2 * np.pi * KNUCKLE_R, 0.0)])[:-1, 0]
    for z in (half - 0.27, half - 0.71, half - 1.15):
        metal += grains(*barrel(around, np.full_like(around, z)), GRAIN, step)
        metal += grains(*barrel(around, np.full_like(around, -z)), GRAIN, step)
    trio = TRIOS.get(number, ())
    for i in range(6):
        turn = 60 * i + 30
        if all(abs((turn - t + 180) % 360 - 180) > 38 for t, _ in trio):
            s = np.radians(turn) * (KNUCKLE_R + 0.12)
            metal += curl(raised, s, 0.0, 2.75, WIRE, i % 2 == 0, f'{name} filigree {i + 1}')
    for turn, z in trio:
        s = np.radians(turn) * KNUCKLE_R
        metal += curl(barrel, s, z, 2.8, WIRE, True, f'{name} collet')
        metal += grains(*barrel(np.array([s]), np.array([z])), 2.0, step, -0.5)
    web = prism(np.array([(-1.7, 0), (1.7, 0), (1.7, HEM_X + 0.4), (-1.7, HEM_X + 0.4)]) * (1, side), -half, half)
    return [HINGE.place(m.translate((0, 0, _knuckle_y(number)))) for m in [*metal, web]]


def _keyway(z0: float, z1: float) -> Solid:
    return prism([(-KEY_R, -KEY_W / 2), (KEY_R, -KEY_W / 2), (KEY_R, KEY_W / 2), (-KEY_R, KEY_W / 2)], z0, z1)


def _finial(step: float, name: str) -> list[Solid]:
    """The granulated cap of the pin, its flat side at z = 0."""
    dome = Bulb(pear_outline(2 * FINIAL_R, 2 * FINIAL_R, 0), FINIAL_H, below_deg=90)
    a = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    edge = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    return [dome.body(name), *dome.granulated(step, end_deg=86),
            ring_wire(edge * FINIAL_R + (0, 0, 0.25), edge, 0.5, name + ' edge'),
            *grains((0, 0, FINIAL_H + 0.8), (0, 0, 1), 1.5, step)]


ENDS = PITCH_Y * KNUCKLES / 2 - CLEAR / 2                       # the outer faces of the first and last knuckle
CHAMBER = (-ENDS - 1.2, -ENDS - 1.2 - LUG_H - 2 * CLEAR)        # where the lugs turn, under the last knuckle
FOOT_Y, HEAD_Y = -ENDS - 2.4, ENDS + 1.6                        # flat sides of the lower and the upper finial


def _pin_seat(step: float) -> tuple[list[Solid], list[Solid]]:
    """The lower finial, fixed under the last knuckle, and the room in it for the pin's lugs. The bore drains it."""
    over = np.column_stack([np.diag([1.0, -1, -1]), (0, 0, FOOT_Y)])
    cap = [m.transform(over) for m in _finial(step, 'lower finial')]
    neck = cylinder(NECK_R, FOOT_Y - 0.5, -ENDS + 0.3, step, 'lower neck')
    room = cylinder(KEY_R, CHAMBER[1], CHAMBER[0], step, 'lug chamber')
    return [HINGE.place(m) for m in [neck, *cap]], [HINGE.place(room)]


def pin_front(step: float) -> trimesh.Trimesh:
    """Locked: its lugs lie across the keyways."""
    r, foot = BORE_R - CLEAR, CHAMBER[1] + CLEAR
    lugs = prism([(-0.55, -KEY_R + CLEAR), (0.55, -KEY_R + CLEAR), (0.55, KEY_R - CLEAR), (-0.55, KEY_R - CLEAR)], foot,
                 foot + LUG_H) ^ cylinder(KEY_R - CLEAR, foot, foot + LUG_H, step, 'pin lugs')
    solids = [cylinder(r, foot, HEAD_Y, step, 'pin'), lugs,
              cylinder(NECK_R, ENDS + CLEAR, HEAD_Y + 0.4, step, 'pin neck'),
              *(m.translate((0, 0, HEAD_Y)) for m in _finial(step, 'upper finial'))]
    return one_body(HINGE.place(union(solids)), 'pin_front')


# ---------------------------------------------------------------- one half

def _hem(side: int, step: float) -> tuple[list[Solid], list[Solid]]:
    """The upright sheet along the hinge, the beads on the sleeve's edge, and the drain behind the knuckles."""
    sheet = Solid.cube((WALL, 2 * HEM_Y, 6.3)).translate((HEM_X, -HEM_Y, 30.4))
    end = axis_frame((SLEEVE_IN[0] + 0.3, 0, SLEEVE_IN[1]), (1, 0, 0))
    beads = [end.place(g) for g in circle_row(SLEEVE_R, 0, GRAIN, step)]
    drain = Solid.cube((3, 5.0, 1.2)).translate((HEM_X - 1, -2.5, 28.7))
    turn = np.diag([side, 1.0, 1.0]) @ np.eye(3, 4)
    return [m.transform(turn) for m in [sheet, *beads]], [drain.transform(turn)]


def half(which: str, step: float) -> trimesh.Trimesh:
    side, plan = SIDES[which], HALVES[which]
    face = panel(side)
    metal, air = _collar(side, step, f'{which} collar')
    sleeve = _sweep(side, SLEEVE_R, 0.0, 1.0, step, f'{which} sleeve')
    metal.append(sleeve)
    bosses = [_boss(b, face, step, f'{which} boss {i + 1}') for i, b in enumerate(plan.bosses)]
    inside = _sweep(side, SLEEVE_R - WALL, WALL / 28, 1.0, step, f'{which} sleeve inside')
    air.append(inside - union([made[0][0] for made in bosses]))       # the balls keep their whole wall in there
    for made in (_hem(side, step), *bosses):
        metal += made[0]
        air += made[1]
    for i, (x, y) in enumerate(plan.cups):
        cup, hollow = _cup(x, y, step, f'{which} cup {i + 1}')
        metal.append(face.place(cup))
        air.append(face.place(hollow) - sleeve)
    metal.append(face.place(_strap(side, step)))
    for up, r in zip((1, -1), plan.roundels):
        at = face.turned(-up * SPLAY_DEG, (r.x, up * DISC_Y, 0))
        made = roundel(r, step)
        metal += [at.place(m) for m in [*made[0], gusset(side, up)]]
        air += [at.place(a) for a in made[1]]
    first = 1 if which == 'left' else 2
    for number in range(first, KNUCKLES + 1, 2):
        metal += _knuckle(number, side, step)
    air += [HINGE.place(cylinder(BORE_R, CHAMBER[0] - 0.1, ENDS + 2, step, 'bore')),
            HINGE.place(_keyway(CHAMBER[0] - 0.1, ENDS + 2))]
    if which == 'left':
        seat, room = _pin_seat(step)
        metal, air = metal + seat, air + room
    return one_body(union(metal) - union(air), which)


def parts(step: float) -> dict[str, trimesh.Trimesh]:
    """The clasp's castings, closed and locked. step: mm, sets the facets of round walls; below 0.06 the granules get
    rounder too."""
    if not 0 < step <= 0.5:
        raise ValueError(f'step {step} mm: between 0 and 0.5')
    return {'right': half('right', step), 'left': half('left', step), 'pin_front': pin_front(step)}
