"""The Met armlet's four domed roundels and the coins on their backs, in the roundel's own frame: middle of the disc's
front at the origin, z towards the viewer, x to the picture's right, y up. Lengths in mm."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely
from clasp_forms import (GRAIN, PITCH, Bulb, Solid, along, apart, circle_row, cylinder, grains, loft, pear_outline,
                         prism, ring_wire, tube)
from frame import FACET, WALL

PLATE = 0.7                     # disc and coin in one sheet: the original's two thin sheets, about 0.4 together
DOME_CUT = -0.05                # the dome's hollow goes this far into the disc: two faces in one plane leave folds
LIP = 2.6                       # the rim's depth behind the front
DOME_R = 9.9
BOSS_R, BOSS_H, BOSS_Z = 4.1, 3.9, 10.4
KNOB, KNOB_UP, KNOB_BORE = 1.6, 0.5, 0.29   # the ball on a boss, its middle over the boss's top, and the hole that opens it
                                            # to the boss's room, or it would set last
BEAD, BEAD_PITCH = 1.2, 1.3    # the large granules round the dome
FOOT_BEAD, TIP_BEAD = 0.95, 0.9 # those on the dome, between its openings and at their tips
OPENINGS = 5
RIB_W, RIB_UP, RIB_FROM, RIB_TO = 1.75, 0.45, 4.0, 12.3    # the raised strip between two openings: three beaded wires on it
RIM_W, RIM_UP = 1.10, 0.45      # the raised border round an opening, two beaded wires on it, a row of granules at its foot
TIP, FOOT, HOLE_W = 5.0, 10.6, 3.1     # an opening from its tip to its round foot, measured over the dome from the top
COIN_R = 9.8
RELIEF, DRAFT = 0.4, 0.4        # height of the script, and how much its sides slope
# the strokes below are px of wb-57.88b.JPG, cropped at (690, 170) for 'left' and (1340, 160) for 'right'
COIN_PX, COIN_MIDDLE = 17.8, (240, 232)     # px per mm, the coin's middle

# the coin's script, seen from behind: polylines, and rings as (x, y, radius)
LINES = {
    'left': [[(108, 152), (150, 170), (165, 165), (118, 200)], [(165, 165), (168, 140), (178, 145), (190, 190)],
             [(192, 125), (245, 115)], [(200, 147), (245, 143), (278, 170)], [(215, 188), (245, 180), (265, 170)],
             [(258, 110), (290, 120), (318, 102)], [(290, 120), (268, 152)], [(325, 103), (343, 200)],
             [(290, 162), (325, 155)], [(305, 188), (328, 184)], [(130, 215), (203, 198)],
             [(132, 240), (165, 228), (203, 220)], [(103, 220), (115, 245)], [(103, 265), (145, 260)],
             [(118, 285), (135, 278), (140, 300)], [(88, 303), (112, 303)], [(98, 328), (137, 315)],
             [(155, 293), (175, 270), (192, 262), (207, 275), (205, 290), (185, 288)], [(152, 315), (222, 302)],
             [(150, 335), (200, 338), (222, 322), (238, 365)], [(200, 340), (165, 385)],
             [(228, 228), (275, 218), (288, 232)], [(235, 280), (275, 255), (285, 275), (297, 325)],
             [(262, 285), (268, 325)], [(242, 322), (265, 322)],
             [(255, 347), (298, 335), (306, 350), (295, 362), (258, 358)],
             [(295, 218), (340, 212), (355, 208), (370, 235)], [(295, 240), (343, 237)],
             [(308, 285), (325, 275), (335, 255), (345, 257), (352, 285)],
             [(308, 310), (370, 300), (375, 315), (355, 335)]],
    'right': [[(215, 130), (230, 118)], [(195, 200), (195, 155), (255, 145)], [(225, 155), (230, 190)],
              [(268, 160), (264, 115), (275, 135), (290, 122), (340, 98)], [(310, 148), (345, 140)],
              [(270, 175), (310, 165), (347, 172)], [(115, 160), (120, 140), (140, 138), (142, 155), (125, 168)],
              [(155, 165), (180, 160)], [(130, 190), (145, 222)], [(165, 220), (155, 192), (182, 183)],
              [(212, 220), (245, 196)], [(150, 240), (170, 225), (190, 243)], [(110, 235), (125, 258), (185, 255)],
              [(200, 259), (250, 257)], [(275, 205), (290, 195), (305, 200), (288, 215), (275, 205)],
              [(305, 222), (338, 198)], [(290, 258), (355, 247)], [(280, 288), (355, 268)],
              [(205, 312), (215, 285), (230, 278), (245, 290), (270, 303)],
              [(225, 318), (268, 312), (275, 330), (240, 342), (215, 330)], [(155, 288), (175, 285)],
              [(158, 305), (180, 303)], [(160, 340), (198, 322)], [(165, 372), (185, 355), (205, 370)],
              [(225, 362), (280, 357)], [(298, 345), (294, 306), (312, 315), (365, 288)], [(345, 325), (370, 340)],
              [(355, 140), (370, 155)], [(370, 172), (400, 157)], [(360, 192), (400, 182)], [(350, 225), (370, 232)],
              [(385, 220), (405, 240)], [(133, 268), (142, 370)]]}
RINGS = {'left': [(250, 242, 10)], 'right': [(200, 127, 13), (230, 241, 13)]}
MARGIN = {'left': [[(340, 140), (372, 133)], [(342, 153), (380, 145)], [(363, 192), (400, 185)],
                   [(370, 240), (400, 238)], [(370, 254), (405, 252)], [(372, 268), (400, 268)],
                   [(378, 282), (398, 281)]],
          'right': [[(78, 188), (108, 186)], [(78, 202), (108, 200)], [(75, 216), (110, 215)], [(75, 283), (108, 278)],
                    [(100, 327), (125, 320)], [(105, 342), (128, 334)]]}


@dataclass(frozen=True)
class Roundel:
    name: str
    radius: float               # over the rim
    x: float                    # its middle's offset from the panel's
    openings_deg: float         # picture angle of the first of the five openings
    lean: tuple[float, float]   # how far the boss stands off the dome's middle
    coin: str                   # which of the two dies struck its back


def _on_dome(xy, radius: float, turn_deg: float) -> np.ndarray:
    """(sideways, distance from the top) in mm over the dome, about the meridian at turn_deg -> points."""
    xy = np.asarray(xy, float)
    down = xy[..., 1] / DOME_R
    a = np.radians(turn_deg) + xy[..., 0] / (DOME_R * np.sin(down))
    return radius * np.stack([np.sin(down) * np.cos(a), np.sin(down) * np.sin(a), np.cos(down)], -1)


def _drop() -> shapely.Polygon:
    """One opening laid flat: a tip towards the boss, a round foot."""
    foot, tip = shapely.Point(0, FOOT - HOLE_W / 2).buffer(HOLE_W / 2, 16), shapely.Point(0, TIP + 0.3).buffer(0.3)
    return shapely.unary_union([foot, tip]).convex_hull


def _opening(turn_deg: float, name: str) -> Solid:
    flat = along(np.asarray(_drop().exterior.coords)[:-1], FACET, closed=True)
    return loft(np.stack([_on_dome(flat, r, turn_deg) for r in (DOME_R - 2.2, DOME_R + 1.5)]), name)


def _raised(flat, height: float, turn_deg: float, name: str) -> Solid:
    """A strip laid on the dome, `height` over it, its outline drawn flat like an opening's: cut out of a larger ball, so that
    its top is as round as the dome."""
    ring = along(np.asarray(flat.exterior.coords)[:-1], 2 * FACET, closed=True)
    wall = loft(np.stack([_on_dome(ring, r, turn_deg) for r in (DOME_R - 3.5, DOME_R + 4)]), name)
    return (wall ^ Solid.sphere(DOME_R + height, 160)) - Solid.sphere(DOME_R - 0.3, 96)


def _rib() -> shapely.Polygon:
    return shapely.box(-RIB_W / 2, RIB_FROM, RIB_W / 2, RIB_TO)


def _dome_rows(turn_deg: float) -> np.ndarray:
    """Middles of the granules round one opening and of the strip between it and the next: on the raised borders and strips,
    and one row on the dome itself at each border's foot. The dome stays bare between them."""
    between = turn_deg + 180 / OPENINGS
    border = [np.asarray(_drop().buffer(d).exterior.coords)[:-1] for d in (0.28, 0.28 + PITCH)]
    foot = np.asarray(_drop().buffer(RIM_W + GRAIN / 2 + 0.05).exterior.coords)[:-1]
    wires = [_on_dome(along([(x, RIB_FROM + 0.3), (x, RIB_TO - 0.25)]), DOME_R + RIB_UP, between) for x in (0.0, -PITCH, PITCH)]
    return np.vstack([*(_on_dome(along(b, closed=True), DOME_R + RIM_UP, turn_deg) for b in border), *wires,
                      _on_dome(along(foot, closed=True), DOME_R, turn_deg)])


