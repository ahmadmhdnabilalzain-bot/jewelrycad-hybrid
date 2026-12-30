"""Gold kada (bracelet), Metropolitan Museum of Art 446732 (15.95.33), India, 19th century: two chased animal heads that meet
at a pin clasp on a hollow hoop of pierced lozenges, hinged at the lower left.

    python agent/pieces/met446732/build.py view1.jpg out/          # from the repository's root, engine environment

The photo is the museum's view 1 (2221 x 2141). View 2 (3264 x 2448), the heads from the front, gave the folds of their faces
through the camera `view_2`, and view 3 the lines of the roundels: their pixels are written below, the files are not needed.
Every fold, lobe and bead of a head is a body of its own (`ROLLS`), laid on a sunk ground and joined; the tools' marks follow. Frame: mm, the hoop lies in XY as view 1 shows it, +Z to
the viewer. Two versions are written, standard/ and lightweight/: `build(photo)` is the piece that was judged, `build(photo, light=True)`
the same with thinner hidden walls (`Walls`). Allow for each 2 minutes and 4.5 GB for the build, 10 more minutes and 6.7 GB for
the sign-off.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline, PchipInterpolator, make_smoothing_spline
from scipy.ndimage import gaussian_filter, gaussian_filter1d, shift, zoom
from scipy.spatial import cKDTree
from shapely.affinity import rotate, scale, translate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import joints as J
import repair
import symmetry
from bench import checklist, clay, even_skin, look, versions
from bench.camera import Camera, facing
from bench.live import Part, kept
from bench.piece import Piece, own_photo
from cad.bracelets import model

# ---------------------------------------------------------------- view 1: scale and places

SIZE_1 = (2221, 2141)
PX_PER_MM = 25.01                      # the hoop is 7 cm wide in the museum's record and 1751 px in the view
MIDDLE_1 = (1110.5, 1070.9)            # the frame's origin
LENS_MM = 320.0


def view_1() -> Camera:
    return facing(SIZE_1, 1 / PX_PER_MM, MIDDLE_1, dist=LENS_MM)


def on_plane(px) -> np.ndarray:
    """View 1 pixels to mm in the hoop's middle plane."""
    p = np.asarray(px, float)
    return np.stack([(p[..., 0] - MIDDLE_1[0]) / PX_PER_MM, (MIDDLE_1[1] - p[..., 1]) / PX_PER_MM], -1)


def zoom_1(xy) -> np.ndarray:
    """Pixels read on the enlargement of the heads (box 450, 180, factor 1.626) to view 1 pixels."""
    return np.array([450, 180]) + np.asarray(xy, float) / 1.626


# ---------------------------------------------------------------- the hoop's middle line

TUBE_R = 3.85                          # mm, outside
# middle between the hoop's inner and outer edge in view 1, (degrees, px from the middle at 1960 px width)
HOOP = [(210, 684), (220, 678), (230, 668), (240, 657), (250, 647), (260, 641), (270, 640), (280, 641), (290, 645),
        (300, 650), (310, 657), (320, 667), (330, 678), (340, 685), (350, 688), (360, 687), (370, 684), (380, 675),
        (390, 657)]
HOOP_LEFT = [(200, 687), (190, 688), (180, 687), (170, 685), (160, 680), (150, 668)]
COLLAR_LEFT, COLLAR_RIGHT = zoom_1([(160, 660)])[0], np.array([1596, 540])     # middles of the two collars, px


@lru_cache(maxsize=1)
def hoop() -> CubicSpline:
    """Middle line from the left collar down and round to the right one, by length in mm."""
    polar = np.array(HOOP_LEFT[::-1] + HOOP, float)
    a = np.radians(polar[:, 0])
    p = np.stack([np.cos(a), np.sin(a)], 1) * (polar[:, 1] / 1960 * SIZE_1[0] / PX_PER_MM)[:, None]
    p = np.vstack([on_plane(COLLAR_LEFT), p, on_plane(COLLAR_RIGHT)])
    s = np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1)))
    even = np.linspace(0, s[-1], 60)
    q = np.stack([make_smoothing_spline(s, p[:, k], lam=30.0)(even) for k in range(2)], 1)
    s = np.append(0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1)))
    return CubicSpline(s, q)


def hoop_place(s, phi, r) -> np.ndarray:
    """On the hoop: s mm along it, phi round the tube (0 = away from the wrist, +90 degrees = +Z), r mm from its middle."""
    line = hoop()
    s, phi, r = np.broadcast_arrays(*(np.asarray(v, float) for v in (s, phi, r)))
    c, t = line(s), line(s, 1)
    t /= np.linalg.norm(t, axis=-1, keepdims=True)
    out = np.stack([t[..., 1], -t[..., 0]], -1) * (r * np.cos(phi))[..., None]
    return np.concatenate([c + out, (r * np.sin(phi))[..., None]], -1)


# ---------------------------------------------------------------- the left head: its rough form

# the head's outline in view 1, read on the enlargement: brow side from the collar to the lip, jaw side the same way
BROW = [(-150, 720), (30, 500), (45, 440), (75, 400), (110, 350), (240, 262), (400, 158), (480, 125), (560, 112), (630, 135), (690, 185), (720, 205),
        (760, 165), (820, 143), (870, 175), (905, 212), (945, 218), (995, 232)]
JAW = [(120, 1040), (290, 825), (390, 772), (500, 740), (650, 692), (740, 668), (800, 664), (850, 650), (890, 615), (915, 570),
       (960, 500), (978, 430), (990, 330), (995, 232)]
AXIS = [(160, 660), (300, 550), (500, 440), (700, 400), (860, 395), (958, 392)]       # the head's own middle line
# half width across the wrist, mm, at these shares of the axis
WIDE = [(0, 4.3), (.12, 4.45), (.35, 5.1), (.6, 5.1), (.75, 4.5), (.88, 3.9), (.95, 3.45), (1, 2.8)]
RIGHT_LARGER = (1.09, 1.03)            # the right head against the left one in view 1, along its axis and across it
SQUARE = 2.25                          # superellipse exponent of the head's section


def _plane(points) -> np.ndarray:
    return on_plane(zoom_1(points))


def head_axis(n: int) -> tuple[np.ndarray, np.ndarray]:
    p = _plane(AXIS)
    s = np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1)))
    line, at = CubicSpline(s, p), np.linspace(0, s[-1], n)
    t = line(at, 1)
    return line(at), t / np.linalg.norm(t, axis=1, keepdims=True)


def _reach(origin: np.ndarray, way: np.ndarray, outline: np.ndarray) -> float:
    """How far from `origin` the outline is met in direction `way`."""
    hit = LineString([origin, origin + 14 * way]).intersection(LineString(outline))
    if hit.is_empty:
        raise ValueError(f'the head\'s outline is not met from {origin.round(1).tolist()} towards {way.round(2).tolist()}')
    return hit.distance(LineString([origin, origin + 1e-6 * way]))


