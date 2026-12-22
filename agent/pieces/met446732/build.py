"""Gold kada (bracelet), Metropolitan Museum of Art 446732 (15.95.33), India, 19th century: two chased animal heads that meet
at a pin clasp on a hollow hoop of pierced lozenges, hinged at the lower left.

    python agent/pieces/met446732/build.py view1.jpg out/          # from the repository's root, engine environment

The photo is the museum's view 1 (2221 x 2141). View 2 (3264 x 2448), the heads from the front, gave the lines on their brows through
the camera `view_2`: its pixels are written below, the file is not needed. Frame: mm, the hoop lies in XY as view 1 shows it, +Z to
the viewer. Allow 3 minutes and 4.5 GB for the build, 15 more minutes and 6.5 GB for the sign-off.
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
from scipy.ndimage import gaussian_filter, gaussian_filter1d, zoom
from scipy.spatial import cKDTree
from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import joints as J
import repair
import symmetry
from bench import checklist, clay, even_skin, look
from bench.camera import Camera, facing
from bench.piece import Piece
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
HAMMER = .012                          # mm
ACROSS = symmetry.Plane((0.0, 0.0, 1.0), 0.0, 1.0, 0.0, 0.0)          # the heads are the same on both sides of the hoop's plane
HEAD_MM = 21.3                         # the head's length along its axis


def view_2() -> Camera:
    """The museum's view 2 (the heads from the front), from 12 places on the heads and the outline of the hoop."""
    rot = np.array([[.98854, .1288, .07876], [.12167, -.37078, -.92071], [-.08939, .91975, -.3822]])
    return Camera(rot, 96.970, 2690.0, 1787.30, 1382.80, 3264, 2448)


# lines are read on two enlargements: 'side' is view 1's box 450, 180, three times; 'front' is view 2's box 960, 1520, 2.25 times.
# 'brow' lines are (share of the head's length from the collar, mm across the hoop's plane)
PLACES = {'side': (view_1, (450, 180), 3.0), 'front': (view_2, (960, 1520), 2.25)}


@dataclass(frozen=True)
class Crease:
    """The valley between two hammered folds. The skin swells on both sides of it, up to `reach` mm away."""
    on: str
    line: list
    reach: float
    depth: float
    under: bool = False                # runs on across the wrist side to its mirror image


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
    both: bool = True                  # also on the far side of the hoop's plane
    closed: bool = False


def spot(on: str, place, size: float, height: float, sharp: float = .5) -> Mark:
    """A bead of `size` mm."""
    a = np.asarray(place, float)
    tiny = np.array([.003, 0]) if on == 'brow' else np.array([5.0, 0])
    return Mark(on, [tuple(a - tiny), tuple(a + tiny)], size, height, sharp=sharp, both=on != 'brow' or a[1] != 0)


