"""Gold kada (bracelet), Metropolitan Museum of Art 446732 (15.95.33), India, 19th century: two chased animal heads that meet
at a pin clasp on a hollow hoop of pierced lozenges, hinged at the lower left.

    python agent/pieces/met446732/build.py view1.jpg out/          # from the repository's root, engine environment

The photo is the museum's view 1 (2221 x 2141). View 2 (3264 x 2448), the heads from the front, gave the folds of their faces
through the camera `view_2`, and view 3 the lines of the roundels: what was read is written below, the files are not needed.
A head is one relief over its rough form (`face.py`). Frame: mm, the hoop lies in XY as view 1 shows it, +Z to the viewer. Two versions are written, standard/ and lightweight/: `build(photo)` is the piece that was judged, `build(photo, light=True)`
the same with thinner hidden walls (`Walls`). Allow for each 2 minutes and 4.5 GB for the build, 10 more minutes and 6.7 GB for
the sign-off.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline, PchipInterpolator, make_smoothing_spline
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, zoom
from scipy.spatial import cKDTree
from shapely.affinity import rotate, scale, translate
from shapely import contains_xy
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import joints as J
import face
import repair
from bench import checklist, clay, closures, even_skin, look, rods, versions
from bench.camera import Camera, facing
from bench.live import Part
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
WIDE = [(0, 4.55), (.12, 5.0), (.35, 6.45), (.6, 6.45), (.75, 5.75), (.88, 4.95), (.95, 4.3), (1, 3.5)]    # by view 2's outline
WIDE_1 = [(0, 4.55), (.12, 5.0), (.35, 6.45), (.6, 6.35), (.75, 5.0), (.82, 3.8), (.88, 3.2), (.95, 3.5), (1, 3.3)]   # view 1's flank: view 2 shows it cut away under the muzzle
RIGHT_LARGER = (1.09, 1.03)            # the right head against the left one in view 1, along its axis and across it
SQUARE = 2.25                          # superellipse exponent of the head's section


def _plane(points) -> np.ndarray:
    return on_plane(zoom_1(points))


def head_axis(n: int) -> tuple[np.ndarray, np.ndarray]:
    p = _plane(AXIS)
    s = np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1)))
    line, at = CubicSpline(s, p), np.linspace(0, s[-1] + LONGER, n)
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
    wide, wide_1 = (PchipInterpolator(*np.array(w).T)(share) for w in (WIDE, WIDE_1))
    phi = np.linspace(0, 2 * np.pi, m, endpoint=False)
    a, b = np.cos(phi), np.sin(phi)
    half = np.where(a[None] > 0, up[:, None], down[:, None])
    across = np.where(b[None] > 0, wide_1[:, None], wide[:, None])
    r = (np.abs(a[None] / half) ** SQUARE + np.abs(b[None] / across) ** SQUARE) ** (-1 / SQUARE)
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


def back_on_the_left(points: np.ndarray) -> np.ndarray:
    """right_of, the other way."""
    to = right_of(np.vstack([np.zeros(3), np.eye(3)]))
    return np.linalg.solve((to[1:] - to[0]).T, (np.asarray(points, float) - to[0]).T).T


def mirrored(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    return trimesh.Trimesh(right_of(mesh.vertices), mesh.faces[:, ::-1], process=False)


# ---------------------------------------------------------------- the left head: chased on the clay

STEP = 0.06                            # mm, the clay's grid
HAMMER = .008                          # mm

# the museum's view 2, the heads from the front: fitted to the outline of the whole bracelet, the clasp and seven
# places of either head. The camera
# looks at the place `AT_2` of the piece, so that its middle is the photo's middle
AT_2 = np.array([-4.898, -2.933, -6.414])


def view_2() -> Camera:
    rot = np.array([[0.99701, 0.07583, 0.01527], [0.04291, -0.37806, -0.92479], [-0.06435, 0.92267, -0.38019]])
    return Camera(rot, 140.00, 4018.5, 1623.1, 1240.7, 3264, 2448)



FACE = 645, 1020                       # places along the head and round it: .033 mm, half the clay's step


LONGER = .6                            # mm the clay runs on past view 1's outline, so that the mouths meet at the cut between them


def head_clay(step: float = STEP, side: int = -1) -> clay.Clay:
    """The left head (-1), or the right one (1) in its place: the relief of `face` over its rough form, with room round it for what stands out."""
    n, m = FACE
    mesh = rough_head(n, m)
    long = _length(head_axis(400)[0])[-1]
    v = mesh.vertices.copy()
    v[:n * m] = face.modelled(v[:n * m].reshape(n, m, 3), long, side).reshape(-1, 3)
    mesh = folded_along(v, mesh.faces, n, m)
    form = clay.model(clay.Sketch(mesh), clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), step, mesh.bounds + .8 * np.array([[-1], [1]]))
    return hammered(form)


def folded_along(v: np.ndarray, faces: np.ndarray, n: int, m: int) -> trimesh.Trimesh:
    """The head's skin with every square folded along the chased line that crosses it, its shorter diagonal. Folded all one way,
    a steep edge that runs askew over the squares comes out as a stair."""
    i, j = (q.ravel() for q in np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij'))
    a, b, c, d = i * m + j, (i + 1) * m + j, (i + 1) * m + (j + 1) % m, i * m + (j + 1) % m
    first = (np.linalg.norm(v[a] - v[c], axis=1) < np.linalg.norm(v[b] - v[d], axis=1))[:, None]
    skin = np.concatenate([np.where(first, np.stack([a, b, c], 1), np.stack([a, b, d], 1)), np.where(first, np.stack([a, c, d], 1), np.stack([d, b, c], 1))])
    caps = faces[(faces >= n * m).any(1)]
    k = list(caps[0]).index(n * m)
    shared = int(caps[0][(k + 1) % 3]), int(caps[0][(k + 2) % 3])
    if any(shared in zip(t, np.roll(t, -1)) for t in skin[(skin < m).sum(1) == 2].tolist()):       # neighbours pass their common edge opposite ways
        skin = skin[:, ::-1]
    return trimesh.Trimesh(v, np.concatenate([skin, caps]), process=False)


def _length(points: np.ndarray) -> np.ndarray:
    return np.append(0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1)))


def ease(v):
    v = np.clip(v, 0, 1)
    return v * v * (3 - 2 * v)


def hammered(form: clay.Clay) -> clay.Clay:
    """The skin's small flats from the hammer: waves about a millimetre and a half long, `HAMMER` high."""
    even = gaussian_filter(form.field, .7)                                    # .04 mm: a steep wall keeps the grid's own ripple otherwise
    return replace(form, field=even + hammer(form.field.shape, form.step))


def hammer(shape: tuple, step: float) -> np.ndarray:
    noise = gaussian_filter(np.random.default_rng(1915).standard_normal(shape).astype(np.float32), .45 / step)
    noise += noise[:, :, ::-1].copy()                                         # both sides alike, like the rest of the head
    return HAMMER * noise / noise.std()


# ---------------------------------------------------------------- the head as metal: hollow, open to the hoop

SKIN, SKIN_LEFT = 1.0, .75             # mm, the head's wall under its softened chasing, and at least this under every cut
WALL = .72                             # mm of the hoop's tube: .8 between bars of .45 froze in 21 places that wanted feeding, the sign-off's limit is 16
THINNEST = .45                         # mm, what every wall and every bar of the net holds in both weights


@dataclass(frozen=True)
class Walls:
    """How thick the metal is from the outside in. The outside, the sides of the openings and the joints do not depend on it."""
    skin: float = SKIN
    least: float = SKIN_LEFT


STANDARD = Walls()                     # the signed piece, judged against the photo
# the lightweight version: the closed heads alone. The floor for 18k is .6 (engine/lighten.py KARAT_FLOORS); .03 over it for the facets.
# The hoop keeps its wall: through every opening one looks at the inside of it (bench.shown_loss)
LIGHT = Walls(skin=.70, least=.63)


