"""Solids for the Met armlet's clasp: granules, beaded wires, granulated bosses and frames. Lengths in mm.

Everything is an exact mesh in manifold3d. A granule is sunk half-way into its carrier and touches its neighbours, so no
slot stays open between them.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import shapely
import trimesh

GRAIN = 0.52                    # granule diameter; about 0.42 on the original
PITCH = 0.48                    # granule spacing along a row: neighbours overlap by 0.04
ROW = 0.43                      # spacing of the rows of a granulated field
LIFT = 0.04                     # a field's granules stand this much prouder than half: deeper, darker valleys
FINE_STEP = 0.06                # steps below this give rounder granules
BEAD_MIN = 1.0                  # granules from this size on are seen one by one, and get more facets
CRUMB_MM3 = 0.05                # shavings a cut leaves behind; anything larger must hang together

Solid = m3d.Manifold


@dataclass(frozen=True)
class Frame:
    """A local frame: columns of `axes` are its x, y and z directions in piece coordinates."""
    origin: np.ndarray
    axes: np.ndarray

    def place(self, solid: Solid) -> Solid:
        return solid.transform(np.column_stack([self.axes, self.origin]))

    def points(self, local) -> np.ndarray:
        return self.origin + np.asarray(local, float) @ self.axes.T

    def turned(self, about_x_deg: float, origin) -> Frame:
        """The frame turned about its own x axis, set at a point given in its own coordinates."""
        c, s = np.cos(np.radians(about_x_deg)), np.sin(np.radians(about_x_deg))
        return Frame(self.points(origin), self.axes @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]]))


def axis_frame(origin, z_axis, x_hint=(0.0, 1.0, 0.0)) -> Frame:
    z = np.asarray(z_axis, float) / np.linalg.norm(z_axis)
    y = np.cross(z, x_hint)
    y /= np.linalg.norm(y)
    return Frame(np.asarray(origin, float), np.column_stack([np.cross(y, z), y, z]))


def sides(radius: float, step: float) -> int:
    """Facets round a circle: more for a finer step, within what still looks round and stays light."""
    return int(np.clip(np.ceil(2 * np.pi * radius / (8 * step)), 48, 160))


def solid(vertices, faces, name: str) -> Solid:
    made = Solid(m3d.Mesh(np.asarray(vertices, np.float32), np.asarray(faces, np.uint32)))
    if made.status() != m3d.Error.NoError or made.volume() <= 0:
        raise ValueError(f'{name}: not a closed outward solid ({made.status()}, volume {made.volume():.3f})')
    return made


def union(solids: Sequence[Solid]) -> Solid:
    return Solid.batch_boolean(list(solids), m3d.OpType.Add)


def one_body(made: Solid, name: str) -> trimesh.Trimesh:
    """The casting as a mesh. Raises when something floats free of it or a hollow in it is closed."""
    bodies = sorted(made.decompose(), key=lambda b: -b.volume())
    loose = [round(b.volume(), 3) for b in bodies[1:] if b.volume() > CRUMB_MM3]
    if loose:
        where = np.round([np.reshape(b.bounding_box(), (2, 3)).mean(0) for b in bodies[1:len(loose) + 1]], 1).tolist()
        raise ValueError(f'{name}: {len(loose)} loose bodies of {loose} mm3 at {where}')
    if bodies[-1].volume() < -CRUMB_MM3:
        at = np.round(np.reshape(bodies[-1].bounding_box(), (2, 3)).mean(0), 1).tolist()
        raise ValueError(f'{name}: a closed void of {-bodies[-1].volume():.3f} mm3 at {at} cannot drain')
    m = bodies[0].to_mesh()
    return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=False)


def cylinder(radius: float, z0: float, z1: float, step: float, name: str) -> Solid:
    if z1 <= z0 or radius <= 0:
        raise ValueError(f'{name}: cylinder of radius {radius} from {z0} to {z1}')
    return Solid.cylinder(z1 - z0, radius, circular_segments=sides(radius, step)).translate((0, 0, z0))


def tube(outer: float, inner: float, z0: float, z1: float, step: float, name: str) -> Solid:
    return cylinder(outer, z0, z1, step, name) - cylinder(inner, z0 - 1, z1 + 1, step, name)


def rod(a, b, radius: float, step: float, name: str) -> Solid:
    """A round bar between two points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    hint = (0.0, 1.0, 0.0) if abs((b - a)[1]) < 0.9 * np.linalg.norm(b - a) else (1.0, 0.0, 0.0)
    return axis_frame(a, b - a, hint).place(cylinder(radius, 0, float(np.linalg.norm(b - a)), step, name))


