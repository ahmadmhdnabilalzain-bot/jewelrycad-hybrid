"""The Met armlet's four domed roundels and the coins on their backs, in the roundel's own frame: middle of the disc's
front at the origin, z towards the viewer, x to the picture's right, y up. Lengths in mm."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely
from clasp_forms import (GRAIN, PITCH, Bulb, Solid, along, apart, blunt, circle_row, cylinder, grains, loft, pear_outline,
                         prism, ring_wire, rod, tube)
from frame import FACET, WALL
from scipy.spatial import cKDTree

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
# the raised strip between two openings: two beaded wires along each edge, loose granules between. It fills what the openings'
# borders leave, but for a valley this wide; so it is narrow at the boss and fans out to this half width at the rim
RIB_UP, RIB_FROM, RIB_TO, VALLEY, RIB_HALF = 0.45, 1.6, 12.6, 0.42, 2.45
PAIR = 1.15                     # width of a pair of wires
WIRE_IN = 0.3                   # an edge wire's middle, from the edge of what it lies on
BED_UP = 0.2                    # and how high the bed of the loose granules lies between the two pairs of wires
RIM_W, RIM_UP = 1.10, 0.45      # the raised border round an opening, two beaded wires on it, a row of granules at its foot
TIP, FOOT, HOLE_W = 5.0, 10.6, 3.1     # an opening from its tip to its round foot, measured over the dome from the top
COIN_R = 9.8
RELIEF, SLOPE = (0.22, 0.28), 0.5    # height of the script, thin strokes and broad ones (at 0.5 the broad ones set last, each a hot spot), and how much its sides slope
# the strokes below are px of wb-57.88b.JPG, cropped at (690, 170) for 'left' and (1340, 160) for 'right'
COIN_PX, COIN_MIDDLE = 18.7, (240, 234)     # px per mm, the coin's middle

# the coin's script, seen from behind: every stroke as 'x,y,width ...' along its middle, its ends on the strokes it joins; rings as
# (x, y, radius, width). Traced on the photograph enlarged eight times; broad strokes stand higher, as the die cut them
LINES = {
    'left': (
        '112,156,14 132,164,15 152,171,18 170,148,24', '152,172,18 130,194,22 122,204,15',
        '170,148,24 184,170,15 190,186,12 168,180,12', '192,127,18 215,122,16 245,118,14',
        '200,149,12 225,147,14 245,149,16 262,159,14 278,170,8', '205,166,10 222,169,14 242,165,10',
        '216,187,8 240,179,12 258,173,12 270,170,8', '256,174,12 250,190,22 256,203,16',
        '262,111,12 280,115,14 296,121,16 308,112,12 318,100,8', '296,121,16 284,138,17 274,152,13',
        '302,143,8 316,151,10 325,162,12 326,176,12 322,189,12 305,193,8', '285,161,8 305,155,12 325,162,12',
        '292,178,8 312,174,10 326,174,12', '325,100,8 332,130,9 340,165,10 346,198,9', '128,217,12 165,211,15 202,202,12',
        '130,241,10 165,231,14 202,223,13 208,250,12 214,280,11 217,293,10 205,299,9', '98,219,12 112,223,12 117,250,8',
        '228,229,14 250,225,18 275,221,14 290,222,11 310,216,12 335,215,12 348,215,12 358,211,16 368,223,12 372,236,8',
        '298,248,8 295,241,10 320,243,12 342,239,12 354,233,10 360,255,9 362,280,8',
        '102,265,12 125,263,12 142,263,10 147,274,8', '112,300,8 116,283,9 128,278,11 135,286,9 138,305,8',
        '90,305,10 112,307,10 116,283,9', '154,292,10 170,276,11 185,267,13 200,269,13 208,281,14 200,291,14 185,293,10',
        '240,282,10 252,277,11 268,263,14 276,257,14 286,275,12 292,300,10 296,324,10',
        '272,266,10 267,295,9 270,323,10 255,325,12 240,321,14', '305,283,12 320,279,14 338,261,14 348,275,11 352,291,8',
        '306,295,8 332,290,8', '154,317,14 185,315,16 222,307,14', '100,329,12 118,325,12 138,318,10', '100,329,12 114,338,8',
        '152,339,12 175,345,20 200,347,22 223,330,23 232,350,20 238,365,12', '202,348,22 180,361,20 166,375,22 170,388,14',
        '325,323,8 352,321,18', '308,311,14 340,307,16 368,307,14 376,320,12 370,334,12 350,339,8',
        '252,351,12 280,345,16 304,341,16','262,356,18 282,354,24 302,351,22',),
    'right': (
        '262,117,14 275,119,18 290,128,21 308,117,20 330,105,17 342,98,10', '263,118,12 270,145,10 272,162,8',
        '290,128,20 284,145,14', '282,163,8 298,148,10 315,143,12 340,147,16 352,151,10',
        '270,177,10 300,169,14 335,167,16 350,173,13', '138,148,16 152,141,9 170,147,8', '118,172,11 150,173,14 180,167,14',
        '116,160,12 118,172,11', '192,159,12 215,153,14 240,149,20 256,153,14', '200,158,10 198,186,8', '222,156,10 226,190,8',
        '212,221,10 228,209,14 240,201,14 252,203,12', '133,189,14 135,210,14 131,226,10', '150,191,14 165,187,14 182,185,12',
        '152,191,13 148,217,10', '164,188,12 166,205,10 161,222,8', '150,241,12 165,233,18 178,233,16 189,243,10',
        '112,240,14 120,255,12 140,261,14 165,261,14 188,257,12 198,245,8', '206,260,12 230,262,10 254,260,12',
        '312,203,10 300,201,17 285,201,28 275,214,12 273,236,8', '304,223,8 318,211,12 335,201,12',
        '364,179,8 385,167,12 402,159,10', '400,183,12 380,190,13 360,193,13 372,210,9', '360,141,12 366,157,8',
        '345,226,18 360,229,20 372,233,14', '380,222,10 395,232,12 405,244,10', '288,261,12 320,255,16 356,251,14',
        '285,289,10 320,281,16 356,275,14', '155,287,8 176,285,8 178,301,8 178,318,8 160,319,8', '158,303,8 178,301,8',
        '200,318,12 212,300,16 222,285,18 235,288,20 248,298,16 262,302,12 273,312,12 276,330,12 268,343,10 240,347,9 222,339,10 210,327,9 200,318,12',
        '228,319,10 250,315,12 273,312,12', '248,335,8 276,330,12', '160,339,8 168,345,14 185,337,16 200,326,14',
        '112,240,14 126,262,9 134,275,9 140,320,9 141,360,9 144,382,8', '144,382,8 153,377,11 170,364,15 188,366,15 208,376,10',
        '228,367,16 250,361,20 275,361,18', '290,307,14 302,309,18 318,323,20 340,307,18 362,293,14',
        '318,323,20 306,340,18 298,352,10', '318,323,20 340,334,15 360,343,16 372,349,10',)}
RINGS = {'left': [(250, 242, 10, 11), (376, 170, 10, 8)],
         'right': [(203, 127, 13, 12), (128, 156, 10, 13), (231, 246, 12, 13), (84, 171, 9, 8), (102, 306, 9, 8)]}
# the legend in the margin
MARGIN = {
    'left': (
        '340,140,8 372,133,8', '342,153,8 380,145,8', '363,192,8 400,185,8', '370,240,8 400,238,8', '370,254,8 405,252,8',
        '372,268,8 400,268,8', '378,282,8 398,281,8',),
    'right': (
        '78,188,8 108,186,8', '78,202,8 108,200,8', '75,216,8 110,215,8', '75,283,8 108,278,8', '100,327,8 125,320,8',
        '105,342,8 128,334,8',)}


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


def _rib_half(down: np.ndarray) -> np.ndarray:
    """Half the strip's width at a distance from the dome's top: what the borders of the openings beside it leave."""
    down = np.asarray(down, float)
    border = _drop().buffer(RIM_W)
    taken = [border.intersection(shapely.LineString([(-9, d), (9, d)])).length / 2 for d in down]
    room = DOME_R * np.sin(down / DOME_R) * np.pi / OPENINGS
    return np.minimum(room - np.array(taken) - VALLEY, RIB_HALF)


def _rib() -> tuple[np.ndarray, np.ndarray]:
    """The strip's rows from boss to rim: distance from the top, half width. Its edges are straight, as the wires of the original:
    the widest strip with straight edges that leaves the borders their valley."""
    down = np.linspace(RIB_FROM, RIB_TO, 60)
    room = _rib_half(down)
    slopes = np.linspace(0, 0.3, 61)
    starts = np.array([(room - k * (down - RIB_FROM)).min() for k in slopes])
    best = np.argmax(starts + slopes * (RIB_TO - RIB_FROM) / 2)
    return down, starts[best] + slopes[best] * (down - RIB_FROM)


def _rib_rows() -> tuple[np.ndarray, np.ndarray]:
    """(sideways, distance from the top) of the strip's granules: its four wires, and the loose ones, laid by hand where they fit."""
    down, half = _rib()
    wires = [np.stack([way * (half - back), down], 1)[2:-1] for back in (WIRE_IN, WIRE_IN + PITCH) for way in (1, -1)]
    edge = np.vstack([along(w) for w in wires])
    x, y = np.meshgrid(np.arange(-RIB_HALF, RIB_HALF, 0.07), np.arange(RIB_FROM + 0.3, RIB_TO - 0.3, 0.07))
    x, y = x.ravel() + 0.02, y.ravel()
    free = np.abs(x) < np.interp(y, down, half) - PAIR - GRAIN / 2 - 0.05
    both = np.vstack([edge, np.stack([x, y], 1)[free]])
    kept = apart(both, 0.94 * PITCH)
    return both[kept[kept < len(edge)]], both[kept[kept >= len(edge)]]