CREASES = [
    # under the long lobe, from its tail to the muzzle
    Crease('side', [(462, 1050), (486, 960), (496, 850), (560, 770), (680, 735), (850, 742), (1000, 742), (1130, 715), (1210, 650), (1255, 560)],
           2.3, 1.2),
    # the lobe's edge towards the crown, with its hook round the bead at the back
    Crease('front', [(268, 270), (262, 370), (330, 455), (430, 545), (500, 612), (590, 632), (700, 632), (830, 665), (930, 730), (1030, 758),
                     (1130, 755), (1230, 730), (1300, 690)], 2.3, 1.15),
    Crease('front', [(1238, 440), (1222, 560), (1262, 680)], 1.0, .6),
    # three folds of the cheek that run on under the jaw; the last one is the lip's and goes up round the nose
    Crease('side', [(872, 770), (795, 850), (735, 960), (690, 1050), (680, 1150), (705, 1230)], 1.6, 1.05, True),
    Crease('side', [(1230, 845), (1150, 862), (1050, 890), (950, 965), (892, 1060), (905, 1150), (975, 1225)], 1.45, .95, True),
    Crease('side', [(1610, 470), (1575, 570), (1490, 690), (1400, 815), (1270, 885), (1130, 960), (1080, 1040), (1092, 1130), (1165, 1195)],
           1.7, 1.05, True),
    # round the cell of the cheek's spiral, below
    Crease('side', [(330, 1050), (420, 1072), (530, 1112), (630, 1092), (690, 1040)], 1.1, .6),
    Crease('side', [(262, 900), (262, 1010), (300, 1120), (350, 1230)], 1.0, .5),
    # the frill's cell, the crown's front edge, the nose's back
    Crease('brow', [(.185, 0), (.192, -.9), (.215, -1.7), (.25, -2.4), (.30, -2.75)], 1.2, .85),
    Crease('brow', [(.40, 0), (.395, -.7), (.385, -1.35)], .9, .55),
    Crease('brow', [(.755, 0), (.755, -1.2), (.745, -2.2), (.75, -3.0)], 1.0, .6),
    Crease('brow', [(.905, 0), (.905, -1.2), (.895, -2.3)], 1.0, .5),
]
LARGE = [Mark('ring', [.022], 1.0, .38, sharp=.7), Mark('ring', [.076], .85, .30, sharp=.7),
         # the long lobe stands over the folds beside it
         Mark('side', [(345, 900), (420, 760), (560, 640), (760, 550), (960, 500), (1120, 500)], [1.6, 2.2, 3.0, 3.4, 3.4, 2.6], [.2, .3, .35, .35, .3, .2], sharp=0),
]
SMALL = [
    # the thin rim along the lobe's tail
    Mark('side', [(290, 890), (330, 770), (430, 650), (560, 552)], .6, .14, sharp=.3, taper=2.0),
    # corner of the mouth
    Mark('side', [(1340, 1095), (1420, 1075), (1510, 1040)], [1.0, 1.5, 1.0], [-.35, -.6, -.35], sharp=.2, taper=.8),
    # the cheek's spiral with its bead, the bead in the lobe's hook, the hatched leaf below
    Mark('side', [(780, 800), (680, 770), (580, 810), (535, 900), (560, 1000), (650, 1010), (705, 930), (665, 865), (600, 880)], .5, -.26, 'v', taper=.5),
    spot('side', (640, 925), 1.1, .4, .8), spot('side', (390, 930), 1.2, .45, .8),
    *[Mark('side', [(480 + 32 * k, 1205 - 11 * k), (510 + 32 * k, 1150 - 11 * k)], .26, -.13, 'v', taper=.2) for k in range(5)],
    # beads: in the lobe's curl, beside the lobe's front, the frill's, and the ringed one between the lobes
    spot('front', (585, 735), 1.4, .45, .8), spot('front', (1292, 575), 1.4, .4, .8), spot('brow', (.345, 0), 1.7, .45, .8),
    
    Mark('brow', [(.668 + 1.12 * np.cos(q) / HEAD_MM, 1.12 * np.sin(q)) for q in np.radians(np.linspace(0, 330, 12))], .85, -.32, sharp=.3, closed=True, both=False),
    spot('brow', (.668, 0), 2.0, .3, .3), spot('brow', (.668, 0), .6, -.2, .6),
    # the frill's lip and rays
    Mark('brow', [(.222, 0), (.228, -.8), (.25, -1.5), (.283, -2.05)], .7, .2, sharp=.4, taper=.0),
    *[Mark('brow', [(.345 + r * np.cos(q) / HEAD_MM, r * np.sin(q)) for r in (1.05, 1.5, 2.0)], .32, -.19, 'v', taper=.5, both=False)
      for q in np.radians(np.linspace(112, 248, 13))],
    # the notch on the lobe's front and the small cut on its tail
    Mark('front', [(985, 505), (1065, 550), (1135, 592)], .32, -.14, 'v', taper=.5), Mark('front', [(1135, 594), (1075, 665), (1000, 695)], .32, -.14, 'v', taper=.5),
    Mark('front', [(320, 305), (370, 300), (415, 275)], .36, -.2, 'v', taper=.4),
    # nostril: a bead with its curl
    spot('front', (1565, 575), 2.3, .6, .3), Mark('front', [(1592, 590), (1598, 645), (1640, 668), (1680, 640), (1675, 575), (1620, 512), (1545, 490)], .42, -.24, 'v', taper=.5),
    # nose: its wings and the line under it
    Mark('brow', [(.79, 0), (.83, 0), (.87, 0)], [1.8, 2.6, 2.2], [.3, .42, .3], sharp=.5, both=False),
]


