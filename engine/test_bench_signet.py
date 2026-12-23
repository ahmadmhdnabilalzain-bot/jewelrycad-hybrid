"""bench.signet: a signet ring whose flat table takes initials or a crest.

    python test_bench_signet.py          # from engine/, no Blender, no network
"""
from __future__ import annotations

import numpy as np

from bench import signet, words

ID, TABLE = 18.0, (12.0, 10.0)                       # finger hole; table round the finger x along it (rg112: 12.5 x 10)


def test_a_round_finger_hole_a_flat_table_and_one_body():
    metal, table = signet.ring(ID, TABLE)
    assert metal.is_watertight and metal.body_count == 1 and metal.volume > 0
    r = np.hypot(metal.vertices[:, 0], metal.vertices[:, 2])
    assert abs(r.min() - ID / 2) < 0.02, r.min()
    assert abs(metal.bounds[1][2] - table.z) < 0.01
    top = metal.area_faces[(metal.face_normals[:, 2] > 0.999) & (metal.triangles_center[:, 2] > table.z - .01)].sum()
    oval = np.pi / 4 * TABLE[0] * TABLE[1]
    assert 0.95 * oval < top < 1.02 * oval, (top, oval)               # the oval and nothing of the shoulders
    low = metal.vertices[np.abs(metal.vertices[:, 0]) < 0.3]
    low = low[low[:, 2] < 0]
    assert np.ptp(low[:, 1]) < TABLE[1] / 2, np.ptp(low[:, 1])        # narrow at the palm


def test_initials_are_cut_into_the_table_and_read_back():
    metal, table = signet.ring(ID, TABLE)
    said = words.Words('AZ', 'engraved', 5.0, table)
    cut = words.lay(metal, said)
    assert cut.is_watertight and cut.body_count == 1 and cut.volume < metal.volume - 1
    assert words.problems(cut, (said,), 'AZ') == [], words.problems(cut, (said,), 'AZ')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
