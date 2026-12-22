"""Gold kada (bracelet), Metropolitan Museum of Art 446732 (15.95.33), India, 19th century: two chased animal heads that meet
at a pin clasp on a hollow hoop of pierced lozenges, hinged at the lower left.

    python agent/pieces/met446732/build.py view1.jpg out/          # from the repository's root, engine environment

The photo is the museum's view 1 (2221 x 2141); view 2 (3264 x 2448), the heads from the front, gave the lines on their brows:
its pixels are written below, the file is not needed. Frame: mm, the hoop lies in XY as view 1 shows it, +Z to the viewer.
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
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from shapely.affinity import translate
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import joints as J
import repair
import symmetry
from bench import checklist, clay, look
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
WIDE = [(0, 4.3), (.12, 4.45), (.35, 4.75), (.6, 4.7), (.75, 4.3), (.88, 3.9), (.96, 3.5), (1, 3.1)]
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
ACROSS = symmetry.Plane((0.0, 0.0, 1.0), 0.0, 1.0, 0.0, 0.0)          # the heads are the same on both sides of the hoop's plane


def view_2() -> Camera:
    """The museum's view 2, from 12 places on the heads and the outline of the hoop."""
    rot = np.array([[.98854, .1288, .07876], [.12167, -.37078, -.92071], [-.08939, .91975, -.3822]])
    return Camera(rot, 96.970, 2690.0, 1787.30, 1382.80, 3264, 2448)


@dataclass(frozen=True)
class Mark:
    """One stroke of the chasing tool: where it runs and what the tool does along it.

    on: 'side' (pixels of the enlarged view 1), 'brow' (share of the head's length from the collar, mm across the hoop's plane; read
    on view 2 through its camera), 'ring' (one share: once round the head)."""
    on: str
    line: list
    width: object                      # mm, one number or several along the line
    height: object                     # mm, raised; negative is cut
    profile: str = 'round'
    sharp: float = 1.0
    taper: float = 0.0
    lower: str = 'right'
    both: bool = True                  # also on the far side of the hoop's plane
    under: bool = False                # a side line that runs on across the wrist side to its mirror image
    closed: bool = False


def spot(on: str, place, size: float, height: float, sharp: float = .8) -> Mark:
    """A bead of `size` mm."""
    a = np.asarray(place, float)
    tiny = np.array([3.0, 0]) if on == 'side' else np.array([.003, 0])
    return Mark(on, [tuple(a - tiny), tuple(a + tiny)], size, height, sharp=sharp, both=on == 'side' or a[1] != 0)


def valley(line: list, width, depth: float, **more) -> list[Mark]:
    """The soft valley between two swollen folds, with the chaser's crisp line on its floor."""
    return [Mark('side', line, width, -depth, sharp=0.0, taper=.8, **more), Mark('side', line, .42, -.2, 'v', taper=.5, **more)]


def arc(centre, radius: float, start: float, stop: float, n: int = 9, along: float = 1.0) -> list:
    """Points round a place of the brow; radius in mm, degrees from the muzzle's direction."""
    a = np.radians(np.linspace(start, stop, n))
    return [(centre[0] + radius * along * np.cos(q) / HEAD_MM, centre[1] + radius * np.sin(q)) for q in a]


HEAD_MM = 21.3                         # the head's length along its axis
EYE, BEAD = (.700, 1.55), (.232, 0.0)
FRILL = [(.27, 2.9), (.20, 2.7), (.145, 2.0), (.118, 1.1), (.105, .55), (.116, 0), (.105, -.55), (.118, -1.1), (.145, -2.0),
         (.20, -2.7), (.27, -2.9)]

