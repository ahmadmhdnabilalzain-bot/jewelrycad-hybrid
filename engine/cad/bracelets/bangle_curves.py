"""The strip frame of a bangle band and how it is bent (track K). Units mm.

Strip frame: u along the band (arc length of its neutral layer), y across it, z out of the wrist (z = 0 is the inner
face). A `Curve` bends it: an oval or round bangle lies in the XZ plane with its width along Y, u = 0 at the +X end
running over the top (+Z); a straight curve is the flat strip. The neutral layer sits `zn` over the inner face, so a
flat strip as long as the curve bends to it exactly."""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
from cad.plan import MAX_EDGE_MM

from .model import BraceletError


SHARD_MM3 = 0.01
SLIVER_MM = 0.001  # vertices closer than this are one: a boolean leaves them, and they print as degenerate STL faces
# (the part is cut to cad.plan's longest edge first, so the delivery's own refine makes no new sliver)


def manifold(V, F) -> m3d.Manifold:
    """A closed mesh in either winding -> a solid. Every facet is its own face: the kernel would merge facets a few
    degrees apart into one and cut it again after a boolean, leaving slivers that read as nicks."""
    tri = V[F]
    volume = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()
    F = F if volume > 0 else F[:, ::-1]
    m = m3d.Manifold(m3d.Mesh(vert_properties=np.array(V, np.float32, order="C"),
                              tri_verts=np.array(F, np.uint32, order="C"),
                              face_id=np.arange(len(F), dtype=np.uint32)))
    if m.status() != m3d.Error.NoError:
        raise BraceletError(f"bangle: the swept band is not a closed solid ({m.status()})")
    return m


def one_body(m: m3d.Manifold, name: str) -> m3d.Manifold:
    """The part without the near-zero shards a boolean leaves where faces almost touch; raises when it is more than
    one real body (or none)."""
    bodies = m.decompose()
    real = [b for b in bodies if b.volume() > SHARD_MM3]
    if len(real) != 1:
        raise BraceletError(f"bangle: {name} is {len(real)} bodies ({[round(b.volume(), 3) for b in real]} mm3), "
                            "expected 1")
    body = m if len(bodies) == 1 else real[0]
    return body.refine_to_length(MAX_EDGE_MM).simplify(SLIVER_MM)


class Curve:
    """The neutral curve by arc length, with its outward normal and turning angle."""

    def __init__(self, points, closed: bool, zn: float, width_axis=(0.0, -1.0, 0.0)):
        P = np.asarray(points, float)
        self.closed, self.zn, self.Y = closed, float(zn), np.asarray(width_axis, float)
        self.P = np.vstack([P, P[:1]]) if closed else P
        self.s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(self.P, axis=0), axis=1))]
        self.length = float(self.s[-1])
        if closed:
            T = np.roll(P, -1, axis=0) - np.roll(P, 1, axis=0)
            T = np.vstack([T, T[:1]])
        else:
            T = np.gradient(P, self.s, axis=0)
        self.T = T / np.linalg.norm(T, axis=1)[:, None]
        self.N = np.cross(self.T, self.Y)
        bend = np.arctan2(np.cross(self.T[:-1], self.T[1:]) @ self.Y, np.einsum("ij,ij->i", self.T[:-1], self.T[1:]))
        self.turn = np.abs(np.r_[0.0, np.cumsum(bend)])

    def _at(self, u, A) -> np.ndarray:
        u = np.mod(u, self.length) if self.closed else u
        return np.stack([np.interp(u, self.s, A[:, k]) for k in range(3)], -1)

    def bend(self, X) -> np.ndarray:
        """Strip points (u, y, z), shape (..., 3) -> space."""
        X = np.asarray(X, float)
        N = self._at(X[..., 0], self.N)
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        return self._at(X[..., 0], self.P) + (X[..., 2:] - self.zn) * N + X[..., 1:2] * self.Y

    def frame(self, u: float, y: float, z: float, tilt: tuple = (0.0, 1.0)) -> np.ndarray:
        """3 x 4 matrix of a stone's frame at strip point (u, y, z): columns length (along the band), width, table
        normal, origin. tilt: the table normal in the (y, z) section."""
        origin = self.bend(np.array([u, y, z]))
        up = self._at(np.array([u]), self.N)[0]
        normal = tilt[0] * self.Y + tilt[1] * up / np.linalg.norm(up)
        normal /= np.linalg.norm(normal)
        x = self._at(np.array([u]), self.T)[0]
        x = x - (x @ normal) * normal
        x /= np.linalg.norm(x)
        return np.c_[x, np.cross(normal, x), normal, origin]

    def along(self, u: float, z: float) -> float:
        """Length from u = 0 to u on the layer at height z."""
        laps, rest = divmod(u, self.length) if self.closed else (0.0, u)
        layer = self.s + (z - self.zn) * self.turn
        return float(laps * layer[-1] + np.interp(rest, self.s, layer))

    def u_beside(self, u0: float, offsets, z: float) -> np.ndarray:
        """The u of points `offsets` mm from u0 on the layer at height z (a stone pitch is measured where the stones
        sit, not on the neutral layer)."""
        layer = self.s + (z - self.zn) * self.turn
        want = self.along(u0, z) + np.asarray(offsets, float)
        laps = np.floor(want / layer[-1]) if self.closed else 0.0
        return np.interp(want - laps * layer[-1], layer, self.s) + laps * self.length


