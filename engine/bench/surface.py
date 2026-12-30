"""A smooth surface through curves traced on the photo, or between two edges of built parts, as a thick closed wall.

    nose = surface.on_photo(cam, pixels, z)                      # a traced line, at the depth you decide (mm, towards the viewer)
    petal = surface.through(along=[left, midrib, right], across=[base, mid, tip[None]], wall=0.8)
    lace = surface.flow(flat_ornament, petal)                                          # a flat design, laid on it
    leaf = surface.patch(outline, inner=midrib_points, corners=(0, 6), wall=0.6)       # any closed edge
    a = surface.edge_on(band, points_on_band, towards=head_centre)
    b = surface.edge_on(head, points_on_head, towards=band_centre)
    shoulder = surface.between(a, b, wall=0.9)                   # leaves each part along its own surface
    metal = petal.solid + shoulder.solid;  print(petal.report)

The traced curves are the face of the metal; the wall goes behind it. `through` is a Gordon surface (Loft + Loft -
tensor product of natural cubic splines; W. Gordon 1969, as in Piegl and Tiller, The NURBS Book, 10.5): every curve lies
on it. It is measured against the points you gave and refused
when it is further than `tol` from one of them. What lies between two curves is a smooth guess: a feature that no curve
crosses (an eye, a groove) is not there. Only a rough form (`form=`) can show that, and then it is refused too.
between() is position, tangent and curvature continuous, measured at both edges the way Rhino names them. Page: agent/skills/network_surface.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise

import manifold3d as m3d
import numpy as np
import shapely
import trimesh
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve
from scipy.spatial import Delaunay, cKDTree
from shapely.geometry import Polygon

LONGEST_MM = (2.0, 60.0)       # the longest curve: proven range (test_surface.py)
GAP_MM = (1.0, 30.0)           # between(): the gap bridged
WALL_MM = (0.5, 5.0)
MEET_MM = 0.15                 # two curves that cross must pass this close
END_MM = 0.2                   # and a curve may run this far past the edge curve it ends on
STEP_MM = 0.1                  # grid of the delivered face (the detail bar: facet edges 0.1 mm)
OFF_PART_MM = 0.05             # an edge point of edge_on() lies on its part this closely
SINK_MM, LAP_MM = 0.005, 0.15   # between(): the blend runs on this far into each part, this far under its face
JOINT_MM, KINK_DEG = 0.01, 1.0 # between(): largest gap and angle between the blend and a part at their joint
BEND_PCT = 5.0                 # and difference of curvature, percent of the part's (flatter than 20 mm radius: of 20 mm)
BEND_STEP_MM = 0.5             # edge_on() reads the part's curvature from its face this far and twice this far back
CREASE_DEG = 50.0              # neighbouring facets of a smooth face never turn more


class SurfaceError(ValueError):
    """What could not be built and what to change."""


@dataclass
class Surface:
    solid: m3d.Manifold              # the wall
    face: trimesh.Trimesh            # the traced side of it, normals out of the metal
    drift: float = 0.0               # mm: the furthest given point from the face
    wall: float = 0.0
    joints: tuple = ()               # between(): {'mm', 'deg', 'curve_pct' (None: tangent only)} at edge a and edge b
    notes: tuple = field(default_factory=tuple)
    grid: np.ndarray | None = None   # the face's points along its two directions, for flow(); patch() has none

    @property
    def kink(self) -> tuple:
        return tuple(j['deg'] for j in self.joints)

    def mesh(self) -> trimesh.Trimesh:
        m = self.solid.to_mesh64()
        return trimesh.Trimesh(np.array(m.vert_properties[:, :3]), np.array(m.tri_verts), process=False)

    @property
    def report(self) -> str:
        low, high = np.reshape(self.solid.bounding_box(), (2, 3))
        words = [(f'surface {" x ".join(f"{d:.1f}" for d in high - low)} mm, wall {self.wall:.2f}, '
                  f'{self.solid.volume():.1f} mm3, furthest given point {self.drift:.3f} mm off')]
        for name, j in zip(('a', 'b'), self.joints):
            bend = 'tangent only' if j['curve_pct'] is None else f'curvature {j["curve_pct"]:.1f} % off'
            words.append(f'edge {name}: gap {j["mm"]:.3f} mm, turn {j["deg"]:.2f} deg, {bend}')
        return '; '.join(words + list(self.notes))


def on_photo(cam, pixels, z) -> np.ndarray:
    """Photo pixels carried to depth z (mm towards the viewer; one number or one per pixel), in piece coordinates."""
    lens, rays = cam.rays(np.asarray(pixels, float))
    towards = cam.towards_viewer
    z = np.broadcast_to(np.asarray(z, float), rays.shape[:-1])
    return lens + rays * ((z - lens @ towards) / (rays @ towards))[..., None]


# ================================================================================================= curves

class _Curve:
    """A natural cubic spline through traced points, by chord length 0..1. One point: a tip."""

    def __init__(self, points, name: str):
        p = np.asarray(points, float)
        if p.ndim != 2 or p.shape[1] != 3 or not len(p) or not np.isfinite(p).all():
            raise SurfaceError(f'{name}: points of 3 finite numbers (mm), got shape {p.shape}')
        keep = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-6]
        self.given, p, self.name = p, p[keep], name
        self.tip = len(p) == 1
        chord = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        self.length = float(chord[-1])
        self.f = (lambda t: np.broadcast_to(p[0], (*np.shape(t), 3))) if self.tip else \
            CubicSpline(chord / chord[-1], p, bc_type='natural')

    def __call__(self, t):
        return self.f(t)


def _nearest(a: _Curve, b: _Curve) -> tuple[float, float, float]:
    """(t on a, t on b, distance) where the two curves pass closest."""
    lo, hi = np.zeros(2), np.ones(2)
    for _ in range(3):
        s, t = np.linspace(lo[0], hi[0], 401), np.linspace(lo[1], hi[1], 401)
        d, j = cKDTree(b(t)).query(a(s))
        i = int(np.argmin(d))
        at = np.array([s[i], t[j[i]]])
        span = (hi - lo) / 200
        lo, hi = np.clip(at - span, 0, 1), np.clip(at + span, 0, 1)
    return float(at[0]), float(at[1]), float(d[i])


def _crossings(along: list, across: list) -> tuple[np.ndarray, np.ndarray]:
    """Where each along curve j meets each across curve i: parameters s[i, j] on along j and t[i, j] on across i."""
    s, t = np.zeros((2, len(across), len(along)))
    for i, c in enumerate(across):
        for j, g in enumerate(along):
            if c.tip:
                s[i, j] = 0.0 if i == 0 else 1.0
                gap = float(np.linalg.norm(g(s[i, j]) - c(0.0)))
            else:
                s[i, j], t[i, j], gap = _nearest(g, c)
            if gap > MEET_MM:
                at = ', '.join(f'{v:.2f}' for v in g(s[i, j]))
                raise SurfaceError(f'{g.name} and {c.name} pass {gap:.2f} mm apart near ({at}): they must meet within '
                                   f'{MEET_MM} mm; move a traced point so the two cross')
    return s, t


def _knots(t: np.ndarray, curves: list, others: list, axis_name: str) -> np.ndarray:
    """The shared parameter of the crossings on one family, after checking their order and the curves' ends.
    t[k, m]: parameter on curve m at its crossing with the k-th curve of the other family."""
    for m, curve in enumerate(curves):
        if curve.tip:
            continue
        if np.any(np.diff(t[:, m]) <= 0):
            raise SurfaceError(f'{curve.name} meets the {axis_name} curves out of order: list every curve from one side '
                               'to the other, and let each run the same way')
        for k, end in ((0, 0.0), (-1, 1.0)):
            past = abs(end - t[k, m]) * curve.length
            if past > END_MM:
                raise SurfaceError(f'{curve.name} runs {past:.2f} mm past {others[k].name}, the edge: end it there, or '
                                   f'trace an {axis_name} curve at its end')
    real = [m for m, c in enumerate(curves) if not c.tip]
    u = ((t[:, real] - t[0, real]) / (t[-1, real] - t[0, real])).mean(axis=1)
    u[0], u[-1] = 0.0, 1.0
    return u


def _spline(knots: np.ndarray, values: np.ndarray, at: np.ndarray) -> np.ndarray:
    return CubicSpline(knots, values, axis=0, bc_type='natural')(at)


def _gordon(along: list, across: list, step: float) -> np.ndarray:
    s, t = _crossings(along, across)
    u = _knots(s, along, across, 'across')
    v = _knots(t.T, across, along, 'along')
    at_u = [PchipInterpolator(u, s[:, j]) for j in range(len(along))]
    at_v = [None if c.tip else PchipInterpolator(v, t[i]) for i, c in enumerate(across)]
    G = [lambda x, j=j: along[j](at_u[j](x)) for j in range(len(along))]
    C = [(lambda x, c=c: c(x)) if c.tip else (lambda x, c=c, i=i: c(at_v[i](x))) for i, c in enumerate(across)]
    # where the two curves of a crossing miss each other, each gives half
    Gx = np.stack([g(u) for g in G], axis=1)                              # (nu, nv, 3)
    Cx = np.stack([c(v) for c in C], axis=0)
    X = (Gx + Cx) / 2
    size = (max(c.length for c in along), max(c.length for c in across))
    def lines(length, knots):
        even = np.linspace(0, 1, int(np.ceil(length / step)) + 1)
        clear = np.abs(even[:, None] - knots[None]).min(1) > even[1] / 4        # no slivers beside a given curve
        return np.union1d(even[clear], knots)
    U, V = lines(size[0], u), lines(size[1], v)
    Gs = np.stack([G[j](U) + _spline(u, X[:, j] - Gx[:, j], U) for j in range(len(along))], axis=1)
    Cs = np.stack([C[i](V) + _spline(v, X[i] - Cx[i], V) for i in range(len(across))], axis=0)
    Lu = _spline(u, Cs, U)
    Lv = np.moveaxis(_spline(v, np.moveaxis(Gs, 1, 0), V), 0, 1)
    T = np.moveaxis(_spline(v, np.moveaxis(_spline(u, X, U), 1, 0), V), 0, 1)
    return Lu + Lv - T


# ================================================================================================= the wall

def _sheet(P: np.ndarray) -> trimesh.Trimesh:
    """A grid of points as triangles; a tip's collapsed row is one vertex."""
    n, m = P.shape[:2]
    i = np.arange(n * m).reshape(n, m)
    a, b, c, d = (x.ravel() for x in (i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]))
    V = P.reshape(-1, 3)
    short = np.linalg.norm(V[a] - V[c], axis=1) <= np.linalg.norm(V[b] - V[d], axis=1)
    F = np.vstack([np.where(short[:, None], np.c_[a, b, c], np.c_[a, b, d]),
                   np.where(short[:, None], np.c_[a, c, d], np.c_[b, c, d])])
    _, first, same = np.unique(np.round(V, 6), axis=0, return_index=True, return_inverse=True)
    F = same.ravel()[F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    return trimesh.Trimesh(V[first], F, process=False)


def _where(p) -> str:
    return '(' + ', '.join(f'{v:.1f}' for v in p) + ')'


def _wall(face: trimesh.Trimesh, wall: float) -> m3d.Manifold:
    """The face and a sheet `wall` behind it, closed round the rim. Refused where the sheet behind folds."""
    turn = np.degrees(face.face_adjacency_angles)
    if turn.size and turn.max() > CREASE_DEG:
        at = face.vertices[face.face_adjacency_edges[int(turn.argmax())]].mean(0)
        raise SurfaceError(f'the face creases by {turn.max():.0f} deg near {_where(at)}: the curves ask for a fold there; '
                           'smooth the traced points, or build the two sides of an edge as two surfaces')
    V, F = face.vertices, face.faces
    back = V - wall * face.vertex_normals
    normals = np.cross(back[F[:, 1]] - back[F[:, 0]], back[F[:, 2]] - back[F[:, 0]])
    area = np.linalg.norm(normals, axis=1)
    folded = (np.einsum('ij,ij->i', normals, face.face_normals) <= 0) & (area > 1e-9)
    near = cKDTree(V).query(back)[0] < 0.9 * wall
    if folded.any() or near.any():
        at = V[F[folded][0, 0]] if folded.any() else V[int(np.flatnonzero(near)[0])]
        raise SurfaceError(f'a wall of {wall} mm folds into itself near {_where(at)}: the face bends tighter than the wall '
                           'there. If that is the rounding of an edge, build to the rounding (end the outer curves where it '
                           'begins, each side its own surface); else give a thinner wall, or ease the curve')
    edges = np.sort(face.edges, axis=1)
    _, inverse, count = np.unique(edges, axis=0, return_inverse=True, return_counts=True)
    rim = face.edges[count[inverse.ravel()] == 1]                          # as the face runs them
    n = len(V)
    a, b = rim[:, 0], rim[:, 1]
    faces = np.vstack([F, F[:, ::-1] + n, np.c_[b, a, a + n], np.c_[b, a + n, b + n]])
    solid = m3d.Manifold(m3d.Mesh64(np.vstack([V, back]).astype(np.float64), faces.astype(np.uint64)))
    if solid.status() != m3d.Error.NoError or solid.volume() <= 0:
        raise SurfaceError(f'the wall does not close ({solid.status().name}): two curves overlap or the face crosses '
                           'itself; look at the traced curves')
    return solid


def _faced(P: np.ndarray, outward: np.ndarray) -> trimesh.Trimesh:
    """The sheet with its normals out of the metal, `outward` being the side the viewer is on."""
    face = _sheet(P)
    lean = float((face.face_normals * face.area_faces[:, None]).sum(0) @ outward) / face.area
    if abs(lean) < 0.05:
        raise SurfaceError('which side of the surface the metal is on cannot be told: give behind=(x, y, z), '
                           'the direction from the face into the metal')
    if lean < 0:                       # built anew: invert() keeps normals cached the old way round
        face = trimesh.Trimesh(face.vertices, face.faces[:, ::-1], process=False)
    return face


def _check_wall(wall: float) -> None:
    if not WALL_MM[0] <= wall <= WALL_MM[1]:
        raise SurfaceError(f'a wall of {wall} mm: give {WALL_MM[0]} to {WALL_MM[1]} mm')


def _between_curves(face: trimesh.Trimesh, form: trimesh.Trimesh, form_tol: float, along: list, across: list) -> None:
    """Refuse where the face is off the form, along the face's own normal."""
    points, normals = face.vertices, face.vertex_normals
    hits, ray, _ = form.ray.intersects_location(np.r_[points, points], np.r_[normals, -normals])
    off = np.full(len(points), np.inf)
    np.minimum.at(off, ray % len(points), np.linalg.norm(hits - np.r_[points, points][ray], axis=1))
    missed = ~(off < 3.0)                                  # past the form's edge: the nearest place of it
    if missed.any():
        off[missed] = trimesh.proximity.closest_point(form, points[missed])[1]
    if off.max() <= form_tol:
        return
    at = points[int(off.argmax())]

    def nearest(curves):
        far = [np.linalg.norm(c(np.linspace(0, 1, 200)) - at, axis=1).min() for c in curves]
        return ' and '.join(c.name for c in (curves[k] for k in sorted(np.argsort(far)[:2])))
    raise SurfaceError(f'between the curves the surface is {off.max():.2f} mm off the form (form_tol {form_tol}) near '
                       f'{_where(at)}, between {nearest(along)} and between {nearest(across)}: add a curve through that '
                       'place, or sculpt it (bench.clay, bench.cage): curves cannot hold what no curve crosses')


def through(along, across, wall: float, behind=(0, 0, -1), tol: float = 0.05, step: float = STEP_MM, form=None,
            form_tol: float = 0.15) -> Surface:
    """One smooth surface through a network of curves, as a wall.

    along: two or more curves ((n, 3) points, mm) running the same way, listed from one side edge to the other.
    across: two or more curves crossing all of them, listed from one end to the other; the first and last may be a
    single point, where the along curves meet in a tip. behind: the direction from the face into the metal.
    form: a rough form (trimesh) of the same place; refused where the surface is over form_tol mm from it."""
    _check_wall(wall)
    along = [_Curve(p, f'along {k}') for k, p in enumerate(along)]
    across = [_Curve(p, f'across {k}') for k, p in enumerate(across)]
    if len(along) < 2 or len(across) < 2:
        raise SurfaceError('at least two curves along and two across')
    if any(c.tip for c in along) or any(c.tip for c in across[1:-1]):
        raise SurfaceError('only the first or the last curve across may be a single point (a tip)')
    longest = max(c.length for c in along + across)
    if not LONGEST_MM[0] <= longest <= LONGEST_MM[1]:
        raise SurfaceError(f'the longest curve is {longest:.1f} mm long: proven from {LONGEST_MM[0]:.0f} to '
                           f'{LONGEST_MM[1]:.0f} mm; check the scale, or build it in parts')
    P = _gordon(along, across, step)
    face = _faced(P, -np.asarray(behind, float) / np.linalg.norm(behind))
    drift, worst = 0.0, ''
    for curve in along + across:
        d = trimesh.proximity.closest_point(face, curve.given)[1]
        if d.max() > drift:
            drift, worst = float(d.max()), f'{curve.name}, point {int(d.argmax())} {_where(curve.given[d.argmax()])}'
    if drift > tol:
        raise SurfaceError(f'the surface drifts {drift:.3f} mm from {worst}, more than tol {tol}: the curves miss each '
                           'other there (move that point onto the crossing curve), or give a larger tol')
    if form is not None:
        _between_curves(face, form, form_tol, along, across)
    return Surface(_wall(face, wall), face, drift, wall, grid=P)


# ================================================================================================= a closed outline

def _rim(outline: np.ndarray, corners: list, step: float) -> np.ndarray:
    """The closed outline, sampled: one smooth loop, or natural splines from corner to corner (sharp there)."""
    if not corners:
        chord = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(np.r_[outline, outline[:1]], axis=0), axis=1))]
        f = CubicSpline(chord, np.r_[outline, outline[:1]], bc_type='periodic')
        return f(np.concatenate([np.linspace(a, b, int(np.ceil((b - a) / step)) + 1)[:-1]
                                 for a, b in pairwise(chord)]))
    sides = []
    for a, b in zip(corners, [*corners[1:], corners[0] + len(outline)]):
        side = _Curve(outline[np.arange(a, b + 1) % len(outline)], f'outline from point {a}')
        chord = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(side.given, axis=0), axis=1))] / side.length
        sides += [side(np.linspace(t0, t1, int(np.ceil((t1 - t0) * side.length / step)) + 1)[:-1])
                  for t0, t1 in pairwise(chord) if t1 > t0]
    return np.concatenate(sides)


