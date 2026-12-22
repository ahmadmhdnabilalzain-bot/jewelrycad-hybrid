"""Panther ring, US 7, from one photo: a panther lying over the band, five diamonds across the shoulder it looks at.

    python agent/pieces/panther/build.py photo.png out/          # from the repository's root, engine environment

Pixels are read on the photo (748 x 748), mm come through its camera or from the trade rule named beside them. The method is
agent/METHOD.md, the technique agent/skills/figures.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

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


STEP_DEG, ROW_DEG, RAIL_DEG = 52.0, 58.4, (54.0, 63.2)       # the sleeve's edge, the stones and the two rails, on the photo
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
    """The bed of the stones and a rail along each side of it, a step under the sleeve's edge."""
    r = ROW_R
    groove = Limb(across(STEP_DEG, r + .06, 4.9), .14, tangent(STEP_DEG))
    return [Stroke(Limb(across(ROW_DEG, r - .66, 3.6), [(1.05, .6)] * 9, tangent(ROW_DEG), 4), blend=.1),
            *[Stroke(Limb(across(d, r - .22, 3.95), [(.30, .40)] * 9, tangent(d), 3), blend=.07) for d in RAIL_DEG],
            Stroke(groove, 'cut', .02)]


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

HEAD = dict(nose=(1.62, 0, -.36), eyeL=(.98, .46, .08), earL=(-.2, .82, 1.12), earR=(-.2, -.82, 1.12), browR=(.7, -.66, .32),
            browL=(.3, .88, .28), mouthL=(1.2, .3, -.72), jawL=(.1, .85, -.62), cheekL=(-.2, 1.02, -.14), brow0=(1.05, 0, .24),
            chin=(1.2, 0, -.98))
HEAD_PX = dict(nose=(270, 247), eyeL=(318, 206), earL=(345, 136), earR=(259, 137), browR=(254, 192), browL=(347, 188),
               mouthL=(292, 258), jawL=(345, 240), cheekL=(378, 206), brow0=(283, 203), chin=(290, 273))
# lines of the face on its left side, px; the right side is their mirror image
FACE_LINES = {
    'under eye': ([(302, 226), (312, 227), (322, 221)], .10)}


def head_pose(cam) -> figure.Pose:
    return figure.pose(cam, HEAD, HEAD_PX, near=figure.place(cam, (312, 205), y=0.3), scale=(1.4, 3.2))


