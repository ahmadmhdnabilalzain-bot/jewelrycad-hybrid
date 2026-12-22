"""rehearsal_r1: a swivel signet ring (engraved box bezel on two pivot pins, wire-wrapped shoulders, plain swelling foot).

    build(photo)                the standard piece (solid gold)
    build(photo, light=True)    hollow bezel (open underneath) and hollow shank with drain holes

Every number named *_PX was read on the order photo (1280 x 1150); millimetres follow from one scale, set so that the
largest circle through the finger hole (foot to bezel underside, bezel lying flat) is the ordered size.
Frame: finger axis Y, head +Z, the viewer on -Y.
"""
from __future__ import annotations

from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon

import seats
from bench import camera, relief
from bench.checklist import Order
from bench.coil import loft
from bench.piece import Piece
from bench.trace import Flat

BORE_MM = 18.14                       # US 8

# ---------------------------------------------------------------- the reading of the photo

PIVOT_Y_PX = 378                      # the pivot axis (middle of the knob ends)
FOOT_INNER_Y_PX = 782                 # inner edge of the foot at its lowest
MIDDLE_X_PX = 648
BOX_X_PX = (439, 867)                 # the bezel's two ends
BOX_WIDE_PX, BOX_HIGH_PX = 240, 170   # section of the box lying flat (seen turned: 165 px of top, 125 px of front)
TOP_SEEN_Y_PX = (247, 412)            # the engraved top face as photographed
FRONT_SEEN_Y_PX = (415, 540)          # the front face (crocodile)

PX_PER_MM = (FOOT_INNER_Y_PX - (PIVOT_Y_PX + BOX_HIGH_PX / 2)) / BORE_MM
ORIGIN_Y_PX = FOOT_INNER_Y_PX - BORE_MM / 2 * PX_PER_MM      # the finger hole's axis
TURN_DEG = float(np.degrees(np.arctan2(165 / BOX_WIDE_PX, 125 / BOX_HIGH_PX)))   # how far the photo's bezel is turned

# the shank's middle line with its outside diameter, from the left knob round the foot to the right knob: (x, y, d) px
SHANK_PX = [(390, 418, 74), (375, 450, 80), (362, 495, 87), (354, 545, 94), (352, 605, 103), (362, 668, 120),
            (392, 738, 150), (430, 790, 136), (500, 836, 160), (575, 858, 169), (645, 863, 170), (715, 858, 165),
            (790, 838, 154), (848, 805, 135), (884, 768, 150), (915, 708, 126), (932, 640, 109), (928, 562, 96),
            (916, 490, 84), (904, 440, 74), (890, 412, 68)]
WRAP_END_PX = ((405, 757), (866, 787))   # where each wire wrapping ends above the foot
WIRE_PITCH_MM, WIRE_DEEP_MM = 0.62, 0.30
# knob ends, from the shank to the tip: (x, y, d) px
KNOB_PX = [(391, 436, 70), (399, 405, 68), (404, 375, 64), (406, 345, 58), (406, 322, 42), (406, 308, 16)]
KNOB_RIGHT_PX = [(904, 440, 72), (901, 408, 70), (898, 378, 66), (895, 348, 58), (893, 325, 42), (892, 312, 16)]

PIN_MM, PIN_BORE_MM, PIN_DEPTH_MM = 1.2, 1.3, 2.6

# ---------------------------------------------------------------- the engraving (photo px on the turned faces)

GROOVE_MM = 0.45


def xz(x_px: float, y_px: float) -> tuple[float, float]:
    return (x_px - MIDDLE_X_PX) / PX_PER_MM, (ORIGIN_Y_PX - y_px) / PX_PER_MM


PIVOT_Z = xz(0, PIVOT_Y_PX)[1]
BOX_X = tuple(xz(x, 0)[0] for x in BOX_X_PX)
BOX_W, BOX_H = BOX_WIDE_PX / PX_PER_MM, BOX_HIGH_PX / PX_PER_MM


def _face(seen_y, size_mm):
    """Photo px on a turned face -> (s, v) mm on that face laid flat."""
    middle, high = sum(seen_y) / 2, seen_y[1] - seen_y[0]
    return lambda pts: [((x - MIDDLE_X_PX) / PX_PER_MM, (middle - y) / high * size_mm) for x, y in pts]


top = _face(TOP_SEEN_Y_PX, BOX_W)
front = _face(FRONT_SEEN_Y_PX, BOX_H)


def _oval(cx, cy, rx, ry, n=40):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return list(zip(cx + rx * np.cos(a), cy + ry * np.sin(a)))


