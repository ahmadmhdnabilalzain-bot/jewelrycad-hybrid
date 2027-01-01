"""Stamp seal, Metropolitan Museum of Art 453205 (1983.135.11), attributed to Turkey, 18th century: a round plate cut with
writing round a star of lines, on a flat stem that narrows to a drilled ball.

    python agent/pieces/met453205/build.py cut DP299947.jpg front.png      # the museum's picture -> the cut-out used here
    python agent/pieces/met453205/build.py front.png out/ [light]          # from the repository's root, engine environment

The original is silver; this one is 22k gold. The writing is `writing.marks`: the photo's own cuts, checked on the finished
metal by bench.traced. Plate, stem and ball were read on the side view (DP304313), whose tilt the face's ellipse gives.
Two frames, mm. On the face: x right, y up, z towards the viewer, the face at 0. The piece as it hangs: +Y up the stem,
+Z along the hole through the ball.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import shapely
import trimesh
from PIL import Image
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from skimage import measure
from skimage.morphology import disk, skeletonize

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[3] / 'engine')]
import edges
import seats
import writing
from bench import graver, look, traced
from bench.bail import Bail
from bench.camera import facing
from bench.checklist import Order
from bench.piece import Piece, own_photo
from bench.sizes import size

PHOTO_MARK = '1720x1700:00f0005c05de0cb714cf2f19551125156553265922770c930ccf018e027800e007003e807a20f208cb30d0e6aa24d2289aac8924cc88d324e2307a3039800f00'
WHOLE_MARK = '3909x3423:0000000000000000000000e000b001700370043002b0006000c00000000000000000000000000000010007000f000c8018800a000d000e000300000000000000'      # the same, not cut down: photo.yaml
K, MIDDLE = writing.PX_PER_MM, (860.0, 832.0)
LOOKS_UP = 10.0                          # degrees: the photo sees the plate's lower side, and the ring 1.5 % flat
MARGIN = 0.32                            # mm from the border line to the plate's edge
PLATE = size('plate')
STAR = 0.24                              # how hollow a struck star's side is on the photo, part of its length
EDGE = 0.18                              # the plate's edges are eased by this
# The handle, read on both of the museum's other pictures (DP304313, sf1983-135-11b), each solved from the writing on the face:
# the edges of the stem's narrow side stand on both, so they are placed by crossing the two views. mm under the face.
WIDE = [(0, 4.5), (6.3, 4.6), (7.2, 4.95), (8.75, 5.85), (9.15, 5.78), (11, 4.87), (13, 3.84), (15.5, 2.78), (18, 2.06), (20.5, 1.7), (24, 1.75)]      # from the middle to the narrow side both pictures show
OTHER = [(0, 4.7), (6.3, 4.75), (7.2, 4.85), (8.75, 5.1), (9.15, 5.05), (11, 4.59), (13, 3.8), (15.5, 2.91), (18, 2.18), (20.5, 1.85), (24, 1.9)]    # ... and to the other one
THICK, NECK = size('stem thick') / 2, size('neck thick') / 2
DEEPS = [(0, THICK), (7.0, THICK), (8.0, 2.24), (9, 1.98), (11, 1.5), (13, 1.14), (14.2, NECK), (20.2, NECK), (24, NECK + .1)]                        # half the thickness
FOOT, LEAN = np.array([.23, .31]), np.array([-.46, -.34]) / 20           # the stem's middle at the plate, and how it leans, by hand
BALL, BALL_AT, HOLE = (size('ball through the hole') / 2, size('ball across') / 2, size('ball along') / 2), 25.0, size('hole')
BALL_MID = np.array([-.11, -.48])
EGG, FULL = -.18, .85                    # the ball is slimmer towards its end, and a little fuller than an ellipsoid beside the hole: laid over both side photos
LIP = .25                                # mm: the round on the hole's mouths
HOLE_TURN = -62.0                        # degrees on the face's plane: the way the hole runs, square to the stem's wide sides
MELT = 1.5                               # mm: how far the neck and the ball run into each other
LEFT, RIM = size('light wall'), 1.2       # the light one: a panel in the stem's other flat, this left behind it, this border round it
PANEL_TOP, ARCH, SOFT, FLOOR, LEANS = 5.8, 1.7, .55, .5, np.radians(6)
BREAK = .25                              # mm: the quarter round on the panel's rim
DEEP, STEEP = size('cut deep'), np.tan(np.radians(62))                   # the graver's floor, and its walls
FINE = .025                             # mm: the cuts' own mesh
SMOOTH = 0.0006                          # mm: what the mesh may be simplified by
ROUND = 0.03                             # mm: the graver's point and the foot of its walls
HAIR = 3                                 # px each side of the middle of a hairline, or of a hair's breadth of gold between two cuts: 0.12 mm
EVEN = 1.2                               # px: only the pixels' own stairs; the grain is taken out by bench.graver
CHAIN = 1.2
RECUT = 0.3                              # mm: a line narrower than this is recut by hand after casting


def turned() -> np.ndarray:
    """Rows: the hanging piece's X, Y and Z on the face's frame."""
    a = np.radians(HOLE_TURN)
    hole = np.array([np.cos(a), np.sin(a), 0])       # +Z: the flat that both of the museum's side photos show; -Z lies on the body
    up = np.array([0, 0, -1.0])
    return np.stack([np.cross(up, hole), up, hole])


def face_camera():
    return facing(writing.WINDOW, 1 / K, MIDDLE, tilt_deg=(-LOOKS_UP, 0.0))


def camera():
    cam = face_camera()
    return replace(cam, rot=cam.rot @ turned().T)


def to_px(p: np.ndarray) -> np.ndarray:
    return face_camera().project(np.c_[p, np.zeros(len(p))])[0]


def to_mm(px: np.ndarray) -> np.ndarray:
    """Pixels of the photo's window -> the face's plane."""
    lens, way = face_camera().rays(px)
    return (lens - way * (lens[2] / way[..., 2:3]))[..., :2]


@lru_cache(maxsize=2)
def marks(photo) -> tuple:
    return writing.marks(photo)


def _hairs(mask: np.ndarray) -> np.ndarray:
    """The middles of the thin places, made as wide as a line or a gap must be to outlive the evening of the edges."""
    return nd.binary_dilation(skeletonize(mask) & (nd.distance_transform_edt(mask) <= HAIR + 1), disk(HAIR))


@lru_cache(maxsize=2)
def traced_loops(photo) -> list[np.ndarray]:
    """The cuts' edges in mm as the photo's pixels have them, a hair as wide as a graver's finest line."""
    seen = marks(photo)[0]
    kept = (seen & ~_hairs(~seen)) | _hairs(seen)
    for more, p in edges.WIDER:
        kept |= nd.binary_dilation(seen & traced.filled([np.array(p, float)], seen.shape), disk(more))
    soft = nd.gaussian_filter(kept.astype(float), EVEN)
    loops = [to_mm(c[:, ::-1] - 1) for c in measure.find_contours(np.pad(soft, 1), .5)]
    return [np.asarray(q) for q in m3d.CrossSection([p[:-1] for p in loops if len(p) > 8], m3d.FillRule.EvenOdd).to_polygons()]