def _plate(uv: np.ndarray, F: np.ndarray, held: np.ndarray) -> np.ndarray:
    """Heights over a flat mesh that bend the least, the first len(held) vertices held: squared Laplacian (cotangent
    weights) over the free places, least at the solution. A shape that needs no bending inside comes out exactly."""
    n = len(uv)
    P = uv[F]
    a, b = P[:, [1, 2, 0]] - P, P[:, [2, 0, 1]] - P
    twice = np.abs(a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0])
    cot = (a * b).sum(2) / twice / 2
    i, j = F[:, [1, 2, 0]].ravel(), F[:, [2, 0, 1]].ravel()
    L = coo_matrix((np.r_[cot.ravel(), cot.ravel()], (np.r_[i, j], np.r_[j, i])), (n, n)).tocsr()
    L = L - diags(np.asarray(L.sum(1)).ravel())
    size = np.bincount(F.ravel(), np.repeat(twice[:, 0] / 6, 3), n)
    edges, count = np.unique(np.sort(np.c_[i, j], axis=1), axis=0, return_counts=True)
    inside = np.setdiff1d(F.ravel(), edges[count == 1])                  # every vertex off the rim bends the sheet
    A = (diags(1 / np.sqrt(size[inside])) @ L[inside]).tocsc()
    free = np.intersect1d(np.arange(len(held), n), F.ravel())
    w = np.zeros(n)
    w[:len(held)] = held
    Af = A[:, free]
    w[free] = spsolve((Af.T @ Af).tocsc(), -(Af.T @ (A @ w)))
    return w