def _stadium(x0, x1, y0, y1, n=20):
    r, cy = (y1 - y0) / 2, (y0 + y1) / 2
    a = np.linspace(-np.pi / 2, np.pi / 2, n)
    right = [(x1 - r + r * np.cos(t), cy + r * np.sin(t)) for t in a]
    left = [(x0 + r - r * np.cos(t), cy - r * np.sin(t)) for t in a]
    return right + left + right[:1]


def _cut(name, pts_px, width_mm=0.42, deep=GROOVE_MM, smooth=None, to=top, on=None):
    return relief.Stroke(name, to(pts_px), width_mm, -deep, section='round', smooth=smooth, edge=0.05, on=on)


def _sunk(name, pts_px, deep=GROOVE_MM, edge=0.1, to=top):
    return relief.Level(name, to(pts_px), -deep, edge=edge, foot=0.08)


def _field(half_x, half_y):
    return relief.Level('field', [(-half_x, -half_y), (half_x, -half_y), (half_x, half_y), (-half_x, half_y)], 0.0)


def _box_field(size_y):
    centre = sum(BOX_X) / 2
    half, high = (BOX_X[1] - BOX_X[0]) / 2 - 0.5, size_y / 2 - 0.5
    return relief.Level('field', [(centre - half, -high), (centre + half, -high), (centre + half, high),
                                  (centre - half, high)], 0.0)


def top_motif() -> relief.Motif:
    """The cartouche of the upper face: every sign sunk, as a seal is cut."""
    levels = (
        _box_field(BOX_W),
        _sunk('disk_left', _oval(604, 296, 29, 19), 0.5, 0.4),
        _sunk('disk_right', _oval(791, 336, 33, 29), 0.5, 0.4),
        _sunk('scarab', [(611, 343), (625, 331), (650, 328), (668, 335), (678, 330), (692, 334), (699, 345), (697, 358),
                         (688, 366), (676, 362), (672, 353), (657, 361), (632, 359), (615, 352)]),
    )
    strokes = [
        _cut('frame', [(458, 260), (849, 263), (851, 400), (455, 398), (458, 260)], 0.40, 0.35),
        _cut('cartouche', _stadium(494, 838, 270, 387), 0.55),
        _cut('cartouche_tie', [(478, 279), (474, 378)], 0.70),
        _cut('water', [(534, 294), (526, 304), (539, 312), (526, 322), (538, 331), (526, 340), (537, 350), (528, 361)], 0.34),
        _cut('arm', [(545, 286), (558, 297), (564, 317), (579, 331), (597, 339), (596, 349), (575, 349)], 0.55, smooth=0.01),
        _cut('gate', [(563, 337), (550, 337), (548, 362), (563, 362)], 0.45),
        _cut('gate_bar', [(553, 349), (567, 351)], 0.30),
        _cut('staff', [(777, 291), (756, 293), (763, 302), (744, 316), (735, 332), (736, 366), (754, 373)], 0.62, smooth=0.01),
        _cut('scarab_leg', [(652, 317), (664, 321), (668, 329)], 0.30),
    ]
    for i, y in enumerate((284, 296, 308)):
        strokes.append(_cut(f'plural{i}', [(663, y), (704, y + 1)], 0.34))
    dashes = [((600, 324), (623, 322)), ((693, 323), (719, 328)), ((601, 365), (628, 369)), ((645, 371), (662, 368)),
              ((695, 372), (721, 370)), ((766, 375), (806, 374))]
    strokes += [_cut(f'dash{i}', list(d), 0.32, 0.3) for i, d in enumerate(dashes)]
    return relief.Motif(levels=levels, strokes=tuple(strokes))


CROCODILE_PX = [(470, 501), (482, 486), (540, 475), (622, 474), (652, 464), (726, 464), (766, 457), (803, 466),
                (840, 471), (810, 480), (776, 486), (736, 501), (704, 506), (676, 510), (650, 502), (615, 504),
                (540, 501), (492, 504)]


def front_motif() -> relief.Motif:
    """The front face: a framed crocodile, sunk and blackened."""
    levels = (_box_field(BOX_H), _sunk('crocodile', CROCODILE_PX, 0.45, 0.08, to=front))
    strokes = (
        _cut('frame', [(459, 429), (854, 440), (845, 527), (460, 521), (459, 429)], 0.48, 0.4, to=front),
        _cut('hind_leg', [(640, 488), (640, 503), (651, 511), (667, 515)], 0.36, to=front, on='field'),
        _cut('fore_leg', [(700, 485), (712, 503), (728, 511), (748, 513), (776, 517)], 0.36, to=front, on='field'),
    )
    return relief.Motif(levels=levels, strokes=strokes)


# ---------------------------------------------------------------- the bezel

def _cylinder_x(x0: float, x1: float, z: float, d: float) -> m3d.Manifold:
    return (m3d.Manifold.cylinder(x1 - x0, d / 2, d / 2, 64).rotate((0, 90, 0)).translate((x0, 0, z)))


