"""Panther ring, US 7, from one photo: a panther lying over the band, five diamonds across the shoulder it looks at.

    python agent/pieces/panther/build.py photo.png out/          # from the repository's root, engine environment

Pixels are read on the photo (748 x 748), mm come through its camera or from the trade rule named beside them. The method is
agent/METHOD.md, the technique agent/skills/figures.md.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import final_check
import seats
from bench import camera, checklist, figure, forms, look, piece, wires
from bench.forms import Ball, Half, Limb, Shape, Stroke

BORE = 17.35                                    # US 7
R = BORE / 2
# the finger hole's two rims, and the middles of the five stones, px
NEAR_RIM = [(334, 650), (345, 665), (367, 672), (400, 665), (440, 641), (480, 598), (520, 543), (540, 505), (556, 462),
            (572, 415), (583, 372), (425, 325), (395, 374), (368, 425), (347, 485), (333, 550), (327, 600)]
FAR_RIM = [(332, 628), (360, 618), (400, 592), (440, 545), (465, 485), (474, 430), (477, 385), (477, 335)]
STONES = [(157, 478), (178, 499), (211, 520), (250, 535), (299, 541)]


# ---------------------------------------------------------------- the band

BAND_DEG = [-180, -140, -108, -60, 0, 45, 58, 75, 100, 140, 180]              # from the head (+Z) towards the stones (+X)
BAND_MM = [1.40, 1.40, 1.45, 1.6, 2.0, 2.3, 2.30, 1.95, 1.60, 1.42, 1.40]        # thickness at the middle of the width
DOME = 7.1                                      # mm, the radius the stones' middles lie on across the band


def polar(deg: float, r: float, y: float = 0.0) -> np.ndarray:
    a = np.radians(deg)
    return np.array([r * np.sin(a), y, r * np.cos(a)])


def band_width(deg, half) -> np.ndarray:
    return figure._harmonics(half, np.radians(deg))


def band(cam) -> Shape:
    """Width from the two rims, domed across, its outside edges rounded."""
    half, corner = cam.band['half_width_mm'], 0.35

    def of(p):
        deg, rr = np.degrees(np.arctan2(p[:, 0], p[:, 2])), np.hypot(p[:, 0], p[:, 2])
        w, t = band_width(deg, half), np.interp(deg, BAND_DEG, BAND_MM)
        # the band widens outwards under the stones, whose end prongs stand past its edge in the photo
        w = w + .55 * np.exp(-((deg - ROW_DEG) / 9) ** 2) * np.clip((rr - R - .2) / .9, 0, 1)
        slope = p[:, 1] / DOME
        top = R + np.maximum(t - p[:, 1] ** 2 / (2 * DOME), 0.95)              # a shank wall: 1.0 mm (castability), less its rounding
        a = np.abs(p[:, 1]) - w + corner
        b = np.maximum((rr - top) / np.sqrt(1 + slope ** 2), R - 0.4 - rr) + corner
        return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - corner
    w = max(half[0] + half[1], half[0]) + 0.6
    return Shape(of, [[-12, -w, -12], [12, w, 12]])


STEP_DEG, ROW_DEG, RAIL_DEG = 50.9, 58.4, (52.5, 64.3)       # the sleeve's edge, the stones and the two rails, on the photo
SEAT = dict(stone=1.7, pitch=1.8)               # mm: the stones read 42 px at 25.1 px/mm; melee is sold as 1.7
ROW_R = 11.05                                   # radius of the stones' line at the middle of the band


def across(deg: float, r: float, reach: float, n: int = 9) -> np.ndarray:
    """Points across the band at one angle, following its dome out to `reach` mm of arc on each side."""
    a = np.linspace(-reach, reach, n) / DOME
    return np.array([polar(deg, r - DOME * (1 - np.cos(q)), DOME * np.sin(q)) for q in a])


def tangent(deg: float) -> tuple:
    a = np.radians(deg)
    return (np.cos(a), 0.0, -np.sin(a))


def row_metal() -> list:
    """The bed of the stones and a step under the sleeve's edge."""
    r = ROW_R
    groove = Limb(across(STEP_DEG, r + .06, 4.9), .14, tangent(STEP_DEG))
    return [Stroke(Limb(across(ROW_DEG, r - .66, 3.6), [(1.05, .6)] * 9, tangent(ROW_DEG), 4), blend=.1),
            Stroke(groove, 'cut', .02)]