def patch(outline, wall: float, inner=(), corners=(), behind=(0, 0, -1), tol: float = 0.05,
          step: float = STEP_MM) -> Surface:
    """One smooth surface filling a closed outline of any shape, as a wall (Patch of a CAD seat).

    outline: three or more points round the edge (mm), in order; the loop closes itself. corners: indices of the points
    where the edge is sharp (a leaf's two tips); elsewhere it runs smooth. inner: points the surface passes through
    inside the outline (a midrib, a dome's top). The surface is the one that bends least (a thin plate), as a height
    above the outline's own plane, so an outline that wraps round (a half tube) is refused and built in parts."""
    _check_wall(wall)
    outline, inner = np.asarray(outline, float), np.asarray(inner, float).reshape(-1, 3)
    if outline.ndim != 2 or outline.shape[1:] != (3,) or not np.isfinite(outline).all() or not np.isfinite(inner).all():
        raise SurfaceError(f'outline and inner: points of 3 finite numbers (mm), got shape {outline.shape}')
    if len(outline) > 1 and np.linalg.norm(outline[0] - outline[-1]) < 1e-6:
        outline = outline[:-1]
    if len(outline) < 3:
        raise SurfaceError('an outline is three or more points round the edge')
    corners = sorted(set(corners))
    if corners and not (0 <= corners[0] and corners[-1] < len(outline)):
        raise SurfaceError(f'corner indices {corners}: points of the outline, 0 to {len(outline) - 1}')
    rim = _rim(outline, corners, step)
    longest = float(np.linalg.norm(rim[:, None] - rim[::max(len(rim) // 200, 1)][None], axis=2).max())
    if not LONGEST_MM[0] <= longest <= LONGEST_MM[1]:
        raise SurfaceError(f'the outline is {longest:.1f} mm across: proven from {LONGEST_MM[0]:.0f} to '
                           f'{LONGEST_MM[1]:.0f} mm; check the scale, or build it in parts')
    centre = rim.mean(0)
    e1, e2, normal = np.linalg.svd(rim - centre, full_matrices=False)[2]
    lean = -float(normal @ (np.asarray(behind, float) / np.linalg.norm(behind)))
    if abs(lean) < 0.05:
        raise SurfaceError('which side of the surface the metal is on cannot be told: give behind=(x, y, z), '
                           'the direction from the face into the metal')
    normal = normal * np.sign(lean)
    e2 = np.cross(normal, e1)
    flat = (rim - centre) @ np.c_[e1, e2]
    area = Polygon(flat)
    if not area.is_valid:
        raise SurfaceError('the outline crosses itself, seen square onto its own plane: list its points in order round '
                           'the edge; an outline that wraps round is built in parts')
    place = (inner - centre) @ np.c_[e1, e2, normal]
    outside = ~shapely.contains_xy(area, place[:, 0], place[:, 1])
    if outside.any():
        k = int(np.flatnonzero(outside)[0])
        raise SurfaceError(f'inner point {k} {_where(inner[k])} is outside the outline: move it inside, or widen it')
    for i, j in cKDTree(place[:, :2]).query_pairs(MEET_MM):
        if abs(place[i, 2] - place[j, 2]) > tol:
            raise SurfaceError(f'inner points {i} and {j} lie over one place, {abs(place[i, 2] - place[j, 2]):.2f} mm '
                               'apart in height: the surface would drift from one; keep one')
    xs, ys = np.arange(flat[:, 0].min(), flat[:, 0].max(), step), np.arange(flat[:, 1].min(), flat[:, 1].max(), step * .866)
    grid = np.stack(np.meshgrid(xs, ys), axis=2)
    grid[1::2, :, 0] += step / 2
    grid = grid.reshape(-1, 2)
    room = area.buffer(-step / 2)
    shapely.prepare(room)
    grid = grid[shapely.contains_xy(room, grid[:, 0], grid[:, 1])]
    heights = (rim - centre) @ normal
    if len(place):
        grid = grid[cKDTree(place[:, :2]).query(grid)[0] > step / 2]
    uv = np.r_[flat, place[:, :2], grid]
    F = Delaunay(uv).simplices
    mid = uv[F].mean(1)
    u, v = uv[F[:, 1]] - uv[F[:, 0]], uv[F[:, 2]] - uv[F[:, 0]]
    F = F[shapely.contains_xy(area, mid[:, 0], mid[:, 1]) & (u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0] > 1e-9)]
    w = _plate(uv, F, np.r_[heights, place[:, 2]])
    face = trimesh.Trimesh(centre + uv @ np.c_[e1, e2].T + w[:, None] * normal, F, process=False)
    face.remove_unreferenced_vertices()
    given = np.r_[outline, inner]
    d = trimesh.proximity.closest_point(face, given)[1]
    if d.max() > tol:
        k = int(d.argmax())
        raise SurfaceError(f'the surface drifts {d.max():.3f} mm from point {_where(given[k])}, more than tol {tol}: '
                           'ease the outline there, or give a larger tol')
    return Surface(_wall(face, wall), face, float(d.max()), wall)


# ================================================================================================= between two edges

@dataclass(frozen=True)
class Edge:
    """An edge of the surface: points along it (mm) and, one for all or one each, the direction in which the surface
    leaves them into the gap. normals: out of the part's metal; bend: the part's curvature (1/mm) at each point in that
    direction, below 0 on a convex face (edge_on gives both)."""
    points: np.ndarray
    leaves: np.ndarray
    normals: np.ndarray | None = None
    bend: np.ndarray | None = None

    def __post_init__(self):
        p = np.asarray(self.points, float)
        if p.ndim != 2 or p.shape[1] != 3 or len(p) < 2:
            raise SurfaceError(f'an edge is two or more (x, y, z) points, got shape {p.shape}')
        d = np.broadcast_to(np.asarray(self.leaves, float), p.shape)
        size = np.linalg.norm(d, axis=1, keepdims=True)
        if not (np.isfinite(d).all() and size.min() > 1e-9):
            raise SurfaceError('a direction the surface leaves an edge in is zero or not finite')
        object.__setattr__(self, 'points', p)
        object.__setattr__(self, 'leaves', d / size)


def edge_on(part, points, towards) -> Edge:
    """An edge lying on a built part (trimesh or manifold3d): the surface leaves it along the part's own face, towards
    the point `towards`. Give points on a face, not on a sharp rim: there the face they belong to is not known."""
    if isinstance(part, m3d.Manifold):
        m = part.to_mesh64()
        part = trimesh.Trimesh(np.array(m.vert_properties[:, :3]), np.array(m.tri_verts), process=False)
    p = np.asarray(points, float)
    if p.ndim != 2 or p.shape[1] != 3 or len(p) < 2:
        raise SurfaceError(f'an edge is two or more (x, y, z) points, got shape {p.shape}')
    on, dist, tri = trimesh.proximity.closest_point(part, p)
    if dist.max() > OFF_PART_MM:
        k = int(dist.argmax())
        raise SurfaceError(f'edge point {k} {_where(p[k])} is {dist[k]:.2f} mm off the part: put it on the part '
                           f'(within {OFF_PART_MM} mm)')
    bary = trimesh.triangles.points_to_barycentric(part.triangles[tri], on)
    normal = part.face_normals[tri].copy()
    corners = part.vertex_normals[part.faces[tri]]
    # the smoothed normal, only on a smooth place: beside a crisp edge or a flat cap the corners' normals lean away
    smooth = (np.einsum('ikj,ij->ik', corners, normal) > np.cos(np.radians(5))).all(axis=1)
    normal[smooth] = trimesh.unitize((corners[smooth] * bary[smooth, :, None]).sum(1))
    along = trimesh.unitize(np.gradient(on, axis=0))
    leaves = np.cross(normal, along)
    sign = np.sign(np.einsum('ij,j->i', leaves, np.asarray(towards, float) - on.mean(0)).sum())
    if sign == 0:
        raise SurfaceError('`towards` lies along the edge itself: give a point across the gap')
    return Edge(on, leaves * sign, normal, _bend(part, on, leaves * sign, normal))


def _three(a, b, c) -> np.ndarray:
    """Signed curvature of the circle through three rows of (x, z) points, x rising: above 0 curving up."""
    u, v = b - a, c - a
    twice = u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]
    sides = np.linalg.norm(u, axis=-1) * np.linalg.norm(c - b, axis=-1) * np.linalg.norm(v, axis=-1)
    return 2 * twice / sides


def _bend(part, on, leaves, normal) -> np.ndarray | None:
    """The part's curvature at each edge point, read from its own face behind the edge; None where there is no smooth
    face that far back."""
    flat = [np.zeros((len(on), 2))]
    for back in (BEND_STEP_MM, 2 * BEND_STEP_MM):
        start = on - back * leaves + back * normal
        hits, ray, tri = part.ray.intersects_location(start, -normal)
        depth = np.full(len(on), np.inf)
        found = np.full((len(on), 2), np.nan)
        for hit, k, t in zip(hits, ray, tri):
            d = np.linalg.norm(hit - start[k])
            if d < depth[k] and part.face_normals[t] @ normal[k] > np.cos(np.radians(60)):
                depth[k] = d
                found[k] = (hit - on[k]) @ leaves[k], (hit - on[k]) @ normal[k]
        if not np.all(depth < 2 * back):
            return None
        flat.insert(0, found)
    return _three(*flat)


def between(a: Edge, b: Edge, wall: float, behind=None, bulge: float = 1.0, step: float = STEP_MM,
            continuity: str | None = None) -> Surface:
    """A surface from edge a to edge b, leaving each the way it says (tangent at both), as a wall. Give both edges'
    points in the same order. bulge: how far it holds those directions (0.3 nearly straight, 1.5 full).
    behind: the direction into the metal; edges from edge_on() know it.
    continuity: 'curvature' (the default for two edges from edge_on) or 'tangent' (the default otherwise)."""
    _check_wall(wall)
    if not 0.2 <= bulge <= 2.0:
        raise SurfaceError(f'bulge {bulge}: give 0.2 to 2')
    if continuity is None:
        continuity = 'curvature' if a.normals is not None and b.normals is not None else 'tangent'
    if continuity not in ('tangent', 'curvature'):
        raise SurfaceError(f"continuity {continuity!r}: 'tangent' or 'curvature'")
    if continuity == 'curvature':
        for edge, name in ((a, 'edge a'), (b, 'edge b')):
            if edge.bend is None:
                raise SurfaceError(f'{name}: no curvature to match (it needs a smooth face {2 * BEND_STEP_MM} mm behind '
                                   "the edge, read by edge_on): move the edge onto the face, or give continuity='tangent'")
    curves = [_Curve(e.points, name) for e, name in ((a, 'edge a'), (b, 'edge b'))]
    n = max(int(np.ceil(max(c.length for c in curves) / step)) + 1, 8)
    U = np.linspace(0, 1, n)
    pa, pb = (c(U) for c in curves)
    reversed_, straight = np.linalg.norm(pa - pb[::-1], axis=1).sum(), np.linalg.norm(pa - pb, axis=1).sum()
    if reversed_ < straight - 1e-6:
        raise SurfaceError("edge b's points run the other way: give both edges in the same order")
    gap = np.linalg.norm(pb - pa, axis=1)
    if not (GAP_MM[0] <= gap.min() + 1e-9 and gap.max() <= GAP_MM[1] + 1e-9):
        raise SurfaceError(f'the gap between the edges is {gap.min():.2f} to {gap.max():.2f} mm: proven from '
                           f'{GAP_MM[0]:.0f} to {GAP_MM[1]:.0f} mm')

    def along_u(edge, curve, values):
        chord = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(edge.points, axis=0), axis=1))] / curve.length
        return np.stack([np.interp(U, chord, column) for column in np.atleast_2d(values.T)], 1)

    def at_u(edge, curve, values):
        return trimesh.unitize(along_u(edge, curve, values))
    ta, tb = at_u(a, curves[0], a.leaves), -at_u(b, curves[1], b.leaves)
    reach = bulge * gap[:, None]
    nv = max(int(np.ceil(gap.max() * 1.3 / step)) + 1, 8)
    w = np.linspace(0, 1, nv)[None, :, None]
    bends = [None, None]
    a0 = a1 = np.zeros_like(pa)
    if continuity == 'curvature':
        bends = [along_u(e, c, e.bend)[:, 0] for e, c in ((a, curves[0]), (b, curves[1]))]
        a0, a1 = (k[:, None] * reach ** 2 * at_u(e, c, e.normals) for k, e, c in zip(bends, (a, b), curves))
    # Hermite: place, direction and (for curvature) second derivative at both ends; cubic, or quintic
    w3, w4, w5 = w ** 3, w ** 4, w ** 5
    if continuity == 'curvature':
        terms = ((1 - 10 * w3 + 15 * w4 - 6 * w5, pa), (w - 6 * w3 + 8 * w4 - 3 * w5, reach * ta),
                 ((w ** 2 - 3 * w3 + 3 * w4 - w5) / 2, a0), ((w3 - 2 * w4 + w5) / 2, a1),
                 (-4 * w3 + 7 * w4 - 3 * w5, reach * tb), (10 * w3 - 15 * w4 + 6 * w5, pb))
    else:
        terms = ((2 * w3 - 3 * w ** 2 + 1, pa), (w3 - 2 * w ** 2 + w, reach * ta),
                 (-2 * w3 + 3 * w ** 2, pb), (w3 - w ** 2, reach * tb))
    P = sum(h * value[:, None] for h, value in terms)

    if behind is not None:
        outward = -np.asarray(behind, float)
    elif a.normals is not None and b.normals is not None:
        outward = at_u(a, curves[0], a.normals).sum(0) + at_u(b, curves[1], b.normals).sum(0)
    else:
        raise SurfaceError('edges given by hand do not say which side the metal is on: give behind=(x, y, z)')
    face = _faced(P, outward / np.linalg.norm(outward))

    # the joints, measured on the delivered grid: the blend's own tangent plane and curvature against the part's
    measured = []
    for edge, curve, rows, t, bend in ((a, curves[0], P[:, :4], ta, bends[0]), (b, curves[1], P[:, ::-1][:, :4], -tb, bends[1])):
        leave = trimesh.unitize(-3 * rows[:, 0] + 4 * rows[:, 1] - rows[:, 2])
        pct = None
        if edge.normals is None:
            turn = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', leave, t), -1, 1)))
        else:
            normal = at_u(edge, curve, edge.normals)
            own = trimesh.unitize(np.cross(np.gradient(rows[:, 0], axis=0), leave))
            turn = np.degrees(np.arccos(np.clip(np.abs(np.einsum('ij,ij->i', own, normal)), 0, 1)))
            if bend is not None:
                flat = np.stack([np.einsum('ik,ijk->ij', t, rows - rows[:, :1]),
                                 np.einsum('ik,ijk->ij', normal, rows - rows[:, :1])], -1)
                first, second = (_three(*np.moveaxis(flat[:, k:k + 3], 1, 0)) for k in (0, 1))
                off = np.abs(2 * first - second - bend) / np.maximum(np.abs(bend), 0.05)
                pct = float(100 * np.percentile(off[1:-1], 95))
        mm = float(np.linalg.norm(rows[:, 0] - curve(U), axis=1).max())
        measured.append({'mm': mm, 'deg': float(np.percentile(turn[1:-1], 95)), 'curve_pct': pct})
    for name, j in zip(('a', 'b'), measured):
        if j['mm'] > JOINT_MM or j['deg'] > KINK_DEG or (j['curve_pct'] or 0) > BEND_PCT:
            bend = '' if j['curve_pct'] is None else f' and its curvature is {j["curve_pct"]:.0f} % off'
            raise SurfaceError(f'at edge {name} the surface is {j["mm"]:.3f} mm off and turns {j["deg"]:.1f} deg against the part{bend}: not smooth; '
                               'the edge points run across a crease of the part, or the edges are twisted against each '
                               'other: keep each edge on one smooth face')

    # run on a little into each part, just under its face, so that the union fuses
    normals = _normals_on(P, face)
    follow = [np.zeros_like(pa) if k is None else 0.5 * LAP_MM ** 2 * k[:, None] * at_u(e, c, e.normals)
              for k, e, c in zip(bends, (a, b), curves)]                        # the lap bends as the part does
    start = P[:, :1] - LAP_MM * ta[:, None] - SINK_MM * normals[:, :1] + follow[0][:, None]
    end = P[:, -1:] + LAP_MM * tb[:, None] - SINK_MM * normals[:, -1:] + follow[1][:, None]
    whole = _faced(np.concatenate([start, P, end], axis=1), outward / np.linalg.norm(outward))
    drift = float(max(trimesh.proximity.closest_point(whole, e.points)[1].max() for e in (a, b)))
    return Surface(_wall(whole, wall), whole, drift, wall, tuple(measured), grid=P)