@lru_cache(maxsize=2)
def graved(photo) -> tuple:
    """(edge, how far each of its points is from the photo's edge, whether it is a dot) of every cut, as a graver leaves it."""
    smooth = [(*to_mm(np.array([[x, y]]))[0], r / K) for x, y, r in edges.SMOOTH]
    sharp = [tuple(p) for p in to_mm(np.array(edges.SHARP, float))]
    bowls = [(*to_mm(np.array([[x, y]]))[0], r / K) for x, y, r in edges.BOWLS]
    dots, out = [to_mm(np.array(q, float)) for q in edges.DOTS], []
    pits = [np.r_[to_mm(np.array([p[:2]]))[0], np.array(p[2:]) / K] for p in edges.PITS]
    for q in traced_loops(photo):
        size_mm, middle = np.ptp(q, axis=0).max(), q.mean(0)
        mine = [d for d in dots if np.linalg.norm(d.mean(0) - middle) < .3] if size_mm < 1.2 else []
        got = graver.dot(q, mine[0], hollow=STAR) if mine else graver.dot(q) if size_mm < 1 and graver.area(q) > 0 else None
        pit = [p for p in pits if np.linalg.norm(p[:2] - middle) < .25] if size_mm < 1.2 else []
        if pit:
            t = np.linspace(0, 2 * np.pi, 97)[:-1]
            p = pit[0][:2] + pit[0][2:] * np.c_[np.cos(t), np.sin(t)]
            got = p, float(np.percentile(cKDTree(graver.even(p, .01)).query(q)[0], 90))
        if got is None:
            on = lambda p, r: np.linalg.norm(q - p[:2], axis=1).min() < r
            edge, moved = graver.fair(q, free=[p for p in smooth if on(p, p[2])], sharp=[p for p in sharp if on(p, .12)],
                                      bowls=[p for p in bowls if on(p, p[2])])
        else:
            edge, moved = got[0], np.full(len(got[0]), got[1])
        out.append((edge, moved, got is not None))
    return tuple(out)