def rails(step: float = 0.04) -> trimesh.Trimesh:
    """A rail along each side of the stones, 0.06 mm clear of their girdles. Added after the seats are cut: their clearance
    takes everything away that stands beside a stone."""
    work = [Stroke(Limb(across(d, ROW_R - .12, 3.95), [(.24, .42)] * 9, tangent(d), 3), blend=.05) for d in RAIL_DEG]
    return forms.mesh(work, step)


# cracks cut in the sleeve, px
CRACKS = [[(172, 418), (186, 426), (203, 433), (215, 431), (226, 424)], [(203, 436), (208, 446), (198, 452), (191, 456)],
          [(283, 437), (268, 444), (252, 455), (238, 464)],
          [(238, 466), (258, 466), (272, 466), (270, 474), (268, 482), (276, 487), (292, 484), (308, 481), (318, 474)],
          [(293, 401), (292, 412), (294, 424), (291, 433)], [(277, 384), (268, 390), (256, 400), (240, 407), (224, 418)],
          [(360, 343), (368, 368), (372, 380), (366, 400), (360, 428), (352, 437), (338, 438), (322, 434), (318, 424), (326, 420)],
          [(232, 350), (240, 356), (244, 366), (238, 373)], [(205, 386), (214, 394), (228, 398)], [(262, 412), (272, 414)]]


def cracks(cam, on) -> list:
    """The cracks of the rock the panther lies on: 0.24 mm wide, 0.16 mm deep, in the band only."""
    return [Stroke(Limb(figure.on_surface(cam, on, px, lift=-.02, beside=True), .13), 'cut', .07) for px in CRACKS]


# ---------------------------------------------------------------- the panther's head

# its own frame, mm: x forward, y its left, z up, from the middle of the brow. Named points and where the photo has them.
# FACE and CAP are the few points a side that the two smooth forms of the head run through. Across the picture they lie on the
# photo; how deep they lie one photo cannot tell, so it was measured on the generated reference form fitted to the same
# landmarks. The surface between them, its folds, eyes, nose and ears are built here
HEAD = dict(earR=(-2.32, -2.38, 1.23), earL=(-2.26, 2.43, 1.58), brow=(-.14, .96, -.08), browR=(.14, -.61, .08),
            cheek=(-3.23, 2.11, -.57), noseR=(.50, -.43, -1.75), mouth=(.14, .82, -2.05), eye=(-.82, 1.27, -.24),
            jaw=(-1.60, 1.72, -1.68))
HEAD_PX = dict(earR=(260.6, 137.2), earL=(371, 150.5), brow=(297.5, 205.5), browR=(255, 196),
               cheek=(377.5, 203.7), noseR=(256, 252), mouth=(292.5, 261), eye=(318.7, 206.2), jaw=(342.5, 237))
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
NECK = [(-2.5, -.1, 1.0), (-3.4, -.05, 1.4)]                                  # its middle line behind the ears, head frame


def head_pose(cam) -> figure.Pose:
    """One photo cannot tell how near the lens the head is; `near` puts its brow as far from the finger as the reference form has
    it. 2.5 mm nearer looks the same from the lens, and the head floats over the ring from the side."""
    return figure.pose(cam, HEAD, HEAD_PX, near=(2.02, .49, 15.10), scale=(.98, 1.05), start=(0, -30, 20))


def _bend(d: np.ndarray) -> np.ndarray:
    return d ** 3