def _box(x0, x1, y_half, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.cube((x1 - x0, 2 * y_half, z1 - z0)).translate((x0, -y_half, z0))


def _rounded_box(r: float = 0.35) -> m3d.Manifold:
    """The bezel about its pivot axis, lying flat."""
    ball = m3d.Manifold.sphere(r, 24)
    corners = [ball.translate((x, y, z)) for x in (BOX_X[0] + r, BOX_X[1] - r)
               for y in (-BOX_W / 2 + r, BOX_W / 2 - r) for z in (-BOX_H / 2 + r, BOX_H / 2 - r)]
    return m3d.Manifold.batch_hull(corners)


def bezel(light: bool) -> tuple[trimesh.Trimesh, dict]:
    """The engraved box about the pivot (z = 0), and the blackened recesses of its front face."""
    mesh = seats.manifold_to_trimesh(_rounded_box())
    mesh = relief.laid(mesh, Flat(BOX_H / 2), top_motif())
    quarter = trimesh.transformations.rotation_matrix(-np.pi / 2, (1, 0, 0))     # front face (-Y) turned up
    mesh.apply_transform(quarter)
    motif = front_motif()
    mesh = relief.laid(mesh, Flat(BOX_W / 2), motif)
    dark = relief.recess(Flat(BOX_W / 2), motif, 'crocodile', share=0.85)
    mesh.apply_transform(np.linalg.inv(quarter))
    dark.apply_transform(np.linalg.inv(quarter))

    solid = seats.trimesh_to_manifold(mesh)
    if light:
        wall = 1.3                       # 0.45 mm of engraving and 0.85 mm of gold behind it
        hollow = _box(BOX_X[0] + wall, BOX_X[1] - wall, BOX_W / 2 - wall, -BOX_H, BOX_H / 2 - wall)
        for x0, x1 in ((BOX_X[0], BOX_X[0] + PIN_DEPTH_MM + 0.9), (BOX_X[1] - PIN_DEPTH_MM - 0.9, BOX_X[1])):
            hollow -= _cylinder_x(x0, x1, 0, PIN_BORE_MM + 2.0) + _box(x0, x1, 0.9, -BOX_H / 2, 0)
        solid -= hollow
    for x0 in (BOX_X[0] - 0.1, BOX_X[1] - PIN_DEPTH_MM):
        solid -= _cylinder_x(x0, x0 + PIN_DEPTH_MM + 0.1, 0, PIN_BORE_MM)
    return seats.manifold_to_trimesh(solid), {'oxidised': dark}


# ---------------------------------------------------------------- the shank

def _shank_path(step: float = 0.062):
    """Points (n, 3), outside diameter (n,) and arc length (n,) of the shank's middle line, sampled every `step` mm."""
    pts = np.array([[*xz(x, y), d / PX_PER_MM] for x, y, d in SHANK_PX])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1))]
    at = np.linspace(0, s[-1], int(s[-1] / step))
    f = PchipInterpolator(s, pts)(at)
    return np.stack([f[:, 0], np.zeros(len(at)), f[:, 1]], 1), f[:, 2], at


def _wrap_ends(path) -> tuple[int, int]:
    """Index of the last wire turn above the foot, left and right."""
    return tuple(int(np.argmin(np.linalg.norm(path[:, [0, 2]] - xz(*p), axis=1))) for p in WRAP_END_PX)


def _radius(path, outer_d, arc) -> np.ndarray:
    """The skin's radius along the middle line: wire turns as half-round ridges, the foot plain between them."""
    left, right = _wrap_ends(path)
    r = outer_d / 2
    turns = np.where(np.arange(len(arc)) <= left, arc[left] - arc, arc - arc[right])
    phase = np.mod(turns, WIRE_PITCH_MM) / WIRE_PITCH_MM
    ridge = WIRE_DEEP_MM * (np.sqrt(np.clip(1 - (2 * phase - 1) ** 2, 0, 1)) - 1)
    wrapped = (np.arange(len(arc)) <= left) | (np.arange(len(arc)) >= right)
    return np.where(wrapped, r + ridge, r - 0.22)     # the foot lies a little under the last turn