def rough_head(n: int = 160, m: int = 180) -> trimesh.Trimesh:
    """The left head without its chasing: the outline of view 1 in the hoop's plane, `WIDE` across it."""
    c, t = head_axis(n)
    out = np.stack([-t[:, 1], t[:, 0]], 1)
    brow, jaw = _plane(BROW), _plane(JAW)
    up = np.array([_reach(o, w, brow) for o, w in zip(c, out)])
    down = np.array([_reach(o, -w, jaw) for o, w in zip(c, out)])
    share = np.linspace(0, 1, n)
    wide = PchipInterpolator(*np.array(WIDE).T)(share)
    phi = np.linspace(0, 2 * np.pi, m, endpoint=False)
    a, b = np.cos(phi), np.sin(phi)
    half = np.where(a[None] > 0, up[:, None], down[:, None])
    r = (np.abs(a[None] / half) ** SQUARE + np.abs(b[None] / wide[:, None]) ** SQUARE) ** (-1 / SQUARE)
    rings = np.concatenate([c[:, None] + out[:, None] * (r * a)[..., None], (r * b)[..., None]], -1)
    v = np.vstack([rings.reshape(-1, 3), np.append(c[0], 0), np.append(c[-1], 0)])
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij')
    k = (j + 1) % m
    f = [np.stack(q, -1).reshape(-1, 3) for q in ((i * m + j, (i + 1) * m + j, i * m + k), (i * m + k, (i + 1) * m + j, (i + 1) * m + k))]
    j = np.arange(m)
    k = (j + 1) % m
    f += [np.stack([j * 0 + n * m, j, k], 1), np.stack([j * 0 + n * m + 1, (n - 1) * m + k, (n - 1) * m + j], 1)]
    mesh = trimesh.Trimesh(v, np.vstack(f), process=False)
    if mesh.volume < 0:
        mesh.invert()
    return mesh


def right_of(points: np.ndarray) -> np.ndarray:
    """The left head's places on the right head: mirrored, and turned, moved and enlarged as view 1 shows it."""
    a0, a1 = on_plane(COLLAR_LEFT), on_plane([1031, 420])
    b0, b1 = on_plane(COLLAR_RIGHT), on_plane([1045, 420])
    way = complex(*((a1 - a0) * [-1, 1]))
    aim = complex(*(b1 - b0))
    p = np.array(points, float)
    own = (-(p[:, 0] - a0[0]) + 1j * (p[:, 1] - a0[1])) * way.conjugate() / abs(way)        # along the mirrored axis, across it
    q = (own.real * RIGHT_LARGER[0] + 1j * own.imag * RIGHT_LARGER[1]) * aim / abs(aim)
    return np.stack([q.real + b0[0], q.imag + b0[1], p[:, 2] * RIGHT_LARGER[1]], 1)