def _dome_rows(turn_deg: float) -> np.ndarray:
    """Middles of the granules round one opening and of the strip between it and the next."""
    border = [np.asarray(_drop().buffer(d).exterior.coords)[:-1] for d in (0.28, 0.28 + PITCH)]
    wires, loose = _rib_rows()
    return np.vstack([*(_on_dome(along(b, closed=True), DOME_R + RIM_UP, turn_deg) for b in border),
                      _on_dome(wires, DOME_R + RIB_UP, turn_deg + 180 / OPENINGS),
                      _on_dome(loose, DOME_R + BED_UP, turn_deg + 180 / OPENINGS)])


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
    # the boss's own granules stop where its skin goes into the dome, and the dome's where they would all but touch them
    skin, ways = boss.field(end_deg=92)
    stand = np.linalg.norm(skin + at, axis=1) > DOME_R + RIB_UP + GRAIN / 4
    skin, ways = skin[stand] + at, ways[stand]
    rows = rows[cKDTree(skin).query(rows)[0] > GRAIN + 0.08]
    foot = np.vstack([_on_dome([(x, 13.3) for x in (-1.75, 1.75)], DOME_R, t + 180 / OPENINGS) for t in turns])
    tips = np.vstack([_on_dome([(0, TIP - 0.75)], DOME_R, t) for t in turns])
    raised = [_raised(_drop().buffer(RIM_W), RIM_UP, t, f'{r.name} border {i + 1}') for i, t in enumerate(turns)]
    down, half = _rib()
    bands = [shapely.Polygon(np.r_[np.stack([way * half, down], 1), np.stack([way * np.maximum(half - PAIR, 0), down], 1)[::-1]]) for way in (1, -1)]
    bed = shapely.Polygon(np.r_[np.stack([half - 0.2, down], 1), np.stack([0.2 - half, down], 1)[::-1]])
    for i, t in enumerate(turns):
        raised += [_raised(flat, up, t + 180 / OPENINGS, f'{r.name} strip {i + 1}') for flat, up in ((bed, BED_UP), *((b, RIB_UP) for b in bands))]
    metal = [shell, *raised, boss.body(r.name + ' boss').translate(at),
             # below its widest line the boss goes straight down: curling in it left a crevice over the dome
             rod(at, at * 0.75, BOSS_R, step, r.name + ' boss foot')]
    metal += grains(skin, ways, GRAIN)
    ball, bore = knob(BOSS_H, step, r.name)
    metal.append(ball.translate(at))
    metal += grains(rows, rows, GRAIN)
    metal += grains(foot, foot, FOOT_BEAD, -0.15) + grains(tips, tips, TIP_BEAD, -0.1)
    # the boss opens into the dome over its whole foot
    under = boss.inside(WALL, r.name + ' boss').translate(at)
    air = [room, under, bore.translate(at), *blunt(room, under, 0.75)]
    return metal, air + [_opening(t, f'{r.name} opening {i + 1}') for i, t in enumerate(turns)]


