"""The drilled pearl on its peg: closed, to size, the hole matches the peg, the sign-off's fill rule passes.

    cd engine && PYTHONPATH=. uv run python bench/test_pearls.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import castability
import seats
from bench import finish
from bench.pearls import PLAY_MM, drilled_pearl


def refused(words: str, **bad):
    try:
        drilled_pearl(**({'size': 8.0, 'at': (0, 0, 0)} | bad))
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {bad}')


def test_round_pearl_to_size_with_a_matching_hole():
    p = drilled_pearl(8.0, at=(1, 2, 3), axis=(0, 0, 1))
    assert p.pearl.is_watertight and p.peg.is_watertight
    np.testing.assert_allclose(np.ptp(p.whole.vertices, 0), 8.0, atol=1e-6)
    hole = p.whole.volume - p.pearl.volume
    want = np.pi * (p.hole / 2) ** 2 * p.drill
    assert abs(hole - want) < 0.05 * want, (hole, want)
    assert abs(p.hole - (np.ptp(p.peg.vertices[:, 0]) + 2 * PLAY_MM)) < 1e-4
    gold, pearl = seats.trimesh_to_manifold(p.peg), seats.trimesh_to_manifold(p.pearl)
    assert (gold ^ pearl).volume() < 1e-6 and pearl.min_gap(gold, 0.5) < 0.05
    assert abs(p.peg.bounds[0, 2] - (p.entry[2] - 1.2)) < 1e-4, 'the root is behind the pearl'


def test_baroque_keeps_its_size_and_is_not_round():
    p = drilled_pearl((7, 6, 10), at=(0, 0, 0), axis=(1, 1, 0), baroque=0.15, seed=4)
    assert p.pearl.is_watertight and len(p.pearl.split()) == 1
    a = p.axis
    assert abs(np.ptp(p.whole.vertices @ a) - 10) < 1e-6
    smooth = drilled_pearl((7, 6, 10), at=(0, 0, 0), axis=(1, 1, 0))
    off = np.linalg.norm(p.whole.vertices - smooth.whole.vertices, axis=1)
    assert off.max() > 0.3, off.max()                       # over 0.3 mm from the plain oval somewhere
    again = drilled_pearl((7, 6, 10), at=(0, 0, 0), axis=(1, 1, 0), baroque=0.15, seed=4)
    assert np.allclose(again.whole.vertices, p.whole.vertices)


def test_on_a_mount_the_sign_off_takes_it_as_a_fill_and_the_peg_casts():
    p = drilled_pearl(8.0, at=(0, 0, 0), axis=(0, 1, 0))
    mount = trimesh.creation.cylinder(2.5, 2.0, sections=96)
    mount.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    mount.apply_translation((0, p.entry[1] - 0.6, 0))                 # its top stands 0.4 mm into the pearl
    metal = seats.manifold_to_trimesh(seats.trimesh_to_manifold(mount) - p.seat() + seats.trimesh_to_manifold(p.peg))
    assert metal.is_watertight and len(metal.split()) == 1
    assert finish.fill_problems(metal, [('pearl', p.pearl)]) == []
    rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
    assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']


def test_refusals_name_the_number():
    refused('0.70 mm is under the 0.80', peg=0.7)
    refused('round its hole', size=2.6, depth=1.7)
    refused('beyond it', depth=7.6)
    refused('less than 1 mm', depth=0.8)
    refused('baroque is 0 to', baroque=0.5)
    refused('above 0', size=0)
    refused('no direction', axis=(0, 0, 0))


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