def prism(polygon, z0: float, z1: float) -> Solid:
    """Upright walls on a polygon [(x, y), ...]."""
    ring = np.asarray(shapely.geometry.polygon.orient(shapely.Polygon(polygon)).exterior.coords)[:-1]
    return m3d.CrossSection([ring]).extrude(z1 - z0).translate((0, 0, z0))


def loft(rings: np.ndarray, name: str, closed: bool = False, tips: np.ndarray | None = None) -> Solid:
    """Skin over rings (rows, points, 3), capped at both ends by a fan from the ring's middle or from the two `tips`, or
    closed on itself like a wire ring."""
    rows, n = rings.shape[:2]
    i, k = np.meshgrid(np.arange(rows if closed else rows - 1), np.arange(n), indexing='ij')
    a, b = i * n + k, i * n + (k + 1) % n
    c, d = (i + 1) % rows * n + k, (i + 1) % rows * n + (k + 1) % n
    faces = np.concatenate([np.stack(t, -1).reshape(-1, 3) for t in ((a, b, d), (a, d, c))])
    v = rings.reshape(-1, 3)
    if not closed:
        k, first, last = np.arange(n), rows * n, rows * n + 1
        v = np.vstack([v, rings[[0, -1]].mean(1) if tips is None else tips])
        end = (rows - 1) * n
        faces = np.vstack([faces, np.stack([(k + 1) % n, k, np.full(n, first)], 1),
                           np.stack([end + k, end + (k + 1) % n, np.full(n, last)], 1)])
    if trimesh.Trimesh(v, faces, process=False).volume < 0:
        faces = faces[:, ::-1]
    return solid(v, faces, name)


def ring_wire(path: np.ndarray, normals: np.ndarray, diameter: float, name: str, facets: int = 10) -> Solid:
    """A round wire along a closed path; `normals` point away from the carrier."""
    t = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    across = np.cross(t, normals)
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    up = np.cross(across, t)
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    a = np.linspace(0, 2 * np.pi, facets, endpoint=False)[None, :, None]
    return loft(path[:, None] + diameter / 2 * (np.cos(a) * across[:, None] + np.sin(a) * up[:, None]), name, True)