def scales() -> list[Mark]:
    """The crown's punched scales: arcs open to the back, each row between those of the row before."""
    out = []
    for row, share in enumerate(np.arange(.435, .60, .0185)):
        half = np.interp(share, [.42, .5, .62], [1.5, 1.7, 1.1])
        for z in np.arange(-2.4, 2.5, .6) + (.3 if row % 2 else 0):
            if abs(z) <= half:
                out.append(Mark('brow', [(share - .006, z - .25), (share + .008, z), (share - .006, z + .25)], .22, -.07, 'v', both=False))
    return out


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
        camera, corner, times = PLACES[one.on]
        line = clay.trace_line(form, camera(), np.array(corner) + np.array(one.line, float) / times)
        if one.on == 'front':                                                 # view 2 sees the far side of the hoop's plane
            line = line.mirrored(ACROSS)
            line = clay.Line(line.points[::-1], line.normals[::-1], line.closed)
        return line
    if one.on == 'ring':
        a = np.linspace(0, 2 * np.pi, 400)
        c, _, out = _axis_at(np.full(400, one.line[0]))
        way = out * np.cos(a)[:, None] + np.sin(a)[:, None] * [0, 0, 1]
        return _line(form, _met(form, c + 11 * way, -way), True)
    q = _smooth_through(one.line, 80, getattr(one, 'closed', False))
    c, _, out = _axis_at(q[:, 0])
    return _line(form, _met(form, c + 11 * out + q[:, 1:] * [0, 0, 1], -out), getattr(one, 'closed', False))


CREST = .12                            # mm, how soft two valleys meet on the crest between them


