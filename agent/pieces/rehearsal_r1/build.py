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
from scipy.interpolate import PchipInterpolator, splev, splprep
from shapely.geometry import LineString

import seats
from bench import camera, relief
from bench.checklist import Order
from bench.coil import loft
from bench.piece import Piece
from bench.trace import Flat

BORE_MM = 18.14                       # US 8

# ---------------------------------------------------------------- the reading of the photo

PIVOT_Y_PX = 378                      # the pivot axis (middle of the knob ends)
FOOT_INNER_Y_PX = 777                 # inner edge of the foot at its lowest: the finger hole is cut just into it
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
            (394, 740, 150), (432, 795, 148), (500, 839, 162), (575, 860, 170), (645, 866, 172), (715, 860, 168),
            (790, 839, 158), (848, 804, 150), (884, 766, 150), (915, 708, 126), (932, 640, 109), (928, 562, 96),
            (916, 490, 84), (904, 440, 74), (890, 412, 68)]
WRAP_END_PX = ((405, 757), (866, 787))   # where each wire wrapping ends above the foot
WIRE_PITCH_MM, WIRE_DEEP_MM = 0.62, 0.30
CREASE_MM, CREASE_AT_DEG = 0.35, 290  # the foot's lengthwise groove
# knob ends, from the shank to the tip: (x, y, d) px
KNOB_PX = [(391, 436, 74), (397, 405, 80), (401, 375, 80), (404, 346, 74)]
KNOB_RIGHT_PX = [(904, 440, 76), (902, 408, 81), (899, 379, 81), (895, 348, 76)]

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


def _cut(name, pts_px, width_mm=0.5, deep=GROOVE_MM, smooth=None, to=top, on=None):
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


def _smooth(pts, n=160):
    """A closed curve through the clicked points, as the graver draws it."""
    p = np.array(pts + pts[:1], float)
    spline, _ = splprep([p[:, 0], p[:, 1]], s=len(pts) * 0.4, per=True)
    return list(zip(*splev(np.linspace(0, 1, n, endpoint=False), spline)))


def _ribbon(name, line_px, width_px, height, to):
    """A raised sliver left standing inside a sunk figure."""
    outline = LineString(line_px).buffer(width_px / 2, quad_segs=6).exterior.coords[:-1]
    return relief.Level(name, to(list(outline)), height, edge=0.05, foot=0.08)


SCARAB_BODY_PX = [(612, 343), (618, 334), (632, 329), (650, 329), (666, 334), (667, 346), (662, 357), (648, 362),
                  (632, 360), (618, 353)]
SCARAB_HEAD_PX = [(672, 332), (680, 327), (690, 328), (698, 337), (699, 350), (694, 362), (684, 367), (674, 361),
                  (670, 348)]
JAR_PX = [(754, 289), (782, 288), (781, 294), (768, 297), (756, 310), (746, 318), (738, 330), (737, 348), (740, 364),
          (750, 368), (758, 375), (752, 378), (734, 372), (728, 362), (727, 334), (731, 318), (742, 308), (753, 297)]
TIE_PX = [(474, 276), (483, 277), (480, 306), (483, 322), (492, 324), (492, 331), (482, 333), (479, 350), (481, 377),
          (470, 379), (473, 350), (471, 330), (472, 305)]