@lru_cache(maxsize=2)
def outlines(photo) -> m3d.CrossSection:
    """The cuts' edges in mm."""
    lines = [np.asarray(shapely.LineString(np.vstack([q, q[:1]])).simplify(SMOOTH).coords)[:-1] for q, _, _ in graved(photo)]
    return m3d.CrossSection(lines, m3d.FillRule.EvenOdd)


@lru_cache(maxsize=2)
def depths(photo) -> np.ndarray:
    """How deep the graver went at every px of the window, mm; under 0 outside the cuts. The bottom of a V and the foot of a wall
    are rounded over ROUND, as a graver's point and the casting leave them."""
    flat = outlines(photo)
    lines = shapely.union_all([shapely.LinearRing(q) for q in flat.to_polygons()])
    shapely.prepare(lines)
    w, h = writing.WINDOW
    inside = traced.filled([to_px(q) for q in flat.to_polygons()], (h, w))
    near = nd.binary_dilation(inside, disk(8))
    y, x = np.nonzero(near)
    off = shapely.distance(lines, shapely.points(to_mm(np.c_[x, y].astype(float)))) * STEEP
    deep = np.full((h, w), -8 / K * STEEP)
    deep[y, x] = np.where(inside[y, x], np.minimum(off, DEEP), -off)
    return nd.gaussian_filter(deep, ROUND * K)


@lru_cache(maxsize=2)
def cuts(photo) -> m3d.Manifold:
    """The graver's cuts: walls that lean, a V where the line is thin and a floor where it is wide."""
    flat, deep = outlines(photo), nd.spline_filter(depths(photo), 3)
    # the floor on an even grid: a flat outline cut into triangles has long thin ones, which bend into ridges 0.001 mm thick
    x0, y0, x1, y1 = flat.bounds()
    nx, ny = (int(np.ceil((b - a) / FINE)) + 7 for a, b in ((x0, x1), (y0, y1)))
    x, y = np.meshgrid(x0 + (np.arange(nx) - 3) * FINE, y0 + (np.arange(ny) - 3) * FINE)
    at = np.c_[x.ravel(), y.ravel()]
    low = -nd.map_coordinates(deep, to_px(at)[:, ::-1].T, order=3, prefilter=False, mode='nearest')
    i = np.arange(nx * ny).reshape(ny, nx)
    a, b, c, d = (q.ravel() for q in (i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]))
    flip = np.abs(low[b] - low[d]) < np.abs(low[a] - low[c])        # each cell folds along the cut's bottom, not across it
    top = np.r_[np.where(flip[:, None], np.c_[a, b, d], np.c_[a, b, c]), np.where(flip[:, None], np.c_[b, c, d], np.c_[a, c, d])] + nx * ny
    rim = np.r_[i[0, :-1], i[:-1, -1], i[-1, :0:-1], i[:0:-1, 0]]
    nxt = np.roll(rim, -1)
    faces = np.r_[top, top[:, ::-1] - nx * ny, np.c_[rim, nxt, nxt + nx * ny], np.c_[rim, nxt + nx * ny, rim + nx * ny]]
    points = np.r_[np.c_[at, low], np.c_[at, np.full(len(at), 1.0)]]
    under = m3d.Manifold(m3d.Mesh(points.astype(np.float32), faces.astype(np.uint32)))
    if under.status() != m3d.Error.NoError:
        raise ValueError(f'the cuts\' floor is not a solid: {under.status()}')
    # a hair wider than the cut, so that its walls run up through the face: starting on the face they would leave slivers
    wall = flat.offset(.015, m3d.JoinType.Round).extrude(DEEP + .15).translate((0, 0, -DEEP - .1))
    return (under ^ wall).simplify(SMOOTH)


