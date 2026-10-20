"""Example deliverables from the training five-stone bar ring (release training-data-v1).

usage: uv run python analysis/export/fivestone_example.py "<Five-Stone Bar Ring ... 3D Model.stl>" <out_dir>

The designer STL has no stones (CONVENTIONS §1), so the 5 x 1.5 mm rounds (designer Rhino report) are placed
in the seats found on the mesh: local minima of the top surface along the bar centre line (y = 0).
Each girdle sits one pavilion depth above its seat bottom, so the culet touches the cone.
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.signal import argrelmin

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
from export import CUTS, Stone, deliver

D = 1.5  # stone diameter, from the designer's report


def seat_bottoms(mesh, step=0.01):
    """(x, z) of seat bottoms: local minima of the top surface along y = 0, inside the bar."""
    xs = np.arange(-5.0, 5.0, step)
    o = np.c_[xs, np.zeros_like(xs), np.full_like(xs, mesh.bounds[1, 2] + 5)]
    loc, ri, _ = mesh.ray.intersects_location(o, np.tile([0, 0, -1.0], (len(xs), 1)), multiple_hits=False)
    z = np.full(len(xs), np.inf)
    z[ri] = loc[:, 2]
    zs = np.convolve(z, np.ones(5) / 5, mode='same')
    mins = argrelmin(zs, order=int(0.6 / step))[0]
    mins = mins[np.argsort(zs[mins])][:5]  # the 5 deepest are the seats; bead gaps are shallower
    return sorted((float(xs[i]), float(z[i])) for i in mins)


def main(stl, out_dir):
    mesh = trimesh.load(stl)
    _, _, girdle, pav = (f * D for f in CUTS['round'])
    seats = seat_bottoms(mesh)
    assert len(seats) == 5, seats
    stones = [Stone('round', (D,), (x, 0.0, z + pav + girdle / 2), (0, 0, 1), 'bead (channel, 2 beads per gap)')
              for x, z in seats]
    meta = {'design': 'five-stone bar ring', 'metal': 'gold_14k_yellow', 'inner_diameter_mm': 17.35,
            'notes': 'Training example (designer file). Designer report: 5 x round 1.5 mm diamonds, 14k white '
                     '2.97 g at 12.6 g/cm³, ID 17.35. Stones placed by seat detection; metal STL unchanged.'}
    out = deliver(out_dir, mesh, stones, meta, stem='fivestone')
    pitch = np.diff([s[0] for s in seats])
    print('seats x/z:', [(round(x, 2), round(z, 2)) for x, z in seats], 'pitch', np.round(pitch, 2))
    for k, v in out.items():
        print(k, v)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