def top_motif() -> relief.Motif:
    """The cartouche of the upper face: every sign sunk, as a seal is cut."""
    levels = (
        _box_field(BOX_W),
        _sunk('scarab', _smooth(SCARAB_BODY_PX), 0.55, 0.15),
        *(_ribbon(f'wing{i}', line, 3.2, -0.15, top) for i, line in enumerate(
            ([(620, 339), (634, 335), (652, 336), (661, 340)], [(621, 347), (636, 345), (648, 347), (660, 350)],
             [(628, 354), (640, 354), (650, 356)]))),
        _sunk('scarab_head', _smooth(SCARAB_HEAD_PX), 0.55, 0.2),
        *(_ribbon(f'brow{i}', line, 3.2, -0.12, top) for i, line in enumerate(
            ([(678, 337), (677, 349), (680, 359)], [(688, 336), (687, 348), (689, 357)]))),
        _sunk('jar', JAR_PX, 0.55, 0.15),
        _sunk('tie', TIE_PX, 0.5, 0.1),
    )
    strokes = [
        _cut('frame', [(458, 260), (849, 263), (851, 400), (455, 398), (458, 260)], 0.40, 0.35),
        _cut('cartouche', _stadium(494, 838, 270, 387), 0.95, 0.5),
        _cut('water', [(534, 294), (526, 304), (539, 312), (526, 322), (538, 331), (526, 340), (537, 350), (528, 361)], 0.55),
        _cut('arm', [(545, 286), (558, 297), (564, 317), (579, 331), (597, 339), (596, 349), (575, 349)], 0.78, smooth=0.01),
        _cut('gate', [(563, 337), (550, 337), (548, 362), (563, 362)], 0.62),
        _cut('gate_bar', [(553, 349), (567, 351)], 0.42),
        _cut('antenna', [(650, 316), (664, 322), (672, 331)], 0.36),
    ]
    for i, y in enumerate((284, 296, 308)):
        strokes.append(_cut(f'plural{i}', [(663, y), (704, y + 1)], 0.44))
    dashes = [((600, 324), (623, 321)), ((693, 323), (719, 328)), ((601, 365), (628, 369)), ((645, 371), (663, 368)),
              ((695, 372), (721, 370)), ((766, 375), (806, 374))]
    strokes += [_cut(f'dash{i}', list(d), 0.46, 0.4) for i, d in enumerate(dashes)]
    return relief.Motif(levels=levels, strokes=tuple(strokes))


# the two sun discs, dished hollows: (x, y, half width, half height) px and depth mm
DISCS_PX = (((604, 296, 30, 20), 0.75), ((791, 336, 35, 31), 1.0))


def _dishes() -> m3d.Manifold:
    """Cutters for the discs, on the upper face (z = BOX_H / 2)."""
    out = []
    for (x, y, rx, ry), deep in DISCS_PX:
        (s, v), (s1, v1) = top([(x, y), (x + rx, y - ry)])
        # an ellipsoid sunk so that its section at the face has the disc's size and `deep` below it
        out.append(m3d.Manifold.sphere(1.0, 96).scale((s1 - s, v1 - v, deep * 1.25))
                   .translate((s, v, BOX_H / 2 + deep * 0.25)))
    return out[0] + out[1]


# body, snout and tail with the two hooked legs under the belly: one sunk silhouette
CROCODILE_PX = [(471, 502), (476, 488), (492, 479), (515, 473), (545, 473), (580, 474), (615, 474), (640, 468),
                (665, 461), (695, 460), (722, 462), (745, 459), (762, 456), (778, 459), (792, 465), (815, 467),
                (840, 471), (822, 476), (800, 481), (780, 486), (764, 494), (750, 501), (736, 503), (746, 511),
                (760, 512), (779, 517), (760, 518), (742, 516), (726, 510), (712, 502), (704, 502), (692, 509),
                (674, 510), (660, 505), (656, 504), (662, 510), (668, 515), (655, 514), (644, 508), (636, 501),
                (615, 503), (585, 501), (550, 499), (520, 498), (500, 500), (485, 505), (473, 507)]
# what stays bright inside it: the lines that part the legs from the body, the jaw, the eye, the scales of the tail
CROCODILE_BRIGHT_PX = [[(648, 472), (658, 478), (660, 487)], [(644, 489), (652, 497)],
                       [(709, 474), (700, 479), (696, 488), (698, 496)], [(728, 471), (733, 480), (731, 489)],
                       [(752, 485), (770, 479), (795, 474)], [(757, 468), (762, 468)]]
CROCODILE_BRIGHT_PX += [[(x, 479), (x + 3, 485)] for x in range(500, 636, 16)]
CROCODILE_BRIGHT_PX += [[(x, 491), (x + 4, 494)] for x in range(508, 630, 16)]
CROCODILE_BRIGHT_PX += [[(x, 469), (x + 2, 478)] for x in (668, 681)]