def mirrored(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    return trimesh.Trimesh(right_of(mesh.vertices), mesh.faces[:, ::-1], process=False)


# ---------------------------------------------------------------- the left head: chased on the clay

STEP = 0.06                            # mm, the clay's grid
HAMMER = .016                          # mm
ACROSS = symmetry.Plane((0.0, 0.0, 1.0), 0.0, 1.0, 0.0, 0.0)          # the heads are the same on both sides of the hoop's plane
MASK_Z = -.8                           # mm, the middle of the face as view 2 shows it: the maker's, a little off the hoop's plane
HEAD_MM = 21.3                         # the head's length along its axis

# the museum's view 2, the heads from the front: fitted to the outline of the whole bracelet and the clasp's tube. The camera
# looks at the place `AT_2` of the piece, so that its middle is the photo's middle
AT_2 = np.array([-4.898, -2.933, -6.414])


def view_2() -> Camera:
    rot = np.array([[.99499, .09988, -.00537], [.03024, -.35161, -.93566], [-.09534, .9308, -.35287]])
    return Camera(rot, 100.488, 2802.12, 1632.0, 1224.0, 3264, 2448)


# lines are read on two enlargements: 'side' is view 1's box 450, 180, three times; 'front' is view 2's box 960, 1520, 2.25 times
PLACES = {'side': (view_1, (450, 180), 3.0, np.zeros(3)), 'front': (view_2, (960, 1520), 2.25, AT_2)}


@dataclass(frozen=True)
class Roll:
    """One plump fold, lobe or bead, modelled by itself: an oval bar laid on the head along a line."""
    on: str                            # 'side' or 'front'
    line: list                         # px on that enlargement, the bar's middle
    half: list                         # mm, half its width along the line
    high: float                        # mm, how far it stands over the ground, as a share of its half width at most `HIGH`
    lift: float = 0.0                  # mm that its top stands over the head's outline of view 1
    middle: bool = False               # lies on the middle of the face: moved there, no twin
    under: bool = False                # runs on across the wrist side to its twin
    cut: bool = False                  # taken away, not laid on


@dataclass(frozen=True)
class Mark:
    """One stroke of the chasing tool over the folds."""
    on: str                            # 'side', 'front', 'brow', or 'ring' (one share: once round the head)
    line: list
    width: object                      # mm, one number or several along the line
    height: object                     # mm, raised; negative is cut
    profile: str = 'round'
    sharp: float = 1.0
    taper: float = 0.0
    both: bool = True                  # also on the other half of the face
    closed: bool = False


def spot(on: str, place, size: float, height: float, sharp: float = .5, both: bool = True) -> Mark:
    """A bead of `size` mm."""
    a = np.asarray(place, float)
    tiny = np.array([.003, 0]) if on == 'brow' else np.array([5.0, 0])
    return Mark(on, [tuple(a - tiny), tuple(a + tiny)], size, height, sharp=sharp, both=both)


GROUND = .85                          # mm the plain ground lies under the head's outline; the folds stand on it
SEAM = .07                             # mm, how soft two folds meet: a crisp valley that still casts

ROLLS = [
    # the collar's two rings
    Roll('ring', [.034], [.82], .7, .06), Roll('ring', [.092], [.70], .65, .01),
    # the crown's dome between the lobes, the bulb of the nose
    Roll('front', [(615, 872), (720, 880), (900, 890), (1040, 893), (1110, 895)], [1.35, 2.35, 2.75, 2.5, 2.1], 2.0, .28, middle=True),
    Roll('front', [(1480, 864), (1600, 868), (1720, 870)], [1.2, 1.9, 1.9], 1.3, .05, middle=True),
    # the long lobe with its horn-like tail, and the rim along it that ends in a curled bead
    Roll('front', [(322, 252), (300, 325), (335, 425), (450, 485), (610, 500), (760, 472), (900, 470), (1015, 492), (1105, 545)],
         [.5, .8, 1.2, 1.65, 1.9, 2.3, 2.75, 3.0, 2.75], 1.7, .08),
    Roll('front', [(290, 420), (380, 520), (470, 590), (512, 660), (535, 730)], [.3, .4, .45, .42, .4], .9, 0),
    Roll('front', [(575, 715), (590, 735)], [.75, .75], 1.1, .05),
    Roll('front', [(1285, 540), (1290, 595)], [.55, .5], .8, -.15),
    # nostrils and the wings of the nose
    Roll('front', [(1572, 550), (1588, 640), (1640, 760)], [1.05, 1.1, 1.3], 1.3, .12),
    # the folds of the cheek: from under the jaw up in an S to the muzzle
    Roll('side', [(1415, 590), (1335, 680), (1245, 745), (1140, 782), (1030, 805), (900, 855), (800, 945), (755, 1060), (760, 1180)],
         [1.25, 1.55, 1.5, 1.3, 1.15, 1.15, 1.35, 1.55, 1.75], 1.35, .1, under=True),
    Roll('side', [(1240, 852), (1120, 900), (1030, 970), (970, 1080), (965, 1190)], [.35, .65, .95, 1.3, 1.5], 1.25, .05, under=True),
    Roll('side', [(1690, 470), (1645, 600), (1560, 735), (1450, 845), (1310, 940), (1200, 1015), (1145, 1100), (1145, 1175)],
         [.7, .9, 1.0, .9, .85, .9, 1.15, 1.45], 1.25, .05, under=True),
    Roll('front', [(1690, 520), (1760, 620), (1800, 760), (1805, 880)], [.85, 1.0, 1.1, 1.1], 1.0, -.05),
    # the plump lip, the open corner of the mouth in it, the ball in the corner
    Roll('side', [(1660, 880), (1590, 985), (1470, 1060), (1340, 1110)], [1.0, 1.45, 1.6, 1.4], 1.35, .1),
    Roll('side', [(1355, 1090), (1420, 1075), (1500, 1050)], [.84, 1.15, .86], 1.35, 1.12, cut=True),
    Roll('side', [(1462, 1112), (1490, 1104)], [.72, .72], 1.0, -.02),
    # the cheek's cell with its spiral, the bead in the lobe's hook, the leaf and the belly below
    Roll('side', [(585, 1010), (600, 920), (690, 840), (820, 785)], [1.3, 1.55, 1.0, .4], 1.2, .05),
    Roll('side', [(388, 915), (388, 945)], [.78, .78], 1.1, .1),
    Roll('side', [(330, 1095), (420, 1130), (530, 1165), (640, 1190)], [.7, .85, .85, .6], 1.0, 0),
    Roll('side', [(410, 1225), (480, 1250), (570, 1275), (650, 1290)], [1.0, 1.1, 1.1, 1.0], 1.0, -.05),
]


def swirl(centre, start_px: float, end_px: float, turns: float, first: float, squash: float = 1.0) -> list:
    """A spiral on an enlargement, px, from `first` degrees (clockwise from the right)."""
    q = np.linspace(0, 1, 14)
    a, r = np.radians(first) + 2 * np.pi * turns * q, start_px + (end_px - start_px) * q
    return [(centre[0] + u * np.cos(v), centre[1] + squash * u * np.sin(v)) for u, v in zip(r, a)]


SMALL = [
    # the lobe stands off the dome
    Mark('front', [(590, 640), (700, 618), (850, 662), (1000, 722), (1120, 752), (1230, 738), (1305, 695)], .42, -.36, 'v', taper=.8),
    # the spiral of the cheek and its bead
    Mark('side', swirl((632, 918), 56, 84, .95, 100), .36, -.3, 'v', taper=.5), spot('side', (632, 918), .95, .2, .8),
    # the two cuts that split the lobe's end into leaves
    Mark('front', [(1035, 470), (1085, 530), (1140, 566), (1185, 584), (1192, 592), (1182, 602), (1140, 652), (1100, 685),
                   (1030, 722)], .30, -.24, 'v', taper=1.0),
    # the dents beside the ridge of the nose, the bead's ring, the nostril's curl
    *[Mark('front', q, [.5, .85, .5], [-.12, -.3, -.12], sharp=.4, taper=.5, both=False)
      for q in ([(1500, 780), (1570, 795), (1640, 790)], [(1520, 925), (1590, 940), (1650, 925)])],
    Mark('front', [(1240, 640), (1228, 560), (1250, 490), (1290, 470), (1330, 510), (1340, 580), (1322, 650)], .34, -.24, 'v', taper=.5),
    Mark('front', [(1590, 575), (1590, 625), (1622, 668), (1672, 672), (1702, 630), (1692, 560), (1650, 500)], .36, -.3, 'v', taper=.5),
]
EYE = (1300, 896)                      # the small ringed eye in the middle of the brow, on 'front'
FRILL = (468, 860)                     # the bead in the middle of the frill
# the upper half of the frill's scalloped edge, from beside the bead round to the middle
FRILL_EDGE = [(500, 640), (450, 575), (380, 555), (318, 590), (300, 652), (264, 676), (238, 720), (236, 790), (252, 862)]


def _seat(form: clay.Clay, place) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A place of 'front' moved to the middle of the face: where it is, the way to the muzzle, the way out of the skin."""
    line = _place(form, Mark('front', [(place[0] - 4, place[1]), (place[0] + 4, place[1])], 1, 1))
    at = _brow(form, line.points[len(line.points) // 2][None])[0]
    n = clay._unit(even_normal(form, at))
    t = np.cross([0, 0, 1.0], n)
    t = clay._unit(t if t @ _axis_at(np.array([.5]))[1][0] > 0 else -t)
    return at, t, clay._unit(np.cross(t, np.cross(n, t)))


def even_normal(form: clay.Clay, at: np.ndarray, r: float = .7) -> np.ndarray:
    """The skin's way out round a place, evened over `r` mm."""
    q = np.random.default_rng(0).standard_normal((200, 3)) * r / 2
    return form.normal(at + q).mean(0)


def raised(form: clay.Clay, at, t, n, reach: float, height) -> clay.Clay:
    """The skin round a place moved out by `height(mm to the muzzle, mm across)`."""
    where, p = clay._near_surface(form, np.stack([at - reach, at + reach]), 1.6)
    off = p - at
    x, y = (off * t).sum(1), (off * np.cross(n, t)).sum(1)
    h = height(x, y) * np.clip((1.6 - np.abs(form.field[where])) / .8, 0, 1) * ((off * n).sum(1) > -3.0)
    return clay._moved(form, where, form.field[where] - h.astype(np.float32))


def ease(v):
    v = np.clip(v, 0, 1)
    return v * v * (3 - 2 * v)


def plate(form: clay.Clay, plain: clay.Clay) -> clay.Clay:
    """The frill's scalloped fan on the plain ground: a plump edge, a hollow round its bead."""
    from matplotlib.path import Path as Outline
    at, t, n = _seat(plain, FRILL)
    _, corner, times, move = PLACES['front']
    seen = np.array(corner) + np.array(FRILL_EDGE, float) / times
    edge = clay.trace_line(replace(plain, lo=plain.lo - move), view_2(), seen).points + move
    x, y = (edge - at) @ t, (edge - at) @ np.cross(n, t)
    y = y - y[-1]                                                             # the last place lies on the middle
    ring = np.vstack([np.stack([x, y], 1), np.stack([x, -y], 1)[-2::-1]])
    tree, outline = cKDTree(np.array(LineString(ring).segmentize(.03).coords)), Outline(ring)

    def height(u, v):
        q = np.stack([u, v], 1)
        deep = np.where(outline.contains_points(q), 1, -1) * tree.query(q)[0]
        return -.35 * np.exp(-((deep + .16) / .17) ** 2) + ease(deep / .8 + .15) * (1.15 - .6 * np.exp(-(np.hypot(u, v) / 1.6) ** 4))
    return raised(form, at, t, n, 6.0, height)


def frill(form: clay.Clay, plain: clay.Clay) -> clay.Clay:
    """The fan's fine rays and its bead."""
    at, t, n = _seat(plain, FRILL)
    rng = np.random.default_rng(7)
    for a in np.linspace(105, 255, 13) + rng.uniform(-1.5, 1.5, 13):
        w = np.radians(a)
        way = t * np.cos(w) + np.cross(n, t) * np.sin(w)
        form = _strike(form, at + np.outer(np.linspace(1.35, rng.uniform(2.3, 3.0), 12), way), n, .26, .16, 'round')
    return raised(form, at, t, n, 2.0, lambda u, v: .75 * np.sqrt(np.clip(1 - (u / .66) ** 2 - (v / .9) ** 2, 0, 1)))


def _strike(form: clay.Clay, points: np.ndarray, n: np.ndarray, width: float, depth: float, tool: str = 'v') -> clay.Clay:
    """A graver's cut along places near the skin."""
    start = points + 2.2 * n
    line = _line(form, _met(form, start, np.broadcast_to(-n, start.shape)))
    return clay.carve(form, line, max(width, 3 * form.step), depth, tool, .8, (.5 if tool == 'v' else .2) * _length(line.points)[-1], leave=.1)


def eye(form: clay.Clay, plain: clay.Clay) -> clay.Clay:
    """A small crisp disc in a sunk ring, with its pupil."""
    at, _, n = _seat(plain, EYE)
    r0, r1, top, floor = .98, 1.24, -.2, -.85                                # mm: the disc, its ring, both against the outline
    where, p = clay._near_surface(form, np.stack([at - 3, at + 3]), 2.0)
    off = p - at
    up, across = (off * n).sum(1), np.linalg.norm(np.cross(off, n), axis=1)
    old = form.field[where]
    crown = top - .14 * across ** 2 - .26 * ease((.40 - across) / .14)
    disc = np.maximum(across - r0, up - crown)
    room = np.maximum(across - r1, floor - up)                                # what is cut free round and over it
    new = np.minimum(np.maximum(old, -room), np.where(up > -1.6, disc, old))
    return clay._moved(form, where, new.astype(np.float32))


def punches(form: clay.Clay, plain: clay.Clay) -> clay.Clay:
    """The dome's scales: rows of small punch marks, struck by hand, none quite like the next."""
    rng = np.random.default_rng(33)
    c, t, n = _seat(plain, (900, 890))
    side = np.cross(n, t)
    for row, u in enumerate(np.arange(-3.7, 3.2, .66)):
        wide = np.interp(u, [-3.6, -2.4, 0, 2.6, 4.4], [1.2, 2.0, 2.5, 2.1, 1.0])
        for v in np.arange(-3.3, 3.4, .66) + (.33 if row % 2 else 0):
            du, dv = rng.normal(0, .07, 2)
            if abs(v) > wide or rng.random() < .14:
                continue
            a, b_ = rng.uniform(.22, .34), rng.uniform(.16, .24)               # an arc open to the back, or a three-cornered pit
            mid = c + (u + du) * t + (v + dv) * side
            if rng.random() < .55:
                form = _strike(form, mid + np.outer([-.6 * a, 0], t) + np.outer([-b_, b_], side), n, .36, .15)
            else:
                w = np.linspace(-1, 1, 9)
                form = _strike(form, mid + np.outer(-.7 * a * w ** 2, t) + np.outer(1.35 * b_ * w, side), n, .24, .11)
    return form


def _axis_at(share) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The head's axis at a share of its length: place, direction to the muzzle, direction away from the wrist (each with z = 0)."""
    c, t = head_axis(400)
    at = np.linspace(0, 1, 400)
    c, t = (np.stack([np.interp(share, at, v[:, k]) for k in range(2)] + [np.zeros_like(share)], -1) for v in (c, t))
    return c, t, np.stack([-t[..., 1], t[..., 0], t[..., 2]], -1)


def _met(form: clay.Clay, start: np.ndarray, way: np.ndarray) -> np.ndarray:
    """Where rays from outside first meet the clay."""
    t = np.arange(0, 14, .04)
    d = form.distance(start[:, None] + t[None, :, None] * way[:, None])
    hit = (d < 0).argmax(1)
    if (hit == 0).any():
        raise ValueError(f'{int((hit == 0).sum())} places of a brow line miss the head, first {start[hit == 0][0].round(1).tolist()}')
    i = np.arange(len(hit))
    back = d[i, hit] / (d[i, hit - 1] - d[i, hit])
    return start + (t[hit] + back * .04)[:, None] * way


def _line(form: clay.Clay, points: np.ndarray, closed: bool = False) -> clay.Line:
    """Dense places on the skin as an even clay line."""
    s = np.append(0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1)))
    even = np.linspace(0, s[-1], max(int(s[-1] / (.5 * form.step)), 8))
    p = np.stack([np.interp(even, s, points[:, k]) for k in range(3)], 1)
    return clay.Line(p, clay._unit(gaussian_filter1d(form.normal(p), 3, axis=0, mode='nearest')), closed)