SKIN_FACES = {-1: 400_000, 1: 300_000}  # outside of the left head and of the right: facets of .07 and .08 mm. At 300,000 the left one kept teeth
                                       # of .04 mm beside a chased line
INSIDE_FACES = 120_000                 # inside of either: level enough for the printer's bar


FILLET, BLUNT = .5, .22                # mm at the clasp: crevices narrower than twice the first are metal, metal thinner than twice the second is none


def fitted(form: clay.Clay, side: int) -> clay.Clay:
    """The head (-1 the left one, 1 the right) round the clasp: its own knuckle runs into it with a fillet, the other's room is cut with a
    round edge. A plain cut met the folds at a grazing angle and left blades of 0.05 to 0.14 mm. The clay is the left head's: what
    belongs to the right one is brought back to it."""
    left, right, room_l, room_r = clasp_knuckles()
    own, room = (left, room_l) if side < 0 else (right, room_r)
    lo, hi = form.bounds
    # the end of the head at the clasp, whole grid cells of it
    first = int((on_plane(CLASP_AT)[0] - 5.5 - lo[0]) / form.step)
    part = replace(form, field=form.field[first:].copy(), lo=lo + [first * form.step, 0, 0])
    points = np.stack(np.meshgrid(*(np.arange(n) * form.step + a for n, a in zip(part.field.shape, part.lo)), indexing='ij'), -1).reshape(-1, 3)

    def away(solid: m3d.Manifold) -> np.ndarray:
        mesh = repair.from_manifold(solid)
        if side > 0:
            mesh = trimesh.Trimesh(back_on_the_left(mesh.vertices), mesh.faces[:, ::-1], process=False)
        made = clay.model(clay.Sketch(mesh), clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), 2 * form.step, np.stack([part.lo - .6, hi + .6]))
        return made.distance(points).reshape(part.field.shape).astype(np.float32)
    tube, cut = away(own), away(room)

    def reach(field, by: float) -> np.ndarray:
        """mm to the form of `field` grown by `by` (shrunk where negative) and brought back by as much."""
        if by > 0:
            return by - distance_transform_edt(field < by) * form.step + .5 * form.step
        return distance_transform_edt(field > by) * form.step + by - .5 * form.step
    whole = np.minimum(part.field, tube + .02)                                  # the exact tube is joined later and covers this one
    near = ease((FILLET + .5 - np.maximum(tube, part.field)) / .4)
    joined = whole + near * np.minimum(gaussian_filter(reach(whole, FILLET), 1.0) + .03 - whole, 0)
    out = np.maximum(joined, .03 - cut)                                         # a hair wider than the exact room, which is cut later
    near = ease((1.1 - np.abs(cut)) / .4)
    out = out + near * np.maximum(gaussian_filter(reach(out, -BLUNT), 1.0) - .03 - out, 0)
    out = out + near * (gaussian_filter(out, 1.0) - out)                        # a crease sharper than the grid folds when it is thinned,
    out = out + near * hammer(form.field.shape, form.step)[first:]               # and so does a dead flat wall: the skin's own hammer marks
    fade = ease(np.arange(len(out)) * form.step / 1.0 - .3)[:, None, None]
    field = form.field.copy()
    field[first:] += (fade * (out - part.field)).astype(np.float32)
    return replace(form, field=field)


def hollow_head(walls: Walls = STANDARD, side: int = -1) -> m3d.Manifold:
    """The chased head less a softened copy of itself `walls.skin` further in: one even wall, lobes and folds included. The right
    one stands in the left one's place still."""
    chased = head_clay(side=side)
    skin, _ = clay.finish(chased)
    # true distances for the wall: the chasing left its own field steeper than that. Twice the step is enough, the core is soft
    far = clay.model(clay.Sketch(skin), clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), 2 * STEP, chased.bounds)
    thick, least = head_walls(far, walls)
    core = np.maximum(gaussian_filter(far.field, .3 / far.step) + thick, far.field + least)
    # and a whole wall behind the room that is cut for the clasp's knuckles
    core = np.maximum(core, (CLASP_R + APART_CLASP + SKIN - clasp_away(far))[..., None].astype(np.float32))
    inside, _ = clay.finish(finer(hammered(replace(far, field=gaussian_filter(core, .25 / far.step)))))
    # the muzzle's end stays solid: the wavy cut between the heads takes from it later
    end = m3d.Manifold.cube([20, 40, 40], True).translate([on_plane(CLASP_AT)[0] - APART_CLASP / 2 - .3 - SKIN_LEFT + 10, 25, 0])
    outside, _ = clay.finish(fitted(chased, side))
    return repair.to_manifold(even_skin.even(outside, SKIN_FACES[side])) - (repair.to_manifold(even_skin.even(inside, INSIDE_FACES)) - end)


def head_walls(form: clay.Clay, walls: Walls) -> tuple:
    """(wall, least wall) of a head. A lighter one keeps the standard's round the clasp, where the room cut for the other head's
    knuckle would open the hollow to the front, and on the side to the wrist, which shows deep down through the net."""
    if walls == STANDARD:
        return SKIN, SKIN_LEFT
    on = ease((clasp_away(form) - CLASP_R - APART_CLASP - 1.0) / 1.0)[..., None] * ease((off_wrist(form) - 32) / 12)
    on = on.astype(np.float32)
    return SKIN + (walls.skin - SKIN) * on, SKIN_LEFT + (walls.least - SKIN_LEFT) * on


def off_wrist(form: clay.Clay) -> np.ndarray:
    """Degrees round the head from its side to the wrist, for each cell of the grid."""
    middle = np.asarray(head_axis(400)[0], float)[:, :2]
    x, y, z = (form.lo[k] + form.step * np.arange(form.field.shape[k]) for k in range(3))
    q = np.stack(np.meshgrid(x, y, indexing='ij'), -1)
    off = q - middle[cKDTree(middle).query(q)[1]]
    down = -np.sign(off[..., 1]) * np.hypot(*np.moveaxis(off, -1, 0))
    return np.degrees(np.arctan2(np.abs(z)[None, None], down[..., None]))


def clasp_away(form: clay.Clay) -> np.ndarray:
    """mm from the clasp's axis for each column of the grid: the nearer of the clasp and the clasp as the right head has it."""
    clasp = on_plane(CLASP_AT)
    turn = np.array([right_of([[*q, 0]])[0, :2] for q in ((0, 0), (1, 0), (0, 1))])        # the clasp as the right head has it
    twin = np.linalg.solve((turn[1:] - turn[0]).T, clasp - turn[0])
    x, y = (form.lo[k] + form.step * np.arange(form.field.shape[k]) for k in (0, 1))
    return np.minimum(*(np.hypot(x[:, None] - c[0], y[None] - c[1]) for c in (clasp, twin)))


def finer(form: clay.Clay) -> clay.Clay:
    """A soft form on a grid of half the step, so that its facets stay under the printer's."""
    return replace(form, field=zoom(form.field, 2 - 1 / np.array(form.field.shape), order=1, grid_mode=False), step=form.step / 2)


def on_the_right(solid: m3d.Manifold) -> m3d.Manifold:
    return repair.to_manifold(mirrored(repair.from_manifold(solid)))


# ---------------------------------------------------------------- the pierced hoop

CELLS_ROUND, PITCH = 9, 3.42            # openings round the tube and mm along it, both by the spectrum of view 1 unrolled (phase in DRIFT)
RIM = .5                               # mm, plain edge at the split: the photo's openings run almost to it
SPLIT = .40                            # mm between the closed halves
BOW = .6                               # mm the split bows towards the long half in the middle of the tube, read on view 1
HINGE_AT = (537 * 1.1332, 1455 * 1.1332)       # middle of the split in view 1, px
PLATE_AT = (1883, 1482)                 # middle of the whole roundel at the lower right
PLATE_HALF, PLATE_WIDE = 5.35, 1.24     # mm half length along the hoop; half width in radians round the tube
PLATE_HIGH = .18                       # mm over the hoop
APART = 1.35                           # mm, how far the split roundel's halves stand off the split
ARC = 8                                # facets in a quarter of an opening's lobe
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


