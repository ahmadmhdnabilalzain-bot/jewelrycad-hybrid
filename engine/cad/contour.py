"""Girdle outlines and the closed solids drawn from them (rings of points, manifold3d; no OCC).

A `Contour` is a stone's outline with a normal at every point, its corners opened into a fan of normals: moved out along
them by d it is the outline offset by d with round corners, always with the same number of points, so two offsets loft
into each other. OCC's own offset of a small circle inward crashes the process, and its lofts of offset wires fail on a
pear's or a marquise's point; these never do. Every outline is star-shaped about its centre, so a fan closes each end.
Units mm.
"""
from __future__ import annotations

import math
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

from cad.types import ANGLE_DEG, CHORD_MM

TURN = math.radians(ANGLE_DEG)     # a facet turns at most this much (the gate's printer bar)
CLEFT_FILL_MM = 1.0                # a wall or plate round a heart runs across its cleft on this radius
WIRE_STEP_MM = 0.09                # a round wire's facets along its path, under the 0.1 mm detail edge
WIRE_LEAST_MM = 0.02               # ... and no two of its sections closer than this


@dataclass(frozen=True)
class Contour:
    """A closed outline, counter-clockwise: points (n, 2) and the outward direction (n, 2) each moves along."""
    points: np.ndarray
    normals: np.ndarray

    def at(self, d: float = 0.0, scale: float = 1.0) -> np.ndarray:
        """The outline scaled about its centre, then grown by d >= 0 (round corners)."""
        return self.points * scale + self.normals * d

    def walk(self, spacing: float | None = None, n: int | None = None, d: float = 0.0,
             start: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
        """Evenly spaced points (and outward unit normals) along the outline grown by d: n of them, or as many as fit
        at `spacing`; start: the first one's place, as a fraction of the length."""
        p = self.at(d)
        s = _arc_length(p)
        if n is None:
            n = max(3, int(s[-1] // spacing))
        u = (start + np.arange(n) / n) % 1.0 * s[-1]
        return self.along(u, d)

    def along(self, u: np.ndarray, d: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
        """Points and unit normals at arc lengths u (mm) of the outline grown by d."""
        p = self.at(d)
        s = _arc_length(p)
        keep = np.r_[True, np.diff(s) > 1e-9]  # a corner's fan is one place on the ungrown outline
        q, m = np.r_[p, p[:1]][keep], np.r_[self.normals, self.normals[:1]][keep]
        u = np.asarray(u, float) % s[-1]
        pts = np.c_[np.interp(u, s[keep], q[:, 0]), np.interp(u, s[keep], q[:, 1])]
        nrm = np.c_[np.interp(u, s[keep], m[:, 0]), np.interp(u, s[keep], m[:, 1])]
        return pts, nrm / np.linalg.norm(nrm, axis=1, keepdims=True)

    def length(self, d: float = 0.0) -> float:
        return float(_arc_length(self.at(d))[-1])


def _arc_length(p: np.ndarray) -> np.ndarray:
    return np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(np.r_[p, p[:1]], axis=0), axis=1))]


def contour(points: np.ndarray, fill: float = 0.0) -> Contour:
    """The Contour of a counter-clockwise outline. fill: hollows tighter than this radius are bridged first (a heart's
    cleft), so that it can grow by as much without crossing itself."""
    p = np.asarray(points, float)
    if fill:
        cs = m3d.CrossSection([p.tolist()]).offset(fill, m3d.JoinType.Round, 2.0, 180).offset(
            -fill, m3d.JoinType.Round, 2.0, 180)
        p = np.asarray(max(cs.to_polygons(), key=len), float)
    p = p[np.linalg.norm(p - np.roll(p, 1, axis=0), axis=1) > 1e-6]
    e = np.roll(p, -1, axis=0) - p
    out = np.c_[e[:, 1], -e[:, 0]] / np.linalg.norm(e, axis=1, keepdims=True)  # each edge's outward normal
    P, N = [], []
    for q, n0, n1 in zip(p, np.roll(out, 1, axis=0), out):
        turn = math.atan2(n0[0] * n1[1] - n0[1] * n1[0], float(n0 @ n1))
        k = max(1, math.ceil(turn / TURN - 1e-6))
        if k == 1:
            m = n0 + n1
            P.append(q)
            N.append(m * 2 / float(m @ m))  # the mitre: both edges move out by exactly d
            continue
        for a in np.linspace(0.0, turn, k + 1):
            P.append(q)
            N.append((n0[0] * math.cos(a) - n0[1] * math.sin(a), n0[0] * math.sin(a) + n0[1] * math.cos(a)))
    return Contour(np.asarray(P), np.asarray(N))


# --- solids -------------------------------------------------------------------------------------------------------

def _solid(v: np.ndarray, f: np.ndarray, what: str) -> m3d.Manifold:
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(v, np.float32), tri_verts=np.asarray(f, np.uint32)))
    if man.status() != m3d.Error.NoError or man.volume() <= 0:
        raise ValueError(f"{what}: not a closed solid ({man.status()}, {man.volume():.4f} mm3)")
    return man