def _smooth_through(points, n: int, closed: bool) -> np.ndarray:
    p = np.asarray(points, float)
    if closed:
        p = np.vstack([p, p[:1]])
    s = np.append(0, np.cumsum(np.linalg.norm(np.diff(p * [HEAD_MM, 1], axis=0), axis=1)))
    if len(p) < 3:
        return np.stack([np.interp(np.linspace(0, s[-1], n), s, p[:, k]) for k in range(2)], 1)
    return CubicSpline(s, p, bc_type='periodic' if closed else 'not-a-knot')(np.linspace(0, s[-1], n))


def _place(form: clay.Clay, one) -> clay.Line:
    """Where a crease or a stroke lies on the clay."""
    if one.on in PLACES:
        camera, corner, times, at = PLACES[one.on]
        line = clay.trace_line(replace(form, lo=form.lo - at), camera(), np.array(corner) + np.array(one.line, float) / times)
        return clay.Line(line.points + at, line.normals, line.closed)
    if one.on == 'ring':
        a = np.linspace(0, 2 * np.pi, 400)
        c, _, out = _axis_at(np.full(400, one.line[0]))
        way = out * np.cos(a)[:, None] + np.sin(a)[:, None] * [0, 0, 1]
        return _line(form, _met(form, c + 11 * way, -way), True)
    q = _smooth_through(one.line, 80, getattr(one, 'closed', False))
    c, _, out = _axis_at(q[:, 0])
    return _line(form, _met(form, c + 11 * out + q[:, 1:] * [0, 0, 1], -out), getattr(one, 'closed', False))


def _on_skin(form: clay.Clay, line: clay.Line, z: float) -> clay.Line:
    """The line's twin on the other half of the face, `z` the face's middle, back on the skin."""
    p = line.points * [1, 1, -1] + [0, 0, 2 * z]
    for _ in range(3):
        p = p - form.distance(p)[:, None] * form.normal(p)
    return _line(form, p, line.closed)


def _bar(field: np.ndarray, form: clay.Clay, line: clay.Line, roll: Roll, half: np.ndarray) -> None:
    """Joins one roll to the field, in place."""
    n = clay._unit(gaussian_filter1d(line.normals, .6 / (.5 * form.step), axis=0, mode='nearest'))
    high = np.minimum(roll.high, 1.25 * half)
    run = _length(line.points)
    high = np.interp(run, run, gaussian_filter1d(high, 10, mode='nearest'))
    middle = line.points + (roll.lift - high)[:, None] * n
    if roll.cut:                                                              # a hollow has one clean edge
        n = clay._unit(np.broadcast_to(n.mean(0), n.shape))
        bent = gaussian_filter1d(middle, .3 * len(middle), axis=0, mode='nearest')
        middle = .3 * bent + .7 * np.linspace(middle[0], middle[-1], len(middle))
    room = half.max() + 1.0
    lo = np.maximum(((middle.min(0) - room - form.lo) / form.step).astype(int), 0)
    hi = np.minimum(((middle.max(0) + room - form.lo) / form.step).astype(int) + 1, field.shape)
    part = field[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    tree, way = cKDTree(middle), clay._unit(np.gradient(middle, axis=0))
    for k in range(0, len(part), 12):
        layer = part[k:k + 12]
        at = np.nonzero(layer > -1.5)
        p = form.lo + (np.stack(at, -1) + lo + [k, 0, 0]) * form.step
        near, i = tree.query(p, distance_upper_bound=room + 1.5, workers=-1)
        ok = np.isfinite(near)
        at, p, i = tuple(v[ok] for v in at), p[ok], i[ok]
        off = p - middle[i]
        up = (off * n[i]).sum(1)
        on = (off * way[i]).sum(1)
        side = np.sqrt(np.maximum((off ** 2).sum(1) - up ** 2 - on ** 2, 0))
        a, h = half[i], high[i]
        q = np.sqrt((side / a) ** 2 + (on / a) ** 2 + (up / h) ** 2)
        slope = np.sqrt((side / a ** 2) ** 2 + (on / a ** 2) ** 2 + (up / h ** 2) ** 2) / np.maximum(q, 1e-6)
        d = np.where(q > .3, (q - 1) / np.maximum(slope, 1e-6), -.7 * np.minimum(a, h)).astype(np.float32)
        old = layer[at]
        mix = np.maximum(SEAM - np.abs(old - d), 0) / SEAM                    # the smooth union of two bodies
        layer[at] = np.minimum(old, d) - mix ** 2 * SEAM / 4 if not roll.cut else np.maximum(old, -d)


def _length(points: np.ndarray) -> np.ndarray:
    return np.append(0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1)))


