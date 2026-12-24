"""The snake head: a flat wedge with polished head plates, brow plates over round eyes with a slit pupil, a mouth line, and
rows of overlapping scales that run out into the neck. The tables are in mm of a head 14 mm long."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator

from ..forms import Facets, Stroke
from .rig import Rig, Species

LANDMARKS = dict(brow=(0, 0, .2), browL=(1.0, 2.6, -.1), browR=(1.0, -2.6, -.1), eyeL=(1.8, 3.25, -1.2), eyeR=(1.8, -3.25, -1.2),
                 nose=(5.85, 0, -1.9), nostrilL=(5.2, 1.4, -1.5), nostrilR=(5.2, -1.4, -1.5),
                 jaw=(1.0, 0, -3.8), jawL=(-2.2, 3.85, -2.3), jawR=(-2.2, -3.85, -2.3),
                 mouthL=(-1.7, 3.7, -2.5), mouthR=(-1.7, -3.7, -2.5), chin=(4.8, 0, -3.2))
# the wedge from neck to snout: x, half width, half height, middle z
WEDGE = np.array([(-6.2, 2.10, 1.75, -2.1), (-4.7, 2.45, 1.80, -2.05), (-2.3, 3.90, 1.95, -1.95), (.3, 3.40, 1.85, -1.95),
                  (2.6, 2.50, 1.55, -1.95), (4.6, 1.75, 1.25, -2.0)])
ROUND = 2.6                                     # the wedge's section: 2 an ellipse, higher boxier
CROWN = [(-6.0, -.55), (-3.4, -.05), (-1.0, .05), (5.5, -1.05)]                 # the flat of the head: x, z
# outlines on the crown (x, y), of the whole head or of its left side
FRONTAL = [(2.2, 0), (1.8, .85), (-.6, 1.05), (-1.5, 0), (-.6, -1.05), (1.8, -.85)]
PLATES = dict(snout=[(5.2, .17), (5.0, .9), (3.95, 1.2), (3.9, .17)],
              prefrontal=[(3.55, .17), (3.55, 1.4), (2.35, 1.75), (2.15, 1.1), (2.5, .17)],
              parietal=[(-.95, 1.2), (-1.2, 2.35), (-2.5, 2.4), (-3.5, 1.2), (-3.4, .17), (-1.85, .17)])
BROW = [(3.0, 1.85), (2.3, 2.7), (.9, 3.2), (-.5, 3.1), (-1.0, 2.5), (-.75, 1.45), (2.2, 1.5)]
PROUD, PLATE_DEPTH, PLATE_EDGE = .22, .9, .13
BROW_PROUD, BROW_FALL, BROW_THICK = .42, .24, .75     # the brow plate falls outwards by BROW_FALL mm each mm
EYE, EYE_HALF, SOCKET = (1.5, 2.50, -1.2), .85, .99
PUPIL = [(1.8, 3.22, -.75), (1.85, 3.3, -1.2), (1.8, 3.22, -1.7)]
# lines on the skin: x and degrees from the top of the head
MOUTH = [(4.6, 102), (3.2, 103), (1.4, 106), (-.4, 107), (-1.7, 101), (-2.4, 92)]
LIP_FRONT = [(5.86, 0, -2.5), (5.5, .95, -2.5)]
LABIALS, LABIAL_TOP = (3.7, 2.6, 1.4), 84
NOSTRIL = [(5.35, 1.35, -1.38), (4.95, 1.72, -1.42)]
# scale rows, head to neck: x of the free edge; degrees of its scales on one side (0: one on the middle line);
# length, half width, lift of the free edge
ROWS = [(-.7, (69,), 1.6, .72, .36), (-1.6, (56, 82), 1.6, .74, .45), (-2.5, (69,), 1.6, .80, .50), (-3.3, (52, 82), 1.7, .85, .55),
        (-4.0, (0, 34, 67, 100), 1.7, .84, .55), (-4.8, (17, 50, 84), 1.7, .80, .48), (-5.6, (0, 34, 67, 100), 1.7, .76, .38),
        (-6.4, (17, 50, 84), 1.6, .72, .24)]
SHIELD, DEEP = [(0, 0), (.2, .72), (.55, 1), (1, 0)], .8                 # half its outline: part of its length, of its half width; mm


def skin(x: float, degrees: float) -> tuple[np.ndarray, np.ndarray]:
    """A point of the wedge and the direction out of it there; degrees from the top, to the left."""
    w, h, z = PchipInterpolator(WEDGE[:, 0], WEDGE[:, 1:])(np.clip(x, WEDGE[0, 0], WEDGE[-1, 0]))
    s, c = np.sin(np.radians(degrees)), np.cos(np.radians(degrees))
    y, up = np.sign(s) * abs(s) ** (2 / ROUND), np.sign(c) * abs(c) ** (2 / ROUND)
    out = np.array([0, np.sign(s) * abs(y) ** (ROUND - 1) / w, np.sign(c) * abs(up) ** (ROUND - 1) / h])
    return np.array([x, w * y, min(z + h * up, crown(x))]), out / np.linalg.norm(out)


def crown(x) -> float:
    return float(np.interp(x, *np.transpose(CROWN)))


def wedge(h: Rig) -> Stroke:
    body = h.limb(WEDGE[:, [0]] * [1, 0, 0] + WEDGE[:, [3]] * [0, 0, 1], WEDGE[:, 1:3], (0, 1, 0), ROUND)
    flats = [h.cut((a[0], 0, a[1]), (a[1] - b[1], 0, b[0] - a[0]), .25) for a, b in zip(CROWN, CROWN[1:])]
    return Stroke((Stroke(body), *flats), blend=h.size(.1))


def scale(h: Rig, x: float, degrees: float, length: float, half: float, lift: float) -> Stroke:
    """One keeled shield: its point stands `lift` over the next row, its root lies under the row before. Its walls go
    straight down into the metal: a gap under it would be sealed in."""
    tip, out = skin(x, degrees)
    root, out_root = skin(x + length, degrees)
    across = np.cross(out, root - tip) / length

    def at(f, side, up):
        return tip + f * (root - tip) + side * half * across + up * ((1 - f) * out + f * out_root)

    def side_planes(side) -> list:
        rim = [at(f, side * y, 0) for f, y in SHIELD]
        walls = [(a, side * np.cross(out + out_root, b - a)) for a, b in zip(rim, rim[1:])]
        return [(at(0, 0, lift), side * np.cross(root - at(0, 0, lift), at(.55, side, .05) - root)), *walls]
    planes = [h.plane(p, away) for p, away in (*side_planes(1), *side_planes(-1), (at(.5, 0, -DEEP), -out - out_root))]
    corners = h.at([at(f, side * y, up) for f, y in SHIELD for side in (1, -1) for up in (lift, -DEEP)])
    return h.add(Facets(planes, h.size(.1), np.stack([corners.min(0), corners.max(0)])), .06)


def scales(left: Rig, right: Rig) -> list:
    return [scale(h, x, turn, *size) for x, turns, *size in ROWS for turn in turns for h in ((left, right) if turn else (left,))]


def plate(h: Rig, outline) -> Stroke:
    return h.add(h.facets([(x, y, crown(x) + up) for x, y in outline for up in (PROUD, -PLATE_DEPTH)], PLATE_EDGE), .06)


def brow(h: Rig) -> Stroke:
    inner = min(y for _, y in BROW)
    top = [(x, y, crown(x) + BROW_PROUD - BROW_FALL * (y - inner)) for x, y in BROW]
    return h.add(h.facets([(x, y, z - down) for x, y, z in top for down in (0, BROW_THICK)], PLATE_EDGE), .06)


def eye(h: Rig) -> list:
    """A round eye in a ring-shaped groove, the brow plate over it."""
    return [h.carve(h.ball(EYE, (SOCKET,) * 3), .1), h.add(h.ball(EYE, (EYE_HALF,) * 3), .05),
            h.carve(h.limb(PUPIL, [.12, .2, .12], (1, 0, 0)), .05), brow(h)]


def lips(h: Rig) -> list:
    """The mouth line from the snout to the corner of the jaw, and the joints of the upper lip's plates."""
    line = [*LIP_FRONT, *[skin(x, turn)[0] for x, turn in MOUTH]]
    joints = [h.limb([skin(x, turn)[0] for turn in (LABIAL_TOP, 100)], .14, (1, 0, 0)) for x in LABIALS]
    return [h.carve(h.limb(line, .27), .08), *[h.carve(joint, .06) for joint in joints]]


def forms(rig: Rig) -> tuple:
    """The wedge, its scales and plates, then mouth, nostrils and eyes."""
    left, right = sides = rig.sides
    return (wedge(left), *scales(left, right), plate(left, FRONTAL), *[plate(h, p) for h in sides for p in PLATES.values()],
            *[s for h in sides for s in lips(h)], *[h.carve(h.limb(NOSTRIL, .24)) for h in sides], *[s for h in sides for s in eye(h)])


SPECIES = Species('snake', LANDMARKS, ((-8.0, -4.1, -4.1), (6.0, 4.1, .9)), forms)
