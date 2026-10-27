"""Time finish's polish / sharpen / unsharp on one mesh and save the vertices, so a speed-up can be shown to give
the same result bit for bit (#312).

    uv run python analysis/finish_job/bench_stages.py <mesh.stl> <out.npz>
    uv run python analysis/finish_job/bench_stages.py --compare <a.npz> <b.npz>

The mesh is subdivided to the job's 0.06 mm edge first, and the lowest 15 % of the faces along the finger axis are
frozen, like the CAD bore and seats in a job.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
import finish as FN  # noqa: E402


def run(src, out):
    m, _ = FN.subdivide_to(trimesh.load(src, process=True), 0.06)
    C = m.triangles_center
    frozen = C[:, 1] < np.percentile(C[:, 1], 15)
    wall = FN.wall_thickness(m)
    t, res = time.time(), {'faces': len(m.faces)}
    p, _ = FN.polish(m, frozen=frozen, wall=wall)
    res['polish_s'] = round(time.time() - t, 1)
    t = time.time()
    s, _ = FN.sharpen(p, frozen=frozen, wall=wall)
    res['sharpen_s'] = round(time.time() - t, 1)
    t = time.time()
    u, _ = FN.unsharp(s, frozen=frozen, wall=wall)
    res['unsharp_s'] = round(time.time() - t, 1)
    np.savez(out, p=p.vertices, s=s.vertices, u=u.vertices)
    print(json.dumps(res))


def compare(a, b):
    a, b = np.load(a), np.load(b)
    print(json.dumps({k: {'identical': bool(np.array_equal(a[k], b[k])), 'max_diff': float(np.abs(a[k] - b[k]).max())}
                      for k in 'psu'}))


if __name__ == '__main__':
    compare(*sys.argv[2:4]) if sys.argv[1] == '--compare' else run(*sys.argv[1:3])
