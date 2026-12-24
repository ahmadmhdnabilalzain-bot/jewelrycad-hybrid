"""The panther head (agent/pieces/panther/build.py, read as the same piece): the face one smooth form through measured
points, the forehead a second one cut off under the brow, eyes, lids, nose, mouth and ears laid on them. The tables are the
piece's tables, so the head built here is that head; the lines it traces on its photo are stored as table points, and a
builder may trace their own (heads.fit(..., outline=HEAD_PX, lines={'slit': [...], 'lid': [...], 'bag': [...], 'crest': [...]}))."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator

from ..forms import Shape, Stroke
from .rig import MIRROR, Rig, Species

# measured points of the piece's head; L/R: the animal's left and right
_MEASURED = dict(browL=(-.14, .96, -.08), browR=(.14, -.61, .08), cheekL=(-3.23, 2.11, -.57), noseR=(.50, -.43, -1.75),
                 mouthL=(.14, .82, -2.05), eyeL=(-.82, 1.27, -.24), jawL=(-1.60, 1.72, -1.68), earL=(-2.26, 2.43, 1.58),
                 earR=(-2.32, -2.38, 1.23))
LANDMARKS = dict(brow=(0, 0, 0), nose=(.42, 0, -1.98), **_MEASURED,
                 **{name[:-1] + other: tuple(np.asarray(at) * MIRROR)
                    for name, at in _MEASURED.items() for other in ('L', 'R')
                    if name[-1] != other and name[:-1] + other not in _MEASURED})

FACE = [(-2.4, 1, 0.75), (-2.57, 2.11, 0.56), (-3.2, 0.9, 0.5), (-2.11, 2.1, 0.41), (-3.1, 1.73, 0.39), (-2.76, 0, 0.36),
        (-3.29, 0, 0.16), (-2.73, 2.15, 0.15), (-3.24, 1.85, 0), (-1.67, 1.92, -0.02), (-1.24, 1.77, -0.05),
        (-1.04, 1.47, -0.07), (-0.78, 1.22, -0.15), (-0.16, 0, -0.25), (-2.78, 2.14, -0.26), (-1.99, 2.09, -0.3),
        (-0.23, 0.38, -0.31), (-0.78, 0.56, -0.32), (-0.57, 0.44, -0.38), (-1.13, 1.77, -0.43), (-3.36, 1.92, -0.44),
        (-0.71, 0.55, -0.46), (-0.82, 0.71, -0.46), (-0.96, 1.23, -0.52), (-1.6, 1.91, -0.54), (-0.63, 0.66, -0.61),
        (-0.87, 0.99, -0.62), (-1.31, 1.82, -0.65), (-0.4, 0.47, -0.66), (-0.9, 1.5, -0.67), (0.01, 0, -0.68),
        (-0.03, 0.32, -0.7), (-3.19, 2.13, -0.71), (-0.72, 0.9, -0.73), (-0.68, 1.27, -0.83), (-2.57, 2.17, -0.84),
        (-0.45, 0.76, -0.85), (-0.83, 1.42, -0.94), (-0.06, 0.5, -0.96), (0.21, 0.28, -0.99), (0.24, 0, -1), (-0.4, 1.1, -1),
        (-1.48, 1.91, -1), (-0.12, 0.74, -1.03), (-1.9, 2.1, -1.04), (-1.04, 1.55, -1.06), (-3.33, 1.89, -1.09),
        (-0.55, 1.2, -1.15), (-1.33, 1.72, -1.2), (0.14, 0.59, -1.26), (0.39, 0.16, -1.31), (-0.97, 1.53, -1.36),
        (-0.2, 0.87, -1.5), (-2.58, 1.98, -1.5), (-3.15, 1.45, -1.5), (-0.66, 1.28, -1.51), (0.17, 0.65, -1.55),
        (-1.57, 1.81, -1.55), (-1.9, 2.02, -1.55), (-3.3, 0.9, -1.6), (0.46, 0.09, -1.61), (-0.39, 1.06, -1.71),
        (-2.7, 1.55, -1.75), (0.48, 0.45, -1.78), (-2.3, 1.6, -1.8), (-1.6, 1.5, -1.86), (-0.1, 0.96, -1.88),
        (-1.22, 1.5, -1.95), (-2.6, 0.95, -1.95), (0.25, 0.71, -2.01), (0.59, 0.21, -2.02), (-2, 1, -2.1), (0, 0.83, -2.16),
        (-0.33, 1.14, -2.16), (0.2, 0.33, -2.18), (-1.2, 1.25, -2.25), (-1.5, 1.05, -2.25), (0.39, 0, -2.38),
        (0.05, 0.53, -2.39), (-0.17, 0.96, -2.4), (-0.05, 0, -2.48), (-1.19, 0.95, -2.68), (-0.41, 0.68, -2.7),
        (-0.59, 0.1, -2.73), (-0.74, 0.97, -2.74), (-0.39, 0.39, -2.75)]
CAP = [(-3.2, 0.12, 2.65), (-2.95, 1.14, 2.47), (-2.15, 0.49, 2.23), (-1.69, 0, 1.97), (-2.04, 1.18, 1.89),
       (-2.74, 1.5, 1.62), (-0.96, 0.07, 1.53), (-1.8, 1.58, 1.43), (-0.91, 0.82, 1.42), (-1.27, 1.3, 1.39), (-0.48, 0, 1.09),
       (-0.57, 0.75, 1.02), (-0.91, 1.35, 0.97), (-1.6, 1.73, 0.74), (-0.18, 0, 0.73), (-0.22, 0.87, 0.59),
       (-1.1, 1.61, 0.59), (-0.41, 1.28, 0.36), (0.2, 0, 0.29), (-0.72, 1.67, 0.26), (-1.32, 1.92, 0.24), (0.15, 0.54, 0.19),
       (-0.25, 1.19, -0.02), (0.19, 0, -0.12)]
FACE_MIDDLE, CAP_MIDDLE = (-1.5, 0, -1.0), (-1.7, 0, -.3)
# the brow's edge seen from the side: x, z
BROW = [(-4.2, 2.4), (-2.5, 1.5), (-2.1, 1.0), (-1.75, .5), (-1.3, .17), (-.6, 0), (0, -.15), (.3, -.20), (.9, -.22)]
# the lines the piece traces on its photo, as table points
SLIT = [(-.785, .831, -.311), (-.769, 1.081, -.244), (-.873, 1.282, -.217), (-1.014, 1.434, -.156)]      # between the lids
LID = [(-.795, .644, -.51), (-.845, .864, -.555), (-.936, 1.14, -.53), (-1.016, 1.428, -.355), (-1.099, 1.584, -.134)]
BAG = [(-.543, .574, -.634), (-.527, .84, -.815), (-.571, 1.107, -.849), (-.734, 1.286, -.789), (-.878, 1.437, -.675)]
CREST = [(-.66, 1.663, .123), (-1.0, 1.836, .187), (-1.652, 1.865, .27)]       # the brow's edge running up into the ear
CREST_END = (-1.95, 1.82, .66)
CHEEK_BACK = (-3.22, 0, -.6), (-1, 0, .12)              # the plane its cheeks end at: a point, the way out
EARS = {1: [(-1.90, 1.66, .58), (-2.12, 2.00, 1.12), (-2.28, 2.34, 1.52)],
        -1: [(-1.90, 1.66, .50), (-2.15, 2.00, .90), (-2.32, 2.32, 1.20)]}
EAR_WIDE, EAR_CUP = (.8, -.45, -.1), [(.10, .09, -.08), (.12, .03, -.08)]      # its flat side looks at the lens, hollowed
NOSE = [(.24, -.50, -1.90), (.38, -.25, -1.90), (.42, 0, -1.98), (.38, .25, -1.90), (.24, .50, -1.90)]
NOSE_HALF = [.12, .19, .24, .19, .12]
NOSTRIL = [(.62, .25, -2.22), (.52, .52, -2.10), (.30, .72, -1.95)]
MOUTH = [(.36, .0, -2.55), (.20, .45, -2.45), (-.10, .80, -2.45), (-.6, 1.05, -2.4), (-1.1, 1.3, -2.15)]



def under_brow(rig: Rig) -> Shape:
    """All that lies under the brow's edge: cut off the forehead, it leaves the overhang the eyes look out from."""
    x, z = np.array(BROW).T
    edge = PchipInterpolator(x, z)
    slope = edge.derivative()

    def of(p):
        q = rig.local(p)
        a = np.clip(q[:, 0], x[0], x[-1])
        return rig.size((q[:, 2] - edge(a)) / np.sqrt(1 + slope(a) ** 2))
    centre = rig.at((-1.5, 0, 0))
    return Shape(of, [centre - rig.size(5), centre + rig.size(5)])