def _grain(facets: int, lowest_deg: float) -> np.ndarray:
    """Rings of points of a ball of radius 1 below its upper pole, down to `lowest_deg`. They lie a little
    outside the ball, so that the facets keep its size and neighbours in a row still overlap."""
    colat = np.radians(np.linspace(0, lowest_deg, facets // 2))[1:, None]
    a = np.linspace(0, 2 * np.pi, facets, endpoint=False)[None]
    ball = np.stack([np.sin(colat) * np.cos(a), np.sin(colat) * np.sin(a), np.cos(colat) * np.ones_like(a)], -1)
    return ball / np.sqrt(np.cos(np.pi / facets))


def grains(points, normals, diameter: float, step: float, sink: float = 0.0) -> list[Solid]:
    """Granules with their middle on the points (or `sink` below), their poles along the normals."""
    small = 14 if step < FINE_STEP else 8
    # a small granule's lower half lies in its carrier: all its rings go to the half that shows
    rings = _grain(small + 10, 160) if diameter >= BEAD_MIN else _grain(small, 100)
    ball = loft(rings * diameter / 2, 'granule', tips=np.array([(0, 0, diameter / 2), (0, 0, -diameter / 2)]))
    points, normals = np.asarray(points, float).reshape(-1, 3), np.asarray(normals, float).reshape(-1, 3)
    out = []
    for p, n in zip(points, normals):
        hint = (1.0, 0.0, 0.0) if abs(n[0]) < 0.8 * np.linalg.norm(n) else (0.0, 1.0, 0.0)
        out.append(axis_frame(p - sink * n / np.linalg.norm(n), n, hint).place(ball))
    return out


def along(path, pitch: float = PITCH, closed: bool = False) -> np.ndarray:
    """Points evenly spaced on a polyline of any dimension."""
    path = np.asarray(path, float)
    path = np.vstack([path, path[:1]]) if closed else path
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    n = max(round(s[-1] / pitch), 1)
    at = np.linspace(0, s[-1], n + 1)[:n if closed else None]
    return np.stack([np.interp(at, s, c) for c in path.T], 1)


def apart(points: np.ndarray, gap: float) -> np.ndarray:
    """Indices of the points kept when none may come nearer than `gap` to one kept before it."""
    kept: list[int] = []
    for i, p in enumerate(points):
        if not kept or np.linalg.norm(points[kept] - p, axis=1).min() >= gap:
            kept.append(i)
    return np.array(kept, int)


def circle_row(radius: float, z: float, diameter: float, step: float, pitch: float = PITCH) -> list[Solid]:
    """Granules in a circle about the z axis, poles along z."""
    a = np.linspace(0, 2 * np.pi, round(2 * np.pi * radius / pitch), endpoint=False)
    p = np.stack([radius * np.cos(a), radius * np.sin(a), np.full_like(a, z)], 1)
    return grains(p, np.tile((0.0, 0.0, 1.0), (len(p), 1)), diameter, step)


def pear_outline(width: float, length: float, towards_deg: float, tip_r: float = 1.1) -> np.ndarray:
    """A pear seen from above, round end about the origin, as 96 points at even angles. length = width: a circle."""
    a = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    rays = np.stack([np.cos(a), np.sin(a)], 1)
    reach = length - width / 2 - tip_r
    if length <= width or reach <= width / 2 - tip_r:
        return rays * width / 2
    t = np.radians(towards_deg)
    tip = shapely.Point(reach * np.cos(t), reach * np.sin(t)).buffer(tip_r)
    hull = shapely.unary_union([shapely.Point(0, 0).buffer(width / 2, 32), tip]).convex_hull
    r = [shapely.LineString([(0, 0), tuple(3 * length * d)]).intersection(hull).length for d in rays]
    return rays * np.array(r)[:, None]


@dataclass(frozen=True)
class Bulb:
    """A boss standing on z: a flat outline drawn up into a dome with a slight point, curling in again below z = 0."""
    outline: np.ndarray
    height: float
    point: float = 0.35         # how far the top is drawn up
    below_deg: float = 125.0    # how far the skin runs, 90 = the widest line

    def at(self, s: np.ndarray, t: np.ndarray) -> np.ndarray:
        """Points at outline position s (0..1 once round) and angle t from the top (radians)."""
        n = len(self.outline)
        x = np.stack([np.interp(s * n, np.arange(n + 1), np.r_[c, c[0]]) for c in self.outline.T], -1)
        z = self.height * np.cos(t) + self.point * np.clip(1 - t / 0.7, 0, None) ** 2
        return np.concatenate([x * np.sin(t)[..., None], z[..., None]], -1)

    def body(self, name: str, rows: int = 28) -> Solid:
        t = np.radians(np.linspace(1.0, self.below_deg, rows))[:, None]
        s = np.arange(len(self.outline))[None] / len(self.outline)
        return loft(self.at(*np.broadcast_arrays(s, t)), name)

    def inside(self, wall: float, name: str) -> Solid:
        r = np.linalg.norm(self.outline, axis=1, keepdims=True)
        if r.min() <= wall or self.height <= wall:
            raise ValueError(f'{name}: too small to be hollow with a {wall} mm wall')
        return Bulb(self.outline * (1 - wall / r), self.height - wall, self.point, self.below_deg).body(name)

    def granulated(self, step: float, start: float = 0.75, end_deg: float = 112.0) -> list[Solid]:
        """Granules in rings round the top, `start` mm from it, each ring turned half a pitch against the last."""
        t = np.linspace(0, np.radians(end_deg), 400)
        mid = self.at(np.full(400, 0.25), t)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))]
        out: list[Solid] = []
        for i, turn in enumerate(np.interp(np.arange(start, s[-1], ROW), s, t)):
            u = np.linspace(0, 1, 193)
            length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(self.at(u, np.full(193, turn)), axis=0), axis=1))]
            count = max(round(length[-1] / PITCH), 3)
            u = np.interp((np.arange(count) + i % 2 / 2) * length[-1] / count, length, u)
            lower, e = np.full(count, turn), 1e-3
            p = self.at(u, lower)
            normal = np.cross(self.at(u, lower + e) - p, self.at((u + e) % 1, lower) - p)
            out += grains(p, normal, GRAIN, step, -LIFT)
        return out


Place = Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]


def on_barrel(radius: float) -> Place:
    """(distance round from +X towards +Y, z) on a barrel about the z axis -> points and outward normals."""
    def place(s, z):
        a = np.asarray(s, float) / radius
        n = np.stack([np.cos(a), np.sin(a), np.zeros_like(a)], -1)
        return radius * n + np.stack([0 * a, 0 * a, z + 0 * a], -1), n
    return place


def curl(place: Place, s: float, z: float, size: float, wire: float, up: bool, name: str) -> list[Solid]:
    """One filigree ring with the small curl inside it, bent onto a carrier."""
    a = np.linspace(0, 2 * np.pi, 28, endpoint=False)
    out = []
    small = 0.46 * size
    for k, (d, dz) in enumerate(((size, 0.0), (small, (1 if up else -1) * (size - small) / 2))):
        r = (d - wire) / 2
        p, n = place(s + r * np.cos(a), z + dz + r * np.sin(a))
        out.append(ring_wire(p, n, wire, f'{name}, ring {k + 1}'))
    return out