def ground(form: clay.Clay) -> clay.Clay:
    """The head without its folds: sunk under its outline all round, but still as long."""
    _, t = head_axis(200)
    field = form.field + np.float32(GROUND)
    for way, past in ((t[-1], .45), (-t[0], -.15)):                           # the muzzles are cut apart later
        out = np.append(way * (GROUND + past) / form.step, 0)
        field = np.minimum(field, shift(form.field, out, order=1, mode='nearest') + np.float32(GROUND))
    return replace(form, field=field)


def modelled(form: clay.Clay, rolls: list[Roll]) -> clay.Clay:
    """The plain ground with every roll laid on it and joined."""
    field = plate(ground(form), form).field
    for one in rolls:
        line = _place(form, one)
        share = _length(line.points) / _length(line.points)[-1]
        half = np.interp(share, _clicked(one), one.half)
        if one.middle:
            line = _line(form, _brow(form, line.points))
            half = np.interp(np.linspace(0, 1, len(line.points)), share, half)
        if one.under:
            line = _across_wrist(form, line)
            run = _length(line.points) / _length(line.points)[-1]
            here = share[-1] * _length(_place(form, one).points)[-1] / _length(line.points)[-1]
            half = np.interp(np.minimum(run, 1 - run), share * here, half)
        _bar(field, form, line, one, half)
        if not (one.middle or one.under or one.on == 'ring'):
            twin = _on_skin(form, line, MASK_Z if one.on == 'front' else 0.0)
            _bar(field, form, twin, one, np.interp(np.linspace(0, 1, len(twin.points)), share, half))
    return replace(form, field=field)


def _clicked(one: Roll) -> np.ndarray:
    if one.on == 'ring':
        return np.linspace(0, 1, len(one.half))
    s = _length(np.array(one.line, float))
    return s / s[-1]


def _brow(form: clay.Clay, points: np.ndarray) -> np.ndarray:
    """Places moved along the skin to the middle of the face."""
    p = points.copy()
    p[:, 2] = MASK_Z
    c, t = head_axis(400)
    share = np.linspace(0, 1, 400)[np.abs(((p[:, None, :2] - c) * t).sum(-1)).argmin(1)]
    c, _, out = _axis_at(share)
    return _met(form, c + 11 * out + [0, 0, MASK_Z], -out)


def _across_wrist(form: clay.Clay, line: clay.Line) -> clay.Line:
    """A side line led on over the wrist side to the hoop's plane and up the far side."""
    end = line.points[-1]
    c, t = head_axis(400)
    share = np.linspace(0, 1, 400)[np.abs(((end[:2] - c) * t).sum(1)).argmin()]
    z = np.linspace(end[2], 0, 40)[1:]
    c, _, out = _axis_at(np.full(39, share))
    half = np.vstack([line.points, _met(form, c - 11 * out + z[:, None] * [0, 0, 1], out)])
    whole = np.vstack([half, half[-2::-1] * [1, 1, -1]])
    s = np.append(0, np.cumsum(np.linalg.norm(np.diff(whole, axis=0), axis=1)))
    even = np.linspace(0, s[-1], len(whole))
    return _line(form, gaussian_filter1d(np.stack([np.interp(even, s, whole[:, k]) for k in range(3)], 1), 5, axis=0, mode='nearest'))


def chase(form: clay.Clay, mark: Mark, plain: clay.Clay) -> clay.Clay:
    """`plain`: the head before its folds; the line is read there and struck on to the folds."""
    line = _place(form if mark.on == 'ring' else plain, mark)
    width, height = (np.atleast_1d(np.asarray(v, float)) for v in (mark.width, mark.height))
    width = np.maximum(width, 3 * form.step)
    strokes = [(line, width, height)]
    if mark.both and mark.on != 'ring':
        twin = _on_skin(plain, line, MASK_Z) if mark.on == 'front' else line.mirrored(ACROSS)
        strokes.append((twin, width, height) if mark.on == 'front' else (twin, width[::-1], height[::-1]))
    for one, w, h in strokes:
        if mark.on != 'ring':
            one = _line(form, _met(form, one.points + 2.2 * one.normals, -one.normals), one.closed)
        if h.min() >= 0:
            form = clay.raise_(form, one, w, h, mark.profile, mark.sharp, mark.taper)
        else:
            form = clay.carve(form, one, w, -h, mark.profile, mark.sharp, mark.taper, leave=.2)          # the wall is made later
    return form


def rough_clay(step: float) -> clay.Clay:
    """The head before chasing, with room round it for what is raised."""
    mesh = rough_head()
    room = mesh.bounds + 1.5 * np.array([[-1], [1]])
    form = clay.model(clay.Sketch(mesh), clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), step, room)
    return clay.smooth(form, clay.Box(*form.bounds), .25)


def rolled_clay(step: float) -> tuple[clay.Clay, clay.Clay]:
    """(the rough head, the head up to the frill): the long first steps of head_clay."""
    plain = kept(rough_clay, step)
    form = modelled(plain, ROLLS)
    form = clay.smooth(form, clay.Box(*form.bounds), .05)
    return plain, frill(form, plain)


def head_clay(step: float = STEP) -> clay.Clay:
    plain, form = kept(rolled_clay, step)  # the live bench keeps it: a change of the punches or marks starts from here
    form = eye(punches(form, plain), plain)
    for mark in SMALL:
        form = chase(form, mark, plain)
    return hammered(form)


def hammered(form: clay.Clay) -> clay.Clay:
    """The skin's small flats from the hammer: waves about a millimetre and a half long, `HAMMER` high."""
    noise = gaussian_filter(np.random.default_rng(1915).standard_normal(form.field.shape).astype(np.float32), .45 / form.step)
    noise += noise[:, :, ::-1].copy()                                         # both sides alike, like the rest of the head
    return replace(form, field=form.field + HAMMER * noise / noise.std())


# ---------------------------------------------------------------- the head as metal: hollow, open to the hoop

SKIN, SKIN_LEFT = 1.0, .75             # mm, the head's wall under its softened chasing, and at least this under every cut
WALL = .8                              # mm of the hoop's tube


@dataclass(frozen=True)
class Walls:
    """How thick the metal is from the outside in. The outside, the sides of the openings and the joints do not depend on it."""
    skin: float = SKIN
    least: float = SKIN_LEFT
    hoop: float = WALL


STANDARD = Walls()                     # the signed piece, judged against the photo
# the lightweight version. The floor for 18k is .6 (engine/lighten.py KARAT_FLOORS); .02 to .03 over it for the facets. Behind
# the roundels, whose lines are .25 deep, and round the hinge the hoop stays as it is: under the lines it is at the floor already
LIGHT = Walls(skin=.70, least=.63, hoop=.62)


SKIN_FACES = 300_000, 120_000           # outside and inside of one head: facets of .08 mm, level enough for the printer's bar


def hollow_head(walls: Walls = STANDARD) -> m3d.Manifold:
    """The chased head less a softened copy of itself `walls.skin` further in: one even wall, lobes and folds included."""
    chased = head_clay()
    skin, _ = clay.finish(chased)
    # true distances for the wall: the chasing left its own field steeper than that. Twice the step is enough, the core is soft
    far = clay.model(clay.Sketch(skin), clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), 2 * STEP, chased.bounds)
    thick, least = head_walls(far, walls)
    core = np.maximum(gaussian_filter(far.field, .3 / far.step) + thick, far.field + least)
    inside, _ = clay.finish(finer(replace(far, field=gaussian_filter(core, .15 / far.step))))
    # the muzzle's end stays solid: the wavy cut between the heads takes from it later
    end = m3d.Manifold.cube([20, 40, 40], True).translate([on_plane(CLASP_AT)[0] - APART_CLASP / 2 - .3 - SKIN_LEFT + 10, 25, 0])
    return repair.to_manifold(even_skin.even(skin, SKIN_FACES[0])) - (repair.to_manifold(even_skin.even(inside, SKIN_FACES[1])) - end)


