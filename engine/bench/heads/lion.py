"""The lion head: a broad square muzzle with whisker pads, a deep brow over lidded almond eyes, small round ears, and a mane
of pointed locks in rows. The mane and the mouth are set from the photo:

    kind = lion.lion(mouth=20, mane=(lion.Row(back=0, length=1.9, locks=9), lion.Row(back=1.4, length=2.2, locks=8, stagger=.5)))
    rig = heads.fit(kind, cam, PIXELS, near=...)          # heads.species('lion') is lion(): mouth closed, the rows of MANE
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial

import numpy as np

from ..forms import Stroke
from .rig import Rig, Species

# ---------------------------------------------------------------- the face: mm, x forward, y the lion's left, z up
FACE = dict(brow=(.12, 0, .12), browL=(-.12, 1.32, .28), browR=(-.12, -1.32, .28), nose=(1.95, 0, -.92),
            noseL=(1.9, .56, -.95), noseR=(1.9, -.56, -.95), earL=(-1.35, 2.0, 1.62), earR=(-1.35, -2.0, 1.62),
            jawL=(-.5, 1.4, -1.8), jawR=(-.5, -1.4, -1.8), cheekL=(-.2, 1.68, -1.0), cheekR=(-.2, -1.68, -1.0))
CHIN = (1.48, 0, -2.4)
SKULL = [(.18, .66, -.5), (-.35, 1.6, -.5), (-2.4, 1.9, -.3), (.16, .62, .40), (-.45, 1.42, .82), (-2.4, 1.5, 1.75)]
BROW = [(.34, .34, .0), (.28, .76, .14), (.02, 1.24, .24), (-.42, 1.60, .02)]
FURROW = [(.42, 0, -.05), (.12, 0, .42), (-.7, 0, .95)]
CORE = ((-.6, 0, -1.0), (.95, 1.15, 1.05))                                      # fills the middle, or the forms close round a hollow
CHEEK = ((-.5, 1.08, -1.25), (.92, .66, .80))
MUZZLE = [(1.60, .85, -1.05), (1.55, .88, -1.98), (.0, 1.0, -.60), (-.2, 1.35, -1.0), (-.2, 1.40, -2.05)]
BRIDGE = [(.15, .44, .12), (1.80, .50, -.66), (0, .85, -.45), (1.50, .78, -1.10)]
NOSE = [(1.97, .56, -.72), (1.94, .62, -.95), (1.99, .14, -1.42), (1.4, .56, -.60), (1.4, .15, -1.42)]
NOSTRIL = [(2.03, .17, -1.16), (1.98, .38, -1.04), (1.80, .62, -.97)]
PAD = ((1.28, .58, -1.52), (.70, .66, .50))
PHILTRUM = [(2.02, 0, -1.42), (1.92, 0, -1.95)]
DOTS = [(1.80, .62, -1.36), (1.62, .84, -1.30), (1.36, 1.0, -1.26), (1.83, .56, -1.56), (1.66, .82, -1.52), (1.42, 1.0, -1.48),
        (1.72, .70, -1.74), (1.50, .92, -1.70)]                                # each is moved onto the pad
DOT = .070                                                                      # its radius
LIP = [(1.88, 0, -1.96), (1.62, .62, -2.0), (1.05, .92, -1.98), (.35, 1.20, -1.80), (0, 1.32, -1.55)]
LOWER_JAW = [(1.58, .68, -1.94), (1.50, .55, -2.55), (-.6, 1.32, -1.7), (-.6, .95, -2.5)]
BEARD = [((1.20, 0, -2.15), (1.08, 0, -2.70), (.60, 0, -3.10)),                # tufts: the middle one, then those of a side
         ((1.05, .38, -2.10), (.85, .45, -2.62), (.25, .50, -3.00)), ((.75, .72, -2.05), (.35, .82, -2.50), (-.35, .88, -2.85))]
BEARD_HALF = [(.27, .24), (.25, .20), (.07, .07)]
EAR = ((-1.35, 1.85, 1.35), (.27, .50, .52))
EAR_CUP = ((-1.05, 1.92, 1.36), (.20, .32, .34))

# ---------------------------------------------------------------- the eye: its corners, inner and outer
EYE = [(.50, .58, -.56), (-.04, 1.42, -.20)]
EYE_OUT = (1.0, .62, .12)
PUPIL = (.10, .0, .13)                                                          # towards the nose, up, radius
ALMOND = [(-.5, -.04), (-.2, .24), (.14, .28), (.5, .04), (.18, -.21), (-.18, -.21)]     # outline: part of its length, mm across
SOCKET, EYEBALL, LID = .15, (.46, .33, .34), .08                               # the eyeball's half sizes: along, up, out

# ---------------------------------------------------------------- the open mouth
HINGE = (-.5, -1.75)                                                            # x, z the lower jaw turns about
FANGS = [((1.48, .46, -1.75), (1.50, .47, -2.45), .17), ((1.36, .34, -1.95), (1.42, .33, -1.42), .14)]      # upper, lower: root, tip, radius
TEETH_Y = (.10, .28)
TONGUE = [(-.2, 0, -1.85), (.7, 0, -1.78), (1.2, 0, -1.90)]


@dataclass(frozen=True)
class Row:
    """One row of locks round the head. back: mm from the face's edge to its roots, along the mane; length: mm from root to
    tip; locks: on each side; stagger: 0.5 sets them between those of the row in front; arc: degrees from the crown (0) to
    the throat (180); sweep: degrees a tip hangs below its root; lift: mm it stands higher than usual."""
    back: float
    length: float
    locks: int
    stagger: float = 0.0
    arc: tuple = (0, 180)
    sweep: float = 10.0
    lift: float = 0.0


MANE = (Row(0, 2.5, 10, 0, sweep=12), Row(1.0, 2.7, 10, .5, sweep=14), Row(2.2, 2.7, 9, 0, sweep=14), Row(3.4, 2.5, 8, .5, sweep=12))
MANE_SKIN = [(-.55, -.55, 1.60, 1.55), (-.95, -.60, 2.15, 2.10), (-1.7, -.60, 2.45, 2.40), (-2.8, -.50, 2.40, 2.35),
             (-4.2, -.35, 2.10, 2.05), (-5.8, -.20, 1.70, 1.65)]                # its sections: x, middle z, half width, half height
MANE_ENDS = (-.75, -5.6)                                                        # x where the mass under the locks is cut off
LOCK_T = np.array([0, .25, .55, .8, 1])                                         # along a lock: its shape at these parts of its length
LOCK_WIDE = np.array([.65, 1.0, .85, .48, .08])
LOCK_THICK = np.array([.44, .52, .49, .38, .22])                                # half thickness, mm
LOCK_LIFT = np.array([-.26, -.08, .0, .10, .20])
LOCK_BEND = np.array([0, -.35, .05, .75, 1])
LOCK_RIDGE = 1.5                                                               # power under 2: a ridge down its middle
GROOVE = (.30, .12)                                                             # along each lock: share of its half width off its middle, radius
TIPS = dict(crown=30, mane=90, beard=145)                                       # landmarks: tips of the first row nearest these degrees


def skin(back, degrees, lift=0.0) -> np.ndarray:
    """A point `back` mm behind the face's edge on the mane, `degrees` round from the crown on the left."""
    table = np.array(MANE_SKIN)
    along = np.r_[0, np.cumsum(np.hypot(np.diff(table[:, 0]), np.diff(table[:, 2])))]
    x, z, wide, high = (np.interp(back, along, table[:, k]) for k in range(4))
    a = np.radians(degrees)
    return np.stack([x, (wide + lift) * np.sin(a), z + (high + lift) * np.cos(a)], -1)


