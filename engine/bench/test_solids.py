"""bench.solids: what a build may throw away, and what it may not.

    python engine/bench/test_solids.py
"""
import sys
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench import solids

BODY = m3d.Manifold.cube((10, 10, 2), True)


def away(side: float) -> m3d.Manifold:
    return m3d.Manifold.cube((side, side, side), True).translate((20, 0, 0))


def refused(solid: m3d.Manifold, words: str):
    try:
        solids.only_body(solid, 'shank')
    except ValueError as e:
        assert 'shank' in str(e) and words in str(e), str(e)
    else:
        raise AssertionError(f'{words}: accepted')


def test_a_boolean_sliver_is_dropped():
    out = solids.only_body(BODY + away(0.1), 'shank')                    # 0.001 mm3
    assert len(out.decompose()) == 1 and abs(out.volume() - BODY.volume()) < 1e-6


def test_a_loose_part_is_not_a_crumb():
    refused(BODY + away(0.3), '0.027 mm3')                              # a claw tip, a bead: metal somebody drew


def test_a_sealed_hollow_is_not_filled_in_silence():
    refused(BODY - m3d.Manifold.cube((1, 1, 1), True), 'sealed hollow')


def test_nothing_is_no_body():
    refused(m3d.Manifold(), 'no metal')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
