"""A milgrain or rope border along a line traced on a face, fused to the metal.

    line = np.column_stack([pierced.closed_curve(traced_mm), np.full(n, top)])    # points on the face
    metal = milgrain(metal, line, bead=0.5, closed=True)
    metal = rope(metal, line, diameter=0.8, closed=True)

normal: the way out of the face, one vector or one per point. The bead or rope is sunk into the face, so it casts as
one piece with it. The exact CAD forms are `cad.ornaments.milgrain` and `.rope`; its rope takes minutes on a long edge.
"""
from __future__ import annotations

import lattice
import manifold3d as m3d
import numpy as np
import repair
import trimesh
from scipy.spatial import cKDTree

from .. import wires
from . import chart

BEAD = (0.4, 1.2)        # mm: under 0.4 a bead does not form in casting
ROPE = (0.5, 1.8)        # mm over all: each strand is 0.55 of it
SINK = 0.3               # of the diameter
ROUND = 1.5              # x the rope: its tightest bend
OVERLAP = 0.05           # mm between two beads


def _line(line, normal, closed: bool) -> tuple[np.ndarray, np.ndarray, float]:
    """Points and unit normals, the first repeated at the end of a closed line, and its length."""
    p = np.asarray(line, float)
    if p.ndim != 2 or p.shape[1] != 3 or len(p) < 2:
        raise ValueError('the line: at least two points (x, y, z) on the face')
    n = np.broadcast_to(np.asarray(normal, float), p.shape)
    n = n / np.linalg.norm(n, axis=1, keepdims=True)
    if closed:
        p, n = np.vstack([p, p[:1]]), np.vstack([n, n[:1]])
    return p, n, float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def _fuse(metal: trimesh.Trimesh, added: m3d.Manifold) -> trimesh.Trimesh:
    """One body, without the shells of no volume that a union of touching rounds leaves; a real loose piece raises."""
    out = repair.to_manifold(metal) + added
    return wires.one_body(repair.from_manifold(m3d.Manifold.compose(
        [part for part in out.decompose() if abs(part.volume()) > 1e-6])))


def milgrain(metal: trimesh.Trimesh, line, bead: float = 0.5, *, closed: bool = False,
             normal=(0, 0, 1)) -> trimesh.Trimesh:
    """A row of touching beads along a traced line, fused to the metal; `closed` joins its ends."""
    if not BEAD[0] <= bead <= BEAD[1]:
        raise ValueError(f'a bead of {bead:g} mm: {BEAD[0]:g} to {BEAD[1]:g} mm are built')
    p, n, length = _line(line, normal, closed)
    gaps = max(1, int(np.ceil(length / (bead - OVERLAP))))
    at = np.linspace(0, length, gaps + 1)[:-1 if closed else None]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    centres = np.stack([np.interp(at, s, p[:, k] + (0.5 - SINK) * bead * n[:, k]) for k in range(3)], 1)
    ball = m3d.Manifold.sphere(bead / 2, 32)
    return _fuse(metal, m3d.Manifold.batch_boolean([ball.translate(tuple(c)) for c in centres], m3d.OpType.Add))


def rope(metal: trimesh.Trimesh, line, diameter: float = 0.8, *, closed: bool = False,
         normal=(0, 0, 1)) -> trimesh.Trimesh:
    """A two-strand twisted wire of `diameter` along a traced line, fused to the metal."""
    if not ROPE[0] <= diameter <= ROPE[1]:
        raise ValueError(f'a rope of {diameter:g} mm: {ROPE[0]:g} to {ROPE[1]:g} mm are built')
    p, n, _ = _line(line, normal, closed)
    q = chart.rounded(p, ROUND * diameter, closed=closed)   # strands bunch and kink round a sharper bend
    p, n, length = _line(q, n[cKDTree(p).query(q)[1]], closed)
    turns = max(1, round(length / (3 * diameter)))          # whole turns: a closed rope meets itself
    middle = p + (0.5 - SINK) * diameter * n
    return _fuse(metal, lattice.rope(middle, n, diameter, twist=length / turns))