def swell(form: clay.Clay, creases: list[Crease]) -> clay.Clay:
    """The skin sunk along the creases so that it swells between them in full folds: deepest and crisp on the line, level at `reach`."""
    valleys = []
    for one in creases:
        line = _place(form, one)
        p = (_across_wrist(form, line) if one.under else line).points
        s = np.linspace(0, 1, len(p)) * len(p) * .5 * form.step                # its ends run out over a millimetre
        fade = np.clip((s + .35) / 1.2, 0, 1) if one.under else np.clip((np.minimum(s, s[-1] - s) + .35) / 1.2, 0, 1)
        fade = np.minimum(fade, fade[::-1])
        if one.on == 'brow' and one.line[0][1] == 0:                          # meets its mirror image in the middle
            fade[:len(fade) // 2] = 1
        if one.under:                                                         # shallower where it lies on the wrist
            fade = fade * np.interp(np.abs(p[:, 2]), [2.0, 3.6], [.45, 1])
        valleys.append((one.reach, cKDTree(np.vstack([p, p * [1, 1, -1]])), np.concatenate([one.depth * fade] * 2 + [[0]])))
    field = form.field.copy()
    for k in range(0, len(field), 8):                                         # a few layers at a time: the clay has 25 million cells
        layer = form.field[k:k + 8]
        at = np.nonzero(np.abs(layer) < 3.4)
        if not len(at[0]):
            continue
        old, p = layer[at], form.lo + (np.stack(at, -1) + [k, 0, 0]) * form.step
        foot = p - old[:, None] * form.normal(p)
        sunk = np.ones(len(old))
        for r, tree, deep in valleys:                                         # where two meet the crest between them is round
            near, i = tree.query(foot, k=8, distance_upper_bound=r, workers=-1)
            sunk += np.expm1((deep[i] * np.clip(1 - near / r, 0, 1) ** 2).max(1) / CREST)
        sunk = CREST * np.log(sunk)
        field[k:k + 8][at] = old + sunk * np.clip((3.4 - np.abs(old)) / 1.0, 0, 1)
    return replace(form, field=field)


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


def chase(form: clay.Clay, mark: Mark) -> clay.Clay:
    line = _place(form, mark)
    width, height = (np.atleast_1d(np.asarray(v, float)) for v in (mark.width, mark.height))
    strokes = [(line, width, height)]
    if mark.both and mark.on != 'ring':
        strokes.append((line.mirrored(ACROSS), width[::-1], height[::-1]))
    for one, w, h in strokes:
        if h.min() >= 0:
            form = clay.raise_(form, one, w, h, mark.profile, mark.sharp, mark.taper)
        else:
            form = clay.carve(form, one, w, -h, mark.profile, mark.sharp, mark.taper)
    return form


def rough_clay(step: float) -> clay.Clay:
    """The head before chasing, with room round it for what is raised."""
    mesh = rough_head()
    room = mesh.bounds + 1.5 * np.array([[-1], [1]])
    form = clay.model(clay.Sketch(mesh), clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), step, room)
    return clay.smooth(form, clay.Box(*form.bounds), .25)


def head_clay(step: float = STEP) -> clay.Clay:
    form = rough_clay(step)
    for mark in LARGE:
        form = chase(form, mark)
    form = swell(form, CREASES)
    form = clay.smooth(form, clay.Box(*form.bounds), .07)
    for mark in SMALL + scales():
        form = chase(form, mark)
    return hammered(form)


def hammered(form: clay.Clay) -> clay.Clay:
    """The skin's small flats from the hammer: waves about a millimetre and a half long, `HAMMER` high."""
    noise = gaussian_filter(np.random.default_rng(1915).standard_normal(form.field.shape).astype(np.float32), .45 / form.step)
    noise += noise[:, :, ::-1].copy()                                         # both sides alike, like the rest of the head
    return replace(form, field=form.field + HAMMER * noise / noise.std())


# ---------------------------------------------------------------- the head as metal: hollow, open to the hoop

SKIN, SKIN_LEFT = 1.0, .75             # mm, the head's wall under its softened chasing, and at least this under every cut


SKIN_FACES = 300_000, 120_000           # outside and inside of one head: facets of .08 mm, level enough for the printer's bar


def hollow_head() -> m3d.Manifold:
    """The chased head less a softened copy of itself `SKIN` further in: one even wall, lobes and folds included."""
    chased = head_clay()
    skin, _ = clay.finish(chased)
    # true distances for the wall: the chasing left its own field steeper than that. Twice the step is enough, the core is soft
    far = clay.model(clay.Sketch(skin), clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), 2 * STEP, chased.bounds)
    core = np.maximum(gaussian_filter(far.field, .3 / far.step) + SKIN, far.field + SKIN_LEFT)
    inside, _ = clay.finish(finer(replace(far, field=gaussian_filter(core, .15 / far.step))))
    return repair.to_manifold(even_skin.even(skin, SKIN_FACES[0])) - repair.to_manifold(even_skin.even(inside, SKIN_FACES[1]))


def finer(form: clay.Clay) -> clay.Clay:
    """A soft form on a grid of half the step, so that its facets stay under the printer's."""
    return replace(form, field=zoom(form.field, 2 - 1 / np.array(form.field.shape), order=1, grid_mode=False), step=form.step / 2)


def on_the_right(solid: m3d.Manifold) -> m3d.Manifold:
    return repair.to_manifold(mirrored(repair.from_manifold(solid)))


