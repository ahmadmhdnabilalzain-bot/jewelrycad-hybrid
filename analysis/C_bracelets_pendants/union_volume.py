"""Union all watertight shells with manifold3d -> true metal volume (shells overlap, so
sum-of-shells overcounts) and the number of connected bodies after union.
usage: union_volume.py <stl>..."""
import sys

import manifold3d as mf
import numpy as np
import trimesh

for path in sys.argv[1:]:
    parts = trimesh.load(path, force='mesh').split(only_watertight=False)
    wt = [p for p in parts if p.is_watertight]
    ms = [mf.Manifold(mf.Mesh(vert_properties=np.asarray(p.vertices, np.float32),
                              tri_verts=np.asarray(p.faces, np.uint32))) for p in wt]
    u = mf.Manifold.batch_boolean(ms, mf.OpType.Add)
    bodies = len(u.decompose())
    s = sum(abs(p.volume) for p in wt)
    print(f'{path.split("/")[-1]}: shells={len(parts)} watertight={len(wt)} sum={s:.2f} union={u.volume():.2f}mm3 '
          f'18k={u.volume()*15.5/1000:.2f}g  14k={u.volume()*13.1/1000:.2f}g  bodies_after_union={bodies}')
