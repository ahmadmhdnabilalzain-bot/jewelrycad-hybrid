"""Relief, piercing and designed textures on curved surfaces (FULL-CAD track J; analysis/track_j/README.md).

A designer lays a 2-D motif (a flower-of-life lattice, petals, scales, a geometric grid) over a domed or curved
plate and either raises it (repoussé look), sinks it (cast engraving) or pierces it (openwork filigree sheet), and
lays a texture (pebble / bubble, hammered, bark) on a plain field. Here the same is built as true geometry:

1. **Chart.** A surface patch with 2-D coordinates (u, v) in mm on it and w along its normal: a plane (pendant
   plate), a graph surface z = f(u, v) (a saddle or bombé head plate), a band round the finger (u = arc length,
   v = along the finger, w radial), or a graph x = f(y, z) (a gallery fan).
2. **Field.** The solid is a signed distance-like field in chart space (u, v, w), negative inside: a rounded slab
   (thickness, edge radius) cut by the motif's 2-D distance d2(u, v) (pierce), or a slab whose top is raised /
   sunk by a height field (emboss, deboss, texture). 2-D fields are computed once on the (u, v) grid, then the
   3-D field is a broadcast over w, so a 30 mm plate at 0.025 mm costs seconds.
3. **Solid.** Marching cubes in chart space, strip by strip (shared planes give bit-identical vertices, merged),
   then every vertex is mapped to 3-D by x = S(u, v) + w N(u, v). The chart is smooth and the slab thinner than
   its curvature radius, so the map is one-to-one and the chart-space mesh's watertightness carries over: ONE
   closed manifold3d solid, then simplified (flat faces lose their facets, curved faces keep chord < SIMPLIFY_MM).

Castable gauges (CONVENTIONS §3-4, techniques.yaml; the designer floor wins, ledger #23): a pierced web or wire
≥ 0.25 (STROKE_MIN), metal between two cuts ≥ 0.35 (WEB_MIN) for a sunk relief, relief 0.2-0.5 (relief.
repousse_style 0.4-0.65, engraving.relief_cast 0.5), a texture 0.10-0.30 deep (texture.surface). The defaults of the
flower-of-life motif and the plate are the TAKIM 6 R designer ring's, measured on its sections (track J, J2).

    sol = chart_solid(SaddleChart(11.05, 0.013), field, lo, hi)              # any field(U, V, W, sl) -> sdf
    sol = pierced_plate(chart, outline_sdf, motif, thickness=0.30)            # openwork sheet
    sol = relief_plate(chart, outline_sdf, height, thickness=0.8)             # raised / sunk relief or texture
    h = flower_of_life(U, V, ...).relief(depth) ; h = pebble(U, V, pitch, depth)
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

VOXEL = 0.025          # chart-space marching-cubes cell (mm): a 0.25 web is 10 cells across
SIMPLIFY_MM = 5e-4     # the simplified mesh stays this close to the marching-cubes surface (0.5 um: flats merge)
STRIP = 64             # u columns per marching-cubes strip (memory)
STROKE_MIN = 0.25      # the narrowest cast web / wire (designer filigree floor)
WEB_MIN = 0.35         # metal between two sunk cuts
RELIEF_RANGE = (0.15, 0.65)   # relief.repousse_style 0.4-0.65 raised; engraving.relief_cast 0.5; TAKIM 6 R lines 0.07
TEXTURE_RANGE = (0.08, 0.35)  # texture.surface 0.10-0.30 (a hammered dimple 0.05-0.15 is a finish below 0.08)
SQ3 = math.sqrt(3.0)

# the flower-of-life sheet of the TAKIM 6 R designer ring (sections, analysis/track_j/README.md §J2): circles of
# radius 2.52 on a triangular lattice of the same spacing, so the pattern repeats every R x sqrt 3 = 4.37 mm (the
# crescents pierce one lattice class in three); sheet 0.30, webs >= 0.27, crescent holes ~0.64 mm2, outlines
# engraved 0.07 deep and ~0.2 wide
FOL = {"R": 2.52, "line_w": 0.24, "crescent": 0.62, "tri_margin": 0.04, "engrave": 0.07, "engrave_w": 0.20,
       "sheet": 0.30, "edge_r": 0.06}


# ---------------------------------------------------------------------------------------------------------
# Charts: (u, v, w) -> x, vectorised over flat arrays
# ---------------------------------------------------------------------------------------------------------

class PlaneChart:
    """A plane: x = origin + u ex + v ey + w ez (a pendant plate, a test field)."""

    def __init__(self, origin=(0.0, 0.0, 0.0), ex=(1.0, 0.0, 0.0), ey=(0.0, 1.0, 0.0)):
        self.o = np.asarray(origin, float)
        self.ex = np.asarray(ex, float) / np.linalg.norm(ex)
        ey = np.asarray(ey, float)
        ey = ey - self.ex * (ey @ self.ex)
        self.ey = ey / np.linalg.norm(ey)
        self.ez = np.cross(self.ex, self.ey)

    def xyz(self, u, v, w):
        return self.o + u[:, None] * self.ex + v[:, None] * self.ey + w[:, None] * self.ez


class SaddleChart:
    """A graph surface z = z0 + k u v - u^2 / (2 rx) - v^2 / (2 ry) over (u, v) = (x, y): k twists it into a
    saddle (TAKIM 6 R's plate: k 0.013), rx / ry dome it (a bombé plate; None = straight). w along the normal."""

    def __init__(self, z0: float, k: float = 0.0, rx: float | None = None, ry: float | None = None):
        self.z0, self.k = float(z0), float(k)
        self.cx = 0.0 if not rx else 1.0 / float(rx)
        self.cy = 0.0 if not ry else 1.0 / float(ry)

    def f(self, u, v):
        return self.z0 + self.k * u * v - 0.5 * self.cx * u * u - 0.5 * self.cy * v * v

    def grad(self, u, v):
        return self.k * v - self.cx * u, self.k * u - self.cy * v

    def normal(self, u, v):
        fu, fv = self.grad(u, v)
        n = np.stack([-fu, -fv, np.ones_like(u)], -1)
        return n / np.linalg.norm(n, axis=-1, keepdims=True)

    def xyz(self, u, v, w):
        p = np.stack([u, v, self.f(u, v)], -1)
        return p + w[:, None] * self.normal(u, v)


class BandChart:
    """A band round the finger (cad FRAME: finger axis Y, head +Z): u = arc length at radius r0 from the top towards
    +X, v = y along the finger, w = radial offset from r0."""

    def __init__(self, r0: float):
        self.r0 = float(r0)

    def xyz(self, u, v, w):
        th = u / self.r0
        r = self.r0 + w
        return np.stack([r * np.sin(th), v, r * np.cos(th)], -1)


class GraphXChart:
    """A gallery fan: the graph x = f(u, v) over (u, v) = (y, z), its normal pointing to side * +X (outward).
    f and its gradient are callables on arrays."""

    def __init__(self, f, grad=None, side: float = 1.0, h: float = 1e-3):
        self.f, self.side = f, float(side)
        self.g = grad or (lambda u, v: ((f(u + h, v) - f(u - h, v)) / (2 * h), (f(u, v + h) - f(u, v - h)) / (2 * h)))

    def xyz(self, u, v, w):
        fu, fv = self.g(u, v)
        n = np.stack([np.ones_like(u), -fu, -fv], -1) * self.side
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        return np.stack([self.f(u, v), u, v], -1) + w[:, None] * n


class CurveChart:
    """A strip along an open 3-D curve: u = arc length along it, v along `up` (orthogonalised), w along the outward
    normal T x up. C: (n, 3) points, up: (n, 3) or (3,), outward: +1 / -1 picks the side the normal points to."""

    def __init__(self, C, up, outward: float = 1.0, closed: bool = False):
        C = np.asarray(C, float)
        up = np.broadcast_to(np.asarray(up, float), C.shape)
        if closed:  # the loop's first point repeated at its end, tangents by central differences across the seam
            T = np.roll(C, -1, 0) - np.roll(C, 1, 0)
            C, up, T = np.vstack([C, C[:1]]), np.vstack([up, up[:1]]), np.vstack([T, T[:1]])
            self.s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        else:
            self.s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
            T = np.gradient(C, self.s, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        B = up - T * np.einsum("ij,ij->i", up, T)[:, None]
        B /= np.linalg.norm(B, axis=1, keepdims=True)
        N = np.cross(T, B) * outward
        self.C, self.B, self.N = C, B, N
        self.length = float(self.s[-1])

    def _at(self, A, u):
        return np.stack([np.interp(u, self.s, A[:, i]) for i in range(3)], -1)

    def xyz(self, u, v, w):
        B, N = self._at(self.B, u), self._at(self.N, u)
        return self._at(self.C, u) + v[:, None] * B + w[:, None] * N


def loop_solid(curve, up, profile, vw_lo, vw_hi, voxel: float = VOXEL, outward: float = 1.0, n: int = 1200,
               simplify: float | None = SIMPLIFY_MM):
    """A closed loop swept along a periodic curve(t) (t in [0, 1)) with a 2-D profile(V, W) -> sdf, in one periodic
    chart (no seam). up(t): the profile's v direction along the loop."""
    t = np.arange(n) / n
    ch = CurveChart(curve(t), up(t), outward, closed=True)

    def field(U, V, W, sl):
        return profile(V, W) + 0 * U
    return chart_solid(ch, field, [0.0, vw_lo[0], vw_lo[1]], [ch.length, vw_hi[0], vw_hi[1]], voxel, simplify,
                       periodic=True)


def tube_loop(curve, up, r: float, n_along: int = 1200, n_around: int = 28, outward: float = 1.0):
    """A round wire of radius r along a closed curve(t), t in [0, 1): an exact structured tube (rings of n_around
    points on the curve's normal plane), one closed manifold3d solid with no marching-cubes facets."""
    import manifold3d as m3d
    t = np.arange(n_along) / n_along
    ch = CurveChart(curve(t), up(t), outward, closed=True)
    C, B, N = ch.C[:-1], ch.B[:-1], ch.N[:-1]
    ph = 2 * np.pi * np.arange(n_around) / n_around
    P = C[:, None, :] + r * (np.cos(ph)[None, :, None] * N[:, None, :] + np.sin(ph)[None, :, None] * B[:, None, :])
    X = P.reshape(-1, 3)
    i = np.arange(n_along)[:, None]
    j = np.arange(n_around)[None, :]
    a, b = i * n_around + j, ((i + 1) % n_along) * n_around + j
    c, d = ((i + 1) % n_along) * n_around + (j + 1) % n_around, i * n_around + (j + 1) % n_around
    F = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    v0, v1, v2 = X[F[:, 0]], X[F[:, 1]], X[F[:, 2]]
    if np.einsum("ij,ij->i", v0, np.cross(v1, v2)).sum() < 0:
        F = F[:, ::-1]
    return m3d.Manifold(m3d.Mesh(vert_properties=X.astype(np.float32), tri_verts=F.astype(np.uint32)))


# ---------------------------------------------------------------------------------------------------------
# Chart-space solid
# ---------------------------------------------------------------------------------------------------------

def grid(lo, hi, voxel: float = VOXEL):
    """The (u, v, w) sample vectors over [lo, hi] (each padded by two cells, so the solid closes inside)."""
    return [np.arange(a - 2 * voxel, b + 2.5 * voxel, voxel) for a, b in zip(lo, hi)]


def chart_mesh(chart, field, lo, hi, voxel: float = VOXEL, strip: int = STRIP, periodic: bool = False):
    """Marching cubes of field(U, V, W, sl) < 0 in chart space, mapped to 3-D: (vertices, faces), closed, outward.
    field gets U (n,1,1), V (1,m,1), W (1,1,k) and the u slice `sl` of the full grid (for precomputed 2-D fields).
    periodic: u runs once round a closed chart (a band, a loop): lo[0] .. hi[0] is one period, its two end planes
    are the same plane and their vertices are merged (the field must be periodic in u)."""
    from skimage.measure import marching_cubes
    u, v, w = grid(lo, hi, voxel)
    nper = 0
    if periodic:
        nper = max(8, int(round((hi[0] - lo[0]) / voxel)))
        u = lo[0] + np.arange(nper + 1) * ((hi[0] - lo[0]) / nper)
    V3, W3 = v[None, :, None], w[None, None, :]
    verts, faces, n0 = [], [], 0
    nu = len(u)
    for i0 in range(0, nu - 1, strip):
        i1 = min(i0 + strip, nu - 1)
        sl = slice(i0, i1 + 1)
        vol = np.asarray(field(u[sl][:, None, None], V3, W3, sl), np.float32)
        vol = np.broadcast_to(vol, (i1 + 1 - i0, len(v), len(w))).copy()
        vol[vol == 0] = 1e-7
        if i0 == 0 and not periodic:
            vol[0] = np.abs(vol[0]) + 1e-3
        if i1 == nu - 1 and not periodic:
            vol[-1] = np.abs(vol[-1]) + 1e-3
        for ax in (1, 2):  # the solid never touches the grid's side walls
            idx = [slice(None)] * 3
            for e in (0, -1):
                idx[ax] = e
                vol[tuple(idx)] = np.abs(vol[tuple(idx)]) + 1e-3
        if not (vol < 0).any():
            continue
        vs, fs, _, _ = marching_cubes(vol, 0.0, allow_degenerate=False, method="lewiner")
        vs[:, 0] += i0
        verts.append(vs.astype(np.float64))
        faces.append(fs + n0)
        n0 += len(vs)
    if not verts:
        raise ValueError("the field is empty: nothing to build")
    V = np.concatenate(verts)
    F = np.concatenate(faces)
    key = np.round(V * 4096.0).astype(np.int64)  # strip planes: the same edge gives the same bits; exact merge
    if periodic:
        key[:, 0] = np.mod(key[:, 0], nper * 4096)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    V, F = V[first], inv.reshape(-1)[F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    uvw = np.stack([np.interp(V[:, i], np.arange(len(g)), g) for i, g in enumerate((u, v, w))], 1)
    X = chart.xyz(uvw[:, 0], uvw[:, 1], uvw[:, 2])
    # orientation: marching cubes on a field negative inside faces its normals by the gradient; make them outward
    a, b, c = X[F[:, 0]], X[F[:, 1]], X[F[:, 2]]
    if np.einsum("ij,ij->i", a, np.cross(b, c)).sum() < 0:
        F = F[:, ::-1]
    return X, F


def to_manifold(X, F, simplify: float | None = SIMPLIFY_MM):
    """Vertices / faces → one manifold3d solid (raises when the mesh is not closed and manifold)."""
    import manifold3d as m3d
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(X, np.float32), tri_verts=np.asarray(F, np.uint32)))
    if man.status() != m3d.Error.NoError or man.is_empty():
        import trimesh
        tm = trimesh.Trimesh(X, F, process=True)
        tm.merge_vertices()
        trimesh.repair.fix_normals(tm)
        man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(tm.vertices, np.float32),
                                    tri_verts=np.asarray(tm.faces, np.uint32)))
        if man.status() != m3d.Error.NoError:
            raise ValueError(f"chart solid is not manifold: {man.status()}")
    if simplify:
        man = man.simplify(simplify)
    return man