def knob(height: float, step: float, name: str) -> tuple[Solid, Solid]:
    """The ball on a boss of that height, and its bore."""
    return (grains((0, 0, height + KNOB_UP), (0, 0, 1), KNOB)[0],
            cylinder(KNOB_BORE, height - WALL - 0.2, height + KNOB_UP, step, name + ' knob bore'))


def _dome(r: Roundel, step: float) -> tuple[list[Solid], list[Solid]]:
    turns = r.openings_deg + 360 / OPENINGS * np.arange(OPENINGS)
    shell = Solid.sphere(DOME_R, 128) ^ cylinder(DOME_R + 1, -PLATE / 2, DOME_R + 1, step, r.name)
    room = Solid.sphere(DOME_R - WALL, 128) ^ cylinder(DOME_R + 1, DOME_CUT, DOME_R + 1, step, r.name)
    boss = Bulb(pear_outline(2 * BOSS_R, 2 * BOSS_R, 0), BOSS_H, below_deg=155)
    at = np.array([*r.lean, BOSS_Z])
    rows = np.vstack([_dome_rows(t) for t in turns])
    rows = rows[(rows[:, 2] > 0.25) & (np.linalg.norm(rows - at, axis=1) > BOSS_R - 0.2)]
    rows = rows[apart(rows, 0.95 * PITCH)]
    foot = np.vstack([_on_dome([(x, 13.3) for x in (-1.75, 1.75)], DOME_R, t + 180 / OPENINGS) for t in turns])
    tips = np.vstack([_on_dome([(0, TIP - 0.75)], DOME_R, t) for t in turns])
    raised = [_raised(_drop().buffer(RIM_W), RIM_UP, t, f'{r.name} border {i + 1}') for i, t in enumerate(turns)]
    raised += [_raised(_rib(), RIB_UP, t + 180 / OPENINGS, f'{r.name} strip {i + 1}') for i, t in enumerate(turns)]
    metal = [shell, *raised, boss.body(r.name + ' boss').translate(at)]
    metal += [g.translate(at) for g in boss.granulated()]
    ball, bore = knob(BOSS_H, step, r.name)
    metal.append(ball.translate(at))
    metal += grains(rows, rows, GRAIN)
    metal += grains(foot, foot, FOOT_BEAD, -0.15) + grains(tips, tips, TIP_BEAD, -0.1)
    # the boss opens into the dome over its whole foot
    air = [room, boss.inside(WALL, r.name + ' boss').translate(at), bore.translate(at)]
    return metal, air + [_opening(t, f'{r.name} opening {i + 1}') for i, t in enumerate(turns)]


