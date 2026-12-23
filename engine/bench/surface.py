"""A smooth surface through curves traced on the photo, or between two edges of built parts, as a thick closed wall.

    nose = surface.on_photo(cam, pixels, z)                      # a traced line, at the depth you decide (mm, towards the viewer)
    petal = surface.through(along=[left, midrib, right], across=[base, mid, tip[None]], wall=0.8)
    a = surface.edge_on(band, points_on_band, towards=head_centre)
    b = surface.edge_on(head, points_on_head, towards=band_centre)
    shoulder = surface.between(a, b, wall=0.9)                   # leaves each part along its own surface
    metal = petal.solid + shoulder.solid;  print(petal.report)

The traced curves are the face of the metal; the wall goes behind it. `through` is a Gordon surface (Loft + Loft -
tensor product of natural cubic splines): every curve lies on it. It is measured against the points you gave and refused
when it is further than `tol` from one of them. What lies between two curves is a smooth guess: a feature that no curve
crosses (an eye, a groove) is not there. Page: agent/skills/network_surface.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.spatial import cKDTree

LONGEST_MM = (2.0, 60.0)       # the longest curve: proven range (test_surface.py)
GAP_MM = (1.0, 30.0)           # between(): the gap bridged
WALL_MM = (0.5, 5.0)
MEET_MM = 0.15                 # two curves that cross must pass this close
END_MM = 0.2                   # and a curve may run this far past the edge curve it ends on
STEP_MM = 0.1                  # grid of the delivered face (the detail bar: facet edges 0.1 mm)
OFF_PART_MM = 0.05             # an edge point of edge_on() lies on its part this closely
SINK_MM, LAP_MM = 0.02, 0.15   # between(): the blend runs on this far into each part, this far under its face
KINK_DEG = 5.0                 # between(): largest angle allowed between the blend and a part at their joint
CREASE_DEG = 50.0              # neighbouring facets of a smooth face never turn more


class SurfaceError(ValueError):
    """What could not be built and what to change."""


@dataclass
class Surface:
    solid: m3d.Manifold              # the wall
    face: trimesh.Trimesh            # the traced side of it, normals out of the metal
    drift: float = 0.0               # mm: the furthest given point from the face
    wall: float = 0.0
    kink: tuple = ()                 # between(): degrees at the two joints
    notes: tuple = field(default_factory=tuple)

    def mesh(self) -> trimesh.Trimesh:
        m = self.solid.to_mesh64()
        return trimesh.Trimesh(np.array(m.vert_properties[:, :3]), np.array(m.tri_verts), process=False)

    @property
    def report(self) -> str:
        low, high = np.reshape(self.solid.bounding_box(), (2, 3))
        words = [(f'surface {" x ".join(f"{d:.1f}" for d in high - low)} mm, wall {self.wall:.2f}, '
                  f'{self.solid.volume():.1f} mm3, furthest given point {self.drift:.3f} mm off')]
        if self.kink:
            words.append(f'joints turn {self.kink[0]:.1f} and {self.kink[1]:.1f} deg')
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
    U, V = (np.union1d(np.linspace(0, 1, int(np.ceil(length / step)) + 1), k) for length, k in zip(size, (u, v)))
    drop = lambda g, knots: g[np.r_[True, np.diff(g) > 1e-4] | np.isin(g, knots)]   # no slivers beside a knot
    U, V = drop(U, u), drop(V, v)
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
                           'there; give a thinner wall, or ease the curve')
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


def through(along, across, wall: float, behind=(0, 0, -1), tol: float = 0.05, step: float = STEP_MM) -> Surface:
    """One smooth surface through a network of curves, as a wall.

    along: two or more curves ((n, 3) points, mm) running the same way, listed from one side edge to the other.
    across: two or more curves crossing all of them, listed from one end to the other; the first and last may be a
    single point, where the along curves meet in a tip. behind: the direction from the face into the metal."""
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
    face = _faced(_gordon(along, across, step), -np.asarray(behind, float) / np.linalg.norm(behind))
    drift, worst = 0.0, ''
    for curve in along + across:
        d = trimesh.proximity.closest_point(face, curve.given)[1]
        if d.max() > drift:
            drift, worst = float(d.max()), f'{curve.name}, point {int(d.argmax())} {_where(curve.given[d.argmax()])}'
    if drift > tol:
        raise SurfaceError(f'the surface drifts {drift:.3f} mm from {worst}, more than tol {tol}: the curves miss each '
                           'other there (move that point onto the crossing curve), or give a larger tol')
    return Surface(_wall(face, wall), face, drift, wall)


# ================================================================================================= between two edges

@dataclass(frozen=True)
class Edge:
    """An edge of the surface: points along it (mm) and, one for all or one each, the direction in which the surface
    leaves them into the gap. normals: out of the part's metal (edge_on gives them)."""
    points: np.ndarray
    leaves: np.ndarray
    normals: np.ndarray | None = None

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
    return Edge(on, leaves * sign, normal)