def plate_outline() -> shapely.Polygon:
    p = to_mm(writing.loop(writing.OUTER))
    return shapely.Polygon(p).buffer(MARGIN, quad_segs=64).simplify(.004)


def plate(thick: float) -> m3d.Manifold:
    """The disc, its edges eased; face at 0."""
    rim, layers = plate_outline(), []
    for t in np.linspace(0, np.pi / 2, 25):
        layers.append((EDGE * (1 - np.cos(t)), EDGE * (1 - np.sin(t))))      # in from the rim, down from the face
    out = []
    for drop, inset in layers:
        ring = np.asarray(rim.buffer(-inset, quad_segs=64).exterior.coords)[:-1]
        out += [np.c_[ring, np.full(len(ring), -drop)], np.c_[ring, np.full(len(ring), drop - thick)]]
    body = m3d.Manifold.hull_points(np.vstack(out))                          # the rim is round enough to be its own hull
    wave = m3d.CrossSection([np.asarray(rim.exterior.coords)[:-1]], m3d.FillRule.EvenOdd).extrude(thick).translate((0, 0, -thick))
    return body ^ wave


def _egg(p: np.ndarray) -> np.ndarray:
    """How far outside the ball each point is, mm, near enough close to its skin; the egg is flattened where the hole goes through."""
    a = np.radians(HOLE_TURN)
    off = p - np.r_[BALL_MID, -BALL_AT]
    x, y, z = off[..., 0] * np.cos(a) + off[..., 1] * np.sin(a), -off[..., 0] * np.sin(a) + off[..., 1] * np.cos(a), -off[..., 2]
    through, across, along = BALL
    norm = lambda x, y, z: ((np.abs(x / through) ** (2 / FULL) + ((y / (across * (1 + EGG * z / along))) ** 2 + (z / along) ** 2) ** (1 / FULL))
                            + 1e-12) ** (FULL / 2)
    f, h = norm(x, y, z), 1e-4
    steep = np.sqrt(sum((q - f) ** 2 for q in (norm(x + h, y, z), norm(x, y + h, z), norm(x, y, z + h)))) / h
    return (f - 1) / np.maximum(steep, .05)