def _stroke(points, width: float) -> list[Solid]:
    """A ridge on the back of the disc along px points, half of it standing out."""
    p = (np.asarray(points, float) - COIN_MIDDLE) / -COIN_PX
    for _ in range(2):          # corners cut twice: a struck line has none
        quarters = np.stack([0.75 * p[:-1] + 0.25 * p[1:], 0.25 * p[:-1] + 0.75 * p[1:]], 1).reshape(-1, 2)
        p = np.vstack([p[:1], quarters, p[-1:]])
    # flat on top with sloping sides, as a die strikes it; round strokes took 0.3 M facets
    cone = Solid.cylinder(RELIEF + 0.2, width / 2 - DRAFT * RELIEF, width / 2 + DRAFT * 0.2, 32)
    joints = [cone.translate((x, y, -PLATE - RELIEF)) for x, y in p]
    return [Solid.batch_hull([a, b]) for a, b in zip(joints, joints[1:])]


def _coin(die: str) -> list[Solid]:
    out = [s for line in LINES[die] for s in _stroke(line, 1.0)]
    out += [s for line in MARGIN[die] for s in _stroke(line, 0.55)]
    a = np.linspace(0, 2 * np.pi, 17)
    for x, y, radius in RINGS[die]:
        out += _stroke(np.stack([x + radius * np.cos(a), y + radius * np.sin(a)], 1), 0.7)
    a = np.linspace(0, 2 * np.pi, 128, endpoint=False)
    for radius in (COIN_R, COIN_R + 0.75):
        path = np.stack([radius * np.cos(a), radius * np.sin(a), np.full_like(a, -PLATE)], 1)
        out.append(ring_wire(path, np.tile((0, 0, -1.0), (128, 1)), 0.6, f'coin border {radius}'))
    return out


def roundel(r: Roundel, step: float) -> tuple[list[Solid], list[Solid]]:
    """(metal, air to cut out of it afterwards) of one roundel."""
    metal, air = _dome(r, step)
    metal.append(cylinder(r.radius, -PLATE, 0, step, r.name + ' disc'))
    metal += circle_row(r.radius - 0.3, 0, GRAIN) + circle_row(DOME_R + 0.35, 0, GRAIN)
    metal += circle_row(r.radius - 1.25, 0.35, BEAD, BEAD_PITCH) + _coin(r.coin)
    return metal, air


def rim(r: Roundel, step: float) -> Solid:
    """The sheet round the disc, standing back from its edge."""
    return tube(r.radius, r.radius - WALL, -LIP, 0, step, r.name + ' rim')


def gusset(side: int, up: int) -> Solid:
    """The flat sheet that ties a disc's back rim to the sleeve; side: +1 the picture's right half, up: +1 the upper
    disc. It stops where it would run along the sleeve instead of into it, and runs into the
    upright sheet along the hinge (cut there by the caller), as the back view wb-57.88g shows."""
    start = -5.4 if side > 0 and up > 0 else 0.0           # ground shows between disc and upright at the upper right alone
    shape = np.array([(-14.0, start), (-11.6, start), (-4.5, -10.2), (10.5, -10.0), (10.5, -13.8), (-14.0, -13.8)]) * (side, up)
    return prism(shape, -LIP - 0.6, -LIP + 0.2)
