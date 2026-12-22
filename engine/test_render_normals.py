"""Run: uv run python engine/test_render_normals.py (offline: the shading normals of tessellated CAD surfaces)."""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_normals as RN


def band(angles_in: np.ndarray, angles_out: np.ndarray, width=3.0, r=10.0, edge=0.2, steps=6):
    """A cylinder of unevenly spaced long strips (their diagonals alternate) with a quarter round on both edges,
    as a CAD kernel tessellates a band; and the exact normal of every vertex."""
    prof = [(r - edge + edge * np.cos(t), width / 2 - edge + edge * np.sin(t), np.cos(t), np.sin(t))
            for t in np.linspace(0, np.pi / 2, steps)]
    prof = [(a, -b, c, -d) for a, b, c, d in prof[::-1]] + prof
    V, N, F = [], [], []
    k = len(angles_in)
    for rad, z, nr, nz in prof:
        c, s = np.cos(angles_in), np.sin(angles_in)
        V.append(np.c_[rad * c, rad * s, np.full(k, z)])
        N.append(np.c_[nr * c, nr * s, np.full(k, nz)])
    for row in range(len(prof) - 1):
        for i in range(k):
            a, b = row * k + i, row * k + (i + 1) % k
            quad = [(a, b, b + k), (a, b + k, a + k)] if i % 2 else [(a, b, a + k), (b, b + k, a + k)]
            F += quad
    return np.vstack(V), np.array(F), np.vstack(N)


rng = np.random.default_rng(0)
ang = np.sort((np.arange(72) + rng.uniform(-0.35, 0.35, 72)) * 2 * np.pi / 72)
V, F, exact = band(ang, ang)
got = RN.corner_normals(V, F)
strip = np.abs(exact[F.ravel()][:, 2]) < 1e-9  # corners on the cylinder, the seam with the edge round included
err = lambda n: np.degrees(np.arccos(np.clip(np.sum(n * exact[F.ravel()], axis=1), -1, 1)))[strip].max()
area = trimesh.Trimesh(V, F, process=False)
by_area = np.zeros_like(V)
for c in range(3):
    np.add.at(by_area, F[:, c], area.face_normals * area.area_faces[:, None])
by_area /= np.linalg.norm(by_area, axis=1, keepdims=True)
assert err(by_area[F.ravel()]) > 1.0, "area weights tilt the strips (what the renders showed as a zigzag)"
assert err(got) < 0.15, f"the band's normals are off by {err(got):.2f} deg"

# a bore cut into triangles of every size (the pave's drain holes): the vertices lie on it, no weighting is right
from scipy.spatial import Delaunay  # noqa: E402
around = np.cumsum(np.tile([0.02, 0.03, 0.05, 0.14], 5))  # small triangles at the holes, long ones between them
grid = np.stack(np.meshgrid(around, np.arange(8) * 0.6, indexing="ij"), -1).reshape(-1, 2)
pts = grid + rng.uniform(-0.3, 0.3, grid.shape) * [0.02, 0.6]  # angle (rad), height (mm)
tri = Delaunay(pts * [8.65, 1]).simplices
bore = np.c_[8.65 * np.cos(pts[:, 0]), 8.65 * np.sin(pts[:, 0]), pts[:, 1]]
out = np.c_[np.cos(pts[:, 0]), np.sin(pts[:, 0]), 0 * pts[:, 0]]
if np.sum(np.cross(bore[tri[0, 1]] - bore[tri[0, 0]], bore[tri[0, 2]] - bore[tri[0, 0]]) * out[tri[0, 0]]) < 0:
    tri = tri[:, ::-1]
inner = (np.abs(pts - pts.mean(0)) < np.ptp(pts, axis=0) * 0.35).all(1)[tri].ravel()  # past the open border
miss = lambda: np.degrees(np.arccos(np.clip(np.sum(RN.corner_normals(bore, tri) * out[tri.ravel()], axis=1), -1, 1)))[inner]
off, keep, RN.COARSE_DEG = miss(), RN.COARSE_DEG, 180.0
mean = miss()
RN.COARSE_DEG = keep
print(f"irregular bore: {mean.max():.2f} deg off by weights, {off.max():.2f} by the quadric")
assert mean.max() > 1.5 and off.max() < 0.7 and np.median(off) < 0.1, (mean.max(), off.max())

# a sphere is exact, a box keeps its edges
ball = trimesh.creation.icosphere(subdivisions=3)
n = RN.corner_normals(ball.vertices, ball.faces)
assert np.sum(n * ball.vertices[ball.faces.ravel()], axis=1).min() > 0.9999
box = trimesh.creation.box((1, 2, 3))
assert np.allclose(RN.corner_normals(box.vertices, box.faces), np.repeat(box.face_normals, 3, axis=0))

# the chunks change nothing, and a vertex of many faces is one vertex
big = RN.PAIRS_PER_CHUNK
RN.PAIRS_PER_CHUNK = 500
assert np.allclose(RN.corner_normals(V, F), got)
RN.PAIRS_PER_CHUNK = big
print("render normal tests passed")