@dataclass(frozen=True)
class Skin:
    """A smooth closed form through points: its radius round `centre` is the smoothest function of the direction that has the
    given value at each of them (a cubic radial spline)."""
    centre: tuple
    points: object

    @cached_property
    def _spline(self) -> tuple:
        v = np.asarray(self.points, float) - self.centre
        r = np.linalg.norm(v, axis=1)
        u, n = v / r[:, None], len(v)
        a = np.zeros((n + 4, n + 4))
        a[:n, :n] = _bend(np.linalg.norm(u[:, None] - u[None], axis=2))
        a[:n, n:] = np.c_[np.ones(n), u]
        a[n:, :n] = a[:n, n:].T
        return u, np.linalg.solve(a, np.r_[r, np.zeros(4)]), (r.min() * .8, r.max() * 1.05)

    @property
    def box(self) -> np.ndarray:
        r = self._spline[2][1]
        return np.asarray(self.centre, float) + [[-r] * 3, [r] * 3]

    def on(self, points) -> np.ndarray:
        """Points moved along their radius on to the skin."""
        v = np.asarray(points, float) - self.centre
        at, w, _ = self._spline
        u = v / np.linalg.norm(v, axis=1, keepdims=True)
        return self.centre + u * (_bend(np.linalg.norm(u[:, None] - at[None], axis=2)) @ w[:-4] + w[-4] + u @ w[-3:])[:, None]

    def distance(self, p: np.ndarray) -> np.ndarray:
        at, w, (low, high) = self._spline
        v = p - np.asarray(self.centre, float)
        r = np.maximum(np.linalg.norm(v, axis=1), 1e-6)
        u = v / r[:, None]
        gap = u[:, None] - at[None]
        d = np.linalg.norm(gap, axis=2)
        size = np.clip(_bend(d) @ w[:-4] + w[-4] + u @ w[-3:], low, high)
        slope = np.einsum('ij,ijk,j->ik', 3 * d, gap, w[:-4]) + w[-3:]
        slope -= (slope * u).sum(1, keepdims=True) * u
        return (r - size) / np.sqrt(1 + (slope ** 2).sum(1) / size ** 2)


FACE_MIDDLE, CAP_MIDDLE = (-1.5, 0, -1.0), (-1.7, 0, -.3)
# the brow's edge seen from the side: x, z
BROW = [(-4.2, 2.4), (-2.5, 1.5), (-2.1, 1.0), (-1.75, .5), (-1.3, .17), (-.6, 0), (0, -.15), (.3, -.20), (.9, -.22)]
# lines read on the photo, px; the right side of the head is the mirror image
EYE = [(307, 206.5), (312.5, 206), (319, 205.5), (325, 203.5)]                # the slit between the lids, inner corner to outer
LID = [(303, 211), (309, 213), (317, 213), (325, 209), (330, 203)]            # the fold under the lower lid
BAG = [(297, 216), (303, 222.5), (310, 224.5), (317, 222.5), (323, 219)]      # the fold from the bridge under the eye
CHEEK_BACK = (-3.22, 0, -.6), (-1, 0, .12)              # the plane its cheeks end at: a point, the way out
CREST = [(324, 199.5), (334, 196), (346, 189)]                                 # the brow's edge running up into the ear
EARS = {1: [(-1.90, 1.66, .58), (-2.12, 2.00, 1.12), (-2.28, 2.34, 1.52)],
        -1: [(-1.90, 1.66, .50), (-2.15, 2.00, .90), (-2.32, 2.32, 1.20)]}
EAR_WIDE, EAR_CUP = (.8, -.45, -.1), [(.10, .09, -.08), (.12, .03, -.08)]      # its flat side looks at the lens, hollowed
NOSE = [(.24, -.50, -1.90), (.38, -.25, -1.90), (.42, 0, -1.98), (.38, .25, -1.90), (.24, .50, -1.90)]
NOSE_HALF = [.12, .19, .24, .19, .12]
NOSTRIL = [(.62, .25, -2.22), (.52, .52, -2.10), (.30, .72, -1.95)]
MOUTH = [(.36, .0, -2.55), (.20, .45, -2.45), (-.10, .80, -2.45), (-.6, 1.05, -2.4), (-1.1, 1.3, -2.15)]


