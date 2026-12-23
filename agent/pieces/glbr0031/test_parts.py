"""glbr0031's parts() for the live bench: together they are the piece build() makes, and one change rebuilds one part.

    python agent/pieces/glbr0031/test_parts.py
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'engine'))
from bench import live, look  # noqa: E402


def module():
    return live._load(HERE / 'build.py')


def keys(m) -> dict:
    return {p.name: live.digest(p.make, p.args, p.material, p.smooth, root=HERE) for p in m.parts(None)}


def test_the_parts_together_are_the_piece():
    m = module()
    made = {p.name: p.make(*p.args) for p in m.parts(None)}
    assert list(made) == ['links', 'clasp_box', 'clasp_tongue', 'safety', 'pin', 'stones']
    piece = m.build(None)
    assert made['stones'] == piece.stones
    cam = m.camera_of(None)
    one = look.silhouette(cam, trimesh.util.concatenate([piece.metal, *[f for _, f in piece.findings]]))
    together = np.any([look.silhouette(cam, live.repair_mesh(made[n])) for n in list(made)[:-1]], axis=0)
    assert (one & together).sum() / (one | together).sum() > 0.99


def test_a_change_of_the_catch_tab_rebuilds_the_clasp_box_alone():
    m = module()
    before = keys(m)
    m.TAB_LOW = m.TAB_LOW + 0.1
    after = keys(m)
    assert [n for n in before if before[n] != after[n]] == ['clasp_box']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
