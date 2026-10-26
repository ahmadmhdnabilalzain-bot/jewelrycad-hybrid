"""finish's chunk loops on threads (#312): polish, sharpen, unsharp, bilateral, vertex_update and wall_thickness
give the same result bit for bit on 1 thread and on 4, on a mesh big enough to split every loop into several
chunks."""
import time

import numpy as np
import trimesh

import finish as Fi

box, _ = Fi.subdivide_to(trimesh.creation.box(extents=(4.0, 3.0, 2.5)), 0.06)
rng = np.random.default_rng(3)
box = trimesh.Trimesh(box.vertices + 0.004 * rng.normal(size=box.vertices.shape), box.faces, process=False)
C = box.triangles_center
frozen = C[:, 2] < -1.0
assert len(box.faces) > 40_000, len(box.faces)


def run(threads):
    Fi.THREADS = threads
    t = time.time()
    p, _ = Fi.polish(box, frozen=frozen)
    s, rs = Fi.sharpen(p, frozen=frozen)
    u, _ = Fi.unsharp(s, frozen=frozen)
    N0 = np.asarray(box.face_normals)
    b, _ = Fi.bilateral(box, N0, 3, 0.25)
    V = np.asarray(box.vertices, float)
    vu = Fi.vertex_update(V, box.faces, b, 5)
    vn = Fi.vertex_update(V, box.faces, b, 5, normal_only=True)
    stack = trimesh.Trimesh(np.vstack([V + (0, 0, 5 * k) for k in range(3)]),   # > 50 k vertices: several chunks
                            np.vstack([box.faces + k * len(V) for k in range(3)]), process=False)
    w = Fi.wall_thickness(stack)
    return [p.vertices, s.vertices, u.vertices, b, vu, vn, w], rs, time.time() - t


one, rs1, t1 = run(1)
four, rs4, t4 = run(4)
assert rs1["edge_faces"] > 0, rs1                      # sharpen found edges, so its chunk loop did work
names = ("polish", "sharpen", "unsharp", "bilateral", "vertex_update", "normal_only", "wall_thickness")
for name, a, b in zip(names, one, four):
    assert np.array_equal(a, b), (name, float(np.abs(a - b).max()))
assert np.abs(one[2] - np.asarray(box.vertices)).max() > 1e-4   # the stages moved the surface
assert np.isfinite(one[6]).any()                                  # walls were found
print(f"OK: {len(box.faces)} faces, every stage bit-identical on 1 and 4 threads ({t1:.0f} s vs {t4:.0f} s)")