@dataclass(frozen=True)
class HeadSide:
    """Forms given in the head's own frame, set in the ring; `s` is 1 for its left side, -1 for the mirrored right one."""
    pose: figure.Pose
    s: int = 1

    def at(self, points) -> np.ndarray:
        return self.pose(np.asarray(points, float) * [1, self.s, 1])

    def way(self, v) -> np.ndarray:
        return np.asarray(v, float) * [1, self.s, 1] @ self.pose.axes

    def limb(self, points, half, side=(0, 0, 1), power: float = 2.0) -> Limb:
        return Limb(self.at(points), half, self.way(side), power)

    def ball(self, centre, half, axes=None) -> Ball:
        return Ball(tuple(self.at(centre)), half, np.array([self.way(a) for a in (np.eye(3) if axes is None else axes)]))


def local(pose, points) -> np.ndarray:
    return (np.asarray(points, float) - pose.origin) @ pose.axes.T / pose.scale


def skin(pose, centre, points) -> Skin:
    """A form from the points of the head's left side and their mirror images, in the ring."""
    p = np.asarray(points, float)
    p = np.vstack([p, p[p[:, 1] > 0] * [1, -1, 1]])
    return Skin(tuple(pose(centre)), pose(p))


def under_brow(pose) -> Shape:
    """All that lies under the brow's edge: cut off the forehead, it leaves the overhang the eyes look out from."""
    from scipy.interpolate import PchipInterpolator
    x, z = np.array(BROW).T
    edge = PchipInterpolator(x, z)
    slope = edge.derivative()

    def of(p):
        q = local(pose, p)
        a = np.clip(q[:, 0], x[0], x[-1])
        return (q[:, 2] - edge(a)) / np.sqrt(1 + slope(a) ** 2) * pose.scale
    c = pose((-1.5, 0, 0))
    return Shape(of, [c - 5, c + 5])


def head(cam) -> tuple:
    """The face as one swelling form, the folds round its eyes, nose and mouth, then the forehead over it, then the ears."""
    pose = head_pose(cam)
    sides = HeadSide(pose), HeadSide(pose, -1)
    form = skin(pose, FACE_MIDDLE, FACE)
    edge, back = pose(CHEEK_BACK[0]), np.array(CHEEK_BACK[1]) @ pose.axes
    brow = (Stroke(skin(pose, CAP_MIDDLE, CAP)), Stroke(under_brow(pose), 'cut', .10))

    def seen(px, *over, lift=0.0):
        return local(pose, figure.on_surface(cam, (Stroke(form), *over), px, lift=lift))

    def laid(points):
        return local(pose, form.on(pose(points)))
    slit, lid, bag, crest = seen(EYE), seen(LID), seen(BAG), seen(CREST, Stroke(brow), lift=-.02)
    crest = np.vstack([crest, (-1.95, 1.82, .66)])
    nose, nostril, mouth = np.array(NOSE), laid(NOSTRIL), laid(MOUTH)
    along, out = slit[-1] - slit[0], np.array([.75, .62, .10])
    axes = np.stack([along, np.cross(out, along), np.cross(along, np.cross(out, along))])
    ball = slit[1:3].mean(0) - .19 * out / np.linalg.norm(out)
    work = [Stroke(form), Stroke(Half(tuple(edge), tuple(-back), form.box), 'cut', .14)]
    for h in sides:
        work += [Stroke(h.limb(slit, [.10, .19, .19, .09]), 'cut', .10),
                 Stroke(h.ball(ball, (.38, .25, .23), axes), blend=.06),
                 Stroke(h.limb(lid, [.05, .08, .09, .08, .05]), 'cut', .12),
                 Stroke(h.limb(bag, [.06, .10, .12, .09, .05]), 'cut', .16)]
    work += [Stroke(sides[0].limb(nose, NOSE_HALF), blend=.12)]
    work += [Stroke(h.limb(line, half), 'cut', .10) for h in sides
             for line, half in ((nostril, [.07, .10, .08]), (mouth, .08))]
    work.append(Stroke(brow, blend=.08))
    work += [Stroke(h.limb(crest, [.05, .10, .13, .15]), blend=.15) for h in sides]
    for h in sides:
        ear = np.array(EARS[h.s])
        work.append(Stroke(h.limb(ear, [(.26, .20), (.34, .17), (.25, .13)], EAR_WIDE), blend=.14))
        work.append(Stroke(h.limb(ear[1:] + EAR_CUP, [(.17, .10), (.13, .08)], EAR_WIDE), 'cut', .14))
    return tuple(work)