LARGE = [
    Mark('ring', [.022], 1.0, .38, sharp=.7), Mark('ring', [.076], .85, .30, sharp=.7),
    # the long lobe beside the crown: a hooked tail at the back, wide and blunt in front
    Mark('side', [(172, 510), (190, 445), (240, 392), (320, 342), (420, 308), (520, 290), (625, 284)], [.8, 1.2, 1.9, 2.8, 3.4, 3.7, 3.3],
         [.35, .6, .8, 1.0, 1.05, 1.05, .8], sharp=.3),
    Mark('side', [(765, 285), (795, 268), (822, 250)], [1.6, 2.1, 1.7], [.45, .75, .45], sharp=.6),         # nostril
    Mark('side', [(905, 255), (902, 315), (880, 380), (850, 450)], [1.1, 1.2, 1.1, .9], [.2, .3, .3, .2], sharp=.2),     # lip's rim
]
FOLDS = [
    *valley([(690, 330), (640, 385), (560, 405), (480, 398), (400, 405), (315, 428), (268, 470), (252, 525)], 1.1, .35),
    *valley([(490, 415), (425, 465), (382, 540), (370, 615), (385, 690)], [.9, 1.6, 2.2, 2.3, 2.2], .6, under=True),
    *valley([(838, 325), (775, 410), (700, 465), (600, 474), (525, 492), (482, 550), (480, 620), (497, 680)], [.9, 1.0, 1.1, 1.4, 2.0, 2.3, 2.3, 2.2], .62, under=True),
    *valley([(858, 395), (775, 488), (700, 512), (630, 530), (585, 585), (590, 645), (600, 662)], [.8, 1.0, 1.1, 1.5, 2.0, 2.2, 2.2], .6, under=True),
    *valley([(886, 250), (872, 315), (838, 385), (795, 440)], .8, .3),
    *valley([(258, 515), (250, 570), (295, 598), (358, 592)], .8, .25),
    Mark('side', [(728, 594), (775, 582), (825, 563)], [1.0, 1.7, 1.2], [-.35, -.65, -.4], sharp=.15, taper=.9),           # corner of the mouth
]
SMALL = [
    # cheek spiral with its bead, the bead in the lobe's hook, the hatched leaf below
    Mark('side', [(430, 428), (355, 420), (300, 450), (288, 505), (320, 548), (370, 542), (388, 500), (362, 468)], .4, -.2, 'v', taper=.4),
    spot('side', (345, 502), 1.0, .4), spot('side', (218, 500), 1.0, .45),
    *[Mark('side', [(262 + 17 * k, 652 - 6 * k), (278 + 17 * k, 625 - 6 * k)], .24, -.12, 'v', taper=.2) for k in range(5)],
    # the frill behind the crown: its edge, bead and rays
    Mark('brow', FRILL, 1.6, -.6, 'step', lower='right', both=False),
    spot('brow', BEAD, 1.5, .6),
    *[Mark('brow', [arc(BEAD, r, q, q, 1)[0] for r in (.95, 1.5, 2.1)], .3, -.17, 'v', taper=.4, both=False) for q in np.linspace(105, 255, 11)],
    # the lobe's edge over the crown, its curl and its notch
    Mark('brow', [(.30, 2.35), (.38, 2.25), (.47, 1.95), (.56, 1.75), (.64, 1.6), (.67, 1.75)], 1.5, -.55, 'step', lower='right'),
    Mark('brow', [(.30, 2.75), (.38, 2.75), (.47, 2.45), (.56, 2.2), (.64, 2.05)], .7, .26, sharp=.8, taper=1.0),
    spot('brow', (.292, 1.95), .8, .35), Mark('brow', arc((.292, 1.95), .55, -120, 130), .3, -.16, 'v', taper=.3),
    Mark('side', [(545, 225), (600, 262), (560, 300)], .36, -.2, 'v', taper=.4),
    # eyes: a bead with a ring round the pupil, a brow behind
    spot('brow', EYE, 1.6, .5, .9), Mark('brow', arc(EYE, .42, 0, 330, 12), .28, -.16, 'v', closed=True),
    Mark('brow', arc(EYE, .95, 95, 265), .34, -.18, 'v', taper=.3),
    # nose: its pad and wings, the hollow behind it, the line under it, the nostril's curl
    Mark('brow', [(.80, 0), (.85, 0), (.895, 0)], [2.2, 2.9, 2.4], [.35, .45, .3], sharp=.6, both=False),
    Mark('brow', [(.815, .8), (.80, 1.5), (.812, 2.3)], [1.0, .9, .6], [.3, .3, .15], sharp=.7),
    Mark('brow', [(.765, -2.7), (.752, 0), (.765, 2.7)], 1.4, -.35, sharp=0, both=False, taper=1.4),
    Mark('brow', [(.915, -2.6), (.905, 0), (.915, 2.6)], .9, -.35, sharp=.2, both=False, taper=1.4),
    Mark('side', [(748, 300), (748, 255), (785, 222), (828, 232), (845, 272), (822, 306), (792, 300)], .4, -.2, 'v', taper=.4),
]


