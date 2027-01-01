"""Solids for the Met armlet's clasp: granules, beaded wires, granulated bosses and frames. Lengths in mm.

Everything is an exact mesh in manifold3d. A granule is sunk half-way into its carrier and stands just free of its
neighbours: where they overlapped, the unions left thousands of slivers and tunnels.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import manifold3d as m3d
import networkx as nx
import numpy as np
import shapely
import trimesh
from bench import solids
from frame import ball_facets, wire_facets
from bench.solids import joined as union
from bench.strands import STRAND, STRAND_OFF
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

GRAIN = 0.488                  # granule diameter; about 0.42 on the original
PITCH = 0.55                    # granule spacing along a row
LAID = 0.515                    # and the nearest two of a field stand: a hair apart, so that no two run together
EVEN = 0.545                    # the spacing that the whole field has, were it laid in perfect rows
TRIES, SHAKES = 4, 900           # how often a field is laid, and the steps in which it comes to rest; the one with the smallest bare place stays
ROPE_CORE, ROPE_STEP = 0.41, 0.08 # a rope's solid heart, and its mesh along it, both as in hoop.py
SUNK = 0.025                    # a granule's widest line lies this deep in its carrier. Higher, its skirt shows and the
                                # union cuts every granule into a third more facets
SKIRT = 0.2                     # a small granule's sides go straight down this far, into its carrier
# a small granule's points: (degrees from its top, how many, turned by this share of a step). The fewest that keep every
# facet under 0.1 mm, found by trying
GRAIN_RINGS = ((24.1, 6, 0.26), (44.5, 12, 0.96), (67.0, 15, 0.06), (90.0, 17, 0.04))
MIN_SIDES = 80                  # 4.5 degrees a facet: the detail check wants 5 at most between the facets of a round wall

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
    return int(np.clip(np.ceil(2 * np.pi * radius / (8 * step)), MIN_SIDES, 160))


def solid(vertices, faces, name: str) -> Solid:
    made = Solid(m3d.Mesh(np.asarray(vertices, np.float32), np.asarray(faces, np.uint32)))
    if made.status() != m3d.Error.NoError or made.volume() <= 0:
        raise ValueError(f'{name}: not a closed outward solid ({made.status()}, volume {made.volume():.3f})')
    return made


def one_body(made: Solid, name: str) -> trimesh.Trimesh:
    """The casting as a mesh. Raises when something floats free of it or a hollow in it is closed."""
    m = solids.only_body(made, name).to_mesh()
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


def loft(rings: np.ndarray, name: str, closed: bool = False) -> Solid:
    """Skin over rings (rows, points, 3), capped at both ends by a fan from the ring's middle, or closed on itself like
    a wire ring."""
    rows, n = rings.shape[:2]
    i, k = np.meshgrid(np.arange(rows if closed else rows - 1), np.arange(n), indexing='ij')
    a, b = i * n + k, i * n + (k + 1) % n
    c, d = (i + 1) % rows * n + k, (i + 1) % rows * n + (k + 1) % n
    faces = np.concatenate([np.stack(t, -1).reshape(-1, 3) for t in ((a, b, d), (a, d, c))])
    v = rings.reshape(-1, 3)
    if not closed:
        k, first, last = np.arange(n), rows * n, rows * n + 1
        v = np.vstack([v, rings[[0, -1]].mean(1)])
        end = (rows - 1) * n
        faces = np.vstack([faces, np.stack([(k + 1) % n, k, np.full(n, first)], 1),
                           np.stack([end + k, end + (k + 1) % n, np.full(n, last)], 1)])
    if trimesh.Trimesh(v, faces, process=False).volume < 0:
        faces = faces[:, ::-1]
    return solid(v, faces, name)


def ring_wire(path: np.ndarray, normals: np.ndarray, diameter: float, name: str, facets: int = 0) -> Solid:
    """A round wire along a closed path; `normals` point away from the carrier."""
    t = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    across = np.cross(t, normals)
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    up = np.cross(across, t)
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    a = np.linspace(0, 2 * np.pi, facets or wire_facets(diameter / 2), endpoint=False)[None, :, None]
    return loft(path[:, None] + diameter / 2 * (np.cos(a) * across[:, None] + np.sin(a) * up[:, None]), name, True)


def _grain() -> Solid:
    """The half ball that shows of a small granule, on a straight skirt: half the triangles of a whole ball's cut."""
    r = GRAIN / 2
    points = [[(0.0, 0.0, r)]]
    for down, count, turn in GRAIN_RINGS:
        t, a = np.radians(down), 2 * np.pi * (np.arange(count) + turn) / count
        points.append(r * np.stack([np.sin(t) * np.cos(a), np.sin(t) * np.sin(a), np.full(count, np.cos(t))], 1))
    points.append(points[-1] - (0, 0, SKIRT))
    return Solid.hull_points(np.vstack(points))


def grains(points, normals, diameter: float, sink: float = SUNK) -> list[Solid]:
    """Granules with their middle on the points (or `sink` below), their poles along the normals."""
    r = diameter / 2
    ball = _grain() if diameter == GRAIN else Solid.sphere(r, ball_facets(r))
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