def _quads(rows: int, k: int, wrap: bool = False) -> np.ndarray:
    """Triangles between consecutive rows of k points (each row closed; wrap: the last row meets the first)."""
    i, j = np.meshgrid(np.arange(rows if wrap else rows - 1), np.arange(k), indexing="ij")
    a, b = (i * k + j).ravel(), (i * k + (j + 1) % k).ravel()
    c, d = ((i + 1) % rows * k + j).ravel(), ((i + 1) % rows * k + (j + 1) % k).ravel()
    return np.r_[np.c_[a, b, c], np.c_[b, d, c]]


def loft(rings: list[tuple[np.ndarray, float]]) -> m3d.Manifold:
    """The solid through (outline, z) rings of equal point count, bottom to top, closed flat at both ends."""
    k = len(rings[0][0])
    v = np.vstack([np.c_[xy, np.full(k, z)] for xy, z in rings]
                  + [[[*rings[0][0].mean(0), rings[0][1]]], [[*rings[-1][0].mean(0), rings[-1][1]]]])
    j = np.arange(k)
    n = len(rings)
    bottom = np.c_[np.full(k, n * k), (j + 1) % k, j]
    top = np.c_[np.full(k, n * k + 1), (n - 1) * k + j, (n - 1) * k + (j + 1) % k]
    return _solid(v, np.vstack([_quads(n, k), bottom, top]), "loft")


def slab(c: Contour, z0: float, z1: float, d: float = 0.0, round_top: float = 0.0,
         round_bottom: float = 0.0) -> m3d.Manifold:
    """The outline grown by d, from z0 to z1, its rims rounded."""
    q = np.linspace(0, math.pi / 2, 7)
    rb, rt = round_bottom, round_top
    prof = [(d - rb * (1 - math.sin(a)), z0 + rb * (1 - math.cos(a))) for a in q] if rb else [(d, z0)]
    prof += [(d - rt * (1 - math.cos(a)), z1 - rt * (1 - math.sin(a))) for a in q] if rt else [(d, z1)]
    return loft([(c.at(g), z) for g, z in prof])


_FINER = ContextVar("finer", default=(1.0, 1.0))  # times as many segments: (on a claw, on everything else)


@contextmanager
def finer(claws: float, rest: float):
    """Rounds built inside have this many times as many segments (heads.claw_head, for a head that reads faceted)."""
    was = _FINER.set((claws, rest))
    try:
        yield
    finally:
        _FINER.reset(was)


def fineness() -> tuple[float, float]:
    return _FINER.get()