def scales() -> list[Mark]:
    """The crown's punched scales: arcs open to the back, each row between those of the row before."""
    out = []
    for row, share in enumerate(np.arange(.335, .645, .0185)):
        half = np.interp(share, [.33, .45, .64], [1.5, 1.4, 1.0])
        for z in np.arange(-2.4, 2.5, .6) + (.3 if row % 2 else 0):
            if abs(z) <= half:
                out.append(Mark('brow', [(share - .006, z - .25), (share + .008, z), (share - .006, z + .25)], .22, -.12, 'v', both=False))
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


def _place(form: clay.Clay, mark: Mark) -> clay.Line:
    if mark.on == 'side':
        line = clay.trace_line(form, view_1(), zoom_1(mark.line))
        return _across_wrist(form, line) if mark.under else line
    if mark.on == 'ring':
        a = np.linspace(0, 2 * np.pi, 400)
        c, _, out = _axis_at(np.full(400, mark.line[0]))
        way = out * np.cos(a)[:, None] + np.sin(a)[:, None] * [0, 0, 1]
        return _line(form, _met(form, c + 11 * way, -way), True)
    q = _smooth_through(mark.line, 80, mark.closed)
    c, _, out = _axis_at(q[:, 0])
    return _line(form, _met(form, c + 11 * out + q[:, 1:] * [0, 0, 1], -out), mark.closed)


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
    if mark.under:
        width, height = (np.append(v, v[::-1]) for v in (width, height))
    strokes = [(line, width, height)]
    if mark.both and mark.on != 'ring' and not mark.under:
        strokes.append((line.mirrored(ACROSS), width[::-1], height[::-1]))
    for one, w, h in strokes:
        if h.min() >= 0:
            form = clay.raise_(form, one, w, h, mark.profile, mark.sharp, mark.taper)
        else:
            form = clay.carve(form, one, w, -h, mark.profile, mark.sharp, mark.taper, mark.lower)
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
    form = clay.smooth(form, clay.Box(*form.bounds), .15)
    for mark in FOLDS + SMALL + scales():
        form = chase(form, mark)
    return form


# ---------------------------------------------------------------- the head as metal: hollow, open to the hoop

SKIN, SKIN_LEFT = 1.0, .75             # mm, the head's wall under its softened chasing, and at least this under every cut


def hollow_head() -> m3d.Manifold:
    """The chased head less a softened copy of itself `SKIN` further in: one even wall, lobes and folds included."""
    chased = head_clay()
    core = np.maximum(gaussian_filter(chased.field, .3 / STEP) + SKIN, chased.field + SKIN_LEFT)
    core = replace(chased, field=gaussian_filter(core, .15 / STEP))
    skin, _ = clay.finish(chased)
    inside, _ = clay.finish(core)
    return repair.to_manifold(skin) - repair.to_manifold(inside)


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