def _stroke(points) -> list[Solid]:
    """A ridge on the back of the disc along px points (x, y, width): flat on top with sloping sides, as a die strikes it."""
    p = (np.asarray(points, float) - (*COIN_MIDDLE, 0)) / (-COIN_PX, -COIN_PX, COIN_PX)
    for _ in range(3):          # corners cut again and again: a struck line has none
        quarters = np.stack([0.75 * p[:-1] + 0.25 * p[1:], 0.25 * p[:-1] + 0.75 * p[1:]], 1).reshape(-1, 3)
        p = np.vstack([p[:1], quarters, p[-1:]])
    joints = []
    for x, y, width in p:
        high = np.interp(width, (0.5, 1.3), RELIEF)
        joints.append(Solid.cylinder(high + 0.2, width / 2 - SLOPE * high * 0.6, width / 2 + SLOPE * 0.2, 56).translate((x, y, -PLATE - high)))
    return [Solid.batch_hull([a, b]) for a, b in zip(joints, joints[1:])]


def _coin(die: str) -> list[Solid]:
    lines = [[tuple(map(float, p.split(','))) for p in line.split()] for line in (*LINES[die], *MARGIN[die])]
    a = np.linspace(0, 2 * np.pi, 17)
    lines += [np.stack([x + radius * np.cos(a), y + radius * np.sin(a), np.full_like(a, w)], 1) for x, y, radius, w in RINGS[die]]
    out = [s for line in lines for s in _stroke(line)]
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
    shape = shapely.Polygon(shape).buffer(-1.0).buffer(1.0, 32).exterior.coords[:-1]                     # no raw corner
    return prism(np.asarray(shape), -LIP - 0.6, -LIP + 0.2)