def head_walls(form: clay.Clay, walls: Walls) -> tuple:
    """(wall, least wall) of a head. A lighter one keeps the standard's round the clasp, where the room cut for the other head's
    knuckle would open the hollow to the front."""
    if walls == STANDARD:
        return SKIN, SKIN_LEFT
    clasp = on_plane(CLASP_AT)
    turn = np.array([right_of([[*q, 0]])[0, :2] for q in ((0, 0), (1, 0), (0, 1))])        # the clasp as the right head has it
    twin = np.linalg.solve((turn[1:] - turn[0]).T, clasp - turn[0])
    x, y = (form.lo[k] + form.step * np.arange(form.field.shape[k]) for k in (0, 1))
    far = np.minimum(*(np.hypot(x[:, None] - c[0], y[None] - c[1]) for c in (clasp, twin)))
    on = ease((far - CLASP_R - APART_CLASP - 1.0) / 1.0)[..., None].astype(np.float32)
    return SKIN + (walls.skin - SKIN) * on, SKIN_LEFT + (walls.least - SKIN_LEFT) * on


def finer(form: clay.Clay) -> clay.Clay:
    """A soft form on a grid of half the step, so that its facets stay under the printer's."""
    return replace(form, field=zoom(form.field, 2 - 1 / np.array(form.field.shape), order=1, grid_mode=False), step=form.step / 2)


def on_the_right(solid: m3d.Manifold) -> m3d.Manifold:
    return repair.to_manifold(mirrored(repair.from_manifold(solid)))


# ---------------------------------------------------------------- the pierced hoop

CELLS_ROUND, PITCH = 10, 3.4           # openings round the tube (rows 18 to 20 degrees apart in views 1 and 3); mm along it (view 1)
RIM = .55                              # mm, plain edge at the split
SPLIT = .35                            # mm between the closed halves
HINGE_AT = (537 * 1.1332, 1455 * 1.1332)       # middle of the split in view 1, px
PLATE_AT = (1883, 1482)                 # middle of the whole roundel at the lower right
PLATE_HALF, PLATE_WIDE = 5.35, 1.24     # mm half length along the hoop; half width in radians round the tube
PLATE_HIGH = .18                       # mm over the hoop
APART = 1.25                           # mm, how far the split roundel's halves stand off the split
ARC = 6                                # facets in a quarter of an opening's lobe
STEPS_ROUND = 96                       # flat for 2 microns, like the .7 mm along the hoop


def along(px) -> float:
    """Length on the hoop nearest to a place in view 1."""
    s = np.linspace(0, hoop().x[-1], 4000)
    return float(s[np.linalg.norm(hoop()(s) - on_plane(px), axis=1).argmin()])


def rod(r: float, s0: float, s1: float) -> m3d.Manifold:
    """A round bar on the hoop's middle line."""
    n = int((s1 - s0) / .7)
    ring = np.asarray(m3d.CrossSection.circle(1, STEPS_ROUND).to_polygons()[0])
    bar = m3d.Manifold.extrude(m3d.CrossSection([ring]), 1.0, n)
    return bar.warp_batch(lambda p: hoop_place(s0 + np.asarray(p)[:, 2] * (s1 - s0), np.arctan2(-np.asarray(p)[:, 1], np.asarray(p)[:, 0]),
                                               r * np.hypot(np.asarray(p)[:, 0], np.asarray(p)[:, 1])))


def on_hoop(area, r0: float, r1: float, edge: float = .35) -> m3d.Manifold:
    """A flat drawing in (mm along the hoop, radians x TUBE_R round it) laid round the tube between two radii."""
    parts = [g for g in getattr(area, 'geoms', [area]) if g.area > 1e-4]
    rings = [np.asarray(q.coords)[:-1] for g in parts for q in (g.exterior, *g.interiors)]
    flat = m3d.Manifold.extrude(m3d.CrossSection(rings, m3d.FillRule.EvenOdd), r1 - r0).refine_to_length(edge)

    def lay(p):
        p = np.asarray(p)
        return hoop_place(p[:, 0], p[:, 1] / TUBE_R, r0 + p[:, 2])
    solid = flat.warp_batch(lay)
    return solid if solid.volume() > 0 else flat.mirror([0, 0, 1]).translate([0, 0, r1 - r0]).warp_batch(lay)


def opening(rng: np.random.Generator) -> Polygon:
    """One opening as sawn by hand: four soft lobes, the two along the hoop longer; no two quite alike."""
    k = 1 + np.clip(rng.normal(0, .035, 5), -.05, .05)
    lobes = [scale(Point(0, 0).buffer(1, quad_segs=ARC), .76, .44), scale(Point(0, 0).buffer(1, quad_segs=ARC), 1.08, .28)]
    lobes += [scale(Point(side * .96, 0).buffer(1, quad_segs=ARC), .36 * k[i], .27 * k[i]) for i, side in ((0, 1), (1, -1))]
    lobes += [scale(Point(0, side * .37).buffer(1, quad_segs=ARC), .32 * k[i], .29 * k[i]) for i, side in ((2, 1), (3, -1))]
    soft = unary_union(lobes).buffer(.07, quad_segs=ARC).buffer(-.12, quad_segs=ARC).buffer(.05, quad_segs=ARC)
    edge = soft.exterior                                                      # sides too short to be read as flats by a printer's bar
    even = Polygon([edge.interpolate(q, normalized=True) for q in np.linspace(0, 1, int(edge.length / .072), endpoint=False)])
    return translate(rotate(even, np.clip(rng.normal(0, 2.5), -4, 4), origin=(0, 0)), *np.clip(rng.normal(0, .035, 2), -.05, .05))


def oval(at: float, grow: float = 0.0, stretch: float = 0.0) -> Polygon:
    a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    c = np.cos(a)
    return Polygon(np.stack([at + (PLATE_HALF + grow) * c + stretch * np.sign(c), (PLATE_WIDE * TUBE_R + grow) * np.sin(a)], 1))


def lattice(s0: float, s1: float, solid) -> list[tuple[float, float, Polygon]]:
    """The openings between two places of the hoop, clear of the plain areas, each as (mm along the hoop, mm round it, its form
    round that place); a remnant that would not cast stays metal."""
    rng = np.random.default_rng(int(s0 * 100) + 15)
    field = box(s0, -99, s1, 99).difference(solid)
    turn = 2 * np.pi * TUBE_R
    out = []
    for j in range(int(s0 / PITCH * 2) - 2, int(s1 / PITCH * 2) + 3):
        for k in range(CELLS_ROUND):
            x, y = j * PITCH / 2, (k + (j % 2) / 2 - CELLS_ROUND / 2) * turn / CELLS_ROUND
            cell = translate(opening(rng), x, y)
            cut = cell if field.contains(cell) else cell.intersection(field).buffer(-.24).buffer(.24, quad_segs=ARC)
            out += [(x, y, translate(g, -x, -y)) for g in getattr(cut, 'geoms', [cut]) if g.area > .3]
    return out


NARROWS = .23                          # share of its size that an opening loses per mm of depth: the bars keep their width inside
PAST = .5                              # mm a cutter runs past the wall on both sides


