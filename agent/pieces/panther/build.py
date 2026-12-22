"""Panther ring, US 7, from one photo: a panther lying over the band, five diamonds across the shoulder it looks at.

    python agent/pieces/panther/build.py photo.png out/          # from the repository's root, engine environment

Pixels are read on the photo (748 x 748), mm come through its camera or from the trade rule named beside them. The method is
agent/METHOD.md, the technique agent/skills/figures.md.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import final_check
import seats
from bench import camera, checklist, figure, forms, look, piece, wires
from bench.forms import Ball, Facets, Half, Limb, Shape, Stroke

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

# its own frame, mm: x forward, y its left, z up, from the middle of the brow. Pairs read on the photo fix the turn (30 degrees)
HEAD = dict(brow=(0, 0, 0), browL=(-1.7, 1.9, -.03), browR=(-1.7, -1.9, .08), nose=(.84, 0, -1.43), noseL=(.85, .55, -1.5),
            noseR=(.85, -.6, -1.4), earL=(-2.8, 1.9, 1.75), earR=(-2.95, -1.9, 1.85), jaw=(-.9, 1.9, -1.7),
            cheek=(-3.0, 2.35, -1.1))
HEAD_PX = dict(brow=(274, 204), browL=(345, 190), browR=(252, 193), nose=(271, 250), noseL=(285, 253), noseR=(255, 250),
               earL=(347, 130), earR=(260, 137), jaw=(342, 238), cheek=(378, 205))
EDGE = .09                                      # mm: the radius left on a polished edge of the head
CREST = .16                                     # blend of a plane cut: 0.14 mm of radius where the planes stand square
NECK = [(-1.7, 0, -.15), (-2.5, 0, .30), (-3.4, 0, .80)]                      # its middle line behind the brow, head frame
# planes as (point, direction out of the metal), y the panther's left: the eye's plane, the cheek, and what closes them inside
MASK = [((.35, .50, -1.25), (1.70, 1.89, .71)), ((-.95, 1.78, -1.55), (.99, 3.46, .46)), ((.35, 0, -1.25), (1.35, 0, .45)),
        ((0, 0, .5), (0, 0, 1)), ((0, -.6, 0), (0, -1, 0)), ((-3.6, 0, 0), (-1, 0, 0)), ((0, 0, -2.4), (0, 0, -1))]
FOREHEAD = [(.36, .40, -.5), (-1.42, 2.06, -.5), (-3.6, 2.2, -.1), (.12, .55, .16), (-1.55, 1.78, .55), (-3.6, 1.45, 2.05)]
MUZZLE = [(.88, .64, -1.36), (.70, .80, -2.4), (.05, .72, -.80), (-1.0, 1.25, -.95), (-1.0, 1.50, -2.3)]         # and their mirror image
BRIDGE = [(.10, .22, .04), (.94, .32, -1.38), (-.3, .62, -.2), (.45, .62, -1.42)]
NOSE = [(1.03, .42, -1.34), (.96, .46, -1.48), (.97, .12, -1.80), (.5, .42, -1.28), (.4, .2, -1.8)]
JAW = [(.45, .50, -1.7), (.34, .40, -2.42), (-1.8, 1.35, -1.3), (-1.6, 1.0, -2.0)]
EAR = [(-2.36, 1.93, 1.84), (-2.95, 1.86, 2.02), (-2.05, 1.5, 1.15), (-2.65, 2.20, .52), (-3.58, 1.85, 1.32), (-3.0, 1.2, 1.1)]
EYE = [(-.21, .72, -.54), (-1.27, 1.60, -.34)]                                 # its two corners, on the first plane of MASK
ALMOND = [(-.5, 0), (-.16, .23), (.20, .27), (.5, .03), (.16, -.23), (-.18, -.22)]           # outline: part of its length, mm across
UNDER_EYE = [(.25, .62, -.98), (-.12, 1.02, -.92), (-.5, 1.42, -.82)]
NOSTRIL = [(1.02, .27, -1.62), (.88, .50, -1.50)]
EAR_CUP = [(-2.50, 2.03, 1.60), (-2.38, 2.02, 1.0)]
SOCKET = .20                                    # mm deep; the eyeball stands in it, its corners stay open
# the polished cuts: under the brow, behind the cheek, along the lip
UNDER_BROW = [((0, 0, -.06), (0, .10, -1)), ((-1.5, 1.9, .13), (-.24, .05, -1))]
CHEEK_CUTS = [((-3.05, 2.1, .5), (-1, .12, 0)), ((-.95, 1.8, -1.62), (-.2, .1, -1))]
LIP = ((.80, 0, -1.98), (-.19, 0, -1))


def head_pose(cam) -> figure.Pose:
    return figure.pose(cam, HEAD, HEAD_PX, near=figure.place(cam, HEAD_PX['brow'], x=1.91), scale=(.97, 1.03), start=(0, -30, 20))


@dataclass(frozen=True)
class HeadSide:
    """Forms given in the head's own frame, set in the ring; `s` is 1 for its left side, -1 for the mirrored right one."""
    pose: figure.Pose
    s: int = 1

    def local(self, points) -> np.ndarray:
        return np.asarray(points, float) * [1, self.s, 1]

    @property
    def box(self) -> list:
        p = self.pose([(x, y, z) for x in (-3.8, 1.2) for y in (-2.6, 2.6) for z in (-2.6, 2.3)])
        return [p.min(0), p.max(0)]

    def plane(self, point, out) -> tuple:
        return tuple(self.pose(self.local(point))), tuple(self.local(out) @ self.pose.axes)

    def facets(self, corners, edge: float = EDGE) -> Facets:
        return Facets.around(self.pose(self.local(corners)), edge)

    def block(self, corners, edge: float = EDGE) -> Facets:
        """A cell across the middle of the head, from the corners of its left side."""
        return self.facets(np.vstack([corners, np.asarray(corners, float) * [1, -1, 1]]), edge)

    def cut(self, point, out) -> Stroke:
        """Everything beyond a plane taken off, leaving an edge."""
        point, out = self.plane(point, out)
        return Stroke(Half(point, tuple(-np.array(out)), self.box), 'cut', CREST)

    def limb(self, points, half, side=(0, 0, 1), power: float = 2.0) -> Limb:
        return Limb(self.pose(self.local(points)), half, np.asarray(side, float) @ self.pose.axes, power)


