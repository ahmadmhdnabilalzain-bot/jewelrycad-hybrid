"""finish.refine_local / split_faces (#312): refine only where needed, and stay watertight."""
import numpy as np
import trimesh

import finish as Fi

# a sphere refined only on its upper half: conforming (watertight, same orientation), the lower half untouched
s = trimesh.creation.icosphere(subdivisions=3, radius=2.0)
up = lambda C: C[:, 2] < 0.0  # protect: the lower half
m, rounds = Fi.refine_local(s, max_edge=0.2, protect=up)
assert rounds >= 1 and m.is_watertight and m.is_winding_consistent, (rounds, m.is_watertight)
assert abs(m.volume - s.volume) / s.volume < 0.02 and m.volume > 0
C = m.triangles_center
L = np.linalg.norm(m.vertices[m.faces[:, [1, 2, 0]]] - m.vertices[m.faces], axis=2).mean(1)
assert L[C[:, 2] > 0.3].mean() <= 0.2, L[C[:, 2] > 0.3].mean()        # the free half is fine enough
low = s.triangles_center[:, 2] < -0.6
assert (C[:, 2] < -0.6).sum() == low.sum()                               # the protected half kept its faces
uni, r_uni = Fi.subdivide_to(s, 0.2)
assert rounds <= r_uni, (rounds, r_uni)                                # never more rounds than the uniform rule
assert len(m.faces) < 0.75 * len(uni.faces), (len(m.faces), len(uni.faces))

# a box's long thin faces stop when the mean edge is reached, never more rounds than the uniform rule
box = trimesh.creation.box((4, 4, 0.1))
m2, r2 = Fi.refine_local(box, max_edge=0.5)
assert m2.is_watertight and 1 <= r2 <= Fi.subdivide_to(box, 0.5)[1], r2

# every split pattern (1, 2 and 3 split edges) on a strip of two triangles stays conforming
V = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float)
F = np.array([[0, 1, 2], [1, 3, 2]])
for sel in ([True, False], [False, True], [True, True]):
    V2, F2 = Fi.split_faces(V, F, np.array(sel))
    t = trimesh.Trimesh(V2, F2, process=False)
    assert abs(t.area - 1.0) < 1e-12 and (t.face_normals[:, 2] > 0).all(), sel
    once = trimesh.grouping.group_rows(np.sort(t.edges, axis=1), require_count=1)
    mids = V2[np.sort(t.edges, axis=1)[once]].mean(1)
    on_rim = np.isclose(mids, 0).any(1) | np.isclose(mids, 1).any(1)
    assert on_rim.all(), sel                                             # no T-junction inside the strip
print('test_refine_local: OK')