def handle() -> m3d.Manifold:
    """Stem and ball in one skin: a flat bar that widens to a crest, sweeps in, thins to a waist and flows into the ball.
    Ring by ring down the stem: from the middle out, to where bar and ball, melted together over MELT, end."""
    a, tip = np.radians(HOLE_TURN), BALL_AT + BALL[2] - 1e-3
    turn = np.linspace(0, np.pi / 2, 25)
    d = np.unique(np.r_[PLATE - .3, PLATE + .5 - .5 * np.sin(np.linspace(0, np.pi / 2, 48)), np.linspace(PLATE + .6, 7.0, 12), np.linspace(7.05, 23, 320),
                        tip - (tip - 23) * np.cos(np.linspace(0, np.pi / 2, 110))])
    even = np.arange(0, 30, .01)
    smooth = lambda rows, by: np.interp(d, even, nd.gaussian_filter1d(PchipInterpolator(*np.array(rows, float).T)(np.minimum(even, 24)), by / .01, mode='nearest'))
    sweep = np.clip((d - 9.4) / 1.5, 0, 1)                                     # the crest stays crisp, the sweep after it is one long curve
    one, other = ((1 - sweep) * smooth(k, .15) + sweep * smooth(k, .8) for k in (WIDE, OTHER))
    deep = (1 - sweep) * smooth(DEEPS, .25) + sweep * smooth(DEEPS, .7)
    flare = .5 - np.sqrt(np.maximum(.25 - np.clip(PLATE + .5 - d, 0, .5) ** 2, 0))
    ease = np.clip((d - 16) / 7, 0, 1)
    ease = .2 + .7 * ease ** 2 * (3 - 2 * ease)
    to_ball = np.clip((d - 18) / 6, 0, 1)
    to_ball = to_ball ** 2 * (3 - 2 * to_ball)
    along, over = np.array([-np.sin(a), np.cos(a)]), np.array([np.cos(a), np.sin(a)])
    rings = []
    for z, w, v, t, f, r, k in zip(d, one, other, deep, flare, ease, to_ball):
        mid = (1 - k) * (FOOT + LEAN * (z - 1.5)) + k * BALL_MID
        corners = [np.c_[sx * ((w if sx > 0 else v) + f - r) + r * np.cos(turn + q), sy * (t + f - r) + r * np.sin(turn + q)]
                   for q, (sx, sy) in zip(np.arange(4) * np.pi / 2, ((1, 1), (-1, 1), (-1, -1), (1, -1)))]
        line = np.vstack([np.r_[c, c[-1] + (n[0] - c[-1]) * np.linspace(0, 1, 42)[1:-1, None]] for c, n in zip(corners, corners[1:] + corners[:1])])
        reach = np.linalg.norm(line, axis=1)
        way = line / reach[:, None]
        half, middle = np.array([(w + v) / 2 + f - r, t + f - r]), np.array([(w - v) / 2, 0])
        out3 = np.c_[way[:, :1] * along + way[:, 1:] * over, np.zeros(len(way))]

        def outside(far):
            q = np.abs(way * far[:, None] - middle) - half
            bar = np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r
            egg = _egg(np.r_[mid, -z] + out3 * far[:, None])
            near = np.maximum(MELT - np.abs(bar - egg), 0) / MELT
            return np.minimum(bar, egg) - near ** 3 * MELT / 6               # its bend starts at nought: no line where the melt begins

        if z > 23.5:                                                          # past the neck the bar is inside the ball, then ends
            outside = lambda far: _egg(np.r_[mid, -z] + out3 * far[:, None])
        low, high = np.zeros(len(way)), np.full(len(way), 9.0)
        for _ in range(40):
            half_way = (low + high) / 2
            inside = outside(half_way) < 0
            low, high = np.where(inside, half_way, low), np.where(inside, high, half_way)
        rings.append(np.r_[mid, -z] + out3 * low[:, None])
    n, m = len(rings[0]), len(rings)
    points = np.vstack([*rings, rings[0].mean(0), rings[-1].mean(0)])
    i = np.arange(n)
    nxt = np.roll(i, -1)
    faces = [np.r_[np.c_[i, nxt, nxt + n], np.c_[i, nxt + n, i + n]] + k * n for k in range(m - 1)]
    faces += [np.c_[nxt, i, np.full(n, m * n)], np.c_[i + (m - 1) * n, nxt + (m - 1) * n, np.full(n, m * n + 1)]]
    faces = np.vstack(faces)
    made = m3d.Manifold(m3d.Mesh(points.astype(np.float32), faces.astype(np.uint32)))
    if made.status() != m3d.Error.NoError or made.volume() <= 0:
        raise ValueError(f'the handle is not a solid: {made.status()}, {made.volume():.1f} mm3')
    return made.simplify(SMOOTH / 3)                                          # coarser leaves facets of 20 degrees in the foot's hollow