def cheek(h: HeadSide) -> Stroke:
    face = Facets([h.plane(p, out) for p, out in MASK], .30, h.box)
    return Stroke((Stroke(face), *[h.cut(p, out) for p, out in CHEEK_CUTS]), blend=.05)


def eye(h: HeadSide) -> list:
    """An almond cut into the face with a flat floor, and a round eyeball in it."""
    a, b = np.array(EYE)
    out = np.array(MASK[0][1]) / np.linalg.norm(MASK[0][1])
    up = np.cross(out, b - a) / np.linalg.norm(b - a)
    rim = [(a + b) / 2 + u * (b - a) + v * up for u, v in ALMOND]
    ball = h.pose(h.local((a + b) / 2 - .13 * out))
    return [Stroke(h.facets([p + depth * out for p in rim for depth in (-SOCKET, .5)], .04), 'cut', .09),
            Stroke(Ball(tuple(ball), (.29, .29, .29)), blend=.05)]


def forehead(left: HeadSide, right: HeadSide) -> Stroke:
    """One smooth form from the neck to the brow, whose lower edge two planes on each side leave sharp."""
    brow = [h.cut(p, out) for p, out in UNDER_BROW for h in (left, right)]
    skull = left.limb(NECK, [(.80, 1.3), (1.05, 1.6), (1.25, 1.85)], power=2.6)
    return Stroke((Stroke(left.block(FOREHEAD, .45)), *brow, Stroke(skull, blend=.5)), blend=.14)


def head(cam) -> tuple:
    """The head in planes: cheeks, muzzle block and bridge, eyes, jaw and nose, then the forehead over them, then the ears."""
    pose = head_pose(cam)
    left, right = sides = HeadSide(pose), HeadSide(pose, -1)
    philtrum = left.limb([(.94, 0, -1.78), (.84, 0, -2.0)], .07, (0, 1, 0))
    return (*map(cheek, sides), Stroke((Stroke(left.block(MUZZLE, .34)), left.cut(*LIP)), blend=.30),
            Stroke(left.block(BRIDGE, .13), blend=.15), *[stroke for h in sides for stroke in eye(h)],
            *[Stroke(h.limb(UNDER_EYE, [.05, .11, .04]), 'cut', .08) for h in sides],
            Stroke(left.block(JAW, .15), blend=.08), Stroke(left.block(NOSE), blend=.08),
            *[Stroke(h.limb(NOSTRIL, .07), 'cut', .08) for h in sides], Stroke(philtrum, 'cut', .08), forehead(left, right),
            *[Stroke(h.facets(EAR, .13), blend=.12) for h in sides],
            *[Stroke(h.limb(EAR_CUP, [.15, .20], (0, 1, 0)), 'cut', .08) for h in sides])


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
                [(3.7, 2.0), (3.4, 2.0), (2.7, 1.75), (1.9, 1.35), (1.6, 1.0)], (0, 1, 0), 2.5)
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
                  low((193, 325), .55)], [1.25, 1.2, .95, .78, .70, .62])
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