def eye(h: Rig, slit, lid, bag) -> list:
    """The slit between the lids with a ball behind it, the fold under the lower lid and the one under the eye."""
    along, out = slit[-1] - slit[0], np.array([.75, .62, .10])
    axes = np.stack([along, np.cross(out, along), np.cross(along, np.cross(out, along))])
    axes /= np.linalg.norm(axes, axis=1, keepdims=True)
    ball = slit[1:3].mean(0) - .19 * out / np.linalg.norm(out)
    return [h.carve(h.limb(slit, [.10, .19, .19, .09]), .10), h.add(h.ball(ball, (.38, .25, .23), axes), .06),
            h.carve(h.limb(lid, [.05, .08, .09, .08, .05]), .12), h.carve(h.limb(bag, [.06, .10, .12, .09, .05]), .16)]


def forms(rig: Rig) -> tuple:
    """The face as one swelling form, the folds round its eyes, nose and mouth, then the forehead over it, then the ears."""
    sides = rig.sides
    face = rig.skin(FACE_MIDDLE, FACE)
    brow = (Stroke(rig.skin(CAP_MIDDLE, CAP)), rig.carve(under_brow(rig), .10))
    work = [Stroke(face), rig.cut(*CHEEK_BACK, blend=.14)]
    slit, lid, bag = (rig.trace(n, d, (Stroke(face),)) for n, d in (('slit', SLIT), ('lid', LID), ('bag', BAG)))
    crest = np.vstack([rig.trace('crest', CREST, (Stroke(face), Stroke(brow)), -.02), CREST_END])
    for h in sides:
        work += eye(h, slit, lid, bag)
    work.append(rig.add(rig.limb(NOSE, NOSE_HALF), .12))
    nostril, mouth = rig.on(face, NOSTRIL), rig.on(face, MOUTH)
    work += [h.carve(h.limb(line, half), .10) for h in sides
             for line, half in ((nostril, [.07, .10, .08]), (mouth, .08))]
    work.append(rig.add(brow, .08))
    work += [h.add(h.limb(crest, [.05, .10, .13, .15]), .15) for h in sides]
    for h in sides:
        ear = np.array(EARS[h.side])
        work += [h.add(h.limb(ear, [(.26, .20), (.34, .17), (.25, .13)], EAR_WIDE), .14),
                 h.carve(h.limb(ear[1:] + EAR_CUP, [(.17, .10), (.13, .08)], EAR_WIDE), .14)]
    return tuple(work)


SPECIES = Species('panther', LANDMARKS, ((-3.8, -2.6, -3.0), (1.0, 2.6, 2.9)), forms,
                  ('slit', 'lid', 'bag', 'crest'))