def roots(row: Row) -> np.ndarray:
    """Degrees of the locks of one side."""
    first, last = row.arc
    step = (last - first) / row.locks
    return first + step * (np.arange(row.locks) + .5 - row.stagger)


def lock_line(row: Row, degrees: float) -> np.ndarray:
    sweep = row.sweep * np.sin(np.radians(degrees)) ** .5                       # none at the crown and the throat
    return skin(row.back + row.length * LOCK_T, degrees + sweep * LOCK_BEND, row.lift + LOCK_LIFT)


def tips(mane: Sequence[Row]) -> dict:
    """Landmarks: the tips of the first row's locks at the crown, the side and the beard."""
    out = {}
    for name, degrees in TIPS.items():
        at = roots(mane[0])
        tip = lock_line(mane[0], at[np.abs(at - degrees).argmin()])[-1]
        out |= {name + 'L': tuple(tip), name + 'R': tuple(tip * [1, -1, 1])}
    return out


def lock(h: Rig, row: Row, degrees: float) -> Stroke:
    """A pointed lock with a ridge and a groove along it."""
    line = lock_line(row, degrees)
    a, middle = np.radians(degrees), row.back + row.length / 3
    side, out = np.array([(0, np.cos(a), -np.sin(a)), (0, np.sin(a), np.cos(a))])
    spacing = np.linalg.norm(skin(middle, degrees) - skin(middle, degrees + 180 / row.locks))
    wide = .56 * spacing * LOCK_WIDE
    share, radius = GROOVE
    groove = line + np.outer(wide * share, side) + np.outer(LOCK_THICK * (1 - share) + .04, out)
    body = Stroke(h.limb(line, np.stack([wide, LOCK_THICK], 1), side, LOCK_RIDGE))
    return h.add((body, h.carve(h.limb(groove[:-1], radius * LOCK_WIDE[:-1]), .08)), .07)