def head(cam) -> tuple:
    """The head in its own frame (x forward, y its left, z up; 1 = half the skull's width), both sides alike."""
    q = head_pose(cam)

    def ball(c, half, power=2.0, pitch=0.0, yaw=0.0):
        a, b = np.radians(pitch), np.radians(yaw)
        up = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
        side = np.array([[np.cos(b), np.sin(b), 0], [-np.sin(b), np.cos(b), 0], [0, 0, 1]])
        return Ball(tuple(q(c)), tuple(q.scale * np.asarray(half, float)), up @ side @ q.axes, power)

    def limb(points, half, side=(0, 1, 0), power=2.0):
        return Limb(q(points), q.scale * np.asarray(half, float), np.asarray(side, float) @ q.axes, power)

    def both(make):
        return [make(s) for s in (1, -1)]
    work = [Stroke(ball((-.25, 0, .06), (1.0, .88, .74))),                                                     # skull
            *both(lambda s: Stroke(ball((.16, .62 * s, -.24), (.68, .44, .46)), blend=.35)),                   # cheeks
            *both(lambda s: Stroke(ball((-.16, .80 * s, -.10), (.30, .34, .56), 2.6, yaw=-25 * s), blend=.25)), # the ruff behind them
            Stroke(ball((.70, 0, -.40), (.78, .62, .42), 2.4), blend=.35),                                     # muzzle
            Stroke(limb([(.5, 0, .10), (1.0, 0, .02), (1.40, 0, -.20)], [(.34, .20), (.27, .2), (.27, .17)], power=2.6), blend=.3),
            *both(lambda s: Stroke(ball((1.08, .31 * s, -.50), (.42, .34, .27)), blend=.14)),                  # whisker pads
            Stroke(ball((.86, 0, -.82), (.46, .40, .17)), blend=.08),                                          # lower jaw
            *both(lambda s: Stroke(limb([(.75, .32 * s, -.80), (.3, .62 * s, -.66), (-.1, .8 * s, -.5)], [.14, .15, .16]), blend=.15)),
            Stroke(ball((1.46, 0, -.29), (.16, .24, .12), 2.4), blend=.08),                                    # nose
            *both(lambda s: Stroke(ball((1.04, .47 * s, .03), (.30, .30, .15), yaw=20 * s), 'cut', .12)),      # eye sockets
            *both(lambda s: Stroke(ball((.79, .47 * s, .02), (.16, .22, .13), yaw=20 * s), blend=.08)),        # eyes
            Stroke((Stroke(ball((-.12, 0, .40), (1.06, .93, .42), 2.3, pitch=-14)),                            # forehead and brows,
                    *both(lambda s: Stroke(limb([(1.0, .02, .25), (.98, .28 * s, .24), (.84, .56 * s, .285), (.50, .76 * s, .37), (.1, .80 * s, .47)],
                                                [.08, .10, .11, .10, .07]), blend=.6))), blend=.07)]          # one form over the eyes
    left = lambda px: (figure.on_surface(cam, work, px) - q.origin) @ q.axes.T / q.scale
    for px, r in FACE_LINES.values():
        p = left(px)
        work += both(lambda s, p=p, r=r: Stroke(limb(p * [1, s, 1], r / q.scale), 'cut', .10))
    work += both(lambda s: Stroke(limb([(1.42, 0, -.72), (1.28, .28 * s, -.76), (.92, .52 * s, -.73)], .04), 'cut', .05))
    work += [Stroke(limb([(1.6, 0, -.40), (1.52, 0, -.66)], .035), 'cut', .05),                               # under the nose
             *both(lambda s: Stroke(ball((1.55, .17 * s, -.34), (.11, .06, .045), yaw=30 * s), 'cut', .05)),               # nostrils
             *both(lambda s: Stroke(ball((-.34, .84 * s, .62), (.16, .27, .42), pitch=-20, yaw=30 * s), blend=.12)),   # ears
             *both(lambda s: Stroke(ball((-.17, .90 * s, .70), (.15, .17, .28), pitch=-20, yaw=30 * s), 'cut', .06))]
    return tuple(work)


# ---------------------------------------------------------------- its body