def pierced(cells) -> m3d.Manifold:
    """The cutters of the openings: straight and slightly tapered, so that every wall is flat."""
    low, high = TUBE_R - WALL - PAST, TUBE_R + PAST
    small, large = 1 - NARROWS * (WALL + PAST), 1 + NARROWS * PAST
    out = []
    for x, y, form in cells:
        phi = y / TUBE_R
        at = hoop_place(x, phi, 0.0)
        up = hoop_place(x, phi, 1.0) - at
        step = hoop_place(x + .05, phi, TUBE_R) - hoop_place(x - .05, phi, TUBE_R)
        on = step - (step @ up) * up
        stretch = np.linalg.norm(on) / .1                                     # the hoop's outer side is longer than its inner side
        on /= np.linalg.norm(on)
        ring = np.asarray(form.exterior.coords)[:-1] * [stretch, 1] * small
        body = m3d.Manifold.extrude(m3d.CrossSection([ring], m3d.FillRule.EvenOdd), high - low, scale_top=(large / small,) * 2)
        out.append(body.transform(np.column_stack([on, np.cross(up, on), up, at + low * up])))
    return m3d.Manifold.batch_boolean(out, m3d.OpType.Add)


# the roundel's engraved line, left half, read on the enlargement of view 3 (box 1100, 1660, factor 2.5); its middle is x = 580
ROUNDEL_UP = [(580, 655), (300, 665), (148, 692), (165, 560), (215, 420), (290, 290), (372, 188), (402, 238), (310, 350), (252, 480),
              (240, 592), (330, 595), (470, 570), (535, 530), (538, 455), (480, 430), (372, 425), (362, 350), (498, 343), (510, 215), (580, 178)]
ROUNDEL_DOWN = [(580, 775), (350, 795), (132, 845), (137, 1000), (187, 1170), (280, 1310), (420, 1378), (490, 1380), (522, 1310), (520, 1150),
                (505, 1012), (420, 990), (330, 1030), (325, 1105), (400, 1140), (440, 1180), (425, 1240), (330, 1195), (237, 1080), (203, 930),
                (350, 885), (580, 870)]
GROOVE = (.34, .25)                    # mm, wide and deep


def roundel_lines(at: float, apart: float):
    """The two closed lines of the roundel on the hoop's skin."""
    out = []
    for side, half in ((-1, ROUNDEL_UP), (1, ROUNDEL_DOWN)):
        p = np.array(half, float)
        whole = np.vstack([p, np.stack([1160 - p[::-1, 0], p[::-1, 1]], 1)[1:-1]])
        s = at + side * apart + (whole[:, 1] - 722) / 740 * .92 * PLATE_HALF
        v = np.arcsin(np.clip((whole[:, 0] - 580) / 500, -1, 1) * np.sin(PLATE_WIDE)) * TUBE_R
        ring = LineString(np.stack([s, v], 1)[np.r_[:len(s), 0]]).segmentize(.05)
        ring = gaussian_filter1d(np.array(ring.coords)[:-1], 4, axis=0, mode='wrap')
        out.append(LineString(ring[np.r_[:len(ring), 0]]).simplify(.001).buffer(GROOVE[0] / 2, quad_segs=ARC))
    return unary_union(out)


def roundel(at: float, apart: float = 0.0) -> m3d.Manifold:
    """A raised oval plate with its rim and its engraved line."""
    r = TUBE_R + PLATE_HIGH
    whole = oval(at, stretch=apart)
    plate = on_hoop(whole, TUBE_R - .4, r)
    rim = whole.buffer(-.37).exterior.buffer(GROOVE[0] / 2)
    lines = roundel_lines(at, apart).intersection(whole.buffer(-.62)).buffer(-.12).buffer(.12, quad_segs=ARC)      # no sliver of a line
    return plate - on_hoop(rim, r - GROOVE[1], r + .5) - on_hoop(lines, r - GROOVE[1], r + .5)


# ---------------------------------------------------------------- hinge and clasp

HINGE_MM = 4.7                         # length of the hinge across the hoop
CLASP_AT = (918 * 1.1332, 432 * 1.1332)        # the clasp's tube in view 1, px
CLASP_R, CLASP_HALF = 1.9, 5.0        # mm, the tube's radius and half length
CLASP_HOLE, CLASP_PIN = .65, .54       # mm, radii
BUTTON = (1.3, 1.0)                   # radius and depth of the recess that the pin's button lies in
STRAP = 2.9                            # mm, half width of the straps that root the knuckles: the muzzles cover them
APART_CLASP = .35                      # mm between the knuckles, and between a knuckle and the other head


def hinge_joint() -> J.Joint:
    """The pin hinge at the split, its axis across the hoop just under the skin."""
    joint = J.hinge(HINGE_MM, 18, scale='rivet', leaf_len=2.2)
    s = along(HINGE_AT)
    r = TUBE_R + PLATE_HIGH - joint.dims['od'] / 2 - .02
    at, out = hoop_place(s, 0.0, r), hoop_place(s, 0.0, 1.0) - hoop_place(s, 0.0, 0.0)
    on = np.cross(out, [0, 0, 1])                                             # joint Y: from the short half to the long one
    on = on if on @ (hoop_place(s + .1, 0, 0) - hoop_place(s, 0, 0)) > 0 else -on
    turn = np.stack([np.cross(on, out), on, out], 1)
    return joint.placed(np.column_stack([turn, at]))


def halves_of_hoop(walls: Walls = STANDARD) -> tuple[m3d.Manifold, m3d.Manifold]:
    """The pierced tube with its two roundels, split at the hinge: the short half (left head) and the long one."""
    s, end, plate_at = along(HINGE_AT), hoop().x[-1], along(PLATE_AT)
    plain = unary_union([oval(s, .1, APART), oval(plate_at, .1), box(s - SPLIT / 2 - RIM, -99, s + SPLIT / 2 + RIM, 99)])
    holes = pierced(lattice(.35, end - .35, plain))
    tube = rod(TUBE_R, -1.2, end + 1.2) - rod(TUBE_R - WALL, -3, end + 3) - holes + roundel(s, APART) + roundel(plate_at)
    hollow = unary_union([oval(s, -.7, APART).difference(box(s - 3.7, -99, s + 3.7, 99)), oval(plate_at, -.7)])
    tube -= on_hoop(hollow, TUBE_R - WALL - .3, TUBE_R - WALL + PLATE_HIGH - .05)          # behind the plates: one even wall
    if walls.hoop < WALL:
        plates = on_hoop(unary_union([oval(s, .3, APART), oval(plate_at, .3)]), TUBE_R - WALL - PAST, TUBE_R)
        tube -= rod(TUBE_R - walls.hoop, -3, end + 3) - plates - rod(TUBE_R, s - 3.7, s + 3.7)
    joint = hinge_joint()
    short = tube ^ rod(9, -2, s - SPLIT / 2)
    long = tube ^ rod(9, s + SPLIT / 2, end + 2)
    return joint.fuse(short, 'a'), joint.fuse(long, 'b')


def upright(r: float, z0: float, z1: float) -> m3d.Manifold:
    x, y = on_plane(CLASP_AT)
    return m3d.Manifold.cylinder(z1 - z0, r, r, 120).translate([x, y, z0])


def wave(_, y, z) -> np.ndarray:
    """The line where the muzzles meet, mm to the right: a hand-cut one, not straight."""
    return .20 * np.sin(1.25 * y + .6) + .10 * np.sin(1.5 * z + .5 * y)