# ---------------------------------------------------------------- the pierced hoop

WALL = .8                              # mm of the hoop's tube
CELLS_ROUND, PITCH = 11, 3.4           # openings round the tube (half steps of 1.1 mm at its middle, views 1 and 3); mm along it (view 1)
RIM = .55                              # mm, plain edge at the split
SPLIT = .35                            # mm between the closed halves
HINGE_AT = (537 * 1.1332, 1455 * 1.1332)       # middle of the split in view 1, px
PLATE_AT = (1660 * 1.1332, 1335 * 1.1332)      # middle of the whole roundel at the lower right
PLATE_HALF, PLATE_WIDE = 6.1, 1.24     # mm half length along the hoop; half width in radians round the tube
PLATE_HIGH = .45                       # mm over the hoop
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


def opening() -> Polygon:
    """One opening as pierced: a lozenge along the hoop with a rounded lobe in each corner."""
    lozenge = Polygon([(1.2, 0), (0, .71), (-1.2, 0), (0, -.71)])
    lobes = [Point(x, y).buffer(r, quad_segs=ARC) for x, y, r in ((1.14, 0, .20), (-1.14, 0, .20), (0, .54, .28), (0, -.54, .28))]
    ring = np.array(unary_union([lozenge, *lobes]).exterior.coords)[:-1]
    step, back = np.roll(ring, -1, 0) - ring, ring - np.roll(ring, 1, 0)
    turn = abs(step[:, 0] * back[:, 1] - step[:, 1] * back[:, 0]) / np.linalg.norm(step, axis=1) / np.linalg.norm(back, axis=1)
    cusp = turn > .5
    sliver = (np.roll(cusp, 1) & (np.linalg.norm(back, axis=1) < .035)) | (np.roll(cusp, -1) & (np.linalg.norm(step, axis=1) < .035))
    return Polygon(ring[cusp | ~sliver])                                       # no crumb of an arc beside a cusp


def oval(at: float, grow: float = 0.0, stretch: float = 0.0) -> Polygon:
    a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    c = np.cos(a)
    return Polygon(np.stack([at + (PLATE_HALF + grow) * c + stretch * np.sign(c), (PLATE_WIDE * TUBE_R + grow) * np.sin(a)], 1))


def lattice(s0: float, s1: float, solid) -> list[tuple[float, float, Polygon]]:
    """The openings between two places of the hoop, clear of the plain areas, each as (mm along the hoop, mm round it, its form
    round that place); a remnant that would not cast stays metal."""
    one = opening()
    field = box(s0, -99, s1, 99).difference(solid)
    turn = 2 * np.pi * TUBE_R
    out = []
    for j in range(int(s0 / PITCH * 2) - 2, int(s1 / PITCH * 2) + 3):
        for k in range(CELLS_ROUND):
            x, y = j * PITCH / 2, (k + (j % 2) / 2 - CELLS_ROUND / 2) * turn / CELLS_ROUND
            cell = translate(one, x, y)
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
        s = at + side * apart + (whole[:, 1] - 722) / 740 * PLATE_HALF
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
    rim = whole.buffer(-.30).exterior.buffer(GROOVE[0] / 2)
    lines = roundel_lines(at, apart).intersection(whole.buffer(-.75)).buffer(-.12).buffer(.12, quad_segs=ARC)      # no sliver of a line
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


