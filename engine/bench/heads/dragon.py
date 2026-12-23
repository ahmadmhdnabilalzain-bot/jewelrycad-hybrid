"""The Chinese dragon's head, also for makara-like beasts: a long muzzle turned up at the nose, an open jaw with fangs and
tongue, bulging eyes under flaming brows, antlers, a mane of flame locks, whiskers. The tables are in mm of a head 14 mm
long; no half thickness in them is under 0.4, nor under 0.5 in the keeled locks, whose section is a diamond."""
from __future__ import annotations

from ..forms import Stroke
from .rig import Rig, Species

ACROSS = (0, 1, 0)
LANDMARKS = dict(brow=(0, 0, .4), browL=(.6, 2.6, .5), browR=(.6, -2.6, .5), eyeL=(1.1, 2.6, -1.0), eyeR=(1.1, -2.6, -1.0),
                 nose=(7.0, 0, -1.2), nostrilL=(6.5, 1.2, -.9), nostrilR=(6.5, -1.2, -.9), hornL=(-6.6, 2.1, 1.9), hornR=(-6.6, -2.1, 1.9),
                 jaw=(.6, 0, -5.8), jawL=(-1.6, 3.0, -3.6), jawR=(-1.6, -3.0, -3.6), chin=(5.2, 0, -5.6),
                 mouthL=(.2, 2.0, -3.6), mouthR=(.2, -2.0, -3.6))
SKULL, SKULL_HALF = (-1.8, 0, -2.2), (2.7, 2.4, 2.2)
CHEEK, CHEEK_HALF = (-1.5, 1.7, -3.0), (1.5, 1.35, 1.5)
# (points, half thickness at each), across y first where it is a pair
NECK = [(-1.8, 0, -2.6), (-3.6, 0, -3.0), (-4.8, 0, -3.3)], [(2.2, 2.2), (2.1, 2.1), (2.0, 2.0)]
MUZZLE = ([(-1, 0, -2.0), (1.4, 0, -2.1), (3.6, 0, -2.45), (5.1, 0, -2.1), (5.9, 0, -1.5)],
          [(2.2, 1.7), (1.85, 1.25), (1.45, .9), (1.45, .85), (1.35, .95)])
JAW = [(-2.2, 0, -4.0), (.6, 0, -5.0), (3.0, 0, -5.6), (4.6, 0, -5.3)], [(1.9, 1.0), (1.55, .8), (1.2, .62), (1.05, .62)]
TONGUE = ([(-1, 0, -4.0), (2, 0, -4.7), (4.2, 0, -4.5), (5.8, 0, -4.55), (6.5, 0, -4.0)],
          [(.9, .5), (.8, .5), (.75, .45), (.6, .42), (.42, .42)])
WING, WING_HALF = (6.0, .90, -.95), (.85, .72, .72)                            # of the nostril
NOSTRIL = [(7.0, .95, -.95), (6.3, 1.65, -.75)]
LIP = [(6.2, .7, -2.55), (5.2, 1.35, -2.9), (3.4, 1.45, -3.1), (1.4, 1.85, -3.15), (-.3, 2.3, -3.9)]
# fangs and teeth: root, tip, half thickness there
TEETH = [((5.3, 1.05, -2.6), (5.5, 1.15, -4.35), .78, .4), ((3.9, 1.1, -2.9), (3.9, 1.15, -3.95), .6, .4),
         ((2.7, 1.25, -2.9), (2.7, 1.3, -3.95), .6, .4),
         ((1.5, 1.45, -2.9), (1.5, 1.45, -3.95), .6, .4), ((4.5, .8, -5.2), (4.7, .95, -3.65), .65, .4)]