# ---------------------------------------------------------------- its body

# the back: degrees from the head, radius of the spine, half width (read where the outline and the flank's foot lie)
BACK = [(-128, 10.4, 2.9), (-108, 11.0, 3.15), (-94, 11.5, 3.45), (-80, 12.0, 3.7), (-62, 13.1, 4.0), (-46, 14.5, 4.3),
        (-34, 15.6, 4.3), (-26, 15.9, 4.0)]
MID = 9.6                                       # radius of the trunk's middle line
SHELL = 1.1                                     # mm of metal round the hollow (the rim of the opening reads 1.0 to 1.2)
CUFF_DEG = -109                                 # the shank enters the body here
# the arch between the near foreleg and the neck, and the light that falls through the far side, px
ARCH = [(362, 170), (376, 150), (384, 128), (398, 104), (420, 92), (445, 96), (465, 120), (479, 155), (490, 190), (497, 236),
        (470, 246), (440, 258), (400, 270), (375, 255)]
# two openings in the band under its chest, a bar between them, px
WINDOW = [[(380, 238), (392, 221), (425, 222), (444, 240)], [(376, 257), (426, 256), (398, 274), (374, 282)]]
LIGHT = [(441, 128), (447, 121), (456, 128), (469, 150), (473, 172), (463, 179), (455, 166), (437, 157)]


def trunk(nodes, grow: float, power: float = 2.6) -> Limb:
    return Limb([polar(d, MID) for d, _, _ in nodes], [(w + grow, r - MID + grow) for _, r, w in nodes], (0, 1, 0), power)


def hollow(nodes) -> Limb:
    """The room inside the trunk, open to the finger as the photo shows it: a shell and two flanks stay round it."""
    floor = R - 2.5                             # its middle near the finger hole's wall: its round ends meet that wall squarely
    ends = [(d, r - SHELL, w - SHELL) for d, r, w in nodes]
    return Limb([polar(d, (floor + r) / 2) for d, r, _ in ends], [(w, (r - floor) / 2) for _, r, w in ends], (0, 1, 0), 5)


def body(cam) -> tuple:
    """Trunk and neck, hollow from the finger's side. The near shoulder carries the arch; the far one is closed but for the
    gap of light the photo shows."""
    q = head_pose(cam)
    arch = figure.through(cam, ARCH, [[-12, 1.2, 8], [6, 7, 18]])
    neck = Limb([polar(-44, 12.8), polar(-34, 13.6), polar(-24, 14.0, -.1), q(NECK[-1]), q(NECK[-2])],
                [(3.7, 2.0), (3.4, 2.0), (2.7, 1.7), (1.95, 1.3), (1.75, 1.1)], (0, 1, 0), 2.5)
    chest = Limb([figure.place(cam, px, y=y) for px, y in (((405, 82), .1), ((414, 150), .1), ((432, 200), .1), ((446, 238), .1))],
                 [(1.2, .7), (1.2, .7), (1.1, .65), (1.2, .7)], (0, 1, 0))
    return (Stroke(trunk(BACK, 0)), Stroke(neck, blend=.7),
            Stroke(Half(tuple(polar(CUFF_DEG, 11)), tuple(polar(CUFF_DEG + 90, 1)), [[-15, -6, -14], [2, 6, 0]]), 'cut', .12),
            Stroke(hollow(BACK[2:-2]), 'cut', .2),
            Stroke(trunk([*[n for n in BACK if -60 < n[0]], (-8, 14.6, 3.6)], -SHELL, 4), 'cut', .2),
            Stroke(arch, 'cut', .25),
            Stroke(figure.through(cam, LIGHT, [[-14, -7, 0], [0, -1.5, 18]]), 'cut', .2),
            Stroke(chest, blend=.3))