def on_hoop(area, r0: float, r1: float, edge: float | None = .35) -> m3d.Manifold:
    """A flat drawing in (mm along the hoop, radians x TUBE_R round it) laid round the tube between two radii."""
    parts = [g for g in getattr(area, 'geoms', [area]) if g.area > 1e-4]
    rings = [np.asarray(q.coords)[:-1] for g in parts for q in (g.exterior, *g.interiors)]
    flat = m3d.Manifold.extrude(m3d.CrossSection(rings, m3d.FillRule.EvenOdd), r1 - r0)
    if edge:                                                                  # a cutter's straight walls need none
        flat = flat.refine_to_length(edge)

    def lay(p):
        p = np.asarray(p)
        return hoop_place(p[:, 0], p[:, 1] / TUBE_R, r0 + p[:, 2])
    solid = flat.warp_batch(lay)
    return solid if solid.volume() > 0 else flat.mirror([0, 0, 1]).translate([0, 0, r1 - r0]).warp_batch(lay)


def opening() -> Polygon:
    """One opening as pierced: a lozenge along the hoop with a rounded lobe in each corner."""
    lozenge = Polygon([(1.22, 0), (0, .74), (-1.22, 0), (0, -.74)])
    lobes = [Point(x, y).buffer(r, quad_segs=ARC) for x, y, r in ((1.16, 0, .25), (-1.16, 0, .25), (0, .57, .29), (0, -.57, .29))]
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


def lattice(s0: float, s1: float, solid) -> MultiPolygon:
    """The openings between two places of the hoop, clear of the plain areas; a remnant that would not cast stays metal."""
    one = opening()
    field = box(s0, -99, s1, 99).difference(solid)
    turn = 2 * np.pi * TUBE_R
    out = []
    for j in range(int(s0 / PITCH * 2) - 2, int(s1 / PITCH * 2) + 3):
        for k in range(CELLS_ROUND):
            y = (k + (j % 2) / 2 - CELLS_ROUND / 2) * turn / CELLS_ROUND
            cell = translate(one, j * PITCH / 2, y)
            cut = cell if field.contains(cell) else cell.intersection(field).buffer(-.24).buffer(.24, quad_segs=ARC)
            out += [g for g in getattr(cut, 'geoms', [cut]) if g.area > .45]
    return MultiPolygon(out)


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
    lines = roundel_lines(at, apart).intersection(whole.buffer(-.75))
    return plate - on_hoop(rim, r - GROOVE[1], r + .5) - on_hoop(lines, r - GROOVE[1], r + .5)


# ---------------------------------------------------------------- hinge and clasp

HINGE_MM = 4.7                         # length of the hinge across the hoop
CLASP_AT = (918 * 1.1332, 432 * 1.1332)        # the clasp's tube in view 1, px
CLASP_R, CLASP_HALF = 1.9, 5.0        # mm, the tube's radius and half length
CLASP_HOLE, CLASP_PIN = .65, .54       # mm, radii
BUTTON = (1.3, 1.0)                   # radius and depth of the recess that the pin's button lies in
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
    holes = on_hoop(lattice(.35, end - .35, plain), TUBE_R - WALL - .6, TUBE_R + 1.0, None)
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
        strap = [max(z0, -CLASP_HALF + 1.2), min(z1, CLASP_HALF - 1.2)]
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
    """The pin of view 1 (a button in the tube's mouth) and view 2 (a ball under it); the ball screws on at the bench."""
    x, y = on_plane(CLASP_AT)
    z = CLASP_HALF - BUTTON[1]
    button = m3d.Manifold.sphere(1.0, 96).scale([1, 1, .7]).translate([x, y, z + .05]) ^ upright(2, z + .05, 9)
    ball = m3d.Manifold.sphere(1.35, 96).translate([x, y, -CLASP_HALF - 1.25])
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
    bore = upright(CLASP_HOLE, -9, 9) + upright(BUTTON[0], CLASP_HALF - BUTTON[1], 9)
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
    metal = trimesh.util.concatenate([repair.from_manifold(m) for _, m in held.parts])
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
