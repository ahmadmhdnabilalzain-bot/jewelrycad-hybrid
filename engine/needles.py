"""Zero-area faces that export.flip_needles has to leave: collapse their very short edge.

A flip is refused when the new edge is already in the mesh (rehearsal_r3: three corners one weld step apart on a
filled slit). Collapsing an edge of the needle keeps the surface closed when its two ends share exactly the two
neighbours of the faces on that edge (the link condition); the corner moves less than SHORT_MM.
"""
from __future__ import annotations

import numpy as np
import trimesh

SHORT_MM = 1e-4  # only edges this short are collapsed: ten weld steps, a ten-thousandth of the finest resin pixel


def collapse(mesh: trimesh.Trimesh, flat_mm2: float) -> tuple[trimesh.Trimesh, int]:
    """(mesh, edges collapsed). Faces under flat_mm2 lose one short edge; a mesh without such faces comes back as is."""
    v = np.asarray(mesh.vertices, float)
    f = np.asarray(mesh.faces).copy()
    done = 0
    while True:
        t = v[f]
        flat = np.flatnonzero(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) < 2 * flat_mm2)
        edge = next((e for i in flat if (e := _collapsible(v, f, f[i])) is not None), None)
        if edge is None:
            break
        keep, gone = edge
        f[f == gone] = keep
        f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
        done += 1
    if not done:
        return mesh, 0
    out = trimesh.Trimesh(v, f, process=False)
    out.remove_unreferenced_vertices()
    return out, done


def _collapsible(v: np.ndarray, f: np.ndarray, face: np.ndarray) -> tuple[int, int] | None:
    """The shortest edge of the face that may be collapsed, as (kept corner, removed corner)."""
    edges = sorted(((float(np.linalg.norm(v[p] - v[q])), int(p), int(q)) for p, q in zip(face, np.roll(face, -1))))
    for length, p, q in edges:
        if length > SHORT_MM:
            return None
        with_p, with_q = f[(f == p).any(1)], f[(f == q).any(1)]
        shared = set(with_p.ravel().tolist()) & set(with_q.ravel().tolist()) - {p, q}
        if len(shared) == 2 and int((with_p == q).any(1).sum()) == 2:
            return p, q
    return None