# ---------------------------------------------------------------- its forelegs

# per toe: middle line from the back of the paw to the last joint, half thickness along it (mm), and the claw's tip, px
LEFT_TOES = [([(334, 312), (303, 326), (282, 330), (269, 334)], [.50, .40, .36, .39], (256, 336)),
             ([(334, 322), (305, 342), (284, 357), (270, 367)], [.50, .40, .35, .40], (257, 375)),
             ([(338, 328), (316, 355), (302, 374), (294, 389)], [.50, .40, .35, .40], (285, 405)),
             ([(345, 330), (338, 355), (333, 377), (328, 394)], [.50, .40, .35, .40], (324, 416)),
             ([(360, 305), (338, 296), (320, 297)], [.45, .34, .32], (304, 305))]
RIGHT_TOES = [([(188, 326), (174, 345), (164, 360), (163, 379)], [.50, .40, .36, .39], (167, 394)),
              ([(191, 328), (181, 348), (175, 364), (175, 382)], [.50, .40, .36, .40], (179, 401)),
              ([(196, 328), (194, 348), (192, 364), (192, 382)], [.50, .40, .36, .40], (198, 402)),
              ([(203, 326), (207, 344), (212, 358), (213, 371)], [.50, .40, .35, .38], (219, 389)),
              ([(196, 304), (212, 303), (226, 308)], [.50, .42, .33], (234, 319))]


def paw(cam, on, toes) -> list:
    """Toes laid on the band where the photo has them, each a crisp form of its own; claws hook down into the metal."""
    out = []
    for px, half, claw in toes:
        lift = np.array(half) * .68
        lift[1:-1] += .12                                                       # the knuckles stand up
        p = np.array([figure.on_surface(cam, on, u, lift=h, beside=True)[0] for u, h in zip(px, lift)])
        tip = figure.on_surface(cam, on, claw, lift=.02, beside=True)[0]
        mid = (p[-1] + tip) / 2 + .12 * p[-1] * [1, 0, 1] / np.hypot(p[-1][0], p[-1][2])
        out += [Stroke(Limb(p, half), blend=.12),
                Stroke(Ball(tuple(p[-1]), (half[-1] * 1.18,) * 3), blend=.10),
                Stroke(Limb([p[-1], mid, tip], [.23, .20, .11]), blend=.09)]
    return out


def arms(cam, on) -> list:
    def at(px, y):
        return figure.place(cam, px, y=y)

    def low(px, lift):
        return figure.on_surface(cam, on, px, lift=lift, beside=True)[0]
    upper = Limb([at((446, 80), .6), at((480, 112), 2.4), at((500, 175), 3.75), at((502, 232), 4.2), at((503, 258), 4.45)],
                 [(.55, .4), (1.2, .75), (1.25, .85), (1.05, .9), (.95, .95)], (1, 0, .2), 2.6)
    fore = Limb([at((503, 260), 4.5), at((470, 281), 4.7), at((430, 295), 4.5), low((388, 307), .85), low((358, 317), .62), low((335, 324), .35)],
                [(1.0, .95), (1.12, 1.0), (1.08, .95), (.95, .80), (.85, .62), (.55, .38)], (0, .5, .85), 2.6)
    right = Limb([at((318, 135), -1.4), at((262, 188), -3.0), at((224, 228), -4.0), at((211, 265), -4.2), low((199, 302), .7),
                  low((193, 325), .55)], [1.15, 1.02, .86, .78, .70, .62])
    return [Stroke(upper, blend=.8), Stroke(fore, blend=.5), Stroke(right, blend=.45)]