def _normals_on(P: np.ndarray, face: trimesh.Trimesh) -> np.ndarray:
    """The face's vertex normals laid back on its grid."""
    _, nearest = cKDTree(face.vertices).query(P.reshape(-1, 3))
    return face.vertex_normals[nearest].reshape(P.shape)


# ================================================================================================= a design flowed on

def flow(design, onto: Surface, fit: str = 'true', sink: float = 0.1, edge: float = 0.2) -> m3d.Manifold:
    """A flat design laid along a surface's own two directions, every height along its normal (FlowAlongSrf of a CAD
    seat). design: a closed solid drawn flat, x along the surface's first direction (the `along` curves), y across it,
    z its height; its lowest point is set `sink` mm into the face, so that the two unite.

    fit='true': true size, centred; lengths are kept along the surface's middle line and on every line across it.
    fit='stretch': the design's box covers the surface from edge to edge."""
    if fit not in ('true', 'stretch'):
        raise SurfaceError(f"fit {fit!r}: 'true' or 'stretch'")
    if onto.grid is None:
        raise SurfaceError('this surface has no two directions to flow along (patch): build the face with through() '
                           'or between()')
    if isinstance(design, trimesh.Trimesh):
        design = m3d.Manifold(m3d.Mesh64(np.array(design.vertices, np.float64), np.array(design.faces, np.uint64)))
    if design.status() != m3d.Error.NoError or design.is_empty() or design.volume() <= 0:
        raise SurfaceError('the design is not a closed solid with its faces out')
    G = onto.grid
    nu, nv = G.shape[:2]
    N = onto.face.vertex_normals[cKDTree(onto.face.vertices).query(G.reshape(-1, 3))[1]].reshape(G.shape)
    along = np.r_[np.zeros((1, nv)), np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2), axis=0)]
    cross = np.c_[np.zeros(nu), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), axis=1)]
    mid = nv // 2
    line = along[:, mid]
    # a surface whose two directions turn the other way round from the design's x and y would mirror it
    turned = np.einsum('ij,ij->i', np.cross(np.gradient(G, axis=0)[:, mid], np.gradient(G, axis=1)[:, mid]), N[:, mid])
    hand = np.sign(turned.sum())
    low, high = np.reshape(design.bounding_box(), (2, 3))
    span, centre = high - low, (low + high) / 2

    def at(grid, i, j):
        i0, j0 = np.minimum(i.astype(int), nu - 2), np.minimum(j.astype(int), nv - 2)
        a, b = (i - i0)[:, None], (j - j0)[:, None]
        return ((grid[i0, j0] * (1 - b) + grid[i0, j0 + 1] * b) * (1 - a)
                + (grid[i0 + 1, j0] * (1 - b) + grid[i0 + 1, j0 + 1] * b) * a)

    def place(q):
        x, y = q[:, 0] - centre[0], (q[:, 1] - centre[1]) * hand
        s = x + line[-1] / 2 if fit == 'true' else (x / span[0] + 0.5) * line[-1]
        i = np.interp(s, line, np.arange(nu))
        i0 = np.minimum(i.astype(int), nu - 2)
        a = i - i0
        j, past = np.empty(len(q)), 0.0
        for k in range(0, len(q), 4096):
            part = slice(k, k + 4096)
            rows = cross[i0[part]] * (1 - a[part, None]) + cross[i0[part] + 1] * a[part, None]
            t = y[part] + rows[:, mid] if fit == 'true' else (y[part] / span[1] + 0.5) * rows[:, -1]
            past = max(past, float(np.max(np.r_[-t, t - rows[:, -1]])))
            c = np.clip((rows <= t[:, None]).sum(1) - 1, 0, nv - 2)
            r = np.arange(len(t))
            step = rows[r, c + 1] - rows[r, c]
            j[part] = c + np.clip((t - rows[r, c]) / np.where(step > 0, step, 1), 0, 1)
        n = at(N, i, j)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        h = q[:, 2] - low[2] - sink
        return at(G, i, j) + n * h[:, None], n, past

    if fit == 'true' and span[0] > line[-1] + 0.01:
        raise SurfaceError(f'the design is {span[0]:.1f} mm long and the surface {line[-1]:.1f} mm: make it shorter, or '
                           "give fit='stretch'")
    fine = design.refine_to_length(edge)
    q = np.asarray(fine.to_mesh64().vert_properties)[:, :3]
    p, n, past = place(q)
    if past > 0.01:
        raise SurfaceError(f'the design runs {past:.2f} mm past the surface across it: make it narrower, or give '
                           "fit='stretch'")
    # the map turns inside out where the design stands taller than the surface's hollow bends
    inward = np.sign(centre[:2] - q[:, :2])
    inward[inward == 0] = 1
    nudge = 0.05
    px = place(q + np.c_[inward[:, 0] * nudge, np.zeros((len(q), 2))])[0]
    py = place(q + np.c_[np.zeros(len(q)), inward[:, 1] * nudge, np.zeros(len(q))])[0]
    det = np.einsum('ij,ij->i', np.cross((px - p) * inward[:, :1], (py - p) * inward[:, 1:]), n)
    if det.min() < -1e-9:                 # 0 at a tip, where the surface has no width
        raise SurfaceError(f'the surface\'s bend is tighter than the design is tall near {_where(p[int(det.argmin())])}: '
                           'make the design lower there, or ease the curve')
    out = fine.warp_batch(lambda v: place(np.asarray(v))[0])
    if out.status() != m3d.Error.NoError or out.volume() <= 0:
        raise SurfaceError(f'the flowed design does not close ({out.status().name}): make it smaller than the surface')
    return out