def bowed(solid: m3d.Manifold, s: float) -> m3d.Manifold:
    """A bar on the hoop with its cross cut at `s` bowed, as the hand-cut split is in view 1. The halves turn about the pin at the
    tube's outside, so a cut that is bowed only in the hoop's plane still opens freely."""
    at, out = hoop_place(s, 0.0, 0.0), hoop_place(s, 0.0, 1.0) - hoop_place(s, 0.0, 0.0)
    on = hoop_place(s + .1, 0.0, 0.0) - at
    on = on / np.linalg.norm(on)

    def move(p):
        p = np.asarray(p)
        near = ease(1 - np.abs((p - at) @ on) / 3.0)                               # it dies out 3 mm from the cut
        return p + (BOW * near * np.clip(1 - ((p - at) @ out / TUBE_R) ** 2, 0, 1))[:, None] * on
    return solid.warp_batch(move)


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


# the opening as views 1 and 3 show it enlarged: four points. A sharp cusp to either side of its middle; from it the rib swells in with two
# round scallops to a narrow neck, .4 wide or the investment there would break in the casting; the arm ends in a small cornered lobe. One quarter, mm, points drawn long: the rounding takes .1 off
CUSP = [(1.30, 0), (1.295, .10), (1.25, .19), (1.18, .255), (1.10, .278), (1.02, .258), (.94, .220), (.85, .205), (.76, .215), (.68, .25), (.61, .30), (.55, .325),
        (.48, .32), (.39, .315), (.29, .34), (.205, .405), (.135, .505), (.08, .615), (.035, .72), (0, .78)]
CORNER = .10                           # mm, no corner of an opening is sharper: the wax and the investment hold it
SLIM = .0                             # mm the outline stands back from CUSP on every side (negative: outside it), by the table of openings
SIDE = .045                            # mm, one side of an opening's outline


def opening(rng: np.random.Generator) -> Polygon:
    """One opening as sawn by hand: a cusp up and down, a cornered lobe at either end; no two quite alike."""
    k = 1 + np.clip(rng.normal(0, .015, 4), -.02, .02)
    q = np.array(CUSP, float)
    ring = np.vstack([q * [k[0], k[1]], (q * [-k[2], k[1]])[-2::-1], (q * [-k[2], -k[3]])[1:], (q * [k[0], -k[3]])[-2:0:-1]])
    return evened(rotate(Polygon(ring).buffer(-CORNER - SLIM).buffer(CORNER, quad_segs=ARC), np.clip(rng.normal(0, 1.2), -2, 2), origin=(0, 0)))


def evened(form: Polygon) -> Polygon:
    """The outline in sides of one length."""
    edge = form.exterior
    return Polygon([edge.interpolate(q, normalized=True) for q in np.linspace(0, 1, int(edge.length / SIDE), endpoint=False)])


def oval(at: float, grow: float = 0.0, stretch: float = 0.0) -> Polygon:
    a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    c = np.cos(a)
    return Polygon(np.stack([at + (PLATE_HALF + grow) * c + stretch * np.sign(c), (PLATE_WIDE * TUBE_R + grow) * np.sin(a)], 1))


# Where the openings lie, read in view 1 unrolled: along the hoop they stand at a half whole number of s / PITCH + along, round it at
# a half whole number of rows + round. The two sheets were bent a little askew, so the rows climb and fall: (s mm, along, round)
DRIFT_SHORT = [(2.0, -.050, .296), (8.4, -.173, .318), (14.8, -.388, .403), (21.2, -.576, .582), (27.6, -.605, .785), (34.0, -.584, .944),
               (40.4, -.620, 1.170), (46.8, -.587, 1.335)]
DRIFT_LONG = [(49.8, .289, .198), (55.8, .227, .241), (61.8, .314, .449), (67.9, .273, .537), (73.9, .271, .422), (79.9, .304, .397),
              (86.0, .393, .288), (92.0, .427, .136), (98.0, .526, -.064), (104.1, .489, -.306), (110.1, .549, -.520), (116.2, .593, -.699),
              (122.2, .451, -.798), (128.2, .258, -.922), (134.3, -.005, -1.040), (140.3, -.142, -1.146)]


# how far each opening that view 1 shows lies off that even order, mm along the hoop and round it, and its size: sawn by hand, no two alike.
# Read by read_openings.py, which lays every opening on the nearest dark one of the photo
PLACES_READ = Path(__file__).with_name('openings.json')


LAST = ' last'                         # openings.json: a shift and a size given after the borders have moved an opening; size 0, none


@lru_cache(maxsize=1)
def places_read() -> dict[str, list[float]]:
    return json.loads(PLACES_READ.read_text(encoding='utf-8')) if PLACES_READ.exists() else {}


def named_openings(s0: float, s1: float, solid, drift, off: dict) -> list[tuple[str, Polygon]]:
    """The openings between two places of the hoop where view 1 shows them, clear of the plain areas, drawn in (mm along the hoop, mm
    round it, 0 = away from the wrist); a remnant that would not cast stays metal."""
    rng = np.random.default_rng(1915 + int(s0 > 40))
    field = box(s0, -99, s1, 99).difference(solid)
    row = 2 * np.pi * TUBE_R / CELLS_ROUND
    knots, on, up = np.array(drift).T
    s = np.linspace(s0 - 3, s1 + 3, 4000)
    on, up = (make_smoothing_spline(knots, v, lam=8.0)(np.clip(s, knots[0], knots[-1])) for v in (on, up))
    phase = s / PITCH + on
    slope, pitch = -np.gradient(up, s) * row, 1 / np.gradient(phase, s)
    out = []
    for m in range(int(np.ceil(2 * phase[0])), int(2 * phase[-1]) + 1):
        x, v, lean, long = (float(np.interp(m / 2, phase, q)) for q in (s, up, slope, pitch))
        first = int(np.ceil(2 * (v - CELLS_ROUND / 2)))                       # one turn of rows, whatever the drift
        for n in range(first + (first + m) % 2, first + (first + m) % 2 + 2 * CELLS_ROUND, 2):
            y = (n / 2 - v) * row + TUBE_R * np.pi / 2                        # the photo's rows are counted from the side that faces it
            one = opening(rng)
            name = f'{int(s0 > 40)}/{m}/{n}'
            dx, dy, size = off.get(name, (0.0, 0.0, 1.0))
            one = scale(one, size * min(long / PITCH, 1.08), size, origin=(0, 0))
            cell = translate(rotate(one, np.degrees(np.arctan(lean)), origin=(0, 0)), x + dx, y + dy)
            out.append((name, cell))
    whole = {name: evened(cell) for name, cell in out if field.contains(cell)}
    for name, cell in out:                                                       # those that a border cuts, once the others stand
        if name not in whole and cell.intersection(field).area > .15 * cell.area:
            turned = [translate(f, 0, k * 2 * np.pi * TUBE_R) for f in whole.values() for k in (-1, 0, 1)]        # the drawing's seam
            one = beside_border(cell, field, [f for f in turned if f.distance(cell) < 2])
            whole |= {} if one is None else {name: evened(one)}
    last = {n: off.get(n + LAST, (0.0, 0.0, 1.0)) for n in whole}               # read_openings.py settles them where they stand
    return [(n, translate(scale(whole[n], z, z, origin='centroid'), a, b)) for n, _ in out if n in whole for a, b, z in [last[n]] if z > 0]


BAR = .5                               # mm of metal between two openings, at least
ASIDE = sorted(((a, b) for a in np.arange(-1.2, 1.21, .1) for b in np.arange(-.8, .81, .1)), key=lambda v: np.hypot(*v))


def beside_border(cell: Polygon, field, others: list) -> Polygon | None:
    """An opening that a border cuts: the same form, moved aside and made as little smaller as its neighbours allow, never a
    cut-off stump."""
    taken = unary_union([f.buffer(BAR + .01) for f in others])
    free = field.difference(taken)
    for size in (1, .9, .8, .7, .6, .5):
        one = scale(cell, size, size, origin='centroid')
        for d in ASIDE:
            moved = translate(one, *d)
            if free.contains(moved):
                return moved
    return None