def circle_row(radius: float, z: float, diameter: float, pitch: float = PITCH) -> list[Solid]:
    """Granules in a circle about the z axis, poles along z."""
    a = np.linspace(0, 2 * np.pi, round(2 * np.pi * radius / pitch), endpoint=False)
    p = np.stack([radius * np.cos(a), radius * np.sin(a), np.full_like(a, z)], 1)
    return grains(p, np.tile((0.0, 0.0, 1.0), (len(p), 1)), diameter)


BLUNT = 0.45                    # where two hollows break into each other the wall between them runs out to a feather: a round channel of
                                # this radius along that line leaves an edge over 0.3 thick


def blunt(a: Solid, b: Solid, radius: float = BLUNT) -> list[Solid]:
    """Air along the closed lines where the skins of two hollows cross."""
    return [ring_wire(path, path - path.mean(0), 2 * radius, 'blunted edge', 80) for path in _crossings(a, b)]


def blunt_all(pairs) -> list[Solid]:
    """Air along the crossings of every pair, and midway where two of these lines run side by side: a ridge of no thickness stood there."""
    paths = [path for a, b in pairs for path in _crossings(a, b)]
    out = [ring_wire(path, path - path.mean(0), 2 * BLUNT, 'blunted edge', 80) for path in paths]
    for i, one in enumerate(paths):
        for other in paths[i + 1:]:
            off, which = cKDTree(other).query(one)
            middle = (one + other[which]) / 2
            near = (off < 2 * BLUNT + 0.5) & (off > 0.1)          # what stays between two channels is half a millimetre or more
            balls = [Solid.sphere(BLUNT, 80).translate(m.tolist()) if n else None for m, n in zip(middle, near)]
            out += [Solid.batch_hull([p, q]) for p, q in zip(balls, balls[1:] + balls[:1]) if p is not None and q is not None]
    return out


def _crossings(a: Solid, b: Solid) -> list[np.ndarray]:
    a, b = a.as_original(), b.as_original()
    both = a ^ b
    if both.is_empty() or both.volume() < 1e-3:
        return []
    mesh = both.to_mesh()
    points, faces = np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)
    merged = np.arange(len(points))
    merged[np.asarray(mesh.merge_from_vert, int)] = np.asarray(mesh.merge_to_vert, int)
    faces = merged[faces]
    source = np.repeat(np.asarray(mesh.run_original_id), np.diff(np.asarray(mesh.run_index)) // 3)
    edges = {}
    for tri, own in zip(faces, source):
        for i, k in ((0, 1), (1, 2), (2, 0)):
            edges.setdefault((min(tri[i], tri[k]), max(tri[i], tri[k])), set()).add(own)
    line = nx.Graph([e for e, own in edges.items() if len(own) == 2])
    out = []
    for ring in nx.connected_components(line):
        ring = nx.cycle_basis(line.subgraph(ring))
        path = points[max(ring, key=len)] if ring else []
        if len(path) < 8:
            continue
        path = along(path, 0.12, closed=True)
        out.append(gaussian_filter1d(path, 2, axis=0, mode='wrap'))
    return out


def pear_outline(width: float, length: float, towards_deg: float, tip_r: float = 1.9) -> np.ndarray:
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
    """A boss standing on z: a flat outline drawn up into a round dome, curling in again below z = 0."""
    outline: np.ndarray
    height: float
    below_deg: float = 125.0    # how far the skin runs, 90 = the widest line

    def at(self, s: np.ndarray, t: np.ndarray) -> np.ndarray:
        """Points at outline position s (0..1 once round) and angle t from the top (radians)."""
        n = len(self.outline)
        x = np.stack([np.interp(s * n, np.arange(n + 1), np.r_[c, c[0]]) for c in self.outline.T], -1)
        z = self.height * np.cos(t)
        return np.concatenate([x * np.sin(t)[..., None], z[..., None]], -1)

    def body(self, name: str, turn_deg: float = 4.2) -> Solid:
        rows = int(np.ceil(self.below_deg / turn_deg)) + 1
        t = np.radians(np.linspace(1.0, self.below_deg, rows))[:, None]
        s = np.arange(len(self.outline))[None] / len(self.outline)
        return loft(self.at(*np.broadcast_arrays(s, t)), name)

    def inside(self, wall: float, name: str) -> Solid:
        r = np.linalg.norm(self.outline, axis=1, keepdims=True)
        if r.min() <= wall or self.height <= wall:
            raise ValueError(f'{name}: too small to be hollow with a {wall} mm wall')
        return Bulb(self.outline * (1 - wall / r), self.height - wall, self.below_deg).body(name)

    def field(self, start: float = 0.5, end_deg: float = 102.0) -> tuple[np.ndarray, np.ndarray]:
        """Middles and outward ways of granules spread over the boss from the ball on its top down: every one in the middle of its own share of the skin, and no
        two nearer than LAID. So the field is as even as laid rows, without a hole anywhere, whatever the boss's outline."""
        t, u = np.linspace(1e-3, np.radians(end_deg), 520), np.linspace(0, 1, 1081)[:-1]
        uu, tt = (v.ravel() for v in np.meshgrid(u, t, indexing='ij'))
        skin = self.at(uu, tt)
        e = 1e-3
        out = np.cross(self.at(uu, tt + e) - skin, self.at((uu + e) % 1, tt) - skin)
        area = np.linalg.norm(out, axis=1)
        down = np.linalg.norm(skin - (0, 0, self.height), axis=1)
        keep = down >= start
        skin, out, area = skin[keep], out[keep], area[keep]
        dice = np.random.default_rng(1)
        patch = skin[dice.choice(len(skin), 40000, p=area / area.sum())]
        size = area.sum() * (u[1] - u[0]) * (t[1] - t[0]) / e ** 2
        count = int(size / (EVEN ** 2 * np.sqrt(3) / 2))
        tree = cKDTree(skin)
        out /= area[:, None]
        best = (9.0, None)
        for _ in range(TRIES):
            at = patch[dice.choice(len(patch), count, replace=False)]
            for _ in range(60):                             # first each to the middle of what lies nearest to it
                near = cKDTree(at).query(patch)[1]
                share = np.maximum(np.bincount(near, minlength=count), 1)
                at = np.stack([np.bincount(near, patch[:, k], count) for k in range(3)], 1) / share[:, None]
            for i in range(SHAKES):                         # then all push each other away, and are shaken less and less: rows form
                on = tree.query(at)[1]
                at = skin[on]
                pairs = cKDTree(at).query_pairs(1.5 * EVEN, output_type='ndarray')
                way = at[pairs[:, 0]] - at[pairs[:, 1]]
                far = np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 0.05)
                push = np.minimum((EVEN / far) ** 13, 4) * way / far
                move = np.zeros_like(at)
                np.add.at(move, pairs[:, 0], push)
                np.add.at(move, pairs[:, 1], -push)
                calm = 1 - i / SHAKES
                at = at + 0.03 * EVEN * move * (0.3 + calm) + dice.normal(0, 0.09 * EVEN * max(calm - 0.3, 0) ** 2, at.shape)
            found = tree.query(at)[1]
            found = found[apart(skin[found], LAID - 0.012)]
            bare = cKDTree(skin[found]).query(patch)[0].max()
            if bare < best[0]:
                best = bare, found
        return skin[best[1]], out[best[1]]

    def granulated(self, start: float = 0.5, end_deg: float = 102.0) -> list[Solid]:
        return grains(*self.field(start, end_deg), GRAIN)


