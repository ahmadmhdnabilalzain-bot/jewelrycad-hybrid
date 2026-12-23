"""A subdivision control cage built, edited and fitted to the photo. Page: agent/skills/cage.md.

    c = cage.loft([('neck', (-8, 0, 0), 3, 3, 3), ('brow', (0, 0, 0), 3, 3, 3), ('nose', (7, 0, 0), 1.5, 1.5, 1.5)],
                  up=(0, 1, 0), around=12, mirror='z')        # a ring: name, centre, mm above, mm below, half width
    c.split('brow', 'nose', .5, 'eyes')                       # a new ring between two rings
    c.inset('neck', 'brow', cols=(1, 3), by=.4, name='eye')   # faces pushed in, a new loop `eye` (and its twin `eye~`)
    c.extrude('neck', 'brow', cols=(1, 3), by=(0, 2, 1), name='ear')
    c.line('browline', [('brow', 2), ('eyes', 2), ('nose', 2)])
    c.crease('browline', 2.5);  c.move('eyes', (0, .3, 0))    # mm
    fitted, report = cage.fit(c, [cage.View(cam, outline=px, lines={'browline': px}, marks={'ring point name': px})])
    print(report);  metal = fitted.solid()                    # one closed manifold, thin walls refused

The cage is the designer's: its rings and loops follow the form, and subdivision makes it smooth everywhere but on the
creased loops. `fit` moves cage points only across the line of sight of each photo; what no photo sees stays as built, and
the report says so. Nothing of a `reference` form is ever delivered (ledger #59): it only pulls the depth.
"""
from __future__ import annotations

import math
import time
import warnings
from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
import scipy.sparse as sp
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

import castability
from cad import sculpt as S

from .camera import Camera, _to_line

WALL_MM = S.MIN_WALL_MM          # thinnest delivered section
FIT_LEVEL = 3                    # subdivision level that is fitted: 64 surface faces for each cage face
MAX_LEVEL = 6
WALL_STEP_MM = .25               # the walls are measured on a surface this fine,
WALL_LEVEL = 5                   # but never finer than this level: a 6th costs 40 s and finds no other wall
ITERATIONS = 45
FAR_MM, NEAR_MM = 8.0, 1.0       # a trace point further than this from the model is not paired, early and late
FAIR = (.5, .15)                 # weight of a smooth correction, early and late
DAMP = 1e-3                      # weight that keeps what nothing sees where it was built
STEP_MM = .6                     # no cage point moves further than this in one iteration
SAMPLE_MM = .2                   # trace points are spaced this far apart
MASK_PX = 1600                   # the silhouette is drawn no larger than this
MARK_WEIGHT, REF_WEIGHT = 1.0, .25
PUSH_WALL = 3                    # a push stops this many walls short of the far side: smoothing thins what is left
HOLD_SHARE = .95                 # an edit that would fold is taken to this share of the last step that does not
ONE_WAY_DEG = 25.0               # photos whose lines of sight differ by less than this do not show depth


class NotFitted(Exception):
    """The fit did not reach the photo, or folded the cage. The words say where, in mm."""


# ================================================================================================= the cage