def _tube(path, radius, around: int = 120) -> m3d.Manifold:
    tangent = np.gradient(path, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    across = np.array([0.0, 1.0, 0.0])                 # the middle line lies in the XZ plane
    other = np.cross(tangent, across)
    a = np.linspace(0, 2 * np.pi, around, endpoint=False)
    rings = path[:, None] + radius[:, None, None] * (np.cos(a)[None, :, None] * other[:, None]
                                                     + np.sin(a)[None, :, None] * across)
    return loft(rings)


def _knob(points_px, pin_side: float) -> m3d.Manifold:
    """A knob end: a domed capsule, faced flat towards the bezel."""
    balls = [m3d.Manifold.sphere(d / 2 / PX_PER_MM, 64).translate((xz(x, y)[0], 0, xz(x, y)[1])) for x, y, d in points_px]
    knob = m3d.Manifold.batch_boolean([m3d.Manifold.batch_hull([a, b]) for a, b in zip(balls, balls[1:])],
                                      m3d.OpType.Add)
    face = BOX_X[0] - 0.35 if pin_side < 0 else BOX_X[1] + 0.35      # 0.35 mm of play beside the bezel
    keep = (-40, face) if pin_side < 0 else (face, 40)
    return knob ^ _box(*keep, 20, -40, 40)


def shank(light: bool) -> trimesh.Trimesh:
    path, outer_d, arc = _shank_path()
    radius = _radius(path, outer_d, arc)
    metal = _tube(path, radius) + _knob(KNOB_PX, -1) + _knob(KNOB_RIGHT_PX, 1)
    if light:
        wall = 1.1
        ends = int(3.0 / 0.062)
        inner = _tube(path[ends:-ends], (radius - wall - 0.15)[ends:-ends], around=64)
        metal -= inner
        for i in (int(len(path) * f) for f in (0.22, 0.5, 0.78)):        # drain holes, from the finger side
            inward = -path[i] + np.array([0, 0, 0.0])
            inward /= np.linalg.norm(inward)
            hole = m3d.Manifold.cylinder(radius[i] + 0.3, 0.8, 0.8, 32)
            turn = trimesh.geometry.align_vectors((0, 0, 1), inward)
            metal -= seats.trimesh_to_manifold(seats.manifold_to_trimesh(hole).apply_transform(turn)
                                               .apply_translation(path[i]))
    # the finger hole, cut last
    bore = m3d.Manifold.cylinder(30, BORE_MM / 2, BORE_MM / 2, 256).translate((0, 0, -15)).rotate((90, 0, 0))
    metal -= bore
    # pivot pins go in from outside (left) and from inside the knob (right): a through hole left, a blind one right
    left_face, right_face = BOX_X[0] - 0.35, BOX_X[1] + 0.35
    metal -= _cylinder_x(left_face - 7, left_face + 0.1, PIVOT_Z, PIN_BORE_MM)
    metal -= _cylinder_x(right_face - 0.1, right_face + 7, PIVOT_Z, PIN_BORE_MM)
    return seats.manifold_to_trimesh(metal)


# ---------------------------------------------------------------- the piece

def pins() -> tuple:
    """Two gold pins, bought wire: through each knob into the bezel, soldered in the knob and filed flush."""
    out = []
    for name, x0, x1 in (('pivot pin left', BOX_X[0] - 3.4, BOX_X[0] + PIN_DEPTH_MM - 0.1),
                         ('pivot pin right', BOX_X[1] - PIN_DEPTH_MM + 0.1, BOX_X[1] + 3.4)):
        out.append((name, seats.manifold_to_trimesh(_cylinder_x(x0, x1, PIVOT_Z, PIN_MM))))
    return tuple(out)


def _camera() -> camera.Camera:
    """Square on: the lens looks along the finger axis, far enough that sizes do not change with depth."""
    rot = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])
    dist = 1000.0
    return camera.Camera(rot, dist, dist * PX_PER_MM, MIDDLE_X_PX, ORIGIN_Y_PX, 1280, 1150)


def _about_pivot(deg: float) -> np.ndarray:
    return trimesh.transformations.rotation_matrix(np.radians(deg), (1, 0, 0), (0, 0, PIVOT_Z))


def build(photo: Path, light: bool = False) -> Piece:
    head, dark = bezel(light)
    head.apply_translation((0, 0, PIVOT_Z))
    for m in dark.values():
        m.apply_translation((0, 0, PIVOT_Z))
    body = shank(light)
    castings = sorted([head, body], key=lambda m: tuple(m.bounds.mean(0).round(3)))
    metal = trimesh.util.concatenate(castings)
    poses = tuple(_about_pivot(TURN_DEG) if m is head else np.eye(4) for m in castings)
    order = Order('ring', karat='18k', colour='yellow', inner_diameter_mm=BORE_MM, bodies=2, design='rehearsal_r1')
    return Piece(metal=metal, stones=[], order=order, camera=_camera(), photo_stones=[], findings=pins(),
                 plated=tuple(('oxidised', m) for m in dark.values()), poses=poses,
                 remarks=('Two castings: shank and bezel. Join with two 1.2 mm 18k pins: through each knob into the bezel, '
                          'soldered in the knob only, filed flush. The bezel must turn freely.',
                          'The crocodile is blackened after casting; the rest is bright.'))