def at_split(s: float) -> Polygon:
    """The plain edges of the two halves: a strip that bows with the split."""
    v = np.linspace(-30, 30, 1201)
    middle, half = s + BOW * np.sin(v / TUBE_R) ** 2, SPLIT / 2 + RIM
    return Polygon(np.r_[np.stack([middle - half, v], 1), np.stack([middle + half, v], 1)[::-1]])


def behind_the_seats(s: float) -> Polygon:
    """Where the gold behind the hinge's seats meets the tube's wall, and a hair more: an opening there would be cut off flat by it."""
    r = KNUCKLE + SEAT + SEAT_WALL
    v = np.linspace(-np.pi, np.pi, 2001) * TUBE_R
    off = TUBE_R * (1 - np.cos(v / TUBE_R)) - AXIS_DEEP
    v, half = v[np.abs(off) < r], np.sqrt(r ** 2 - off[np.abs(off) < r] ** 2) + .15
    return Polygon(np.r_[np.stack([s - half, v], 1), np.stack([s + half, v], 1)[::-1]]).buffer(0)


def all_openings(off: dict) -> list[tuple[str, Polygon]]:
    """Both halves' openings by name; `off`: how far each stands off the even order, and its size."""
    s, end = along(HINGE_AT), hoop().x[-1]
    plain = unary_union([oval(s, .1, APART), oval(along(PLATE_AT), .1), at_split(s), behind_the_seats(s)])
    both = named_openings(-UNDER, s, plain, DRIFT_SHORT, off) + named_openings(s, end + UNDER, plain, DRIFT_LONG, off)
    for _ in range(2):                                                           # twice: a stump that goes leaves its neighbours room
        both = off_the_seam(fuller(both, plain), s)
    both = off_the_collars(both)
    # the collars cover the net's ends, as in the photo; a slit of an opening that would peep out beside one stays metal
    return [(n, f) for n, f in both if f.bounds[2] > PEEPS and f.bounds[0] < end - PEEPS]


SEAM_RIM = .66                          # mm of metal between the split and an opening, on the bent tube: both edges of that rim are broken.
                                       # RIM is drawn flat, and on the wrist's side .5 mm of the drawing is .44: a neck of .38 was left


STUNTED, STUMP = 1.2, .5               # mm2: an opening smaller than this grows if it can; one still smaller than that is left out


def fuller(named: list[tuple[str, Polygon]], plain) -> list[tuple[str, Polygon]]:
    """The openings that a border made short, grown into what room there is; a stump that reads as a pinhole stays metal."""
    out = {n: f for n, f in named if f.area > STUMP}
    for name, form in sorted(out.items(), key=lambda v: v[1].area):
        if form.area > STUNTED:
            continue
        others = [translate(f, 0, k * 2 * np.pi * TUBE_R) for n, f in out.items() if n != name for k in (-1, 0, 1)]
        taken = unary_union([plain, *(f.buffer(BAR + .01) for f in others if f.distance(form) < 3)])
        tries = ((translate(scale(form, z, z, origin='centroid'), *d)) for z in np.arange(1.9, 1.04, -.05) for d in ASIDE if max(map(abs, d)) < .65)
        out[name] = next((f for f in tries if f.area < 1.9 and not f.intersects(taken)), form)
    return [(n, out[n]) for n, _ in named if n in out]


def off_the_seam(named: list[tuple[str, Polygon]], s: float) -> list[tuple[str, Polygon]]:
    """The openings beside the split moved away from it, or made a little smaller, till the rim is SEAM_RIM wide on the bent tube."""
    v = np.linspace(-np.pi, np.pi, 3000)
    ends = {g: cKDTree(hoop_place(s + BOW * np.sin(v) ** 2 + g * SPLIT / 2, v, np.full(len(v), TUBE_R))) for g in (-1, 1)}

    def rim(form, g):
        r = np.asarray(form.exterior.segmentize(.04).coords)
        return ends[g].query(hoop_place(r[:, 0], r[:, 1] / TUBE_R, np.full(len(r), TUBE_R)))[0].min()
    out = dict(named)
    for name, form in named:
        g = 1 if form.centroid.x > s else -1
        if abs(form.centroid.x - s) > 6 or rim(form, g) >= SEAM_RIM:
            continue
        others = [translate(f, 0, k * 2 * np.pi * TUBE_R) for n, f in out.items() if n != name for k in (-1, 0, 1)]
        near = unary_union([f.buffer(BAR) for f in others if f.distance(form) < 2])
        tries = (translate(scale(form, z, z, origin='centroid'), g * d, u) for z in (1, .95, .9, .85, .8, .75, .7, .65, .6)
                 for d in np.arange(0, .61, .04) for u in (0, .08, -.08, .16, -.16))
        out[name] = next((f for f in tries if not f.intersects(near) and rim(f, g) >= SEAM_RIM), None)
        if out[name] is None:
            raise ValueError(f'opening {name}: no room beside the split')
    return list(out.items())


COLLARS = (-.24, -.72), (-.20, -.64)    # where the collars end on the tube, mm from the hoop's ends: a + b cos(turn), measured on the build
TUCKED, CLEAR = .36, .24               # mm: an opening's end lies this far under a collar or this far from it. One that ended just at its
                                       # edge left a wedge of a slit, .05 mm wide, that no printer draws


def off_the_collars(named: list[tuple[str, Polygon]]) -> list[tuple[str, Polygon]]:
    """The openings that end just at a collar's edge moved along the hoop, the shortest way that leaves the bars whole."""
    end, out = hoop().x[-1], dict(named)

    def starts(form, left):
        r = np.asarray(form.exterior.segmentize(.04).coords)
        a, b = COLLARS[0 if left else 1]
        return float(((r[:, 0] if left else end - r[:, 0]) - a - b * np.cos(r[:, 1] / TUBE_R)).min())

    def good(form, left):
        return not -TUCKED < starts(form, left) < CLEAR
    for name, form in named:
        left = form.centroid.x < end / 2
        if min(form.bounds[0], end - form.bounds[2]) > 3 or good(form, left):
            continue
        others = [translate(f, 0, k * 2 * np.pi * TUBE_R) for n, f in out.items() if n != name for k in (-1, 0, 1)]
        near = unary_union([f.buffer(BAR) for f in others if f.distance(form) < 2])
        tries = sorted(((abs(d) + abs(u) + 3 * (1 - z), z, d, u) for z in (1, .95, .9, .85, .8) for d in np.arange(-.64, .65, .04)
                        for u in (0, .06, -.06, .12, -.12)))
        out[name] = next((f for _, z, d, u in tries for f in [translate(scale(form, z, z, origin='centroid'), d, u)]
                          if good(f, left) and not f.intersects(near)), None)
        if out[name] is None:
            raise ValueError(f'opening {name}: no room beside the collar')
    return list(out.items())


UNDER, PEEPS = .75, .7                 # mm: how far the net runs on under the collars; how much of an opening shows beside one, at least
PAST = .4                              # mm a cutter runs past the wall on both sides
WORN, WORN_DEEP = .09, .26             # mm, an opening's edge slopes back this much over this depth. The photo's bars are .38 wide on their lit crest
                                       # (75 places in view 1); broken at 45 degrees ours showed their whole .56 as one bright band. This
                                       # flank is steep enough to lie in shadow, and the bar under it keeps its strength
WORN_ROUND = .045                      # mm, each of the four facets that round the corner between the flank and the sawn side