def segments(r: float, strict: bool = True) -> int:
    """Circle segments of a round of radius r: within CHORD_MM of the surface and turning at most ANGLE_DEG between
    facets, narrow facets included (24 segments on a 1.08 claw left 0.14 mm facets turning 15 deg). strict=False lets
    facets narrower than 0.095 mm turn more, for a step cut's tab claws: at 5 deg the smoother notch beside each seat
    read as a second population of caps on 9 mm emerald and asscher cuts."""
    by_chord = math.ceil(math.pi / math.acos(max(-1.0, 1 - CHORD_MM / max(r, 1e-3))))
    by_turn = math.ceil(360.0 / ANGLE_DEG)
    if not strict:
        by_turn = min(by_turn, math.ceil(2 * math.pi * r / 0.095))
    return int(min(256, round(max(24, by_chord, by_turn) * _FINER.get()[1])))


def ball(r: float, at=(0.0, 0.0, 0.0), strict: bool = True) -> m3d.Manifold:
    return m3d.Manifold.sphere(float(r), segments(r, strict)).translate([float(x) for x in at])


def rail(outline: np.ndarray, grow: float, z: float, d: float) -> tuple[m3d.Manifold, np.ndarray]:
    """A round wire of diameter d whose centre line is the outline grown by `grow` (either sign) at height z, its turns
    never tighter than the wire; and that centre line. Where the stone is so small that the wire would close on itself,
    a rounded button."""
    r = d / 2
    path = m3d.CrossSection([np.asarray(outline, float).tolist()]).offset(grow, m3d.JoinType.Round, 2.0, 180)
    least = r + 0.05  # the centre line's tightest turn
    path = path.offset(-least - 0.1, m3d.JoinType.Round, 2.0, 180).offset(least + 0.1, m3d.JoinType.Round, 2.0, 180)
    if path.is_empty():
        rx, ry = np.maximum(np.ptp(outline, axis=0) / 2 + grow, 0.05)
        k = segments(max(rx, ry) + r)
        t = np.linspace(0, 2 * math.pi, k, endpoint=False)
        line = np.c_[rx * np.cos(t), ry * np.sin(t)]
        return ring_wire(line, z, r).hull(), line
    line = np.asarray(max(path.to_polygons(), key=len), float)
    return ring_wire(line, z, r), line


def ring_wire(path: np.ndarray, z: float, r: float) -> m3d.Manifold:
    """A round wire of radius r along a closed plane path (counter-clockwise) at height z."""
    c = contour(path)
    # a facet under the printer's detail edge along the wire, and the path's own points kept where it turns: evenly
    # 0.12 mm apart alone, a wire turned 20 deg a facet round a tight corner and no claw head passed (CS-07)
    u = np.r_[np.arange(0.0, c.length(), WIRE_STEP_MM), _arc_length(c.points)[:-1]]
    u = np.unique(np.round(u / WIRE_LEAST_MM)) * WIRE_LEAST_MM
    p, nrm = c.along(u[u < c.length() - WIRE_LEAST_MM / 2])
    n = len(p)
    a = np.linspace(0, 2 * math.pi, segments(r), endpoint=False)
    v = np.stack([np.c_[p + nrm * (r * math.cos(t)), np.full(n, z + r * math.sin(t))] for t in a], axis=1)
    step = np.roll(p, -1, axis=0) - p
    if any((((step + (np.roll(nrm, -1, axis=0) - nrm) * s) * step).sum(1) < -1e-9).any() for s in (r, -r)):
        # a turn tighter than the wire: the swept tube crosses itself and leaves a skin inside the metal, which the
        # sign-off reads as a wall. Built in pieces, the union keeps only the outside
        return union([m3d.Manifold.hull_points(np.vstack([v[i], v[(i + 1) % n]]).tolist()) for i in range(n)])
    return _solid(v.reshape(-1, 3), _quads(n, len(a), wrap=True)[:, ::-1], f"wire ring of radius {r}")


def union(pieces: list[m3d.Manifold]) -> m3d.Manifold:
    pieces = [p for p in pieces if not p.is_empty()]
    if not pieces:
        return m3d.Manifold()
    return m3d.Manifold.batch_boolean(pieces, m3d.OpType.Add) if len(pieces) > 1 else pieces[0]