def clasp_knuckles() -> tuple[m3d.Manifold, m3d.Manifold, m3d.Manifold, m3d.Manifold]:
    """(left head's knuckle, right head's two, room cut from the left head, room cut from the right head)."""
    third = (2 * CLASP_HALF - 2 * APART_CLASP) / 6
    x, y = on_plane(CLASP_AT)

    def rooted(side: int, z0: float, z1: float) -> m3d.Manifold:
        """A knuckle and the strap that roots it in its head, lower than the tube's open end."""
        strap = [max(z0, -STRAP), min(z1, STRAP)]
        root = m3d.Manifold.cube([3.0, 2.4, strap[1] - strap[0]]).translate([x + side * 1.5 - 1.5, y - .6, strap[0]])
        return upright(CLASP_R, z0, z1) + root
    outer = [(-CLASP_HALF, -third - APART_CLASP), (third + APART_CLASP, CLASP_HALF)]
    left, right = rooted(-1, -third, third), rooted(1, *outer[0]) + rooted(1, *outer[1])
    big = CLASP_R + APART_CLASP

    def beyond(side: int) -> m3d.Manifold:
        """What lies past the line where the muzzles meet, so that they never touch: 1 right of it, -1 left."""
        block = m3d.Manifold.cube([4.0, 20, 20], True).translate([side * (2.0 - APART_CLASP / 2), 0, 0]).refine_to_length(.5)

        def move(p):
            p = np.asarray(p)
            return p + np.stack([x + .03 + wave(*p.T), np.full(len(p), y + 5), np.zeros(len(p))], 1)
        return block.warp_batch(move)
    room_left = upright(big, outer[0][0] - 9, -third) + upright(big, third, 9) + beyond(1)
    room_right = upright(big, -third - APART_CLASP, third + APART_CLASP) + beyond(-1)
    return left, right, room_left, room_right


def clasp_pin() -> m3d.Manifold:
    """The pin of view 1 (a button in the tube's mouth) and view 2 (a ball under it); the ball screws on at the bench. Both
    mouths of the tube are alike, so the pin goes in from either side: view 1 shows it one way, view 2 the other."""
    x, y = on_plane(CLASP_AT)
    z = CLASP_HALF - BUTTON[1]
    button = m3d.Manifold.sphere(1.0, 96).scale([1, 1, .7]).translate([x, y, z + .05]) ^ upright(2, z + .05, 9)
    ball = m3d.Manifold.sphere(1.6, 96).translate([x, y, -CLASP_HALF - .98])
    return upright(CLASP_PIN, -CLASP_HALF - 1, z + .2) + button + (ball ^ upright(3, -20, -CLASP_HALF - .1))


@lru_cache(maxsize=1)
def bodies(walls: Walls = STANDARD) -> tuple[m3d.Manifold, m3d.Manifold]:
    """The two castings in the closed position."""
    end = hoop().x[-1]
    head = hollow_head(walls)
    left = head - rod(TUBE_R - walls.hoop, -4.0, 1)
    right = on_the_right(head) - rod(TUBE_R - walls.hoop, end - 1, end + 4.0)
    short, long = halves_of_hoop(walls)
    knuckle_l, knuckle_r, room_l, room_r = clasp_knuckles()
    bore = upright(CLASP_HOLE, -9, 9) + upright(BUTTON[0], CLASP_HALF - BUTTON[1], 9) + upright(BUTTON[0], -9, BUTTON[1] - CLASP_HALF)
    halves = short + (left - room_l) + knuckle_l - bore, long + (right - room_r) + knuckle_r - bore
    return tuple(whole(h) for h in halves)


def whole(half: m3d.Manifold) -> m3d.Manifold:
    """The casting without the grains of no volume that a boolean leaves; a real loose part is an error."""
    first, *rest = sorted(half.as_original().simplify(FACET).decompose(), key=lambda m: -m.volume())
    loose = [m.volume() for m in rest if abs(m.volume()) > 1e-3]
    if loose:
        raise ValueError(f'loose metal of {loose} mm3 beside a casting')
    return first


# ---------------------------------------------------------------- the finished piece

FACET = .0006                          # mm the facets may leave the form by
CRUMB = .0006                          # mm, the last pass over the written castings: slivers that the booleans left
WRIST_WIDE = 55.2                      # mm, the widest way across the opening in view 1, the museum's 7 cm over all as its scale
INSIDE_MM = 158.9                      # mm round the opening in view 1: an ellipse fitted to its outline, contact shadow left out
SHORT, LONG = 'short half with the left head', 'long half with the right head'


def assembly(walls: Walls = STANDARD) -> model.Piece:
    """The two castings and their two pins, and what holds what."""
    short, long = bodies(walls)
    pins = [('hinge pin', hinge_joint().body('pin').solid), ('clasp pin', clasp_pin())]
    return model.Piece('bangle_hinged', [(SHORT, short), (LONG, long)], inside_width(short + long), WRIST_WIDE, hardware=pins,
                       links=[(LONG, 'hinge pin'), (LONG, SHORT), (LONG, 'clasp pin')])


def inside_width(metal: m3d.Manifold) -> float:
    """The widest way across the wrist opening, on the metal."""
    p = repair.from_manifold(metal).vertices
    x = p[abs(p[:, 1]) < 3, 0]
    return float(x[x > 0].min() - x[x < 0].max())


# ---------------------------------------------------------------- the parts of the live bench

LOOK_STEP = .15                        # mm, the clay's grid for a look: 5 s for the head, a minute at STEP


def heads_part(step: float) -> trimesh.Trimesh:
    """Both heads' chased skin, trimmed where the muzzles meet. Solid: the hollow inside is not seen."""
    skin = repair.to_manifold(clay.finish(head_clay(step))[0])
    _, _, room_l, room_r = clasp_knuckles()
    return trimesh.util.concatenate([repair.from_manifold(skin - room_l), repair.from_manifold(on_the_right(skin) - room_r)])


def hoop_part() -> m3d.Manifold:
    return m3d.Manifold.compose(list(halves_of_hoop()))


def clasp_part() -> m3d.Manifold:
    left, right, *_ = clasp_knuckles()
    return left + right


def pins_part() -> m3d.Manifold:
    return hinge_joint().body('pin').solid + clasp_pin()


def parts(photo) -> list[Part]:
    return [Part('heads', heads_part, LOOK_STEP), Part('hoop', hoop_part), Part('clasp', clasp_part), Part('pins', pins_part)]


def camera_of(photo) -> Camera:
    return view_1()


def build(photo: Path, light: bool = False) -> Piece:
    """Every place was read on the museum's views and is written above: `photo` only names what it came from. `light`: thinner walls
    for the lightweight version, the same piece with thinner hidden walls."""
    own_photo(photo, '2221x2141:0000033000fc098e17061c07180330'
                   '033803380318060e06071c017800c0000000000cc03e00725060f06038c01cc01cc00cc01c6038603830e01e0003000000')
    held = assembly(LIGHT if light else STANDARD)
    metal = trimesh.util.concatenate([repair.from_manifold(m.simplify(CRUMB)) for _, m in held.parts])
    pins = tuple((name, repair.from_manifold(m)) for name, m in held.hardware)
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=2, design='met446732', bangle=True, length_mm=INSIDE_MM)
    return Piece(metal, [], order, view_1(), [], pins, held)


def main(photo: str, out: str) -> int:
    out = Path(out)
    piece = build(Path(photo))
    made = versions.two_versions(piece, out, lighter=build(Path(photo), light=True))
    for name in ('standard', 'lightweight'):
        if rep := made[name]:
            print(name, '| castable', rep['castable'], '| grams', rep['grams'], '| size', rep['size_mm'], '| faces', rep['faces'])
            print('failing', rep['failing'], '| notes', rep['notes'])
    if made['lightweight_reason']:
        print('no lightweight version:', made['lightweight_reason'])
    look.beside_photo(photo, piece, out / 'views', size=1500)[0].save(out / 'sheet.png')
    return 0 if made['standard']['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