@dataclass
class Cage:
    V: np.ndarray                                   # cage points, mm
    F: np.ndarray                                   # quads (-1 in the last column: a triangle)
    normal: np.ndarray | None = None                # of the mirror plane through the origin, or None
    names: dict = field(default_factory=dict)       # name -> ordered point ids
    closed: set = field(default_factory=set)        # names that are closed loops
    rings: list = field(default_factory=list)       # the loft's ring names, in order along it
    part: list = field(default_factory=list)        # per point: the name it is reported under
    sharp: dict = field(default_factory=dict)
    patches: dict = field(default_factory=dict)     # name of an extruded loop -> the faces inside it
    held: list = field(default_factory=list)        # words: the edits taken only as far as the cage could go
    sizes: list = field(default_factory=list)       # (unit axis, mm) that stay through every fit

    def copy(self) -> Cage:
        return Cage(self.V.copy(), self.F.copy(), self.normal, {k: list(v) for k, v in self.names.items()},
                    set(self.closed), list(self.rings), list(self.part), dict(self.sharp),
                    {k: list(v) for k, v in self.patches.items()}, list(self.held), list(self.sizes))

    # ------------------------------------------------------------------------------------------ held sizes

    def hold(self, axis, mm: float) -> None:
        """Make the whole form `mm` long along `axis` ('x', 'y', 'z' or a direction) and keep it so through every fit:
        a width the trade knows, a depth from a second view, a size from the order. No photo can move it."""
        a = np.asarray({'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis] if isinstance(axis, str) else axis, float)
        a = a / np.linalg.norm(a)
        if self.normal is not None and 1e-6 < abs(a @ self.normal) < 1 - 1e-6:
            raise ValueError('hold an axis along the mirror normal or square to it: a slanted one breaks the mirror')
        self.sizes = [(b, v) for b, v in self.sizes if abs(a @ b) < 1 - 1e-6] + [(a, float(mm))]
        matrix = self.surface(FIT_LEVEL)[1]
        self.V = self._sized(matrix, self.V)[0]

    def _sized(self, matrix, *more):
        """`more` point sets, scaled as it takes for the surface of the first to have the held sizes."""
        sets = list(more)
        for a, mm in self.sizes:
            along = (matrix @ sets[0]) @ a
            middle, k = (along.max() + along.min()) / 2, mm / np.ptp(along)
            sets = [V + np.outer((k - 1) * (V @ a - middle), a) for V in sets]
        return sets

    # ------------------------------------------------------------------------------------------ folds

    def _hold_back(self, what: str, parts, asked: float, got: float) -> None:
        words = f'{what}: held at {got:.2f} of {asked:.2f} mm, more turns a face over at {", ".join(parts)}'
        self.held.append(words)
        warnings.warn(words, stacklevel=3)

    # ------------------------------------------------------------------------------------------ names and the mirror

    def loop(self, name: str) -> list[int]:
        if name not in self.names:
            raise ValueError(f'no loop {name!r}; there are {", ".join(sorted(self.names))}')
        return self.names[name]

    def _reflect(self, v) -> np.ndarray:
        v = np.asarray(v, float)
        return v if self.normal is None else v - 2 * np.outer(v @ self.normal, self.normal).reshape(v.shape)

    def twins(self) -> np.ndarray:
        """For every cage point the id of its mirror image (itself on the plane, or without a mirror)."""
        if self.normal is None:
            return np.arange(len(self.V))
        d, j = cKDTree(self.V).query(self._reflect(self.V))
        if d.max() > 1e-6:
            raise ValueError(f'the cage is not mirrored: a point is {d.max():.4f} mm from its twin')
        return j

    def _name(self, name: str, ids, closed: bool) -> None:
        self.names[name] = [int(i) for i in ids]
        twin = [int(i) for i in self.twins()[self.names[name]]]
        for key in (name, f'{name}~'):
            self.closed.discard(key)
        self.names.pop(f'{name}~', None)
        if set(twin) != set(self.names[name]):
            self.names[f'{name}~'] = twin
        if closed:
            self.closed |= {n for n in (name, f'{name}~') if n in self.names}

    def _pairs(self, name: str) -> list[tuple[int, int]]:
        ids = self.loop(name)
        return list(zip(ids, ids[1:] + ids[:1] if name in self.closed else ids[1:]))

    def _edges(self) -> set:
        return {tuple(sorted((int(f[i]), int(f[(i + 1) % n])))) for f, n in zip(self.F, self._sizes()) for i in range(n)}

    def _sizes(self) -> np.ndarray:
        return np.where(self.F[:, 3] < 0, 3, 4)

    def line(self, name: str, points) -> None:
        """A named path along cage edges, given as (ring, column) places."""
        ids = [self.loop(ring)[col] for ring, col in points]
        edges = self._edges()
        for (a, b), p, q in zip(zip(ids, ids[1:]), points, points[1:]):
            if tuple(sorted((a, b))) not in edges:
                raise ValueError(f'{p} and {q} are not joined by a cage edge: give the places in between')
        self._name(name, ids, closed=False)

    # ------------------------------------------------------------------------------------------ edits

    def move(self, name: str, mm) -> None:
        """Move a loop by `mm`. With a mirror, the other side moves as its mirror image."""
        mm = np.asarray(mm, float)
        ids = self._carried(name)
        to = self.V.copy()
        if self.normal is None:
            to[ids] += mm
        elif f'{name}~' in self.names:
            to[ids] += mm
            to[self._carried(f'{name}~')] += self._reflect(mm)
        else:
            side = self.V[ids] @ self.normal
            on = np.abs(side) < 1e-9
            flat = mm - (mm @ self.normal) * self.normal
            to[ids] += np.where(on[:, None], flat, np.where(side[:, None] > 0, mm, self._reflect(mm)))
        share, bad = _room(lambda f: _flipped(self.V, self.V + f * (to - self.V), self.F))
        if share < 1:
            asked = float(np.linalg.norm(mm))
            self._hold_back(f'move {name}', self._parts_of(bad), asked, share * asked)
        self.V = self.V + share * (to - self.V)

    def _carried(self, name: str) -> list[int]:
        """A loop's points and, for a feature, all that was cut inside it afterwards."""
        ids = set(self.loop(name))
        if inside := set(self.patches.get(name, ())):
            later = list(self.patches)[list(self.patches).index(name):]
            for key in later:
                if set(self.patches[key]) <= inside:
                    ids |= set(self.names[key])
            ids |= {int(v) for n in inside for v in self.F[n] if v >= 0}
        return sorted(ids)

    def _parts_of(self, faces) -> list[str]:
        return sorted({self.part[int(v)] for f in faces for v in self.F[f] if v >= 0})

    def crease(self, name: str, sharpness: float = S.CREASE_SHARPNESS) -> None:
        """A crisp edge along a loop (0 makes it smooth again)."""
        for key in (name, f'{name}~'):
            if key == name or key in self.names:
                for a, b in self._pairs(key):
                    self.sharp[tuple(sorted((a, b)))] = float(sharpness)

    def split(self, a: str, b: str, t: float, name: str) -> None:
        """A new ring `name` between two neighbouring rings, at share `t` from `a` to `b`."""
        ra, rb = self.loop(a), self.loop(b)
        ia, ib = set(ra), set(rb)
        band = [i for i, f in enumerate(self.F) if f[3] >= 0 and set(map(int, f)) <= ia | ib
                and len(ia & set(map(int, f))) == 2 and len(ib & set(map(int, f))) == 2]
        if len(band) != len(ra):
            raise ValueError(f'{a!r} and {b!r} are not next to each other (or faces between them were inset): no split')
        mid: dict[tuple, int] = {}
        V, part, faces = list(self.V), list(self.part), [f.copy() for f in self.F]
        for i in band:
            f = [int(v) for v in self.F[i]]
            k = next(k for k in range(4) if f[k] in ia and f[(k + 1) % 4] in ib)
            a0, b0, b1, a1 = (f[(k + j) % 4] for j in range(4))
            for u, v in ((a0, b0), (a1, b1)):
                if (u, v) not in mid:
                    mid[u, v] = len(V)
                    V.append((1 - t) * self.V[u] + t * self.V[v])
                    part.append(name)
            faces[i] = np.array([a0, mid[a0, b0], mid[a1, b1], a1])
            faces.append(np.array([mid[a0, b0], b0, b1, mid[a1, b1]]))
            for inside in self.patches.values():
                if i in inside:
                    inside.append(len(faces) - 1)
        self.V, self.F, self.part = np.array(V), np.array(faces), part
        halves = {tuple(sorted(e)): m for e, m in mid.items()}
        for e, m in halves.items():
            if (s := self.sharp.pop(e, None)) is not None:
                self.sharp[tuple(sorted((e[0], m)))] = self.sharp[tuple(sorted((e[1], m)))] = s
        for key, ids in self.names.items():
            out = ids[:1]
            for u, v in self._pairs_of(ids, key in self.closed):
                if (m := halves.get(tuple(sorted((u, v))))) is not None:
                    out.append(m)
                out.append(v)
            self.names[key] = out[:-1] if key in self.closed else out
        self.rings.insert(max(self.rings.index(a), self.rings.index(b)), name)
        u = [next(m for (x, _), m in mid.items() if x == v) for v in ra]
        self._name(name, u, closed=True)

    @staticmethod
    def _pairs_of(ids, closed):
        return list(zip(ids, ids[1:] + ids[:1] if closed else ids[1:]))

    def extrude(self, a: str, b: str | None = None, cols=None, by=(0, 0, 0), shrink: float = 0.0, name: str = 'patch',
                out: float = 0.0) -> None:
        """The faces between rings `a` and `b` from column cols[0] to cols[1], or (without `b`) the faces inside the loop
        `a` of an earlier extrude: moved by `by` mm and `out` mm away from the form (below 0: into it), and shrunk towards
        their middle by `shrink` (0 to 1). Their new rim is the loop `name`; with a mirror the other side does the same."""
        if b is None:
            if a not in self.patches:
                raise ValueError(f'no patch {a!r}: extrude or inset one first')
            what, patch = repr(a), self.patches[a]
        else:
            what = f'the faces from {a!r} to {b!r}, columns {cols}'
            i, j = sorted((self.rings.index(a), self.rings.index(b)))
            around = len(self.loop(self.rings[i]))
            columns = [(cols[0] + k) % around for k in range((cols[1] - cols[0]) % around + 1)]
            wanted = {self.loop(r)[c] for r in self.rings[i:j + 1] for c in columns}
            patch = [n for n, f in enumerate(self.F) if f[3] >= 0 and set(map(int, f)) <= wanted]
            if len(patch) != (j - i) * (len(columns) - 1) or not patch:
                raise ValueError(f'{what}, are not whole any more: extrude the loop inside them by its name')
        twin = self.twins()
        verts = sorted({int(v) for n in patch for v in self.F[n] if v >= 0})
        mirror_verts = {int(twin[v]) for v in verts}
        two = mirror_verts != set(verts)
        if two and mirror_verts & set(verts):
            raise ValueError(f'{what} cross the mirror plane unevenly: give them the same on both sides')
        away = S.poly_normals(self.V, self.F[patch])[1].sum(0)
        away /= np.linalg.norm(away)
        by = np.asarray(by, float) + out * away
        if not two and self.normal is not None:
            by = by - (by @ self.normal) * self.normal
        step = by + shrink * (self.V[verts].mean(0) - self.V[verts])
        new_at = self.V[verts] + self._room_for(name, patch, verts, step, away) * step
        sides = [(patch, verts, new_at, name)]
        if two:
            images = {tuple(sorted(int(twin[v]) for v in self.F[n])) for n in patch}
            other = [n for n, f in enumerate(self.F) if tuple(sorted(map(int, f))) in images]
            sides.append((other, [int(twin[v]) for v in verts], self._reflect(new_at), f'{name}~'))
        V, F, part = list(self.V), [f.copy() for f in self.F], list(self.part)
        loops = {}
        for faces, old, at, label in sides:
            position = dict(zip(old, at))
            directed = [(int(F[n][k]), int(F[n][(k + 1) % 4])) for n in faces for k in range(4)]
            rim = {u: v for u, v in directed if (v, u) not in set(directed)}
            new = {}
            for u in rim:
                new[u] = len(V)
                V.append(position[u])
                part.append(name)
            for v in old:
                if v not in rim:
                    V[v] = position[v]
                    part[v] = name
            for n in faces:
                F[n] = np.array([new.get(int(v), int(v)) for v in F[n]])
            F += [np.array([u, v, new[v], new[u]]) for u, v in rim.items()]
            walk = [next(iter(rim))]
            while len(walk) < len(rim):
                walk.append(rim[walk[-1]])
            loops[label] = [new[v] for v in walk]
            self.patches[label] = list(faces)
        self.V, self.F, self.part = np.array(V), np.array(F), part
        for label, ids in loops.items():
            self.names[label] = ids
            self.closed.add(label)

    def _room_for(self, name: str, patch, verts, step, away) -> float:
        """The share of `step` the patch can take: no face of it turns over, and pushed into the form it stops a wall
        short of the far side."""
        def turned(f):
            V = self.V.copy()
            V[verts] += f * step
            return _flipped(self.V, V, self.F[patch])
        share, bad = _room(turned)
        parts = [name]
        deep = float(np.max(-(step @ away)))
        if deep > 1e-9:
            rest = [f for f in self.F if not set(map(int, f)) & set(verts)]
            tris = self.V[np.array([t for f in rest for t in ([f[:3]] if f[3] < 0 else [f[:3], f[[0, 2, 3]]])])]
            nearest = min((_ray_hit(self.V[v], -away, tris) for v in verts), default=math.inf)
            share = min(share, max(nearest - PUSH_WALL * WALL_MM, 0) / deep)
        if share < 1:
            asked = float(np.linalg.norm(step, axis=1).max())
            self._hold_back(f'extrude {name}', parts, asked, share * asked)
        return share

    def inset(self, a: str, b: str, cols, by: float = .3, name: str = 'inset') -> None:
        """Faces shrunk within themselves: a new loop inside them, for an eye or a nostril."""
        self.extrude(a, b, cols, shrink=by, name=name)

    # ------------------------------------------------------------------------------------------ features of a face
    # Each is cut into the faces between rings `a` and `b`, columns `cols`; its size is in mm, `name` is the loop a
    # traced line follows, and with a mirror both sides get it. Shapes after agent/skills/figures.md.

    def ridge(self, a: str, b: str, cols, out: float = .6, name: str = 'ridge', crease: float = 2.0) -> None:
        """A raised form with an edge: brow ridge, lock of a mane; `crease` 0 for a cheek."""
        self.extrude(a, b, cols, shrink=.25, out=out, name=name)
        self.crease(name, crease)

    def hollow(self, a: str, b: str, cols, depth: float = .6, name: str = 'hollow', opening: float = .3,
               pointed: float = 0.0) -> None:
        """A sunk form behind a crisp rim `name` with a floor `name_floor`: a nostril, a mouth between parted lips (a strip
        one column wide)."""
        self.inset(a, b, cols, by=opening, name=name)
        if pointed:
            self._point(a, b, name, pointed)
        self.crease(name)
        self.extrude(name, shrink=.15, out=-depth, name=f'{name}_floor')

    def eye(self, a: str, b: str, cols, depth: float = .7, ball: float = .5, name: str = 'eye') -> None:
        """An eye: the lid's rim `name`, a socket `name_floor` `depth` deep, and in it a round ball `name_ball` standing
        `ball` mm off the floor, the socket's corners left open."""
        self.hollow(a, b, cols, depth=depth, name=name, pointed=.7)
        self.extrude(f'{name}_floor', shrink=.3, out=ball, name=f'{name}_ball')

    def _point(self, a: str, b: str, name: str, share: float) -> None:
        """Narrow a rim towards its two ends along the form (from ring `a` to ring `b`): an almond, not a box."""
        along = self.V[self.loop(b)].mean(0) - self.V[self.loop(a)].mean(0)
        to = self.V.copy()
        for key in (name, f'{name}~'):
            if key not in self.names:
                continue
            ids = self.names[key]
            rim = self.V[ids] - self.V[ids].mean(0)
            u = along / np.linalg.norm(along)
            away = S.poly_normals(self.V, self.F[self.patches[key]])[1].sum(0)
            across = np.cross(away, u)
            across /= np.linalg.norm(across)
            t = rim @ u / np.abs(rim @ u).max()
            to[ids] -= np.outer(share * t ** 2 * (rim @ across), across)
        room = _room(lambda f: _flipped(self.V, self.V + f * (to - self.V), self.F))[0]
        self.V = self.V + room * (to - self.V)

    def ear(self, a: str, b: str, cols, height_mm: float = 2.0, depth: float = .8, name: str = 'ear') -> None:
        """An ear standing `height_mm` out: its root `name`, its rim `name_rim`, its hollow `name_floor`."""
        self.extrude(a, b, cols, shrink=.3, out=height_mm, name=name)           # it tapers to its tip
        self.crease(name, 1.0)
        self.extrude(name, shrink=.35, name=f'{name}_rim')              # a rim that casts
        self.crease(f'{name}_rim')
        self.extrude(f'{name}_rim', shrink=.15, out=-depth, name=f'{name}_floor')

    # ------------------------------------------------------------------------------------------ the surface

    def surface(self, levels: int):
        """(Poly at `levels`, matrix S with surface points = S @ V)."""
        return S.subdivide(S.Poly(self.V, self.F, self.sharp), levels)

    def _refined(self, name: str, levels: int) -> list[int]:
        """The ids of a named loop's points on the surface at `levels`, in order."""
        poly = S.Poly(self.V, self.F, self.sharp)
        ids, closed = self.loop(name), name in self.closed
        for _ in range(levels):
            E = S.edge_table(poly.F)[0]
            edge = {(int(u), int(v)): k for k, (u, v) in enumerate(E)}
            n = len(poly.V)
            out = ids[:1]
            for u, v in self._pairs_of(ids, closed):
                out += [n + edge[tuple(sorted((u, v)))], v]
            ids = out[:-1] if closed else out
            poly, _ = S.subdivide_step(poly)
        return ids

    def curve(self, name: str, levels: int = FIT_LEVEL, towards: Camera | None = None):
        """A named loop as it lies on the surface: points, and which of them face the camera's lens."""
        poly, _ = self.surface(levels)
        ids = self._refined(name, levels)
        p = poly.V[ids]
        if towards is None:
            return p, np.ones(len(p), bool)
        n = S.poly_normals(poly.V, poly.F)[0][ids]
        lens = towards.rays(np.zeros(2))[0]
        return p, ((lens - p) * n).sum(1) > 0

    def _level(self, step: float) -> int:
        longest = max(np.linalg.norm(self.V[a] - self.V[b]) for a, b in self._edges())
        return int(np.clip(math.ceil(math.log2(max(longest / step, 1))), 1, MAX_LEVEL))

    def mesh(self, step: float = .12) -> trimesh.Trimesh:
        """The delivered surface: subdivided until its edges are about `step` mm, never decimated."""
        return self.surface(self._level(step))[0].to_trimesh()

    def labels(self, matrix) -> np.ndarray:
        """The part of every surface point: that of the cage point with the most say in it."""
        best = np.asarray(matrix.argmax(axis=1)).ravel()
        return np.array(self.part)[best]

    def thin(self, step: float, wall: float) -> dict[str, float]:
        """mm² of skin per part whose section is thinner than `wall`."""
        poly, matrix = self.surface(min(self._level(step), WALL_LEVEL))
        mesh = poly.to_trimesh()
        P, N = np.asarray(mesh.vertices), np.asarray(mesh.vertex_normals)
        tree = cKDTree(P)
        R, C = castability.shrinking_ball(P, N, tree, 3.0)
        T = castability.local_thickness(P, C, R, float(np.median(mesh.edges_unique_length)), tree)
        area = np.zeros(len(P))
        np.add.at(area, mesh.faces.ravel(), np.repeat(mesh.area_faces / 3, 3))
        low, label = T < wall, self.labels(matrix)
        return {str(k): round(float(area[low & (label == k)].sum()), 2) for k in np.unique(label[low])}

    def solid(self, step: float = .12, wall: float = WALL_MM) -> m3d.Manifold:
        """One closed manifold at production detail. A section thinner than `wall` mm over more than a spot is refused."""
        if wall:
            thin = self.thin(max(step, WALL_STEP_MM), wall)
            if sum(thin.values()) > castability.MIN_PATCH_AREA:
                said = ', '.join(f'{k} {v} mm2' for k, v in sorted(thin.items(), key=lambda kv: -kv[1]))
                raise ValueError(f'thinner than {wall} mm and will not cast: {said}. Move those loops apart.')
        mesh = self.mesh(step)
        if mesh.volume < 0:
            mesh.invert()
        solid = m3d.Manifold(m3d.Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))
        if solid.status() != m3d.Error.NoError:
            raise ValueError(f'the cage is not one closed solid: {solid.status().name}')
        return solid


def _flipped(was: np.ndarray, now: np.ndarray, F: np.ndarray) -> np.ndarray:
    """The faces that look the other way after a change."""
    return np.flatnonzero((S.poly_normals(was, F)[1] * S.poly_normals(now, F)[1]).sum(1) < 0)


def _room(turned) -> tuple[float, np.ndarray]:
    """(share of a change that can be taken without a face turning over, the faces the whole change would turn)."""
    bad = turned(1.0)
    if not len(bad):
        return 1.0, bad
    low, high = 0.0, 1.0
    for _ in range(20):
        mid = (low + high) / 2
        low, high = (low, mid) if len(turned(mid)) else (mid, high)
    return HOLD_SHARE * low, bad


def _ray_hit(origin, direction, tris: np.ndarray) -> float:
    """Distance along a unit ray to the nearest triangle ahead, or inf (Moeller-Trumbore)."""
    e1, e2 = tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    p = np.cross(direction, e2)
    det = (e1 * p).sum(1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    t = origin - tris[:, 0]
    u = (t * p).sum(1) * inv
    q = np.cross(t, e1)
    v = (q @ direction) * inv
    dist = (q * e2).sum(1) * inv
    hit = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (dist > 1e-6)
    return float(dist[hit].min()) if hit.any() else math.inf


def loft(rings, up, around: int = 12, mirror: str | None = None) -> Cage:
    """A closed cage through cross-sections. rings: (name, centre, mm above, mm below, half width); `up` points to the
    crest. Column 0 is the crest, around/2 the underside, column j and around-j are the two sides. mirror: 'x', 'y' or
    'z', the plane through the origin in which both sides are alike."""
    if around < 8 or around % 4:
        raise ValueError('around: 8, 12, 16 ... points round a ring')
    centres = np.array([r[1] for r in rings], float)
    tangent = np.gradient(centres, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    normal = None if mirror is None else np.eye(3)['xyz'.index(mirror)]
    V, part = [], []
    for (name, c, above, below, wide), t in zip(rings, tangent):
        u = np.asarray(up, float) - (np.asarray(up, float) @ t) * t
        u /= np.linalg.norm(u)
        side = np.cross(t, u)
        for j in range(around):
            a, b = math.cos(2 * math.pi * j / around), math.sin(2 * math.pi * j / around)
            a, b = (0.0 if abs(a) < 1e-12 else a), (0.0 if abs(b) < 1e-12 else b)
            V.append(np.asarray(c, float) + u * a * (above if a > 0 else below) + side * b * wide)
            part.append(name)
    n = len(rings)
    at = np.arange(n * around).reshape(n, around)
    F = [[at[i, j], at[i + 1, j], at[i + 1, (j + 1) % around], at[i, (j + 1) % around]]
         for i in range(n - 1) for j in range(around)]
    for row, flip in ((0, False), (n - 1, True)):
        V.append(centres[row])
        part.append(rings[row][0])
        for j in range(0, around, 2):
            quad = [at[row, j], at[row, j + 1], at[row, (j + 2) % around]]
            F.append([len(V) - 1, *(quad[::-1] if flip else quad)])
    cage = Cage(np.array(V), np.array(F, np.int64), normal, rings=[r[0] for r in rings], part=part)
    if S.Poly(cage.V, cage.F).to_trimesh().volume < 0:
        cage.F = cage.F[:, ::-1].copy()
    for name, row in zip(cage.rings, at):
        cage._name(name, row, closed=True)
    return cage


# ================================================================================================= the photo

@dataclass
class View:
    """One photo and what was traced on it. outline: a polyline in px, or a list of them (parts of the outline that the
    piece shares with nothing else). lines: a cage loop's name -> the polyline it follows. marks: a named point's loop
    name (its first point) -> px."""
    camera: Camera
    outline: object = None
    lines: dict = field(default_factory=dict)
    marks: dict = field(default_factory=dict)

    def outlines(self) -> list[np.ndarray]:
        if self.outline is None:
            return []
        if isinstance(self.outline, list) and np.ndim(self.outline[0]) == 2:
            return [np.asarray(q, float) for q in self.outline]
        return [np.asarray(self.outline, float)]


def _px_per_mm(cam: Camera, depth) -> np.ndarray:
    return cam.focal / (cam.dist - depth)


def _jacobian(cam: Camera, points: np.ndarray) -> np.ndarray:
    """d pixel / d point, (n, 2, 3)."""
    q = points @ cam.rot.T
    w = cam.dist - q[:, 2]
    s = cam.focal / w
    du = s[:, None] * (cam.rot[0] + (q[:, 0] / w)[:, None] * cam.rot[2])
    dv = s[:, None] * (-cam.rot[1] - (q[:, 1] / w)[:, None] * cam.rot[2])
    return np.stack([du, dv], 1)


def _resample(line: np.ndarray, step_px: float):
    """(points every step_px along a polyline, unit normals to it, is it closed)."""
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    s = np.append(0, np.cumsum(seg))
    at = np.linspace(0, s[-1], max(int(s[-1] / step_px) + 1, 2))
    p = np.stack([np.interp(at, s, line[:, k]) for k in (0, 1)], 1)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    return p, np.stack([-t[:, 1], t[:, 0]], 1), bool(np.linalg.norm(line[0] - line[-1]) < 3 * step_px)


@dataclass
class _Seen:
    """The model in one photo: its outline and the surface points that draw it."""
    u: np.ndarray            # every surface point, px
    scale: np.ndarray        # px per mm there
    jac: np.ndarray
    rim: np.ndarray          # ids of the surface points on the outline
    rim_normal: np.ndarray   # outward in the photo, unit
    edge: np.ndarray         # the outline's pixels
    edge_tree: cKDTree


def _seen(cam: Camera, poly, faces: np.ndarray, normals: np.ndarray) -> _Seen:
    u, depth = cam.project(poly.V)
    k = min(1.0, MASK_PX / max(cam.width, cam.height))
    lo = np.floor(u.min(0) * k) - 3
    size = (np.ceil(u.max(0) * k) - lo + 4).astype(int)
    im = Image.new('1', tuple(int(v) for v in size))
    draw = ImageDraw.Draw(im)
    for t in (u * k - lo)[faces]:
        draw.polygon([tuple(q) for q in t], fill=1)
    mask = np.asarray(im)
    edge = (np.argwhere(mask & ~ndi.binary_erosion(mask))[:, ::-1] + .5 + lo) / k
    tree = cKDTree(edge)
    jac = _jacobian(cam, poly.V)
    n2 = np.einsum('nij,nj->ni', jac, normals)
    n2 /= np.linalg.norm(n2, axis=1, keepdims=True) + 1e-12
    towards = ((cam.rays(np.zeros(2))[0] - poly.V) * normals).sum(1)
    towards /= np.linalg.norm(cam.rays(np.zeros(2))[0] - poly.V, axis=1)
    # on the drawn outline, and turning away from the lens there: not a point of the near face that happens to cover it
    rim = np.flatnonzero((tree.query(u, workers=-1)[0] < 1.6 / k) & (np.abs(towards) < .35))
    return _Seen(u, _px_per_mm(cam, depth), jac, rim, n2[rim], edge, tree)


def _nearest_compatible(points, normals, tree: cKDTree, their_normals, k: int = 12):
    """For every point: the nearest of the tree's points whose normal agrees to 60 degrees (-1: none), and how far."""
    d, j = tree.query(points, k=min(k, tree.n), workers=-1)
    d, j = d.reshape(len(points), -1), j.reshape(len(points), -1)
    ok = np.abs(np.einsum('nkj,nj->nk', their_normals[j], normals)) > .5
    first = np.argmax(ok, axis=1)
    rows = np.arange(len(points))
    return np.where(ok.any(1), j[rows, first], -1), d[rows, first]


# ------------------------------------------------------------------------------------------ pairs: model point, direction, miss

def _pairs(cage: Cage, views, poly, normals, loops, marks_at, traces, far_mm: float):
    """Groups of (view number, surface point ids, directions a with a . move = miss, miss in mm), one per trace."""
    faces = poly.triangles()
    out = []
    for number, (view, (outlines, lines)) in enumerate(zip(views, traces)):
        cam = view.camera
        seen = _seen(cam, poly, faces, normals)

        def rows(ids, n2, target):
            miss = np.einsum('nj,nj->n', n2, target - seen.u[ids])
            direction = np.einsum('nj,njk->nk', n2, seen.jac[ids])
            s = seen.scale[ids]
            return number, ids, direction / s[:, None], miss / s
        rim = seen.rim
        rim_tree = cKDTree(seen.u[rim])
        for p, pn, closed in outlines:
            j, d = _nearest_compatible(p, pn, rim_tree, seen.rim_normal)
            ok = (j >= 0) & (d < far_mm * np.median(seen.scale))
            ids, n2, target = rim[j[ok]], seen.rim_normal[j[ok]], p[ok]
            if closed:          # and the model's outline back onto the trace, or a bulge between trace points stays
                i, d = _nearest_compatible(seen.u[rim], seen.rim_normal, cKDTree(p), pn)
                ok = (i >= 0) & (d < far_mm * np.median(seen.scale))
                ids = np.concatenate([ids, rim[ok]])
                n2, target = np.vstack([n2, seen.rim_normal[ok]]), np.vstack([target, p[i[ok]]])
            out.append(rows(ids, n2, target))
        for name, (p, pn, _) in lines.items():
            ids = np.array(loops[name])
            lens = cam.rays(np.zeros(2))[0]
            ids = ids[((lens - poly.V[ids]) * normals[ids]).sum(1) > 0]
            if not len(ids):
                raise ValueError(f'the loop {name!r} faces away from the camera: the photo cannot show it')
            d, j = cKDTree(seen.u[ids]).query(p)
            ok = d < far_mm * np.median(seen.scale)
            out.append(rows(ids[j[ok]], pn[ok], p[ok]))
        if view.marks:
            ids = np.array([marks_at[name] for name in view.marks])
            px = np.array([view.marks[name] for name in view.marks], float)
            both = [rows(ids, np.tile(axis, (len(ids), 1)), px) for axis in np.eye(2)]
            out.append((number, *(np.concatenate(q) for q in list(zip(*both))[1:])))
    return out


# ------------------------------------------------------------------------------------------ the error, named

def _errors(cage: Cage, views, traces) -> tuple[dict[str, np.ndarray], dict[str, str]]:
    """mm from every traced point to the model in that photo, under the part or loop it belongs to, and for each the
    words for where its worst one is."""
    poly, matrix = cage.surface(FIT_LEVEL)
    normals = S.poly_normals(poly.V, poly.F)[0]
    label = cage.labels(matrix)
    faces = poly.triangles()
    out: dict[str, list] = {}

    worst: dict[str, tuple] = {}

    def add(name, values, at):
        values, name = np.abs(values), str(name)
        out.setdefault(name, []).extend(values.tolist())
        k = int(np.argmax(values))
        if values[k] > worst.get(name, (-1,))[0]:
            worst[name] = (values[k], number, at[k])
    for number, (view, (outlines, lines)) in enumerate(zip(views, traces), 1):
        cam = view.camera
        seen = _seen(cam, poly, faces, normals)
        mm = 1 / np.median(seen.scale)
        rim_tree = cKDTree(seen.u[seen.rim])
        for p, pn, closed in outlines:
            d = seen.edge_tree.query(p)[0] * mm
            part = label[seen.rim[rim_tree.query(p)[1]]]
            for name in np.unique(part):
                add(name, d[part == name], p[part == name])
            if closed:
                back = cKDTree(p).query(seen.edge)[0] * mm
                part = label[seen.rim[rim_tree.query(seen.edge)[1]]]
                for name in np.unique(part):
                    add(name, back[part == name], seen.edge[part == name])
        for name, (p, _, _) in lines.items():
            ids = cage._refined(name, FIT_LEVEL)
            shown = ((cam.rays(np.zeros(2))[0] - poly.V[ids]) * normals[ids]).sum(1) > 0
            u = seen.u[ids]
            if name in cage.closed:
                u, shown = np.vstack([u, u[:1]]), np.append(shown, shown[0])
            u = u[shown]
            add(name, _to_line(p, u) * mm, p)
        for name, px in view.marks.items():
            add(name, [np.linalg.norm(seen.u[cage.loop(name)[0]] - px) * mm], [px])
    where = {k: f'photo {n} at px ({at[0]:.0f}, {at[1]:.0f})' for k, (_, n, at) in worst.items()}
    return {k: np.array(v) for k, v in out.items()}, where


@dataclass
class Error:
    before_rms: float
    before_max: float
    after_rms: float
    after_max: float


@dataclass
class Report:
    parts: dict                     # name -> Error, mm
    not_seen: dict                  # part -> words: what the photos could not tell
    moved_mm: float                 # the furthest a cage point moved
    seconds: float
    held: list = field(default_factory=list)        # words: held sizes, and where the fold limit stopped the fit

    def __str__(self) -> str:
        rows = [f'fit: {self.seconds:.0f} s, cage moved up to {self.moved_mm:.2f} mm',
                f'{"part":<16}{"before rms/max":>18}{"after rms/max":>18}  mm']
        for name, e in self.parts.items():
            rows.append(f'{name:<16}{e.before_rms:>10.2f}/{e.before_max:<7.2f}{e.after_rms:>10.2f}/{e.after_max:<7.2f}')
        rows += [f'{name}: {words}' for name, words in self.not_seen.items()]
        rows += self.held
        return '\n'.join(rows)


# ------------------------------------------------------------------------------------------ fit

def _mirror_dofs(cage: Cage) -> sp.csr_matrix:
    """B with (all x, all y, all z moves) = B q: the two sides move as mirror images, points on the plane stay on it."""
    n = len(cage.V)
    if cage.normal is None:
        return sp.identity(3 * n, format='csr')
    twin, normal = cage.twins(), cage.normal
    flat = np.linalg.svd(normal[None])[2][1:]
    reflect = np.eye(3) - 2 * np.outer(normal, normal)
    rows, cols, vals, m = [], [], [], 0
    for i, t in enumerate(twin):
        if t < i:
            continue
        basis = flat.T if t == i else np.eye(3)
        for point, b in ((i, basis),) if t == i else ((i, basis), (t, reflect @ basis)):
            for axis in range(3):
                for c in range(b.shape[1]):
                    rows.append(axis * n + point)
                    cols.append(m + c)
                    vals.append(b[axis, c])
        m += basis.shape[1]
    return sp.csr_matrix((vals, (rows, cols)), shape=(3 * n, m))


def _reference_pairs(poly, normals, ref, tree, far_mm: float):
    points, ref_n = ref
    d, j = tree.query(poly.V, workers=-1)
    ok = np.flatnonzero((d < far_mm) & ((normals * ref_n[j]).sum(1) > .5))
    return ok, ref_n[j[ok]], ((points[j[ok]] - poly.V[ok]) * ref_n[j[ok]]).sum(1)


def fit(cage: Cage, views, reference: trimesh.Trimesh | None = None, within: float = .3,
        iterations: int = ITERATIONS) -> tuple[Cage, Report]:
    """A copy of the cage moved onto the photos. within: the rms in mm that every traced part must reach (its worst point
    four times that); else NotFitted says which part misses and by how much."""
    t0 = time.time()
    fitted = cage.copy()
    traces = []
    for view in views:
        px = SAMPLE_MM * view.camera.px_per_mm
        for name in list(view.lines) + list(view.marks):
            fitted.loop(name)                      # an unknown name is refused before anything is computed
        traces.append(([_resample(q, px) for q in view.outlines()],
                       {name: _resample(np.asarray(q, float), px) for name, q in view.lines.items()}))
    if not any(o or lines or v.marks for v, (o, lines) in zip(views, traces)) and reference is None:
        raise ValueError('nothing to fit to: give a view an outline, lines or marks')
    if fitted.sizes:
        fitted.V = fitted._sized(fitted.surface(FIT_LEVEL)[1], fitted.V)[0]
    before = _errors(fitted, views, traces)[0]

    n = len(cage.V)
    matrix = fitted.surface(FIT_LEVEL)[1]
    loops = {name: fitted._refined(name, FIT_LEVEL) for view in views for name in view.lines}
    marks_at = {name: fitted.loop(name)[0] for view in views for name in view.marks}
    ref = None
    if reference is not None:
        ref = S._sample(reference, SAMPLE_MM)
        ref_tree = cKDTree(ref[0])
    B = _mirror_dofs(fitted)
    L = sp.block_diag([S.fairness(S.Poly(fitted.V, fitted.F, fitted.sharp))] * 3) @ B
    smooth, size = (L.T @ L) / n, (B.T @ B) / n
    q = np.zeros(B.shape[1])
    start = fitted.V.copy()
    seen_rows: list = []
    stopped: set = set()
    unmirror = sp.diags(1 / np.asarray(B.multiply(B).sum(0)).ravel()) @ B.T      # moves of the points -> q
    for it in range(iterations):
        share = min(it / max(iterations * .7, 1), 1)
        far = FAR_MM * (NEAR_MM / FAR_MM) ** share
        fair = FAIR[0] * (FAIR[1] / FAIR[0]) ** share
        poly = S.Poly(np.asarray(matrix @ fitted.V), _surface_faces(fitted, it))
        normals = S.poly_normals(poly.V, poly.F)[0]
        groups = [(g, 1.0) for g in _pairs(fitted, views, poly, normals, loops, marks_at, traces, far)]
        seen_rows = [g for g, _ in groups]
        if ref is not None:
            groups.append(((None, *_reference_pairs(poly, normals, ref, ref_tree, far)), REF_WEIGHT))
        H = fair * smooth + DAMP * size
        g = -(H @ q)
        for (_, ids, a, miss), weight in groups:
            if not len(ids):
                continue
            rows = matrix[ids]
            A = sp.hstack([sp.diags(a[:, k]) @ rows for k in range(3)]).tocsr() @ B
            w = weight / len(ids)
            H = H + w * (A.T @ A)
            g = g + w * (A.T @ miss)
        dq = spsolve((H + 1e-9 * sp.identity(B.shape[1])).tocsc(), g)
        step = np.asarray(B @ dq).reshape(3, n).T
        longest = np.linalg.norm(step, axis=1).max()
        if longest > STEP_MM:
            dq *= STEP_MM / longest
        while len(bad := _flipped(start, start + np.asarray(B @ (q + dq)).reshape(3, n).T, fitted.F)):
            verts = np.unique(fitted.F[bad])
            verts = verts[verts >= 0]
            stuck = np.unique(B[np.concatenate([verts, verts + n, verts + 2 * n])].indices)
            stopped |= set(fitted._parts_of(bad))
            if not np.abs(dq[stuck]).sum():
                dq[:] = 0
                break
            dq[stuck] = 0
        q += dq
        fitted.V = start + np.asarray(B @ q).reshape(3, n).T
        if fitted.sizes:
            fitted.V, start = fitted._sized(matrix, fitted.V, start)
            q = unmirror @ (fitted.V - start).T.ravel()

    after, where = _errors(fitted, views, traces)
    rms = lambda v: float(np.sqrt(np.mean(v ** 2)))
    parts = {name: Error(round(rms(before[name]), 3) if name in before else math.nan,
                         round(float(before[name].max()), 3) if name in before else math.nan,
                         round(rms(v), 3), round(float(v.max()), 3)) for name, v in after.items()}
    report = Report(parts, _not_seen(fitted, seen_rows, views, matrix, reference is not None),
                    round(float(np.linalg.norm(fitted.V - start, axis=1).max()), 3), round(time.time() - t0, 1))
    report.held = [f'held: {"xyz"[int(np.argmax(np.abs(a)))] if np.abs(a).max() > 1 - 1e-6 else np.round(a, 2)} {mm:.2f} mm'
                   for a, mm in fitted.sizes]
    if stopped:
        report.held.append(f'held at the fold limit: {", ".join(sorted(stopped))}')
    missed = [f'{name} {e.after_rms:.2f} mm (worst {e.after_max:.2f}, {where[name]})' for name, e in parts.items()
              if e.after_rms > within or e.after_max > 4 * within]
    if missed:
        raise NotFitted(f'not converged: over {within} mm rms at {", ".join(missed)}. Build those rings nearer the photo, '
                        f'add a ring or check the trace.\n{report}')
    return fitted, report


def measure(cage: Cage, reference: trimesh.Trimesh, towards=None) -> dict[str, tuple[float, float]]:
    """(rms, worst) mm from each part of the cage's surface to a reference file, and as 'file' from the reference back
    to the cage: what it has and the cage does not reach. For practice and judging only, never to build from. Cut the
    reference to the form first; `towards` keeps the side of both that faces that way (a relief has no back)."""
    poly, matrix = cage.surface(FIT_LEVEL)
    P = np.asarray(matrix @ cage.V)
    mesh, names = poly.to_trimesh(), cage.labels(matrix)
    theirs, face = trimesh.sample.sample_surface_even(reference, len(P), seed=0)
    mine, keep = theirs, np.ones(len(P), bool)
    if towards is not None:
        t = np.asarray(towards, float) / np.linalg.norm(towards)
        keep = S.poly_normals(P, poly.F)[0] @ t > 0
        mine = theirs[reference.face_normals[face] @ t > 0]
    said = lambda d: (float(np.sqrt(np.mean(d * d))), float(d.max()))
    d = trimesh.proximity.closest_point(reference, P)[1]
    out = {str(n): said(d[keep & (names == n)]) for n in np.unique(names[keep])}
    out['file'] = said(trimesh.proximity.closest_point(mesh, mine)[1])
    return out


def _surface_faces(cage: Cage, it: int) -> np.ndarray:
    """The fitted level's faces (they do not change while points move)."""
    if it == 0 or not hasattr(cage, '_faces'):
        cage._faces = cage.surface(FIT_LEVEL)[0].F
    return cage._faces


def _not_seen(cage: Cage, groups, views, matrix, referenced: bool) -> dict[str, str]:
    """Parts that no photo traces, or only photos looking one way (their depth along that line of sight is unknown)."""
    label = cage.labels(matrix)
    lenses: dict[str, list] = {name: [] for name in dict.fromkeys(cage.part)}
    for view, ids, _, _ in groups:
        for name in np.unique(label[ids]):
            lenses[str(name)].append(views[view].camera.towards_viewer)
    source = 'from the reference form, not from a photo' if referenced else 'kept as you built it'
    out = {}
    for name, ways in lenses.items():
        if not ways:
            out[name] = f'not seen on any photo: {source}'
        elif (np.array(ways) @ ways[0]).min() > math.cos(math.radians(ONE_WAY_DEG)):
            x, y, z = ways[0]
            out[name] = f'depth not seen along ({x:.1f}, {y:.1f}, {z:.1f}): {source}'
    return out