def chart_solid(chart, field, lo, hi, voxel: float = VOXEL, simplify: float | None = SIMPLIFY_MM,
                periodic: bool = False):
    X, F = chart_mesh(chart, field, lo, hi, voxel, periodic=periodic)
    return to_manifold(X, F, simplify)


# ---------------------------------------------------------------------------------------------------------
# 3-D profiles over a 2-D distance
# ---------------------------------------------------------------------------------------------------------

def rounded_slab(d2, W, w0: float, w1: float, r: float):
    """The slab w0 <= w <= w1 over the 2-D region d2 < 0, every edge rounded with radius r (exact SDF in the (d2, w)
    plane)."""
    r = min(float(r), 0.49 * (w1 - w0))
    qx = d2 + r
    qw = np.abs(W - 0.5 * (w0 + w1)) - (0.5 * (w1 - w0) - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qw, 0)) + np.minimum(np.maximum(qx, qw), 0) - r


def tube(d2, W, wc: float, r: float):
    """A round wire of radius r along the 2-D curve d2 = 0 (d2 here a distance to the curve, >= 0), its axis at
    w = wc."""
    return np.hypot(d2, W - wc) - r


def smooth_union(a, b, k: float):
    """Polynomial smooth minimum: a and b meet in a fillet about k wide (no crease where a wire meets a plate)."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


# ---------------------------------------------------------------------------------------------------------
# 2-D outlines
# ---------------------------------------------------------------------------------------------------------

def ellipse_sdf(U, V, a: float, b: float, cu: float = 0.0, cv: float = 0.0):
    """Signed distance (mm, negative inside) to the ellipse with semi-axes a (u) and b (v); exact to first order
    near the outline (the gradient-normalised implicit), which is where it is used."""
    x, y = (U - cu) / a, (V - cv) / b
    g = np.hypot(x, y)
    k = np.hypot(x / a, y / b)
    return (g - 1) * g / np.maximum(k, 1e-9)


def rect_sdf(U, V, a: float, b: float, r: float = 0.0):
    qx, qy = np.abs(U) - (a - r), np.abs(V) - (b - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


# ---------------------------------------------------------------------------------------------------------
# Motifs: 2-D fields on (u, v) grids
# ---------------------------------------------------------------------------------------------------------

def _lattice(U, V, R, rot_deg, offset):
    """Points as lattice coordinates (a, b) of the triangular lattice a1 = R (1, 0), a2 = R (1/2, sqrt3/2), rotated."""
    t = math.radians(rot_deg)
    c, s = math.cos(t), math.sin(t)
    x = (U - offset[0]) * c + (V - offset[1]) * s
    y = -(U - offset[0]) * s + (V - offset[1]) * c
    b = y / (R * SQ3 / 2)
    a = x / R - 0.5 * b
    return x, y, a, b


def _pt(a, b, R):
    return R * (a + 0.5 * b), R * SQ3 / 2 * b


DIRS = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]  # the six neighbours, counter-clockwise


@dataclass
class FlowerOfLife:
    """The flower-of-life lattice: circles of radius R centred on a triangular lattice of spacing R. Its petals
    (vesicas, R long, 0.27 R wide) meet six at every lattice point. A pierced sheet opens a crescent along one side
    of every petal of one lattice class in three (`crescent`: its depth into the petal before the margin, mm; the
    pinwheel of TAKIM 6 R), and the curved triangles (`triangles`: 'all', 'none' or 'class': only those whose
    pierced neighbours leave a web >= the line), or a slit down every petal (`slit`: the gallery's open lattice);
    every hole keeps `line_w` of metal to its neighbours."""
    R: float = FOL["R"]
    line_w: float = FOL["line_w"]
    crescent: float | None = FOL["crescent"]
    slit: float | None = None
    triangles: str = "up"
    tri_margin: float = FOL["tri_margin"]
    rot_deg: float = 30.0      # the pierced pattern's row of rosettes runs along u (TAKIM 6 R's plate)
    offset: tuple = (0.0, 0.0)

    @property
    def period(self) -> float:
        """The translation repeat of the pierced pattern along the rosettes' row (u at rot_deg 30): R sqrt 3."""
        return self.R * SQ3 if self.crescent and not self.slit else self.R

    def _circles(self, x, y, a, b, span=2):
        """Signed distance to each lattice circle near the point: dict (i, j) offset -> |p - c| - R."""
        i0, j0 = np.floor(a), np.floor(b)
        out = {}
        for di in range(-span, span + 2):
            for dj in range(-span, span + 2):
                cx, cy = _pt(i0 + di, j0 + dj, self.R)
                out[(di, dj)] = (np.hypot(x - cx, y - cy) - self.R, i0 + di, j0 + dj)
        return out

    def holes(self, U, V):
        """Signed distance-like field of the holes (negative inside a hole)."""
        R = self.R
        x, y, a, b = _lattice(U, V, R, self.rot_deg, self.offset)
        i0, j0 = np.floor(a), np.floor(b)
        best = np.full(np.broadcast(x, y).shape, np.inf)

        def circle(ci, cj):
            cx, cy = _pt(ci, cj, R)
            return np.hypot(x - cx, y - cy) - R

        m = 0.5 * self.line_w

        def tri_field(pi, pj, t1, t2):
            """The curved triangle with corners p, p + t1, p + t2 (neighbour offsets): inside all three corner
            circles, outside the three circles through each edge from the far side."""
            corners = ((0, 0), t1, t2)
            refl = ((t1[0] + t2[0], t1[1] + t2[1]), (t2[0] - t1[0], t2[1] - t1[1]), (t1[0] - t2[0], t1[1] - t2[1]))
            inside = np.maximum.reduce([circle(pi + c[0], pj + c[1]) for c in corners])
            outside = np.minimum.reduce([circle(pi + r[0], pj + r[1]) for r in refl])
            return np.maximum(inside, -outside)

        def lens(pi, pj, k):
            (c1i, c1j), (c2i, c2j) = DIRS[(k + 1) % 6], DIRS[(k - 1) % 6]
            return np.maximum(circle(pi + c1i, pj + c1j), circle(pi + c2i, pj + c2j))

        for di in range(-2, 3):
            for dj in range(-2, 3):
                pi, pj = i0 + di, j0 + dj
                if self.crescent and not self.slit:
                    # the pinwheel: every petal of a primary point (one lattice class in three) opens a crescent:
                    # the petal less the margin, bitten by its anticlockwise circle moved `crescent` further out;
                    # the curved triangles between them open on the up ones ('up'), all ('all') or none
                    primary = np.mod(pi + 2 * pj, 3) == 0
                    for k in range(6):
                        (c1i, c1j), (c2i, c2j) = DIRS[(k + 1) % 6], DIRS[(k - 1) % 6]
                        cx1, cy1 = _pt(pi + c1i, pj + c1j, R)
                        cx2, cy2 = _pt(pi + c2i, pj + c2j, R)
                        dx, dy = cx1 - cx2, cy1 - cy2
                        n = np.hypot(dx, dy)
                        bite = np.hypot(x - (cx1 + self.crescent * dx / n), y - (cy1 + self.crescent * dy / n)) - R
                        h = np.maximum(lens(pi, pj, k) + m, -bite + m)
                        if self.triangles == "all" or (self.triangles in ("up", "down") and
                                                         (k % 2 == 0) == (self.triangles == "up")):
                            h = np.minimum(h, tri_field(pi, pj, DIRS[k], DIRS[(k + 1) % 6]) + m + self.tri_margin)
                        best = np.where(primary, np.minimum(best, h), best)
                elif self.slit:
                    for k in range(3):  # each petal once: the three forward directions
                        best = np.minimum(best, lens(pi, pj, k) + 0.5 * (0.27 * R - self.slit))
                    if self.triangles != "none":
                        for t1, t2 in (((1, 0), (0, 1)), ((0, 1), (-1, 1))):
                            best = np.minimum(best, tri_field(pi, pj, t1, t2) + m + self.tri_margin)
        return best

    def lines(self, U, V):
        """Distance to the nearest lattice circle (the outline every petal is drawn with)."""
        x, y, a, b = _lattice(U, V, self.R, self.rot_deg, self.offset)
        i0, j0 = np.floor(a), np.floor(b)
        best = np.full(np.broadcast(x, y).shape, np.inf)
        for di in range(-2, 3):
            for dj in range(-2, 3):
                cx, cy = _pt(i0 + di, j0 + dj, self.R)
                best = np.minimum(best, np.abs(np.hypot(x - cx, y - cy) - self.R))
        return best

    def plain_petal_outlines(self, U, V):
        """Distance to the outlines of the petals no crescent opens (both ends on non-primary points): the petals a
        pierced sheet keeps whole, which a designer engraves so they read as petals."""
        x, y, a, b = _lattice(U, V, self.R, self.rot_deg, self.offset)
        i0, j0 = np.floor(a), np.floor(b)
        best = np.full(np.broadcast(x, y).shape, np.inf)

        def circle(ci, cj):
            cx, cy = _pt(ci, cj, self.R)
            return np.hypot(x - cx, y - cy) - self.R
        for di in range(-2, 3):
            for dj in range(-2, 3):
                pi, pj = i0 + di, j0 + dj
                for k in range(3):
                    ei, ej = DIRS[k]
                    keep = (np.mod(pi + 2 * pj, 3) != 0) & (np.mod(pi + ei + 2 * (pj + ej), 3) != 0)
                    (c1i, c1j), (c2i, c2j) = DIRS[(k + 1) % 6], DIRS[(k - 1) % 6]
                    L = np.maximum(circle(pi + c1i, pj + c1j), circle(pi + c2i, pj + c2j))
                    best = np.where(keep, np.minimum(best, np.abs(L)), best)
        return best

    def petals(self, U, V, inset: float = 0.0):
        """Signed distance-like field of every petal (vesica), shrunk by `inset` (negative inside a petal)."""
        x, y, a, b = _lattice(U, V, self.R, self.rot_deg, self.offset)
        i0, j0 = np.floor(a), np.floor(b)
        best = np.full(np.broadcast(x, y).shape, np.inf)

        def circle(ci, cj):
            cx, cy = _pt(ci, cj, self.R)
            return np.hypot(x - cx, y - cy) - self.R
        for di in range(-2, 3):
            for dj in range(-2, 3):
                for k in range(3):
                    (c1i, c1j), (c2i, c2j) = DIRS[(k + 1) % 6], DIRS[(k - 1) % 6]
                    best = np.minimum(best, np.maximum(circle(i0 + di + c1i, j0 + dj + c1j),
                                                       circle(i0 + di + c2i, j0 + dj + c2j)) + inset)
        return best


# ---------------------------------------------------------------------------------------------------------
# Relief and texture height fields h(u, v) (mm, > 0 raised) on 2-D grids
# ---------------------------------------------------------------------------------------------------------

def _soft(h, du: float, soft: float, wrap: bool = False):
    """Soften a height field's edges and creases: a Gaussian of `soft` mm on the grid (spacing du); wrap: the first
    axis is periodic (a band's u)."""
    from scipy import ndimage as nd
    return nd.gaussian_filter(h, soft / du, mode=("wrap", "nearest") if wrap else "nearest") if soft > 0 else h


def motif_relief(inside, du: float, depth: float, soft: float = 0.05, wrap: bool = False):
    """A raised (depth > 0) or sunk (depth < 0) relief of the region inside < 0, its edges rounded over ~2 soft."""
    return _soft(depth * (np.asarray(inside) < 0).astype(float), du, soft, wrap)


def scales(U, V, pitch: float = 2.4, depth: float = 0.3):
    """Fish / serpent scales (texture.field_scale: rows pitch / 2 apart, each rim a step), as a raised field."""
    import texture as T
    st = np.stack(np.broadcast_arrays(U, V), -1).reshape(-1, 2)
    h, _ = T.field_scale(st, pitch, depth)
    return (h.reshape(np.broadcast(U, V).shape) + depth)


def geometric(U, V, pitch: float = 2.0, line_w: float = 0.35, kind: str = "hex"):
    """Distance to a geometric grid's lines: 'hex' (honeycomb), 'diamond' (two crossed sets at 60 deg), 'square'."""
    if kind == "square":
        du = np.abs(np.mod(U, pitch) - pitch / 2)
        dv = np.abs(np.mod(V, pitch) - pitch / 2)
        return pitch / 2 - np.maximum(du, dv) - line_w / 2
    if kind == "diamond":
        out = np.inf
        for ang in (60.0, -60.0):
            t = math.radians(ang)
            b = -U * math.sin(t) + V * math.cos(t)
            out = np.minimum(out, np.abs(np.mod(b, pitch) - pitch / 2))
        return pitch / 2 - out - line_w / 2
    # honeycomb: distance to hexagon edges of a hex tiling with centre spacing `pitch`
    s = pitch / SQ3
    best = np.inf
    rows = pitch * SQ3 / 2
    j0 = np.floor(V / rows)
    for dj in (-1, 0, 1, 2):
        j = j0 + dj
        off = 0.5 * pitch * np.mod(j, 2)
        i = np.round((U - off) / pitch)
        for di in (-1, 0, 1):
            cx, cy = (i + di) * pitch + off, j * rows
            x, y = np.abs(U - cx), np.abs(V - cy)
            hexd = np.maximum(x * SQ3 / 2 + y * 0.5, y) - s * SQ3 / 2  # inscribed radius pitch / 2
            best = np.minimum(best, np.abs(hexd)) if np.ndim(best) else np.abs(hexd)
    return best - line_w / 2


def _centres(lo, hi, pitch: float, jitter: float, seed: int, period: float | None = None):
    """Jittered hex-lattice centres over [lo, hi] (hashed per cell, so deterministic); with `period` the cells
    repeat every period along u (a band closes seamlessly; pitch is then rounded to period / n)."""
    import texture as T
    rows = pitch * SQ3 / 2
    js = np.arange(math.floor(lo[1] / rows) - 2, math.ceil(hi[1] / rows) + 3)
    is_ = np.arange(math.floor(lo[0] / pitch) - 2, math.ceil(hi[0] / pitch) + 3)
    I, J = np.meshgrid(is_, js, indexing="ij")
    I, J = I.ravel(), J.ravel()
    Ih = np.mod(I, int(round(period / pitch))) if period else I
    cx = (I + 0.5 * np.mod(J, 2)) * pitch + jitter * pitch * (2 * T._hash(Ih, J, seed) - 1)
    cy = J * rows + jitter * pitch * (2 * T._hash(Ih, J, seed + 7) - 1)
    return np.stack([cx, cy], 1), Ih, J


def pebble(U, V, pitch: float = 0.9, depth: float = 0.22, seed: int = 3, size_jitter: float = 0.18,
           blend: float = 0.06, period: float | None = None):
    """Pebble / bubble texture: close-packed domed bubbles on a jittered hex lattice (`pitch` apart), each a smooth
    cap of its own size (± size_jitter), blended into their neighbours over `blend` mm (no crease in the valleys)
    and fading into the field at the foot. Deterministic in `seed`. h in [0, depth]."""
    import texture as T
    from scipy.spatial import cKDTree
    Ub, Vb = np.broadcast_arrays(U, V)
    P = np.stack([Ub.ravel(), Vb.ravel()], 1)
    if period:
        pitch = period / max(1, round(period / pitch))
    C, I, J = _centres(P.min(0), P.max(0), pitch, 0.12, seed, period)
    rad = 0.62 * pitch * (1 + size_jitter * (2 * T._hash(I, J, seed + 13) - 1))
    dist, idx = cKDTree(C).query(P, k=4, workers=-1)
    q = np.clip(1 - (dist / rad[idx]) ** 2, 0, None)
    caps = depth * (rad[idx] / rad.max()) ** 0.5 * q ** 0.75     # a round top, a soft foot
    caps = -np.sort(-caps, axis=1)
    h = -smooth_union(-caps[:, 0], -caps[:, 1], blend)            # smooth max: valleys rounded, never a V
    return np.clip(h, 0, depth).reshape(Ub.shape)


def hammered(U, V, pitch: float = 2.2, depth: float = 0.12, seed: int = 0, period: float | None = None):
    """Hammered: overlapping spherical dimples on a jittered hex lattice (texture.field_hammered), sunk (h <= 0)."""
    import texture as T
    Ub, Vb = np.broadcast_arrays(U, V)
    st = np.stack([Ub.ravel(), Vb.ravel()], 1)
    h, _ = T.field_hammered(st, pitch, depth, period, seed)
    return h.reshape(Ub.shape)


def bark(U, V, pitch: float = 1.6, depth: float = 0.25, width: float = 0.30, seed: int = 0,
         period: float | None = None):
    """Bark: wandering cracks along v over gently domed plates (texture.field_bark), sunk (h <= 0)."""
    import texture as T
    Ub, Vb = np.broadcast_arrays(U, V)
    st = np.stack([Ub.ravel(), Vb.ravel()], 1)
    h, _ = T.field_bark(st, pitch, width, depth, 4.0, period, seed)
    return h.reshape(Ub.shape)


TEXTURES = {"pebble": pebble, "hammered": hammered, "bark": bark}


def texture_field(kind: str, U, V, du: float, scale: float = 1.0, depth: float | None = None, seed: int = 0,
                  soft: float | None = None, period: float | None = None):
    """A designed texture on a (u, v) grid: kind in TEXTURES, its pitch x `scale`, softened so no facet pair turns
    a crease (hammered ridges, bark cracks: ~0.04 mm round). Deterministic."""
    if kind == "pebble":
        h = pebble(U, V, 0.9 * scale, depth or 0.22, seed, period=period)
        soft = 0.02 if soft is None else soft
    elif kind == "hammered":
        h = hammered(U, V, 2.2 * scale, depth or 0.12, seed, period)
        soft = 0.06 if soft is None else soft
    elif kind == "bark":
        h = bark(U, V, 1.6 * scale, depth or 0.25, 0.30 * max(scale, 0.84), seed, period)
        soft = 0.05 if soft is None else soft
    else:
        raise ValueError(f"unknown texture {kind!r}: {sorted(TEXTURES)}")
    return _soft(h, du, soft, wrap=period is not None)


# ---------------------------------------------------------------------------------------------------------
# Plates: the common solids
# ---------------------------------------------------------------------------------------------------------

def plane_grid(lo, hi, voxel: float = VOXEL):
    u, v, w = grid(lo, hi, voxel)
    return u, v, w, np.meshgrid(u, v, indexing="ij")


def pierced_plate(chart, outline, motif: FlowerOfLife, lo, hi, thickness: float = FOL["sheet"],
                  edge_r: float = FOL["edge_r"], engrave: float = FOL["engrave"], engrave_w: float = FOL["engrave_w"],
                  voxel: float = VOXEL, w0: float = 0.0, extra=None, simplify: float | None = SIMPLIFY_MM):
    """An openwork sheet: the region outline(U, V) < 0 minus the motif's holes, thickness w0..w0+thickness on the
    chart, every edge rounded edge_r, the motif's outlines engraved `engrave` deep (V, engrave_w wide) on the top.
    extra(U2, V2, W, sl, base) -> sdf adds more geometry in the same chart (a rim wire) before meshing."""
    u, v, w = grid(list(lo) + [w0 - 0.1], list(hi) + [w0 + thickness + 0.1], voxel)
    U2, V2 = np.meshgrid(u, v, indexing="ij")
    d_out = outline(U2, V2)
    d2 = np.maximum(d_out, -motif.holes(U2, V2))
    lines = (motif.plain_petal_outlines(U2, V2) if hasattr(motif, "plain_petal_outlines") else motif.lines(U2, V2)) \
        if engrave else None
    top = w0 + thickness
    if engrave:
        # a graver's round-bottomed line, C1 at its edges (cos^2): no kink for the tessellation to bead along
        g = engrave * np.cos(0.5 * np.pi * np.clip(lines / (0.5 * engrave_w), 0, 1)) ** 2
        g = np.where(d_out < -0.3, g, 0.0)

    def field(U, V, W, sl):
        base = rounded_slab(d2[sl][:, :, None], W, w0, top, edge_r)
        if engrave:
            base = np.maximum(base, W - (top - g[sl][:, :, None]))
        if extra is not None:
            base = extra(U2[sl][:, :, None], V2[sl][:, :, None], W, sl, base)
        return base
    wl = w0 - (2.0 if extra is not None else 0.1)
    wh = top + (2.0 if extra is not None else 0.1)
    return chart_solid(chart, field, [lo[0], lo[1], wl], [hi[0], hi[1], wh], voxel, simplify)


def relief_plate(chart, outline, height, lo, hi, thickness: float, edge_r: float = 0.1, voxel: float = VOXEL,
                 w0: float = 0.0, simplify: float | None = SIMPLIFY_MM):
    """A plate over outline(U, V) < 0, w0 .. w0 + thickness + height(U, V) (height: a (len u, len v) grid on the same
    (u, v) samples as grid(), > 0 raised, < 0 sunk), its edges rounded edge_r: relief, engraving or texture."""
    u, v, w = grid(list(lo) + [w0 - 0.1], list(hi) + [w0 + thickness + 1.0], voxel)
    U2, V2 = np.meshgrid(u, v, indexing="ij")
    d2 = outline(U2, V2)
    H = height(U2, V2) if callable(height) else np.asarray(height)
    top = w0 + thickness
    hmax = float(np.max(H)) if H.size else 0.0

    def field(U, V, W, sl):
        base = rounded_slab(d2[sl][:, :, None], W, w0, top + max(hmax, 0.0), edge_r)
        return np.maximum(base, W - (top + H[sl][:, :, None]))
    return chart_solid(chart, field, [lo[0], lo[1], w0 - 0.1], [hi[0], hi[1], top + max(hmax, 0.0) + 0.1],
                       voxel, simplify)


def depth_check(depth: float, kind: str = "relief") -> dict:
    """The castable range of a relief / texture depth (RELIEF_RANGE / TEXTURE_RANGE): {'ok', 'range', 'note'}."""
    lo, hi = RELIEF_RANGE if kind == "relief" else TEXTURE_RANGE
    d = abs(float(depth))
    return {"ok": lo - 1e-9 <= d <= hi + 1e-9, "range": (lo, hi),
            "note": "" if lo <= d <= hi else f"{kind} depth {d:.2f} outside the castable {lo}-{hi} mm"}


# ---------------------------------------------------------------------------------------------------------
# The same relief and textures on a plain band and on a pendant plate (J6)
# ---------------------------------------------------------------------------------------------------------

def fol_for_period(period: float, R: float = FOL["R"]) -> float:
    """The flower-of-life radius nearest R whose horizontal repeat (R sqrt 3) tiles `period` a whole number of
    times (a band closes on a whole lattice)."""
    n = max(1, round(period / (R * SQ3)))
    return period / (n * SQ3)


def surface_height(kind: str, U, V, du: float, depth: float, scale: float = 1.0, period: float | None = None,
                   seed: int = 0):
    """Any decoration as a height field on a (u, v) grid: kind is a relief motif ('fol_petals', 'fol_lines',
    'scales', 'hex', 'diamond', 'square'; raised for depth > 0, sunk for < 0) or a texture ('pebble', 'hammered',
    'bark'; depth None = its default). Seamless along u when `period` is given."""
    if kind in TEXTURES:
        H = texture_field(kind, U, V, du, scale, abs(depth) if depth else None, seed, period=period)
        return H - (H.max() if H.max() <= 0 else 0)
    if kind in ("fol_petals", "fol_lines"):
        R = fol_for_period(period, FOL["R"] * scale) if period else FOL["R"] * scale
        M = FlowerOfLife(R=R, rot_deg=30.0)
        inside = M.petals(U, V, inset=0.12) if kind == "fol_petals" else M.lines(U, V) - 0.17
        return motif_relief(inside, du, depth, soft=0.05, wrap=period is not None)
    if kind == "scales":
        p = 2.4 * scale
        if period:
            p = period / max(1, round(period / p))
        return _soft(scales(U, V, p, abs(depth)) * np.sign(depth), du, 0.03, wrap=period is not None)
    if kind in ("hex", "diamond", "square"):
        p = 2.0 * scale
        if period:
            p = period / max(1, round(period / p))
        return motif_relief(geometric(U, V, p, 0.35, kind), du, depth, soft=0.05, wrap=period is not None)
    raise ValueError(f"unknown decoration {kind!r}")


def decorated_band(id_mm: float, width: float, thickness: float, kind: str, depth: float, scale: float = 1.0,
                   voxel: float = VOXEL, edge: float = 0.25, seed: int = 0):
    """A plain comfort band (flat inside, its outer edges rounded `edge`) whose outside carries a decoration: one
    closed periodic chart solid, seamless round the finger. The decoration fades out 0.4 mm before the edges."""
    r0 = 0.5 * id_mm
    C = 2 * math.pi * r0
    ch = BandChart(r0)
    hmax = max(depth, 0.0) + 0.1 if kind not in TEXTURES else 0.45
    lo, hi = [0, -0.5 * width - 0.1, -0.1], [C, 0.5 * width + 0.1, thickness + hmax]
    u, v, w = grid(lo, hi, voxel)
    n = max(8, int(round(C / voxel)))
    u = np.arange(n + 1) * (C / n)
    U2, V2 = np.meshgrid(u, v, indexing="ij")
    H = surface_height(kind, U2[:-1], V2[:-1], C / n, depth, scale, period=C, seed=seed)
    H = np.vstack([H, H[:1]])                  # u = C is u = 0: the same samples, so the band closes exactly
    H = H * np.clip((0.5 * width - np.abs(V2) - 0.4) / 0.3, 0, 1)

    def field(U, V, W, sl):
        v2, h = V2[sl][:, :, None], H[sl][:, :, None]
        qv = np.abs(v2) - (0.5 * width - edge)
        qw = W - (thickness - edge)
        base = np.hypot(np.maximum(qv, 0), np.maximum(qw, 0)) + np.minimum(np.maximum(qv, qw), 0) - edge
        base = np.maximum(base, -W)                                            # flat inside
        raised = np.maximum(np.maximum(W - (thickness + np.maximum(h, 0)), (thickness - 0.3) - W),
                            np.abs(v2) - (0.5 * width - 0.3))
        f = np.minimum(base, raised)
        return np.where(h < 0, np.maximum(f, W - (thickness + h)), f)          # sunk motifs cut into the top
    return chart_solid(ch, field, lo, hi, voxel, periodic=True)


def decorated_plate(a: float, b: float, thickness: float, kind: str, depth: float, scale: float = 1.0,
                    voxel: float = VOXEL, pierce: bool = False, rim_d: float = 0.6, seed: int = 0):
    """A pendant plate: an a x b (semi-axes) oval in the XZ plane facing -Y (the pendant frame: face to the camera),
    a rim wire round it, the decoration on its face (or the flower-of-life pierced through it). One solid."""
    import manifold3d as m3d
    ch = PlaneChart(origin=(0, 0, 0), ex=(1, 0, 0), ey=(0, 0, 1))   # w = ex x ey = -Y: towards the camera
    rim_r = 0.5 * rim_d
    lo, hi = [-a, -b], [a, b]

    def outline(U, V):
        return ellipse_sdf(U, V, a - rim_r, b - rim_r)
    if pierce:
        plate = pierced_plate(ch, outline, FlowerOfLife(R=FOL["R"] * scale, rot_deg=30.0, triangles="up"),
                              lo, hi, thickness, voxel=voxel)
    else:
        u, v, _ = grid(lo + [0], hi + [1], voxel)
        U2, V2 = np.meshgrid(u, v, indexing="ij")
        H = surface_height(kind, U2, V2, voxel, depth, scale, seed=seed) * np.clip(-outline(U2, V2) / 0.5, 0, 1)
        plate = relief_plate(ch, outline, H, lo, hi, thickness, 0.1, voxel)
    rim = tube_loop(lambda t: ch.xyz((a - rim_r) * np.cos(2 * np.pi * t), (b - rim_r) * np.sin(2 * np.pi * t),
                                     np.full_like(t, thickness - rim_r + 0.08)),
                    lambda t: np.broadcast_to(ch.ez, (len(t), 3)), rim_r)
    bail = m3d.Manifold.cylinder(1.0, 1.6, 1.6, 64, True).rotate([90.0, 0, 0]) - \
        m3d.Manifold.cylinder(2.0, 1.0, 1.0, 64, True).rotate([90.0, 0, 0])
    bail = bail.translate([0, -0.5 * thickness, b + 1.2])
    return m3d.Manifold.batch_boolean([plate, rim, bail], m3d.OpType.Add)