def halves_of_hoop() -> tuple[m3d.Manifold, m3d.Manifold]:
    """The pierced tube with its two roundels, split at the hinge: the short half (left head) and the long one."""
    s, end, plate_at = along(HINGE_AT), hoop().x[-1], along(PLATE_AT)
    plain = unary_union([oval(s, .1, APART), oval(plate_at, .1), box(s - SPLIT / 2 - RIM, -99, s + SPLIT / 2 + RIM, 99)])
    holes = pierced(lattice(.35, end - .35, plain))
    tube = rod(TUBE_R, -1.2, end + 1.2) - rod(TUBE_R - WALL, -3, end + 3) - holes + roundel(s, APART) + roundel(plate_at)
    hollow = unary_union([oval(s, -.7, APART).difference(box(s - 3.7, -99, s + 3.7, 99)), oval(plate_at, -.7)])
    tube -= on_hoop(hollow, TUBE_R - WALL - .3, TUBE_R - WALL + PLATE_HIGH - .05)          # behind the plates: one even wall
    joint = hinge_joint()
    short = tube ^ rod(9, -2, s - SPLIT / 2)
    long = tube ^ rod(9, s + SPLIT / 2, end + 2)
    return joint.fuse(short, 'a'), joint.fuse(long, 'b')


def upright(r: float, z0: float, z1: float) -> m3d.Manifold:
    x, y = on_plane(CLASP_AT)
    return m3d.Manifold.cylinder(z1 - z0, r, r, 120).translate([x, y, z0])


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
    between = m3d.Manifold.cube([APART_CLASP, 20, 20], True).translate([x + .03, y + 5, 0])       # the muzzles never touch
    room_left = upright(big, outer[0][0] - 9, -third) + upright(big, third, 9) + between
    room_right = upright(big, -third - APART_CLASP, third + APART_CLASP) + between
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
def bodies() -> tuple[m3d.Manifold, m3d.Manifold]:
    """The two castings in the closed position."""
    end = hoop().x[-1]
    head = hollow_head()
    left = head - rod(TUBE_R - WALL, -4.0, 1)
    right = on_the_right(head) - rod(TUBE_R - WALL, end - 1, end + 4.0)
    short, long = halves_of_hoop()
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

FACET = .0013                          # mm the facets may leave the form by
CRUMB = .0006                          # mm, the last pass over the written castings: slivers that the booleans left
WRIST_WIDE = 55.2                      # mm, the widest way across the opening in view 1, the museum's 7 cm over all as its scale
INSIDE_MM = 158.9                      # mm round the opening in view 1: an ellipse fitted to its outline, contact shadow left out
SHORT, LONG = 'short half with the left head', 'long half with the right head'


def assembly() -> model.Piece:
    """The two castings and their two pins, and what holds what."""
    short, long = bodies()
    pins = [('hinge pin', hinge_joint().body('pin').solid), ('clasp pin', clasp_pin())]
    return model.Piece('bangle_hinged', [(SHORT, short), (LONG, long)], inside_width(short + long), WRIST_WIDE, hardware=pins,
                       links=[(LONG, 'hinge pin'), (LONG, SHORT), (LONG, 'clasp pin')])


def inside_width(metal: m3d.Manifold) -> float:
    """The widest way across the wrist opening, on the metal."""
    p = repair.from_manifold(metal).vertices
    x = p[abs(p[:, 1]) < 3, 0]
    return float(x[x > 0].min() - x[x < 0].max())


def build(photo: Path) -> Piece:
    """Every place was read on the museum's views and is written above: `photo` only names what it came from."""
    held = assembly()
    metal = trimesh.util.concatenate([repair.from_manifold(m.simplify(CRUMB)) for _, m in held.parts])
    pins = tuple((name, repair.from_manifold(m)) for name, m in held.hardware)
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=2, design='met446732', bangle=True, length_mm=INSIDE_MM)
    return Piece(metal, [], order, view_1(), [], pins, held)


def main(photo: str, out: str) -> int:
    out = Path(out)
    piece = build(Path(photo))
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, piece.photo_stones, piece.findings, piece.assembly)
    print('castable', rep['castable'], '| grams', rep['grams'], '| size', rep['size_mm'], '| faces', rep['faces'])
    print('failing', rep['failing'], '| notes', rep['notes'])
    look.beside_photo(photo, piece, out / 'views', size=1500)[0].save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