Place = Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]


def on_barrel(radius: float) -> Place:
    """(distance round from +X towards +Y, z) on a barrel about the z axis -> points and outward normals."""
    def place(s, z):
        a = np.asarray(s, float) / radius
        n = np.stack([np.cos(a), np.sin(a), np.zeros_like(a)], -1)
        return radius * n + np.stack([0 * a, 0 * a, z + 0 * a], -1), n
    return place


def loop(place: Place, s: float, long: float, size: float, wire: float, up: bool, name: str) -> list[Solid]:
    """One oval filigree loop on a carrier, its middle line `long` round and its outside `size` across, with a small eye at one
    end. Loops that stand `long` apart share the wire where they touch, a figure of eight, as on the original."""
    eye = 0.44 * size
    out = []
    for k, (a, b, at) in enumerate(((long / 2, (size - wire) / 2, 0.0),
                                    ((eye - wire) / 2, (eye - wire) / 2, (1 if up else -1) * (long - eye) / 2))):
        if a < 0.75 * wire:                                                   # the wire would meet itself in the eye and leave a pit: a ball
            out += grains(*place(np.array([s + at]), np.zeros(1)), 0.92 * eye, 0.3 * wire)
            continue
        turn = np.linspace(0, 2 * np.pi, wire_facets(max(a, b) + wire / 2), endpoint=False)
        t = np.arctan2(b * np.sin(turn), a * np.cos(turn))                  # equal turn from point to point
        p, n = place(s + at + a * np.cos(t), b * np.sin(t))
        out.append(ring_wire(p, n, wire, f'{name}, ring {k + 1}'))
    return out


def rope_ring(radius: float, z: float, diameter: float, lead: float, hand: int, name: str) -> Solid:
    """Two strands turned round each other on a solid heart, once round the z axis. Two such rings side by side, turned
    against each other, read as a plait."""
    n = 2 * int(np.ceil(wire_facets(diameter / 2) / 2))
    a = np.arange(n) * 2 * np.pi / n
    off, r = STRAND_OFF * diameter, STRAND * diameter / 2
    section = np.maximum(off * np.abs(np.cos(a)) + np.sqrt(np.clip(r ** 2 - (off * np.sin(a)) ** 2, 0, None)), ROPE_CORE / 2)
    turns = round(2 * np.pi * radius / lead)
    t = np.linspace(0, 2 * np.pi, int(np.ceil(2 * np.pi * radius / ROPE_STEP)), endpoint=False)[:, None]
    at = a[None] + hand * turns * t
    out = radius + section * np.cos(at)
    return loft(np.stack([out * np.cos(t), out * np.sin(t), z + section * np.sin(at)], -1), name, True)