def oval_curve(inner: tuple, zn: float, n: int = 4000) -> Curve:
    """The inner oval (major axis along X, minor along Z) offset outward by zn."""
    a, b = inner[0] / 2, inner[1] / 2
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    normal = np.c_[b * np.cos(t), np.zeros_like(t), a * np.sin(t)]
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    return Curve(np.c_[a * np.cos(t), np.zeros_like(t), b * np.sin(t)] + zn * normal, True, zn)


def straight_curve(length: float) -> Curve:
    """The flat strip: u along +X, the wrist face on z = 0."""
    return Curve(np.c_[np.linspace(0, length, 9), np.zeros(9), np.zeros(9)], False, 0.0, (0.0, 1.0, 0.0))


def stations(u0: float, u1: float, step: float, closed: bool = False, dense_end: float = 0.0,
             end_step: float = np.inf) -> np.ndarray:
    """Where the section is laid along the band. dense_end: length at each end sampled on a cosine (rounded ends), its steps at most end_step."""
    if closed or dense_end <= 0:
        n = max(3, int(np.ceil((u1 - u0) / step)))
        return np.linspace(u0, u1, n, endpoint=not closed)
    k = max(12, int(np.ceil(np.pi / 2 * dense_end / min(step, end_step))))
    end = dense_end * (1 - np.cos(np.linspace(np.pi / 2 / k, np.pi / 2, k)))
    mid = np.linspace(u0 + dense_end, u1 - dense_end, max(3, int(np.ceil((u1 - u0 - 2 * dense_end) / step))))
    return np.r_[u0 + end[:-1], mid, (u1 - end[:-1])[::-1]]


def sweep(curve: Curve, us, sections, closed: bool = False, seam: int = 0) -> m3d.Manifold:
    """Sections (n, m, 2) of counter-clockwise (y, z) polygons at the stations us, bent onto the curve. seam: point j
    of a closed loop's last section meets point j + seam of its first (a section that turned on its way round)."""
    us, sections = np.asarray(us, float), np.asarray(sections, float)
    n, m = sections.shape[:2]
    X = np.concatenate([np.broadcast_to(us[:, None, None], (n, m, 1)), sections], axis=2)
    V = curve.bend(X).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(n if closed else n - 1), np.arange(m), indexing="ij")
    i, j, k, h = i.ravel(), j.ravel(), (i.ravel() + 1) % n, (j.ravel() + 1) % m
    jump = np.where(i == n - 1, seam, 0)  # only a closed loop has quads that start at its last section
    a, b, c, d = i * m + j, k * m + (j + jump) % m, k * m + (h + jump) % m, i * m + h
    F = np.r_[np.c_[a, c, b], np.c_[a, d, c]]
    if not closed:
        first, last = (np.asarray(m3d.triangulate([np.ascontiguousarray(sections[e])]), int) for e in (0, -1))
        F = np.r_[F, first[:, ::-1], (n - 1) * m + last]
    return manifold(V, F)


__all__ = ["Curve", "manifold", "one_body", "oval_curve", "stations", "straight_curve", "sweep"]