# the back: degrees from the head, radius of the spine, half width (read where the outline and the flank's foot lie)
BACK = [(-128, 10.4, 2.9), (-108, 11.0, 3.15), (-95, 11.5, 3.45), (-80, 12.0, 3.7), (-62, 13.1, 4.0), (-46, 14.5, 4.3),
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


def mirrored(form) -> Shape:
    """The same form on the panther's other side."""
    lo, hi = np.asarray(form.box)
    return Shape(lambda p: form.distance(p * [1, -1, 1]), [[lo[0], -hi[1], lo[2]], [hi[0], -lo[1], hi[2]]])


def body(cam) -> tuple:
    """Trunk and neck, hollow from the finger's side; the shoulders carry an arch on each side."""
    arch = figure.through(cam, ARCH, [[-12, 1.2, 8], [6, 7, 18]])
    neck = Limb([polar(-40, 13.0), polar(-26, 14.2), polar(-14, 14.75), polar(-7, 14.5, -.35)],
                [(3.6, 1.9), (3.1, 1.85), (1.9, 1.7), (1.2, 1.4)], (0, 1, 0), 2.2)
    chest = Limb([figure.place(cam, px, y=y) for px, y in (((408, 100), .3), ((414, 150), .3), ((432, 200), .2), ((446, 238), .1))],
                 [(1.0, .6), (.65, .5), (.7, .5), (.9, .6)], (0, 1, 0))
    hollow = [(d, r, w) for d, r, w in BACK if -100 < d]
    return (Stroke(trunk(BACK, 0)), Stroke(neck, blend=.5),
            Stroke(Half(tuple(polar(CUFF_DEG, 11)), tuple(polar(CUFF_DEG + 90, 1)), [[-15, -6, -14], [2, 6, 0]]), 'cut', .12),
            Stroke(trunk([(-103, 11.1, 3.2), *hollow, (-8, 14.6, 3.6)], -SHELL, 4), 'cut', .2),
            Stroke(arch, 'cut', .25), Stroke(mirrored(arch), 'cut', .25),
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
        out += [Stroke(Limb(p, half), blend=.16),
                Stroke(Ball(tuple(p[-1]), (half[-1] * 1.12,) * 3), blend=.10),
                Stroke(Limb([p[-1], mid, tip], [.20, .17, .10]), blend=.07)]
    return out


def arms(cam, on) -> list:
    def at(px, y):
        return figure.place(cam, px, y=y)

    def low(px, lift):
        return figure.on_surface(cam, on, px, lift=lift, beside=True)[0]
    upper = Limb([at((448, 78), 1.8), at((490, 106), 3.5), at((506, 175), 4.35), at((505, 238), 4.6), at((490, 268), 4.75)],
                 [(1.0, .8), (1.2, .85), (.95, .66), (.95, .8), (.9, .85)], (1, 0, .2))
    fore = Limb([at((503, 262), 4.7), at((470, 281), 4.75), at((430, 295), 4.5), low((388, 307), .85), low((358, 317), .62), low((335, 324), .35)],
                [(.95, .9), (1.08, 1.0), (1.05, .98), (.92, .82), (.82, .62), (.55, .38)], (0, 0, 1))
    right = Limb([at((318, 135), -1.4), at((262, 188), -3.0), at((224, 228), -4.0), at((211, 265), -4.2), low((199, 302), .7),
                  low((193, 325), .55)], [.95, 1.0, .78, .68, .66, .62])
    return [Stroke(upper, blend=.45), Stroke(fore, blend=.5), Stroke(right, blend=.45)]


CREASE = [(511, 122), (516, 150), (516, 185), (514, 215), (517, 248)]          # where the shoulder folds over the flank, px


def work(cam) -> list:
    """Every stroke in order. The finger hole and the stones' seats are cut afterwards, exactly."""
    sleeve = [Stroke(band(cam))]
    windows = [Stroke(figure.through(cam, px, [[-9, -3, 5], [3, 3.4, 12]]), 'cut', .15) for px in WINDOW]
    ring = [*sleeve, *row_metal(), *cracks(cam, sleeve), *windows]
    inside = trunk([(-103, 11.1, 3.2), *[n for n in BACK if -100 < n[0] < -40]], -SHELL, 4)
    beast = [Stroke(body(cam), blend=.06), *arms(cam, sleeve)]
    fold = Limb(figure.on_surface(cam, beast, CREASE, lift=.13), [.14, .2, .22, .2, .14])
    return [Stroke(tuple(ring)), Stroke(inside, 'cut', .1), *beast, Stroke(fold, 'cut', .25), Stroke(mirrored(fold), 'cut', .25),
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


FACET = 0.0015                                  # mm the facets may leave the clay by: under 600,000 faces to hand over


def build(photo: Path, step: float = 0.045) -> piece.Piece:
    cam = figure.ring_from_rims(camera.photo_mask(photo), BORE, NEAR_RIM, FAR_RIM, STONES)[0]
    setting, gems = settings()
    clay = seats.trimesh_to_manifold(forms.solid(work(cam), step)).simplify(FACET)
    metal = seats.apply_settings(clay, [setting], max_faces=None) - wires.finger_hole(BORE)
    metal = seats.manifold_to_trimesh(max(metal.decompose(), key=lambda m: m.volume()))
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='panther')
    counted = [final_check.ReadStones('accent', 'round', len(STONES), SEAT['stone'])]
    return piece.Piece(metal, gems, order, cam, counted)


def main(photo: str, out: str) -> int:
    out = Path(out)
    p = build(Path(photo))
    over = look.outline(photo, p.camera, p.metal)
    rep = checklist.sign_off(p.metal, p.stones, p.order, out, p.photo_stones)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(p.metal, look.gems(p.stones), p.camera, out / 'views', 'rose')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