def between(a: Edge, b: Edge, wall: float, behind=None, bulge: float = 1.0, step: float = STEP_MM) -> Surface:
    """A surface from edge a to edge b, leaving each the way it says (tangent at both), as a wall. Give both edges'
    points in the same order. bulge: how far it holds those directions (0.3 nearly straight, 1.5 full).
    behind: the direction into the metal; edges from edge_on() know it."""
    _check_wall(wall)
    if not 0.2 <= bulge <= 2.0:
        raise SurfaceError(f'bulge {bulge}: give 0.2 to 2')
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

    def at_u(edge, curve, values):
        chord = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(edge.points, axis=0), axis=1))] / curve.length
        return trimesh.unitize(np.stack([np.interp(U, chord, values[:, k]) for k in range(3)], 1))
    ta, tb = at_u(a, curves[0], a.leaves), -at_u(b, curves[1], b.leaves)
    reach = bulge * gap[:, None]
    nv = max(int(np.ceil(gap.max() * 1.3 / step)) + 1, 8)
    w = np.linspace(0, 1, nv)[None, :, None]
    P = ((2 * w ** 3 - 3 * w ** 2 + 1) * pa[:, None] + (w ** 3 - 2 * w ** 2 + w) * (reach * ta)[:, None]
         + (-2 * w ** 3 + 3 * w ** 2) * pb[:, None] + (w ** 3 - w ** 2) * (reach * tb)[:, None])

    if behind is not None:
        outward = -np.asarray(behind, float)
    elif a.normals is not None and b.normals is not None:
        outward = at_u(a, curves[0], a.normals).sum(0) + at_u(b, curves[1], b.normals).sum(0)
    else:
        raise SurfaceError('edges given by hand do not say which side the metal is on: give behind=(x, y, z)')
    face = _faced(P, outward / np.linalg.norm(outward))

    # how smooth the joint is: the blend's own normal at an edge against the part's there
    kink = []
    for edge, curve, row, t in ((a, curves[0], 0, ta), (b, curves[1], -1, tb)):
        if edge.normals is None:
            want = t
            leave = trimesh.unitize(P[:, 1] - P[:, 0] if row == 0 else P[:, -1] - P[:, -2])
            angle = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', leave, want), -1, 1)))
        else:
            points = P[:, row]
            sides = np.gradient(points, axis=0), (P[:, 1] - P[:, 0] if row == 0 else P[:, -1] - P[:, -2])
            own = trimesh.unitize(np.cross(*sides))
            angle = np.degrees(np.arccos(np.clip(np.abs(np.einsum('ij,ij->i', own, at_u(edge, curve, edge.normals))), 0, 1)))
        kink.append(float(np.percentile(angle[1:-1], 95)))
    if max(kink) > KINK_DEG:
        raise SurfaceError(f'the surface meets its edges at {kink[0]:.0f} and {kink[1]:.0f} deg, not smoothly: the edge '
                           'points run across a crease of the part, or the edges are twisted against each other; keep '
                           'each edge on one smooth face')

    # run on a little into each part, just under its face, so that the union fuses
    normals = _normals_on(P, face)
    start = P[:, :1] - LAP_MM * ta[:, None] - SINK_MM * normals[:, :1]
    end = P[:, -1:] + LAP_MM * tb[:, None] - SINK_MM * normals[:, -1:]
    whole = _faced(np.concatenate([start, P, end], axis=1), outward / np.linalg.norm(outward))
    drift = float(max(trimesh.proximity.closest_point(whole, e.points)[1].max() for e in (a, b)))
    return Surface(_wall(whole, wall), whole, drift, wall, tuple(kink))


def _normals_on(P: np.ndarray, face: trimesh.Trimesh) -> np.ndarray:
    """The face's vertex normals laid back on its grid."""
    _, nearest = cKDTree(face.vertices).query(P.reshape(-1, 3))
    return face.vertex_normals[nearest].reshape(P.shape)
