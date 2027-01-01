"""The shells of a mesh in one order on every machine and for every order of its faces. trimesh's split groups them with
an unstable sort, and the checks sample faces in the order they get them: the same file warned differently with and
without AVX-512. Vertices by coordinate, each face from its lowest vertex (its winding kept), faces and shells by those."""
from __future__ import annotations

import numpy as np
import trimesh


def canonical(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    V, F = np.asarray(mesh.vertices), np.asarray(mesh.faces)
    order = np.lexsort(V.T[::-1])
    rank = np.empty(len(V), np.int64)
    rank[order] = np.arange(len(V))
    F = rank[F]
    F = F[np.arange(len(F))[:, None], (F.argmin(1)[:, None] + np.arange(3)) % 3]
    out = trimesh.Trimesh(V[order], F[np.lexsort(F.T[::-1])], process=False)
    out.metadata.update(mesh.metadata)
    return out


def split(mesh: trimesh.Trimesh, only_watertight: bool = False, repair: bool = True, adjacency=None) -> list:
    """trimesh.graph.split, its shells made canonical. only_watertight and repair mean what they mean there."""
    parts = [canonical(p) for p in trimesh.graph.split(mesh, only_watertight=only_watertight, repair=repair,
                                                         adjacency=adjacency)]
    return sorted(parts, key=lambda p: (p.vertices[0].tolist(), p.vertices[p.faces[0]].tolist(), len(p.faces)))