def pierced(cells: list[Polygon]) -> m3d.Manifold:
    """The cutters of the openings, bent to the tube: narrower inside as the tube's circle is, with a broken outer edge."""
    lean = np.arctan2(WORN, WORN_DEEP)                                            # where the flank begins it is worn round, no crease
    turn = np.cumsum([WORN_ROUND * np.array([np.sin(a), np.cos(a)]) for a in lean * np.array([.24, .48, .70, .88])], axis=0)
    start = TUBE_R - WORN_DEEP - 2 * WORN_ROUND
    top = turn[-1, 0] + (TUBE_R + .02 - start - turn[-1, 1]) * np.tan(lean)
    depth = np.array([TUBE_R - WALL - PAST, start, *(start + turn[:, 1]), TUBE_R + .02, TUBE_R + PAST])
    wider = np.array([0, 0, *turn[:, 0], top, top])
    out = []
    for form in cells:
        ring = np.asarray(form.exterior.coords)[:-1]
        if form.exterior.is_ccw is False:
            ring = ring[::-1]
        t = np.roll(ring, -1, 0) - np.roll(ring, 1, 0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        normal, near = np.stack([t[:, 1], -t[:, 0]], 1), cKDTree(ring)
        body = m3d.Manifold.extrude(m3d.CrossSection([ring]), 1.0, len(depth) - 2)

        def bent(p, near=near, normal=normal):
            p = np.asarray(p)
            k = np.rint(p[:, 2] * (len(depth) - 1)).astype(int)
            q = p[:, :2] + normal[near.query(p[:, :2])[1]] * wider[k][:, None]
            return hoop_place(q[:, 0], q[:, 1] / TUBE_R, depth[k])
        solid = body.warp_batch(bent)
        if solid.volume() < 0:
            solid = body.mirror([0, 0, 1]).translate([0, 0, 1]).warp_batch(lambda p, f=bent: f(np.asarray(p) * [1, 1, -1] + [0, 0, 1]))
        out.append(solid)
    return m3d.Manifold.batch_boolean(out, m3d.OpType.Add)


# the roundel's engraved line, left half, read on the enlargement of view 3 (box 1100, 1660, factor 2.5); its middle is x = 580
ROUNDEL_UP = [(580, 655), (300, 665), (148, 692), (165, 560), (215, 420), (290, 290), (372, 188), (402, 238), (310, 350), (252, 480),
              (240, 592), (330, 595), (470, 570), (535, 530), (538, 455), (480, 430), (372, 425), (362, 350), (498, 343), (510, 215), (580, 178)]
ROUNDEL_DOWN = [(580, 775), (350, 795), (132, 845), (137, 1000), (187, 1170), (280, 1310), (420, 1378), (490, 1380), (522, 1310), (520, 1150),
                (505, 1012), (420, 990), (330, 1030), (325, 1105), (400, 1140), (440, 1180), (425, 1240), (330, 1195), (237, 1080), (203, 930),
                (350, 885), (580, 870)]
CHASED = (.23, .18)                    # mm, half width and depth of a chased line: soft shoulders, as view 3 shows them, no channel
PLATE_RIM, PLATE_SOFT = .48, .40       # mm from the plate's edge: its rim line, and how far the edge swells up from the hoop
PLATE_MESH = .04                       # mm


def roundel_lines(at: float, apart: float) -> np.ndarray:
    """Points close together on the two closed lines of the roundel, on the hoop's skin."""
    out = []
    for side, half in ((-1, ROUNDEL_UP), (1, ROUNDEL_DOWN)):
        p = np.array(half, float)
        whole = np.vstack([p, np.stack([1160 - p[::-1, 0], p[::-1, 1]], 1)[1:-1]])
        s = at + side * apart + (whole[:, 1] - 722) / 740 * .92 * PLATE_HALF
        v = np.arcsin(np.clip((whole[:, 0] - 580) / 500, -1, 1) * np.sin(PLATE_WIDE)) * TUBE_R
        ring = LineString(np.stack([s, v], 1)[np.r_[:len(s), 0]]).segmentize(.05)
        ring = gaussian_filter1d(np.array(ring.coords)[:-1], 4, axis=0, mode='wrap')
        out.append(np.array(LineString(ring[np.r_[:len(ring), 0]]).segmentize(.02).coords))
    return np.vstack(out)


def roundel(at: float, apart: float = 0.0) -> m3d.Manifold:
    """A raised oval plate that swells out of the hoop, with its rim line and its chased line: one height over the hoop's skin
    at every place, so that no line has a wall and no edge stands up."""
    whole = oval(at, stretch=apart)
    s0, v0, s1, v1 = whole.bounds
    s, v = (np.linspace(a - .2, b + .2, int((b - a + .4) / PLATE_MESH)) for a, b in ((s0, s1), (v0, v1)))
    at_s, at_v = np.meshgrid(s, v, indexing='ij')
    q = np.stack([at_s.ravel(), at_v.ravel()], 1)
    edge = cKDTree(np.array(whole.exterior.segmentize(.02).coords)).query(q)[0] * np.where(contains_xy(whole, q[:, 0], q[:, 1]), 1, -1)
    lines = roundel_lines(at, apart)
    inner = whole.buffer(-PLATE_RIM - 1.6 * CHASED[0])
    line = cKDTree(lines[contains_xy(inner, lines[:, 0], lines[:, 1])]).query(q)[0]
    near = np.minimum(np.abs(edge - PLATE_RIM), line) / CHASED[0]
    sunk = .06                                                                  # the edge starts this far under the skin
    high = -sunk + (PLATE_HIGH + sunk) * np.sin(np.pi / 2 * np.clip(edge / PLATE_SOFT, 0, 1)) \
        - CHASED[1] * np.cos(np.pi / 2 * np.clip(near, 0, 1)) ** 2 * (np.clip((np.abs(q[:, 0] - at) - KNUCKLE - SEAT - .35) / .7, 0, 1) if apart else 1)
    # beside the hinge the lines run out before the cut for the barrels: a ridge as thin as 0.08 mm stood between
    n, m = at_s.shape
    k = np.arange(n * m).reshape(n, m)
    a, b, c, d = k[:-1, :-1].ravel(), k[1:, :-1].ravel(), k[1:, 1:].ravel(), k[:-1, 1:].ravel()
    high = gaussian_filter(high.reshape(n, m), 1.2).ravel()
    along_line = np.abs(high[a] - high[c]) <= np.abs(high[b] - high[d])            # each square is folded along the line, not across: no saw teeth
    top = np.concatenate([np.where(along_line[:, None], np.stack(u, 1), np.stack(w, 1)) for u, w in (((a, b, c), (a, b, d)), ((a, c, d), (b, c, d)))])
    rim = np.concatenate([k[:, 0], k[-1, 1:], k[-2::-1, -1], k[0, -2:0:-1]])
    nxt = np.roll(rim, -1)
    faces = np.concatenate([top, top[:, ::-1] + n * m, np.stack([nxt, rim, rim + n * m], 1), np.stack([nxt, rim + n * m, nxt + n * m], 1)])
    points = np.concatenate([hoop_place(q[:, 0], q[:, 1] / TUBE_R, TUBE_R + high), hoop_place(q[:, 0], q[:, 1] / TUBE_R, np.full(n * m, TUBE_R - .4))])
    if trimesh.Trimesh(points, faces, process=False).volume < 0:
        faces = faces[:, ::-1]
    slab = m3d.Manifold(m3d.Mesh(points.astype(np.float32), faces.astype(np.uint32)))
    if slab.status() != m3d.Error.NoError:
        raise ValueError(f'roundel: not a solid ({slab.status()})')
    return slab ^ on_hoop(whole.buffer(.02), TUBE_R - .39, TUBE_R + .5)


# ---------------------------------------------------------------- hinge and clasp

HINGE_MM = 5.5                         # length of the hinge across the hoop, .71 of the tube: as wide as its skin stands over the pin
KNUCKLE = 1.3                          # mm, its radius; .5 of wall round the pin's hole is asked of cast gold (cast.wall.hinge_tube)
AXIS_DEEP = 1.15                       # mm the pin lies under the hoop's skin: a seat round it then meets the skin at 44 degrees, broken by FLARE. A pin that
                                       # lies a whole knuckle deep cuts the skin at a grazing angle, down to a blade
FLARE = .30                            # mm of the seats' edge broken at the skin
SEAT, SEAT_WALL = .30, .65             # mm between a knuckle and the other half's seat; solid gold behind the seat
CLASP_AT = (918 * 1.1332, 432 * 1.1332)        # the clasp's tube in view 1, px
CLASP_R, CLASP_HALF = 1.95, 5.2       # mm, the tube's radius and half length
CLASP_HOLE, CLASP_PIN = .76, .68       # mm, radii
POST, PITCH_POST, THREAD = 1.2, .25, .10    # mm: M1.2 coarse, right-handed, and the depth of it that is drawn; .04 of play all round
POST_LONG = 1.65                       # mm of thread in the ball, 1.4 times its width: .6 mm of gold stays whole under the drill
CLASP_LOW = .5                         # mm the tube's middle lies off the hoop's, to view 1's side: in view 2, from the other side, its
                                       # mouth ends level with the heads at z = -4.7, and the pin's ball shows under them at 6.9
REMARKS = ('FOR THE CUSTOMER: the heads will turn under a loose wrist; order the inside size close.',        # printed on the spec sheet
           'FOR THE CUSTOMER: to open, unscrew the ball under the clasp (right-handed), draw the pin out upwards, swing the long half away.',
           'FOR THE GOLDSMITH: cast the two halves, the clasp pin and its ball, four files. Hinge pin: 18k drawn wire, riveted at both ends, not cast.',
           'Clasp pin: turn its end to 1.2 mm, 1.65 long, and cut M1.2 x 0.25 right-handed up to the shoulder; no saw cut. Ball: drill 0.95, 1.8 deep, tap M1.2.',
           'The square under the pin\'s button sits in the square seat of the tube and keeps the pin from turning with its ball: file the seat true, never round.',
           'Cast play: 0.30 mm beside every knuckle of hinge and clasp, 0.08 round the clasp pin. Closer: leave the knuckles full and file each to 0.10 at the bench.',
           'Screw the ball up hard against the pin\'s shoulder with one drop of medium thread lock: that keeps it from working loose, and a firm turn by hand opens it.')
RIM_FILED, RIM_UNEVEN = .13, .05        # mm taken off the outer edge of the tube's mouths, and how far their rims rise and fall
BUTTON = (1.46, 2.1)                  # radius and depth of the recess that the pin's button lies in
KEY, KEY_DEEP, KEY_PLAY = 1.46, .62, .07   # mm: the square under the button, across its flats; its height; the air to its seat on every side. A pin
                                       # round all over turns with its ball and never lets go of it
STRAP, STRAP_1 = 2.9, 1.7              # mm, how far the straps that root the knuckles reach to either side: the muzzles cover them
MEET = .42                             # mm between the two muzzles along the hoop: .3 or more square to the wavy cut
APART_CLASP = .30                      # mm between the knuckles, and between a knuckle and the other head


@lru_cache(maxsize=1)
def hinge_joint() -> J.Joint:
    """The pin and the places of the three knuckles, across the hoop at the split; the knuckles are drawn here, set into the hoop's skin."""
    return J.hinge(HINGE_MM, 18, scale='rivet', leaf_len=2.2).placed(hinge_frame())


def hinge_frame() -> np.ndarray:
    """The hinge's own x (across the hoop), y (from the short half to the long one) and z (out), and where its pin lies."""
    s = along(HINGE_AT)
    at, out = hoop_place(s, 0.0, TUBE_R - AXIS_DEEP), hoop_place(s, 0.0, 1.0) - hoop_place(s, 0.0, 0.0)
    on = np.cross(out, [0, 0, 1])                                             # joint Y: from the short half to the long one
    on = on if on @ (hoop_place(s + .1, 0, 0) - hoop_place(s, 0, 0)) > 0 else -on
    turn = np.stack([np.cross(on, out), on, out], 1)
    return np.column_stack([turn, at])


def across(r: float, x0: float, x1: float, soft: float = 0.0) -> m3d.Manifold:
    """A round body on the hinge's axis from x0 to x1, its rims rounded by `soft`."""
    a = np.linspace(0, np.pi / 2, 7)
    rim = np.stack([r - soft + soft * np.sin(a), soft - soft * np.cos(a)], 1) if soft else np.array([[r, 0.0]])
    half = np.vstack([[0, 0], rim, (rim * [1, -1] + [0, x1 - x0])[::-1], [0, x1 - x0]])
    return m3d.Manifold.revolve(m3d.CrossSection([half]), 128).translate([0, 0, x0]).rotate([0, 90, 0])


def flared(seat: m3d.Manifold, edge: float = FLARE) -> m3d.Manifold:
    """A seat on the hinge's own axis, opened in a soft round where it nears the hoop's skin: no sharp edge there, and no crease."""
    def move(p):
        p = np.array(p)
        under = TUBE_R - np.hypot(p[:, 0], p[:, 2] + TUBE_R - AXIS_DEEP)
        r = np.hypot(p[:, 1], p[:, 2])
        out = .07 * np.logaddexp(0, (edge - under) / .07)
        by = 1 + 2 * edge * np.tanh(out / (2 * edge)) * ease((r - .5) / .5) / np.maximum(r, .5)
        return np.stack([p[:, 0], p[:, 1] * by, p[:, 2] * by], 1)
    return seat.refine_to_length(.05).warp_batch(move)


def hinge_pin() -> m3d.Manifold:
    """The joint's pin; its riveted ends, which stay in sight at the flanks, are hammered round."""
    pin = hinge_joint().body('pin').solid
    flat = np.linalg.inv(np.vstack([np.column_stack([hinge_frame()[:, :3], hinge_frame()[:, 3]]), [0, 0, 0, 1]]))[:3]
    long = pin.transform(flat).bounding_box()[3]
    return pin ^ across(hinge_joint().dims['head_d'] / 2, -long, long, soft=.35).transform(hinge_frame())


def hinge_sides() -> dict[str, tuple[m3d.Manifold, m3d.Manifold]]:
    """{'a' short half, 'b' long half: (its knuckles, what is cut from it)}: a seat round each knuckle of the other half, concentric with
    the pin and with the knuckle's rounded rim, and at both flanks a round dish where the pin's end is riveted and stays in sight."""
    dims = hinge_joint().dims
    gap, half = SEAT, HINGE_MM / 2
    one = (HINGE_MM - 2 * gap) / 3
    spans = {'a': [(-half, one - half), (half - one, half)], 'b': [(-one / 2, one / 2)]}
    bore = across(dims['hole'] / 2, -9, 9)
    dish = flared(across(KNUCKLE + .1, half, 5), .1) + flared(across(KNUCKLE + .1, -5, -half), .1)
    out = {}
    for own, other in ('ab', 'ba'):
        knuckles = m3d.Manifold.batch_boolean([across(KNUCKLE, *v, soft=.15) for v in spans[own]], m3d.OpType.Add) - bore
        ends = [(x0 - (gap if x0 > -half else 9), x1 + (gap if x1 < half else 9)) for x0, x1 in spans[other]]
        seats = m3d.Manifold.batch_boolean([flared(across(KNUCKLE + SEAT, max(v[0], -5), min(v[1], 5), soft=.15 + SEAT)) for v in ends], m3d.OpType.Add)
        out[own] = knuckles.transform(hinge_frame()), (seats + dish + bore).transform(hinge_frame())
    return out


EDGE = .25                             # mm, the split's outer edges are broken: the bow makes them 73 degrees sharp in places


def split_edges() -> m3d.Manifold:
    """What is taken off both outer edges of the split, at 45 degrees."""
    s, half = along(HINGE_AT), SPLIT / 2 + EDGE
    def coned(p):
        p = np.asarray(p)
        off, share = (p[:, 2] - .5) * 2 * half, np.hypot(p[:, 0], p[:, 1])
        return hoop_place(s + off, np.arctan2(-p[:, 1], p[:, 0]), share * (TUBE_R - (half - np.abs(off))))
    ring = np.asarray(m3d.CrossSection.circle(1, STEPS_ROUND).to_polygons()[0])
    waist = m3d.Manifold.extrude(m3d.CrossSection([ring]), 1.0, 9).warp_batch(coned)
    return bowed((rod(TUBE_R + .5, s - half + .01, s + half - .01) - waist).refine_to_length(.4), s)


def sawn(form: Polygon) -> Polygon:
    """The opening as it is cut: it ends .3 mm under a collar. Cut on, it left slits inside the head between the tube's end and the head's wall."""
    end = hoop().x[-1]
    if min(form.bounds[0], end - form.bounds[2]) > 3:
        return form
    left = form.centroid.x < end / 2
    a, b = COLLARS[0 if left else 1]
    y = np.linspace(form.bounds[1] - 1, form.bounds[3] + 1, 60)
    edge = a + b * np.cos(y / TUBE_R) - .3
    near, far = (edge, np.full(60, 20.)) if left else (end - edge, np.full(60, end - 20))
    kept = form.intersection(Polygon(np.r_[np.stack([near, y], 1), np.stack([far, y], 1)[::-1]]))
    return evened(max(getattr(kept, 'geoms', [kept]), key=lambda g: g.area))


# what breaks the inner corner of the split in the short half and in the long one: its side, and its middle from the pin (along the hoop, out), mm
GROOVE = {'a': (.6, .48, -2.25), 'b': (.78, .55, -2.18)}


def halves_of_hoop() -> tuple[m3d.Manifold, m3d.Manifold]:
    """The pierced tube with its two roundels, split at the hinge: the short half (left head) and the long one."""
    s, end, plate_at = along(HINGE_AT), hoop().x[-1], along(PLATE_AT)
    holes = pierced([sawn(form) for _, form in all_openings(places_read())])
    tube = rod(TUBE_R, -1.2, end + 1.2) - rod(TUBE_R - WALL, -3, end + 3) - holes
    hollow = unary_union([oval(s, -.7, APART).difference(box(s - 3.7, -99, s + 3.7, 99)), oval(plate_at, -.7)])
    tube -= on_hoop(hollow, TUBE_R - WALL - .3, TUBE_R - WALL + PLATE_HIGH - .05)          # behind the plates: one even wall
    solid = across(KNUCKLE + SEAT + SEAT_WALL, -9, 9).transform(hinge_frame()) ^ rod(TUBE_R, s - 4, s + 4)          # gold behind the seats

    def broken(size: float, y: float, z: float) -> m3d.Manifold:
        """What breaks the corner between that gold's inside and the split."""
        groove = m3d.Manifold.cube([18, size, size], True).rotate([45, 0, 0]).translate([0, y, z])
        return groove.transform(hinge_frame()) ^ rod(TUBE_R - WALL, s - 4, s + 4)

    body = tube + solid + roundel(s, APART) - split_edges() + roundel(plate_at)
    made = hinge_sides()

    def side(which: str, reach: m3d.Manifold) -> m3d.Manifold:
        knuckles, cut = made[which]
        return (body ^ bowed(reach.refine_to_length(.4), s)) - broken(*GROOVE[which]) - (cut ^ rod(9, s - 4, s + 4)) + knuckles
    return side('a', rod(9, -2, s - SPLIT / 2)), side('b', rod(9, s + SPLIT / 2, end + 2))


def upright(r: float, z0: float, z1: float) -> m3d.Manifold:
    x, y = on_plane(CLASP_AT)
    return m3d.Manifold.cylinder(z1 - z0, r, r, 120).translate([x, y, z0 + CLASP_LOW])


def wave(_, y, z) -> np.ndarray:
    """The line where the muzzles meet, mm to the right: a hand-cut one, not straight."""
    return .20 * np.sin(1.25 * y + .6) + .10 * np.sin(1.5 * z + .5 * y)


def clasp_knuckles() -> tuple[m3d.Manifold, m3d.Manifold, m3d.Manifold, m3d.Manifold]:
    """(left head's knuckle, right head's two, room cut from the left head, room cut from the right head)."""
    third = (2 * CLASP_HALF - 2 * APART_CLASP) / 6
    x, y = on_plane(CLASP_AT)

    def tube(z0: float, z1: float) -> m3d.Manifold:
        """A knuckle; an end that is a mouth of the clasp has its outer edge filed off and is a little uneven, as by hand."""
        a, b = (RIM_FILED if abs(z) == CLASP_HALF else 0 for z in (z0, z1))
        low = [[1.2, z0], [CLASP_R - a, z0]] + ([[CLASP_R, z0 + a]] if a else [])
        high = ([[CLASP_R, z1 - b]] if b else []) + [[CLASP_R - b, z1], [1.2, z1]]
        body = m3d.Manifold.revolve(m3d.CrossSection([np.array([[0, z0], *low, *high, [0, z1]])]), 120)

        def uneven(p):
            p = np.array(p)
            turn = np.arctan2(p[:, 1], p[:, 0])
            p[:, 2] += np.where(CLASP_HALF - np.abs(p[:, 2]) < .5, RIM_UNEVEN * (np.sin(2 * turn + .8) + .5 * np.sin(3 * turn)), 0) * np.sign(p[:, 2])
            return p
        return body.warp_batch(uneven).translate([x, y, CLASP_LOW])

    def rooted(side: int, z0: float, z1: float) -> m3d.Manifold:
        """A knuckle and the strap that roots it in its head, lower than the tube's open end."""
        strap = [max(z0, -STRAP), min(z1, STRAP_1)]
        if strap[1] <= strap[0]:                                                  # the muzzle itself holds this one
            return tube(z0, z1)
        root = m3d.Manifold.cube([3.0, 2.4, strap[1] - strap[0]]).translate([x + side * 1.5 - 1.5, y - .6, strap[0] + CLASP_LOW])
        return tube(z0, z1) + root
    outer = [(-CLASP_HALF, -third - APART_CLASP), (third + APART_CLASP, CLASP_HALF)]
    left, right = rooted(-1, -third, third), rooted(1, *outer[0]) + rooted(1, *outer[1])
    big = CLASP_R + APART_CLASP

    def beyond(side: int) -> m3d.Manifold:
        """What lies past the line where the muzzles meet, so that they never touch: 1 right of it, -1 left."""
        block = m3d.Manifold.cube([4.0, 20, 20], True).translate([side * (2.0 - MEET / 2), 0, 0]).refine_to_length(.5)

        def move(p):
            p = np.asarray(p)
            worn = .08 * np.sin(3.3 * p[:, 1] + .9) * (side > 0)                    # the left snout's edge is wavy besides
            return p + np.stack([x + .03 + wave(*p.T) + worn, np.full(len(p), y + 5), np.zeros(len(p))], 1)
        return block.warp_batch(move)
    room_left = upright(big, outer[0][0] - 9, -third) + upright(big, third, 9) + beyond(1)
    room_right = upright(big, -third - APART_CLASP, third + APART_CLASP) + beyond(-1)
    return left, right, room_left, room_right


def square(across_flats: float, z0: float, z1: float) -> m3d.Manifold:
    """A square body on the clasp's axis, its corners rounded; its sides lie along the hoop and across it."""
    x, y = on_plane(CLASP_AT)
    flat = box(-across_flats / 2, -across_flats / 2, across_flats / 2, across_flats / 2).buffer(-.15).buffer(.15, quad_segs=24)
    return m3d.Manifold.extrude(m3d.CrossSection([np.asarray(flat.exterior.coords)[:0:-1]]), z1 - z0).translate([x, y, z0 + CLASP_LOW])


def mouth(side: int) -> m3d.Manifold:
    """The recess in an end of the clasp's tube, with the square seat in its floor. The floor slopes down to the pin: a level one mirrors like the rim and the ring reads
    twice as thick as the photo's."""
    x, y = on_plane(CLASP_AT)
    slope = m3d.Manifold.cylinder(.5, 1.26, BUTTON[0], 120) + m3d.Manifold.cylinder(9, BUTTON[0], BUTTON[0], 120).translate([0, 0, .5 - 1e-3])
    slope = slope.translate([0, 0, CLASP_HALF - BUTTON[1]])
    seat = square(KEY + 2 * KEY_PLAY, CLASP_HALF - BUTTON[1] - KEY_DEEP - KEY_PLAY, CLASP_HALF - BUTTON[1] + .1).translate([-x, -y, -CLASP_LOW])
    return ((slope + seat) if side > 0 else (slope + seat).rotate([180, 0, 0])).translate([x, y, CLASP_LOW])


def clasp_pin() -> m3d.Manifold:
    """The pin of view 1 (a button in the tube's mouth): a square under the button keeps it from turning, the button lies on the mouth's floor, its shoulder ends level with the ball's
    top, and the threaded end holds the ball. It is drawn out upwards once the ball is off. Both mouths of the tube are alike, so the
    pin goes in from either side: view 1 shows it one way, view 2 the other."""
    x, y = on_plane(CLASP_AT)
    z = CLASP_HALF - BUTTON[1]
    top = z + .05 + BUTTON[1] - .82
    foot = (upright(1.2, z + .05, z + .51) + m3d.Manifold.cylinder(.28, 1.2, .92, 120).translate([x, y, z + .5 + CLASP_LOW]))     # no sharp rim under it
    button = upright(.92, z + .05, top) + foot + square(KEY, z + .05 - KEY_DEEP, z + .1) + (m3d.Manifold.sphere(.92, 96).scale([1, 1, .7]).translate([x, y, top + CLASP_LOW]) ^ upright(2, top, 9))
    return upright(CLASP_PIN, SHOULDER, z + .2) + button + post()


SHOULDER = -CLASP_HALF - .1            # mm from the tube's middle: where the pin's shaft ends and the ball begins


def cast_pin() -> m3d.Manifold:
    """The clasp pin as it is cast: its shaft runs on at full width where the thread is cut later."""
    whole = clasp_pin() ^ upright(3, SHOULDER + .01, 9)
    return whole + upright(CLASP_PIN, SHOULDER - POST_LONG, SHOULDER + 1)


def post(play: float = 0.0) -> m3d.Manifold:
    """The pin's threaded end; with `play` the room for it in the ball, the thread cut wider all round."""
    x, y = on_plane(CLASP_AT)
    screw = rods.threaded_post(POST + 2 * play, SHOULDER + .3, SHOULDER - POST_LONG - 3 * play, PITCH_POST, THREAD, plain=.5)
    return repair.to_manifold(screw).translate([x, y, CLASP_LOW])


def clasp_ball(tapped: bool = True) -> m3d.Manifold:
    """The ball of view 2 under the clasp, screwed on the pin. Not `tapped`: as it is cast, with a centre mark for the drill."""
    x, y = on_plane(CLASP_AT)
    ball = m3d.Manifold.sphere(1.6, 160).scale([1.31, 1.31, 1]).translate([x, y, -CLASP_HALF - .98 + CLASP_LOW]) ^ upright(3, -20, SHOULDER - .02)
    mark = m3d.Manifold.cylinder(.35, .05, .4, 48).translate([x, y, SHOULDER - .36 + CLASP_LOW])
    return ball - (post(.04) if tapped else mark)


@lru_cache(maxsize=1)
def bodies(walls: Walls = STANDARD) -> tuple[m3d.Manifold, m3d.Manifold]:
    """The two castings in the closed position."""
    end = hoop().x[-1]
    left = hollow_head(walls, -1) - rod(TUBE_R - WALL, -4.0, 1)
    right = on_the_right(hollow_head(walls, 1)) - rod(TUBE_R - WALL, end - 1, end + 4.0)
    short, long = halves_of_hoop()
    knuckle_l, knuckle_r, room_l, room_r = clasp_knuckles()
    bore = upright(CLASP_HOLE, -9, 9) + mouth(1) + mouth(-1)
    # the head's softened fillet holds a rough copy of the tube, which broke through the exact one in specks at its filed upper
    # mouth; the lower one is grown into the head
    free = upright(CLASP_R + .1, CLASP_HALF - .6, CLASP_HALF + 1)
    left, right = left - room_l + knuckle_l, right - room_r - free + knuckle_r
    halves = short + left - bore, long + right - bore
    return tuple(whole(h) for h in halves)


def whole(half: m3d.Manifold) -> m3d.Manifold:
    """The casting without the grains of no volume that a boolean leaves; a real loose part is an error."""
    if half.status() != m3d.Error.NoError or half.volume() <= 0:
        raise ValueError(f'no casting: {half.status()}, {half.volume():.3f} mm3')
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
OPENS, OPENS_WAY = 90.0, -1             # degrees the long half turns about the hinge's pin, and which way about +Z
MOUTH = 55.2                           # mm between the heads when it is open: as wide as the wrist opening itself
SHORT, LONG, BALL = 'short half with the left head', 'long half with the right head', 'clasp ball'


def assembly(walls: Walls = STANDARD) -> model.Piece:
    """The two castings and their two pins, and what holds what."""
    short, long = bodies(walls)
    pins = [('hinge pin', hinge_pin()), ('clasp pin', clasp_pin()), (BALL, clasp_ball())]
    about = (0.0, 0.0, OPENS_WAY), 0.0, OPENS, tuple(hinge_frame()[:, 3])
    opening = model.Hinge(J.Motion('rotate', *about), (LONG, 'hinge pin'), removed=('clasp pin', BALL),
                          mouth_at=(*on_plane(CLASP_AT), CLASP_LOW), mouth_mm=MOUTH)
    thread = closures.Thread('clasp pin', BALL, PITCH_POST, (*on_plane(CLASP_AT), SHOULDER + CLASP_LOW), (0, 0, -1))
    # no link ball to short half: its middle knuckle is held by the pin and the long half's knuckles round it, which `opens.py` proves
    return model.Piece('bangle_hinged', [(SHORT, short), (LONG, long)], inside_width(short + long), WRIST_WIDE, hardware=pins,
                       links=[(LONG, 'hinge pin'), (LONG, SHORT), (BALL, 'clasp pin'), (BALL, LONG)], hinges=[opening],
                       closures=[closures.Closure('clasp', (BALL,), holds='thread', thread=thread)], pins=[closures.Pin('clasp pin', (0, 0, 1))])


def inside_width(metal: m3d.Manifold) -> float:
    """The widest way across the wrist opening, on the metal."""
    p = repair.from_manifold(metal).vertices
    x = p[abs(p[:, 1]) < 3, 0]
    return float(x[x > 0].min() - x[x < 0].max())


# ---------------------------------------------------------------- the parts of the live bench

LOOK_STEP = .15                        # mm, the clay's grid for a look: 5 s for the head, a minute at STEP


def heads_part(step: float) -> trimesh.Trimesh:
    """Both heads' chased skin, trimmed where the muzzles meet. Solid: the hollow inside is not seen."""
    skin, twin = (repair.to_manifold(clay.finish(head_clay(step, side))[0]) for side in (-1, 1))
    _, _, room_l, room_r = clasp_knuckles()
    return trimesh.util.concatenate([repair.from_manifold(skin - room_l), repair.from_manifold(on_the_right(twin) - room_r)])


def hoop_part() -> m3d.Manifold:
    return m3d.Manifold.compose(list(halves_of_hoop()))


def clasp_part() -> m3d.Manifold:
    left, right, *_ = clasp_knuckles()
    return left + right


def pins_part() -> m3d.Manifold:
    return hinge_pin() + clasp_pin() + clasp_ball()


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
    held = replace(held, parts=[(name, m.simplify(CRUMB)) for name, m in held.parts])       # one mesh in the model and in its casting file
    metal = trimesh.util.concatenate([repair.from_manifold(m) for _, m in held.parts])
    pins = tuple((name, repair.from_manifold(m)) for name, m in held.hardware)
    castings = [*held.parts, ('clasp pin', cast_pin()), (BALL, clasp_ball(tapped=False))]
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=2, design='met446732', bangle=True, length_mm=INSIDE_MM,
                            hollow='heads and hoop, thinnest at the bars of the net', wall_mm=THINNEST)
    return Piece(metal, [], order, view_1(), [], pins, held, remarks=REMARKS,
                 castings=tuple((name, repair.from_manifold(m)) for name, m in castings))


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