def recess(body: m3d.Manifold) -> m3d.Manifold:
    """The light one's: a panel in the stem's flat that no picture shows and that lies on the body. Its border is even and follows the
    stem's own sides, its top is one round arch, its rim is broken by a quarter round of BREAK, its walls lean in to a round foot and its floor follows the other flat. It ends under
    the crest: higher up, where the flat slopes back, one looking down the stem would see it, however shallow."""
    a = np.radians(HOLE_TURN)
    d = np.linspace(PLATE + RIM, PANEL_TOP, 80)
    one, other = (PchipInterpolator(*np.array(k, float).T)(d) - RIM for k in (WIDE, OTHER))
    mid = (FOOT + LEAN * (d[:, None] - 1.5)) @ np.array([-np.sin(a), np.cos(a)])
    x = np.linspace(-1, 1, 161)
    low, high = np.interp(PANEL_TOP - ARCH, d, mid - other), np.interp(PANEL_TOP - ARCH, d, mid + one)
    arch = np.c_[low + (high - low) * (x + 1) / 2, PANEL_TOP - ARCH * (1 - np.sqrt(1 - x ** 2))]
    field = shapely.Polygon(np.r_[np.c_[mid + one, d], np.c_[mid - other, d][::-1]])
    field = field.intersection(shapely.Polygon(np.r_[[[low - 1, PANEL_TOP - ARCH]], arch, [[high + 1, PANEL_TOP - ARCH], [high + 1, 0], [low - 1, 0]]])).buffer(-SOFT).buffer(SOFT, quad_segs=48)
    back = np.array([-np.cos(a), -np.sin(a)])
    heart, deep, turn = np.array(field.centroid.coords[0]), 2 * THICK - LEFT, np.linspace(0, np.pi / 2 - LEANS, 24)
    way = np.linspace(-np.pi, np.pi, 1440, endpoint=False)
    rings, lip = [], np.linspace(0, np.pi / 2 - .15, 16)
    for up, inset in ([(FLOOR * (1 - np.cos(t)), FLOOR * (1 - np.sin(t))) for t in turn] + [(u, 0) for u in np.linspace(FLOOR, deep - BREAK, 16)[1:-1]]
                      + [(deep - BREAK * (1 - np.sin(t)), -BREAK * (1 - np.cos(t))) for t in lip] + [(deep + .4, -BREAK - .5)]):
        edge = field.buffer(-inset - (deep - up) * np.tan(LEANS), quad_segs=48)      # the wall's own lean
        edge = edge.buffer(-.4, quad_segs=48).buffer(.4, quad_segs=48).exterior.segmentize(.02)                     # no corner at the foot
        q = np.asarray(edge.coords)[:-1] - heart
        t = np.arctan2(q[:, 1], q[:, 0])
        flat = heart + np.interp(way, t, np.hypot(*q.T), period=2 * np.pi)[:, None] * np.c_[np.cos(way), np.sin(way)]
        lies = (FOOT + LEAN * (flat[:, 1:] - 1.5)) @ back - THICK + LEFT + up                                  # from the other flat
        rings.append(np.c_[flat[:, :1] * [-np.sin(a), np.cos(a)] + lies[:, None] * back, -flat[:, 1]])
    return seats.trimesh_to_manifold(_loft(np.array(rings)))


def _loft(rings: np.ndarray) -> trimesh.Trimesh:
    """Rings of points, one over the other, skinned and closed at both ends."""
    n, m = rings.shape[:2]
    at_ = np.arange(n * m).reshape(n, m)
    p, q, r, s = at_[:-1], np.roll(at_[:-1], -1, 1), np.roll(at_[1:], -1, 1), at_[1:]
    ends = [np.c_[np.full(m, n * m + e), np.roll(at_[row], -1), at_[row]][:, ::way] for e, row, way in ((0, 0, 1), (1, -1, -1))]
    mesh = trimesh.Trimesh(np.r_[rings.reshape(-1, 3), rings[[0, -1]].mean(1)],
                           np.concatenate([np.c_[p.ravel(), q.ravel(), r.ravel()], np.c_[p.ravel(), r.ravel(), s.ravel()], *ends]), process=False)
    if mesh.volume < 0:
        mesh.invert()
    return mesh