def mane_forms(left: Rig, rows: Sequence[Row]) -> list:
    """The rear row first: every row lies over the roots of the one behind it."""
    table = np.array(MANE_SKIN)
    mass = left.limb(table[:, [0]] * [1, 0, 0] + table[:, [1]] * [0, 0, 1], table[:, 2:], (0, 1, 0))
    front, rear = MANE_ENDS
    out = [left.add((Stroke(mass), left.cut((front, 0, 0), (1, 0, 0)), left.cut((rear, 0, 0), (-1, 0, 0))))]
    for row in sorted(rows, key=lambda r: -r.back):
        for degrees in roots(row):
            middle = abs(np.sin(np.radians(degrees))) < .02
            out += [lock(h, row, degrees) for h in (left.sides[:1] if middle else left.sides)]
    return out


# ---------------------------------------------------------------- the face

def opened(points, degrees: float) -> np.ndarray:
    """Points of the lower jaw, turned down about its hinge."""
    p, a = np.array(points, float), np.radians(degrees)
    x, z = p[..., 0] - HINGE[0], p[..., 2] - HINGE[1]
    p[..., 0], p[..., 2] = HINGE[0] + x * np.cos(a) + z * np.sin(a), HINGE[1] - x * np.sin(a) + z * np.cos(a)
    return p


def eye(h: Rig) -> list:
    """An almond socket, an eyeball in it, and a lid laid along its upper and its lower edge."""
    a, b = np.array(EYE)
    along = (b - a) / np.linalg.norm(b - a)
    out = np.array(EYE_OUT) - along * np.dot(EYE_OUT, along)
    out /= np.linalg.norm(out)
    up = np.cross(out, along)
    up *= np.sign(up[2])
    rim = np.array([(a + b) / 2 + u * (b - a) + v * up for u, v in ALMOND])
    upper, lower = rim[:4] + .03 * out, rim[[0, 5, 4, 3]]
    eyeball = h.ball((a + b) / 2 - .19 * out, EYEBALL, (along, up, out))
    pupil = (a + b) / 2 - PUPIL[0] * along + PUPIL[1] * up + (EYEBALL[2] - PUPIL[2]) * out
    return [h.carve(h.facets([p + d * out for p in rim for d in (-SOCKET, .6)], .04), .06),
            h.add(eyeball, .06), h.carve(h.ball(pupil, (PUPIL[2],) * 3), .05),
            h.add(h.limb(upper, [LID, 1.3 * LID, 1.3 * LID, LID]), .09), h.add(h.limb(lower, LID), .09)]


