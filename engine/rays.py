"""The first wall a ray meets, on dense meshes (0.2 to 2 million faces), in microseconds a ray.

trimesh's ray query without embree looks at every face near the whole ray: 3,000 rays through a 1.2 million face piece took
six minutes. manifold3d keeps its own tree, but a ray costs what the box round it covers. So each ray goes out in short steps,
and only those that met nothing go further.
"""
from __future__ import annotations

import manifold3d
import numpy as np
import trimesh

STEPS_MM = (0.5, 2.0, 8.0)      # then to the far side of the piece


def _solid(mesh: trimesh.Trimesh) -> manifold3d.Manifold | None:
    solid = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    return solid if solid.status() == manifold3d.Error.NoError and not solid.is_empty() else None


def first_hit(mesh: trimesh.Trimesh, origins, directions, chunk: int = 100) -> tuple[np.ndarray, np.ndarray]:
    """(mm to the first wall, the normal of that wall) for each ray; inf and 0 where there is none. directions: unit vectors.
    A mesh that is no closed solid goes the slow way, `chunk` rays at a time (its memory grows with rays x faces)."""
    origins, directions = np.asarray(origins, float), np.asarray(directions, float)
    far, normal = np.full(len(origins), np.inf), np.zeros((len(origins), 3))
    solid = _solid(mesh)
    if solid is None:
        for i in range(0, len(origins), chunk):
            at, ray, face = mesh.ray.intersects_location(origins[i:i + chunk], directions[i:i + chunk], multiple_hits=False)
            far[i + ray] = np.linalg.norm(at - origins[i + ray], axis=1)
            normal[i + ray] = mesh.face_normals[face]
        return far, normal
    to_middle = np.linalg.norm(origins - mesh.bounds.mean(0), axis=1).max(initial=0)
    todo, start = np.arange(len(origins)), 0.0
    for end in (*STEPS_MM, float(to_middle + np.linalg.norm(mesh.extents))):
        if end <= start:
            continue
        a, b = origins[todo] + start * directions[todo], origins[todo] + end * directions[todo]
        hits = [solid.ray_cast(tuple(p), tuple(q)) for p, q in zip(a, b)]
        met = np.array([len(h) > 0 for h in hits], bool)
        far[todo[met]] = [start + h[0].distance * (end - start) for h in hits if h]
        normal[todo[met]] = np.array([h[0].normal for h in hits if h]).reshape(-1, 3)
        todo, start = todo[~met], end
    return far, normal
