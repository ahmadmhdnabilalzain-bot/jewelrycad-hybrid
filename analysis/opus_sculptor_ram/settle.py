"""Second half of stage 1: the outlines of all four photos settle the L, R and Q cameras on the clay (F stays the frame, focal lengths stay).
The rigid part of a miss goes to the camera, what is left is the clay's. Rewrites cams.json.

    ../../.venv/bin/python settle.py folder_of_photos
"""
import json
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

import cams
import form
import look
from marks import _AT, MARKS

if __name__ == '__main__':
    clay = form.build(.15)
    mesh, C = clay.mesh(), cams.load()
    data = json.loads((cams.HERE / 'cams.json').read_text())
    for v in 'LRQ':
        x, y, k = _AT[v]
        for turn in range(5):
            (d, _), a, b, m, on = look.miss(mesh, C[v], v, sys.argv[1])
            if turn == 0:
                before = np.median(d), np.percentile(d, 90)
            full_on, _, p = look.see(mesh, C[v], v, m.shape[1])
            place = np.zeros((*full_on.shape, 3))
            place[full_on] = p
            b = b[full_on[b[:, 0], b[:, 1]]]
            rim = place[b[:, 0], b[:, 1]]                       # places on the clay that make its outline
            seen = a[::9]
            far, i = cKDTree(b).query(seen)
            near = far < 1.2 * look.MM[v]
            q, s = rim[i[near]], seen[near][:, ::-1] + [int(x), int(y)]
            R0, t0 = C[v].R, C[v].t

            def camera(e):
                return cams.Camera((Rotation.from_rotvec(e[:3] / 20) * Rotation.from_matrix(R0)).as_rotvec(), t0 + e[3:] * [1, 1, 20], C[v].f, C[v].c * 2)
            o = least_squares(lambda e: np.r_[np.linalg.norm(camera(e).project(q)[0] - s, axis=1) / look.MM[v], e * .05], np.zeros(6), loss='soft_l1', f_scale=.12)
            C[v] = camera(o.x)
        (d, _), *_ = look.miss(mesh, C[v], v, sys.argv[1])
        print(v, f'photo outline to clay: median {before[0]:.2f}, 90 % {before[1]:.2f}  ->  {np.median(d):.2f}, {np.percentile(d, 90):.2f} mm; eye now {C[v].eye.round()}')
        data[v] = {'turn': Rotation.from_matrix(C[v].R).as_rotvec().tolist(), 'shift': C[v].t.tolist(), 'focal': float(C[v].f)}
    print('marks, after: farthest sight line from the common place, mm')
    for n, d in MARKS.items():
        print(f'  {n:14} {cams.meet(C, d)[1]:.2f}')
    (cams.HERE / 'cams.json').write_text(json.dumps(data, indent=1))