EYE, EYE_HALF, SOCKET = (.85, 1.75, -1.0), 1.05, 1.22
PUPIL, PUPIL_HALF = (1.45, 2.65, -1.0), .30
LOWER_LID = [(2.35, 1.55, -1.45), (1.6, 2.35, -2.1), (.5, 2.65, -2.2), (-.6, 2.5, -1.6)]
KEEL = 1.28                                     # the section of a flame lock: 2 an ellipse, 1 a diamond with a ridge down its middle
UPRIGHT, FLAT = (0, 0, 1), (0, 1, 0)            # the way a lock is wide
# locks: points from root to tip, (half width, half thickness) at each, the way it is wide
BROWS = [([(2.5, .75, -1.0), (1.8, 1.75, -.05), (.5, 2.5, .25), (-1.1, 3.1, .5), (-2.5, 3.3, 1.7)],
          [(.5, .5), (.7, .6), (.85, .6), (.7, .5), (.5, .5)], UPRIGHT),
         ([(1.6, 1.0, -.4), (.5, 1.6, .5), (-.5, 2.0, 1.0), (-1.3, 2.2, 2.2)], [(.5, .5), (.75, .55), (.7, .5), (.5, .5)], UPRIGHT),
         ([(2.7, .5, -1.0), (1.8, .7, .1), (1.0, .95, .6), (.5, 1.1, 1.7)], [(.5, .5), (.65, .5), (.6, .5), (.5, .5)], UPRIGHT)]
MANE = [([(-1.4, 2.2, -.6), (-3.0, 2.9, -.5), (-4.7, 3.1, -.7), (-6.4, 3.8, .5)], [(.7, .5), (1.0, .6), (.85, .55), (.5, .5)], UPRIGHT),
        ([(-1.6, 2.7, -2.0), (-3.3, 3.2, -2.1), (-4.8, 3.2, -2.3), (-6.4, 3.7, -1.2)],
          [(.7, .5), (1.05, .6), (.85, .55), (.5, .5)], UPRIGHT),
        ([(-1.6, 2.7, -3.3), (-3.2, 3.0, -3.7), (-4.6, 2.9, -3.9), (-6.2, 3.4, -2.9)],
          [(.7, .5), (1.05, .6), (.85, .55), (.5, .5)], UPRIGHT),
        ([(-1.8, 2.1, -4.3), (-3.2, 2.5, -5.1), (-4.5, 2.4, -5.4), (-6.0, 2.8, -4.6)], [(.7, .5), (1.0, .6), (.8, .55), (.5, .5)], UPRIGHT),
        ([(-2.0, 1.5, .1), (-3.4, 2.2, .5), (-4.6, 2.5, .5), (-5.6, 3.0, 1.4)], [(.6, .5), (.8, .5), (.7, .5), (.5, .5)], UPRIGHT),
        ([(-2.4, 1.0, -4.9), (-3.4, 1.3, -5.6), (-4.4, 1.2, -5.8), (-5.4, 1.4, -5.4)], [(.6, .5), (.8, .5), (.7, .5), (.5, .5)], UPRIGHT)]
# metal behind the joints of the mane: without it narrow gaps between the locks are sealed in
BED = [[(-1.8, 1.7, -.2), (-3.4, 2.2, -.1), (-4.9, 2.4, -.1)], [(-1.8, 2.0, -1.3), (-3.4, 2.6, -1.3), (-5.0, 2.7, -1.5)],
       [(-1.8, 2.1, -2.8), (-3.4, 2.6, -2.9), (-5.5, 2.75, -3.0)], [(-2.0, 1.8, -3.9), (-3.4, 2.1, -4.4), (-4.7, 2.0, -4.7)]]
CREST = [([(.2, 0, -.6), (-1.0, 0, .3), (-2.2, 0, .8), (-3.2, 0, 2.0)], [(.6, .5), (.9, .6), (.8, .55), (.5, .5)], UPRIGHT),
         ([(-1.8, 0, -.4), (-3.2, 0, .1), (-4.4, 0, .4), (-5.5, 0, 1.5)], [(.7, .5), (1.0, .6), (.8, .55), (.5, .5)], UPRIGHT)]
HORNS = [([(-1.2, 1.0, -.4), (-2.8, 1.3, 1.1), (-4.6, 1.7, 2.0), (-6.4, 2.1, 1.9)], [.80, .68, .55, .42]),
         ([(-3.2, 1.4, 1.3), (-4.0, 1.7, 2.5), (-4.1, 1.8, 3.4)], [.55, .48, .42]),
         ([(-4.7, 1.7, 2.0), (-5.6, 1.6, 2.9)], [.48, .42])]