def hole() -> m3d.Manifold:
    """The hole through the ball. Each mouth's round runs from the wall into the ball's own skin, all the way round: the skin is an egg's,
    so one lathe profile would stand off it by 0.05 on two sides."""
    a, r = np.radians(HOLE_TURN), HOLE / 2
    axis, side, up = np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0]), np.array([0, 0, 1.])
    turn = np.linspace(0, 2 * np.pi, 361)[:-1]
    ring, t = np.cos(turn)[:, None] * side + np.sin(turn)[:, None] * up, np.linspace(0, 1, 25)

    def skin(far, way):
        low, high = np.zeros(len(turn)), np.full(len(turn), 6.0)
        for _ in range(45):
            mid = (low + high) / 2
            inside = _egg(np.r_[BALL_MID, -BALL_AT] + ring * far + way * mid[:, None] * axis) < 0
            low, high = np.where(inside, mid, low), np.where(inside, high, mid)
        return low

    halves = []
    for way in (1, -1):
        at, slope = skin(r + LIP, way), (skin(r + LIP - .01, way) - skin(r + LIP + .01, way)) / .02
        top = at + slope * LIP                                                # where the skin's own line meets the wall's
        foot = top - np.hypot(LIP, slope * LIP)
        bend = [((r + LIP * q * q), (1 - q) ** 2 * foot + 2 * q * (1 - q) * top + q * q * at) for q in t]
        halves.append(bend + [(r + LIP + .5, at - slope * .5 + .02), (r + LIP + .5, np.full(len(turn), 8.0))])
    rows = [(far, -high) for far, high in halves[1][::-1]] + halves[0]
    return seats.trimesh_to_manifold(_loft(np.array([np.r_[BALL_MID, -BALL_AT] + ring * far + high[:, None] * axis for far, high in rows])))


def blackened(photo) -> trimesh.Trimesh:
    """The skin of the cuts, for the pictures and the workshop's line: black stays in them, the face is rubbed bright."""
    under = outlines(photo).offset(-.012, m3d.JoinType.Round).extrude(DEEP + .1 - .003).translate((0, 0, -DEEP - .1))
    return seats.manifold_to_trimesh(under)


def brushed(photo) -> trimesh.Trimesh:
    """The face between the cuts: brushed, as the museum's is, so that the writing is read and not the room it mirrors."""
    rim = np.asarray(plate_outline().buffer(-EDGE).exterior.coords)[:-1]
    skin = m3d.CrossSection([rim], m3d.FillRule.EvenOdd) - outlines(photo).offset(.004, m3d.JoinType.Round)
    return seats.manifold_to_trimesh(skin.extrude(.06).translate((0, 0, -.03)))


def fine_share(photo) -> tuple[float, float]:
    """(share of the lines' length narrower than RECUT, the thinnest mm)."""
    m = marks(photo)[0]
    w = 2 * nd.distance_transform_edt(m)[skeletonize(m)] / K
    return float((w < RECUT).mean()), float(np.percentile(w, 2))


def solid(photo, light: bool) -> m3d.Manifold:
    body = handle()
    if light:
        body -= recess(body)
    return plate(PLATE) + body - hole() - cuts(photo)


def check_writing(photo, man: m3d.Manifold) -> list:
    """The finished face against the photo; the border line's outer side has no ground of its own to compare."""
    seen = traced.clean(marks(photo)[0], K)
    built = traced.cut(man, 0, to_px, seen.shape, below=.01) & writing.area()
    return traced.compare(seen, built, K)


def remarks(photo) -> tuple:
    share, thin = fine_share(photo)
    told = marks(photo)[1]
    return (
        'COPY FOR STUDY, not for sale, not to be worn, not for advertising: the face carries sacred names. It is handled and '
        'stored as such',
        'a person who reads Arabic has NOT yet approved the writing: do not cast before that',
        'the museum\'s original is silver; this copy is ordered in 22k yellow gold',
        'a working seal: the face is cut mirrored, as the original is; its print reads right. Never turn it',
        f'cast the whole face, then a hand engraver recuts every line under {RECUT:g} mm wide ({share:.0%} of the lines\' length, '
        f'the thinnest {thin:.2f} mm): the small names in the middle, the dots\' points and the strokes\' thin ends. The wide '
        f'lines and the border are cast, {DEEP:g} mm deep, and only cleaned',
        'the graver follows the cast line and adds nothing: every dot and every gap is on the picture',
        f'print it on one of these: {PRINTS}. The others measured cannot hold the finest cuts (0.11 mm)',
        'the finest strokes may come out weak: recut them by hand after casting, never polish over them',
        'two sprues: the main one on the ball, a second where the stem meets the plate: both are heavy and the neck between them '
        'is thin. Never on the face or on the plate\'s rim',
        f'the stem\'s waist is {2 * NECK:g} mm thick where the original\'s is 1.25, a chosen difference: cast 22k is soft (about 60 HV, taken as '
        '100 MPa), the thin waist would bend under 8 N sideways on the end of the ball and this one holds 20 N, a push of 2 kg. A fall on a hard floor '
        'may still bend it; it can be bent back',
        'black in the cuts: after the last polish blacken the cuts and rub the face bright, as the original is today. Left bright is the customer\'s choice',
        'cord or ring, not on the photo and not in the weight: up to 2.5 mm passes the hole',
        f'places on the photo hidden by wax, powder or shadow, followed by eye: {len(told)}; {sum("NOT SURE" in t or "look at" in t for t in told)} '
        'of them are for the reader to look at (NOTES.md lists them)')