def ring_work(cam) -> list:
    """The band with its cracks, windows and the bed of the stones, and the room left under the hollow trunk."""
    windows = [Stroke(figure.through(cam, px, [[-9, -3, 5], [3, 3.4, 12]]), 'cut', .3) for px in WINDOW]
    sleeve = [Stroke(band(cam))]
    inside = hollow(BACK[2:-3])                 # ends behind the windows: between the two the band keeps its floor
    return [Stroke((*sleeve, *row_metal(), *cracks(cam, sleeve), *windows)), Stroke(inside, 'cut', .1)]


def panther_work(cam) -> list:
    """The panther alone, every stroke in order."""
    sleeve = [Stroke(band(cam))]
    return [Stroke(body(cam), blend=.06), *arms(cam, sleeve),
            *paw(cam, sleeve, LEFT_TOES), *paw(cam, sleeve, RIGHT_TOES), Stroke(head(cam), blend=.2)]


# ---------------------------------------------------------------- the finished casting

def settings() -> tuple:
    """Five round stones across the band in shared beads, on the dome the photo shows (seats.pave_field, one row)."""
    a = np.radians(ROW_DEG)
    out, along = np.array([np.sin(a), 0, np.cos(a)]), np.array(tangent(ROW_DEG))
    frame = np.eye(4)
    frame[:3, :3] = np.stack([out, np.cross(along, out), along], 1)
    frame[:3, 3] = out * (ROW_R - DOME)
    reach = 5 * SEAT['pitch']
    patch = seats.SurfacePatch('cylinder', frame, reach, 1.5, DOME)
    setting = seats.pave_field(patch, SEAT['stone'], 'rail', plate=None, pitch=SEAT['pitch'])
    girdle = seats.girdle_height(SEAT['stone']) + export.CUTS['round'][2] * SEAT['stone'] / 2
    gems = [export.Stone('round', (d,), tuple(f[:3, 3] + f[:3, 2] * girdle), tuple(f[:3, 2]), 'pave',
                         tuple(f[:3, 0])) for d, f, _ in setting.stones]
    return setting, gems


COAT = 0.05                                     # mm the plated area stands off the panther: its joint with the band stays rose
FACET = 0.0015                                  # mm the facets may leave the clay by: under 600,000 faces to hand over


def coat(panther: list, step: float = 0.08) -> trimesh.Trimesh:
    """The closed form round the panther's skin that is rhodium plated (bench.finish): for the picture, never cast."""
    box = forms.bounds(panther) + np.array([[-COAT], [COAT]])
    return forms.mesh([Stroke(Shape(lambda p: forms.distance(panther, p) - COAT, box))], step)


def build(photo: Path, step: float = 0.045) -> piece.Piece:
    cam = figure.ring_from_rims(camera.photo_mask(photo), BORE, NEAR_RIM, FAR_RIM, STONES)[0]
    setting, gems = settings()
    panther = panther_work(cam)
    clay = seats.trimesh_to_manifold(forms.solid([*ring_work(cam), *panther], step)).simplify(FACET)
    rail = seats.trimesh_to_manifold(rails()).simplify(FACET)
    metal = seats.apply_settings(clay, [setting], max_faces=None) + rail - wires.finger_hole(BORE)
    metal = seats.manifold_to_trimesh(max(metal.decompose(), key=lambda m: m.volume()))
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='panther')
    counted = [final_check.ReadStones('accent', 'round', len(STONES), SEAT['stone'])]
    return piece.Piece(metal, gems, order, cam, counted, plated=(('rhodium', coat(panther)),))


def main(photo: str, out: str) -> int:
    out = Path(out)
    p = build(Path(photo))
    over = look.outline(photo, p.camera, p.metal)
    rep = checklist.sign_off(p.metal, p.stones, p.order, out, p.photo_stones)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    look.beside_photo(photo, p, out / 'views')[0].save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