def _rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def front_motif() -> relief.Motif:
    """The front face: a framed crocodile, sunk and blackened."""
    levels = (_box_field(BOX_H), _sunk('frame', _rect(455, 855, 427, 529), 0.4, 0.08, to=front),
              relief.Level('panel', front(_rect(464, 846, 434, 522)), 0.0, edge=0.05, foot=0.08),
              _sunk('crocodile', _smooth(CROCODILE_PX, 400), 0.45, 0.08, to=front),
              *(_ribbon(f'scale{i}', line, 3.6, -0.05, front) for i, line in enumerate(CROCODILE_BRIGHT_PX)))
    return relief.Motif(levels=levels)


# ---------------------------------------------------------------- the bezel

def _cylinder_x(x0: float, x1: float, z: float, d: float) -> m3d.Manifold:
    return (m3d.Manifold.cylinder(x1 - x0, d / 2, d / 2, 64).rotate((0, 90, 0)).translate((x0, 0, z)))


def _box(x0, x1, y_half, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.cube((x1 - x0, 2 * y_half, z1 - z0)).translate((x0, -y_half, z0))


def _rounded_box(r: float = 0.35) -> m3d.Manifold:
    """The bezel about its pivot axis, lying flat."""
    ball = m3d.Manifold.sphere(r, 48)
    corners = [ball.translate((x, y, z)) for x in (BOX_X[0] + r, BOX_X[1] - r)
               for y in (-BOX_W / 2 + r, BOX_W / 2 - r) for z in (-BOX_H / 2 + r, BOX_H / 2 - r)]
    return m3d.Manifold.batch_hull(corners)


def bezel(light: bool) -> tuple[trimesh.Trimesh, list]:
    """The engraved box about the pivot (z = 0), and the blackened recesses of its front face."""
    mesh = seats.manifold_to_trimesh(_rounded_box())
    mesh = relief.laid(mesh, Flat(BOX_H / 2), top_motif())
    mesh = seats.manifold_to_trimesh(seats.trimesh_to_manifold(mesh) - _dishes())
    quarter = trimesh.transformations.rotation_matrix(-np.pi / 2, (1, 0, 0))     # front face (-Y) turned up
    mesh.apply_transform(quarter)
    motif = front_motif()
    mesh = relief.laid(mesh, Flat(BOX_W / 2), motif)
    dark = [relief.recess(Flat(BOX_W / 2), motif, name, share=0.85) for name in ('frame', 'crocodile')]
    mesh.apply_transform(np.linalg.inv(quarter))
    for m in dark:
        m.apply_transform(np.linalg.inv(quarter))

    solid = seats.trimesh_to_manifold(mesh)
    if light:
        wall = 1.3                       # 0.45 mm of engraving and 0.85 mm of gold behind it
        hollow = _box(BOX_X[0] + wall, BOX_X[1] - wall, BOX_W / 2 - wall, -BOX_H, BOX_H / 2 - wall)
        for x0, x1 in ((BOX_X[0], BOX_X[0] + PIN_DEPTH_MM + 0.9), (BOX_X[1] - PIN_DEPTH_MM - 0.9, BOX_X[1])):
            hollow -= _cylinder_x(x0, x1, 0, PIN_BORE_MM + 2.0) + _box(x0, x1, 0.9, -BOX_H / 2, 0)
        solid -= hollow
    for x0 in (BOX_X[0] - 0.1, BOX_X[1] - PIN_DEPTH_MM):
        solid -= _cylinder_x(x0, x0 + PIN_DEPTH_MM + 0.1, 0, PIN_BORE_MM)
    return seats.manifold_to_trimesh(solid), dark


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
    heavy = np.where(wrapped & (turns < 2 * WIRE_PITCH_MM), 0.15, 0.0)
    return np.where(wrapped, r + ridge + heavy, r - 0.22)     # the foot lies a little under the last turn


def _crease(path, arc) -> np.ndarray:
    """Depth (n,) of the foot's lengthwise groove, fading out under the wrappings."""
    left, right = _wrap_ends(path)
    return CREASE_MM * np.clip(np.minimum(arc - arc[left], arc[right] - arc) / 2.0, 0, 1)


def _tube(path, radius, around: int = 120, crease=None) -> m3d.Manifold:
    tangent = np.gradient(path, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    across = np.array([0.0, 1.0, 0.0])                 # the middle line lies in the XZ plane
    other = np.cross(tangent, across)
    a = np.linspace(0, 2 * np.pi, around, endpoint=False)
    skin = np.repeat(radius[:, None], around, axis=1)
    if crease is not None:                             # on the viewer's side, towards the finger hole
        off = np.angle(np.exp(1j * (a - np.radians(CREASE_AT_DEG))))
        skin = skin - crease[:, None] * np.exp(-(off / 0.22) ** 2)[None, :]
    rings = path[:, None] + skin[:, :, None] * (np.cos(a)[None, :, None] * other[:, None]
                                                + np.sin(a)[None, :, None] * across)
    return loft(rings)


def _knob(points_px, pin_side: float) -> m3d.Manifold:
    """A knob end: a domed capsule, faced flat towards the bezel."""
    balls = [m3d.Manifold.sphere(d / 2 / PX_PER_MM, 128).translate((xz(x, y)[0], 0, xz(x, y)[1])) for x, y, d in points_px]
    knob = m3d.Manifold.batch_boolean([m3d.Manifold.batch_hull([a, b]) for a, b in zip(balls, balls[1:])],
                                      m3d.OpType.Add)
    face = BOX_X[0] - 0.35 if pin_side < 0 else BOX_X[1] + 0.35      # 0.35 mm of play beside the bezel
    keep = (-40, face) if pin_side < 0 else (face, 40)
    return knob ^ _box(*keep, 20, -40, 40)


def shank(light: bool) -> trimesh.Trimesh:
    path, outer_d, arc = _shank_path()
    radius = _radius(path, outer_d, arc)
    metal = _tube(path, radius, crease=_crease(path, arc)) + _knob(KNOB_PX, -1) + _knob(KNOB_RIGHT_PX, 1)
    if light:
        wall = 1.1
        ends = int(3.0 / 0.062)
        inner = _tube(path[ends:-ends], (radius - wall - 0.15)[ends:-ends], around=144)
        metal -= inner
        left, right = _wrap_ends(path)
        for i in (int(left + (right - left) * f) for f in (0.12, 0.88)):    # drain holes in the foot, from the finger side
            inward = -path[i]
            inward /= np.linalg.norm(inward)
            hole = m3d.Manifold.cylinder(radius[i] + 0.3, 0.8, 0.8, 96)
            turn = trimesh.geometry.align_vectors((0, 0, 1), inward)
            metal -= seats.trimesh_to_manifold(seats.manifold_to_trimesh(hole).apply_transform(turn)
                                               .apply_translation(path[i]))
    # the bezel turns: nothing of the shank stands inside its swing
    swing = float(np.hypot(BOX_W, BOX_H)) / 2 + 0.35
    metal -= _cylinder_x(BOX_X[0] - 0.35, BOX_X[1] + 0.35, PIVOT_Z, 2 * swing)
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
    for m in dark:
        m.apply_translation((0, 0, PIVOT_Z))
    body = shank(light)
    castings = sorted([head, body], key=lambda m: tuple(m.bounds.mean(0).round(3)))
    metal = trimesh.util.concatenate(castings)
    poses = tuple(_about_pivot(TURN_DEG) if m is head else np.eye(4) for m in castings)
    order = Order('ring', karat='18k', colour='yellow', inner_diameter_mm=BORE_MM, bodies=2, design='rehearsal_r1')
    return Piece(metal=metal, stones=[], order=order, camera=_camera(), photo_stones=[], findings=pins(),
                 plated=tuple(('oxidised', m) for m in [trimesh.util.concatenate(dark)]), poses=poses,
                 remarks=('Two castings: shank and bezel. Join with two 1.2 mm 18k pins: through each knob into the bezel, '
                          'soldered in the knob only, filed flush. The bezel must turn freely.',
                          'The crocodile is blackened after casting; the rest is bright.'))