PRINTS = ('Asiga MAX X27, Formlabs Form 4, DWS DW 029MKIII HR, Solidscape S325, 3D Systems ProJet MJP 2500W, '
          'Flashforge WaxJet WJ530')          # those that took this file in its sign-off, machines.printers
LET_IN = (f'the light one: the flat of the stem that lies on the body is let in, with a round foot and {RIM:g} mm left all round; {LEFT:g} mm of gold '
          'stays behind it. Finish the recess like the flat round it. The face, the plate, the outline, the ball and the flat the museum '
          'photographed are the standard one\'s. A third sprue stands on the crest just above the recess')


def build(photo, light: bool = False) -> Piece:
    size = Image.open(photo).size
    own_photo(photo, PHOTO_MARK if size == writing.WINDOW else WHOLE_MARK)
    man = solid(photo, light)
    if faults := check_writing(photo, man):
        raise ValueError(f'the writing is not the photo\'s, {len(faults)} places: ' + '; '.join(map(str, faults[:12])))
    pose = np.eye(4)
    pose[:3, :3] = turned()
    metal, black, face = seats.manifold_to_trimesh(man), blackened(photo), brushed(photo)
    for mesh in (metal, black, face):
        mesh.apply_transform(pose)
    order = Order('pendant', '22k', 'yellow', design='met453205', seal=True, bail=Bail(tuple(turned() @ np.r_[BALL_MID, -BALL_AT]), 'Z', CHAIN),
                  length_mm=round(float(np.ptp(metal.bounds[:, 1])), 1))
    cam = camera()
    if size != writing.WINDOW:                                                # the museum's whole picture: the same view, moved
        cam = replace(cam, cx=cam.cx + writing.AT[0], cy=cam.cy + writing.AT[1], width=size[0], height=size[1])
    cam = replace(cam, overlap=look.outline(photo, cam, metal)['overlap'])
    return Piece(metal, [], order, cam, [], plated=(('oxidised', black), ('satin_yellow', face)), remarks=remarks(photo) + ((LET_IN,) if light else ()),
                 built=(('seal plate', 1), ('stem', 1), ('drilled ball', 1)))


def cut_out(original, to) -> None:
    """The museum's picture cut down to the seal: the grey room and the shadow under it taken away."""
    rgb = writing.window(original)
    body = np.zeros(rgb.shape[:2], bool)
    cam, rim = face_camera(), np.asarray(plate_outline().exterior.coords)
    for z in np.linspace(0, -PLATE, 8):
        px = cam.project(np.c_[rim, np.full(len(rim), z)])[0]
        body |= traced.filled([px], body.shape)
    Image.fromarray(np.dstack([rgb, body.astype(np.uint8) * 255])).save(to)


if __name__ == '__main__':
    if sys.argv[1] == 'cut':
        cut_out(sys.argv[2], sys.argv[3])
        sys.exit()
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    piece = build(sys.argv[1], light='light' in sys.argv[3:])
    print(piece.metal.is_watertight, piece.metal.body_count, piece.metal.extents, len(piece.metal.faces), piece.metal.volume * .0178, piece.camera.overlap)
    piece.metal.export(out / 'm.stl')
    look.beside_photo(sys.argv[1], piece, out / 'views', views=('photo',), size=1600)[0].save(out / 'sheet.png')