BEARD = [([(4.2, 0, -5.5), (3.0, 0, -6.4), (1.9, 0, -6.6), (.9, 0, -7.3)], [(.7, .5), (.8, .6), (.65, .5), (.5, .5)], FLAT)]
JAW_LOCKS = [([(2.2, .9, -5.3), (1.0, 1.4, -5.8), (0, 1.5, -5.9), (-1.0, 1.8, -6.7)], [(.6, .5), (.8, .5), (.65, .5), (.5, .5)], UPRIGHT)]
WHISKER = ([(5.7, 1.2, -2.2), (4.6, 1.8, -2.35), (2.8, 2.15, -2.1), (1.0, 3.0, -2.35), (-.8, 3.6, -2.0), (-2.0, 4.1, -1.2)],
           [.45, .45, .42, .42, .42, .42])
WRINKLES = [[(x + .25, -y, z - .5), (x, 0, z), (x + .25, y, z - .5)]
            for x, y, z in ((4.5, 1.1, -1.45), (3.6, 1.15, -1.5), (2.7, 1.2, -1.25))]


def flames(h: Rig, locks) -> list:
    return [h.add(h.limb(points, half, wide, KEEL), .06) for points, half, wide in locks]


def horns(h: Rig) -> list:
    return [h.add(h.limb(points, half, ACROSS), .15) for points, half in HORNS]


def body(h: Rig) -> Stroke:
    """Skull, neck and the upper jaw, flowing into each other."""
    masses = [h.add(h.limb(points, half, ACROSS, 2.4), .5) for points, half in (NECK, MUZZLE)]
    return Stroke((h.add(h.ball(SKULL, SKULL_HALF)), *masses, *[h.add(h.ball(CHEEK, CHEEK_HALF), .4) for h in h.sides]), blend=h.size(.1))


def mouth(h: Rig) -> list:
    jaw = h.add(h.limb(*JAW, ACROSS, 2.4), .25)
    teeth = [side.add(side.limb([root, tip], [a, b], ACROSS), .08) for root, tip, a, b in TEETH for side in h.sides]
    lips = [side.add(side.limb(LIP, .42, ACROSS), .12) for side in h.sides]
    return [jaw, h.add(h.limb(*TONGUE, ACROSS), .1), *teeth, *lips]


def snout(h: Rig) -> list:
    wings = [side.add(side.ball(WING, WING_HALF), .15) for side in h.sides]
    return [*wings, *[side.carve(side.limb(NOSTRIL, .27, (0, 0, 1))) for side in h.sides],
            *[h.carve(h.limb(w, .16, (1, 0, 0)), .1) for w in WRINKLES]]


def eye(h: Rig) -> list:
    """A bulging eye in its groove, a dot for the pupil, a lid under it and the flames of the brow over it."""
    ball = [h.carve(h.ball(EYE, (SOCKET,) * 3), .1), h.add(h.ball(EYE, (EYE_HALF,) * 3), .05)]
    return [h.add(h.limb(LOWER_LID, .42), .15), *ball, h.carve(h.ball(PUPIL, (PUPIL_HALF,) * 3), .05), *flames(h, BROWS)]


def mane(h: Rig) -> list:
    return [*[h.add(h.limb(points, .65), .3) for points in BED], *flames(h, MANE)]


def whisker(h: Rig) -> Stroke:
    return h.add(h.limb(*WHISKER), .1)


def forms(rig: Rig) -> tuple:
    """Head and jaws, snout, eyes and brows, then what grows on them: mane, crest, antlers, beard, whiskers."""
    paired = [stroke for h in rig.sides for stroke in (*eye(h), *mane(h), *flames(h, JAW_LOCKS), *horns(h), whisker(h))]
    return (body(rig), *mouth(rig), *snout(rig), *flames(rig, CREST + BEARD), *paired)


SPECIES = Species('dragon', LANDMARKS, ((-6.9, -4.6, -7.7), (7.1, 4.6, 3.9)), forms)