def on_pad(point) -> np.ndarray:
    centre, half = np.array(PAD)
    v = np.array(point) - centre
    return centre + v / np.linalg.norm(v / half)


def muzzle(left: Rig) -> list:
    """Block, pads, bridge and nose, with the lines between them."""
    return [left.add(left.block(MUZZLE, .32), .30), *[left.add(h.ball(*PAD, power=2.3), .20) for h in left.sides],
            left.add(left.block(BRIDGE, .22), .28), left.carve(left.limb(PHILTRUM, .07, (0, 1, 0))),
            left.add(left.block(NOSE, .08), .10), *[h.carve(h.limb(NOSTRIL, [.09, .10, .05])) for h in left.sides],
            *[h.carve(h.ball(on_pad(p), (DOT,) * 3), .05) for h in left.sides for p in DOTS]]


def jaw(left: Rig, mouth: float) -> list:
    middle = left.limb(opened(BEARD[0], mouth), BEARD_HALF, (0, 1, 0))
    tufts = [h.limb(opened(line, mouth), BEARD_HALF, (0, 1, 0)) for line in BEARD[:0:-1] for h in left.sides]
    return [left.add(left.block(opened(LOWER_JAW, mouth), .22), .10), *[left.add(t, .06) for t in (*tufts, middle)]]


def mouth_forms(left: Rig, mouth: float) -> list:
    """The line of the closed lips, or the open mouth: a wedge between the jaws, fangs, teeth and tongue."""
    if mouth <= 0:
        return [h.carve(h.limb(LIP, [.09, .10, .11, .10, .06])) for h in left.sides]
    upper, lower = np.array([(2.4, 1.6, -1.95), (.25, 1.6, -1.80)]), opened([(2.4, 1.6, -1.98), (.25, 1.6, -1.85)], mouth)
    out = [left.carve(left.block(np.vstack([upper, lower]), .05), .08),
           left.add(left.limb(opened(TONGUE, .8 * mouth), [(.5, .2), (.48, .17), (.3, .1)], (0, 1, 0)), .05)]
    for (root, tip, radius), turn in zip(FANGS, (0, mouth)):
        out += [h.add(h.limb(opened([root, tip], turn), [radius, .07], (0, 1, 0)), .05) for h in left.sides]
    return out + [h.add(h.limb([(1.62, y, -1.8), (1.62, y, -2.1)], .085, (0, 1, 0)), .05) for h in left.sides for y in TEETH_Y]


def ear(h: Rig) -> list:
    return [h.add(h.ball(*EAR), .10), h.carve(h.ball(*EAR_CUP), .08)]


def forms(rig: Rig, mouth: float = 0.0, mane: Sequence[Row] = MANE) -> tuple:
    """The mane, then the face over it as a form of its own, then the ears."""
    left, right = rig.sides
    face = (Stroke(left.block(SKULL, .45)), left.add(left.ball(*CORE)),
            *[h.add(h.ball(*CHEEK, power=2.2), .35) for h in rig.sides], *jaw(left, mouth), *muzzle(left),
            *[h.add(h.limb(BROW, [.12, .19, .20, .12]), .45) for h in rig.sides], left.carve(left.limb(FURROW, [.05, .10, .04]), .2),
            *eye(left), *eye(right), *mouth_forms(left, mouth))
    return (*mane_forms(left, mane), left.add(face, .05), *ear(left), *ear(right))


def lion(mouth: float = 0.0, mane: Sequence[Row] = MANE) -> Species:
    """A lion whose lower jaw is `mouth` degrees open (0 closed, 25 roaring) and whose mane has these rows, the first at the face."""
    marks = FACE | {'chin': tuple(opened(CHIN, mouth))} | tips(mane)
    return Species('lion', marks, ((-6.0, -2.9, -3.3), (2.05, 2.9, 2.3)), partial(forms, mouth=mouth, mane=tuple(mane)))


SPECIES = lion()
