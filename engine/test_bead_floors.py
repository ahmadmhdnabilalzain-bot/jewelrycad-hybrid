"""Bead floors the pool states, held by the setting library.  python engine/test_bead_floors.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np

import channel_band
import seats as S


def patch() -> S.SurfacePatch:
    return S.SurfacePatch('plane', np.eye(4), 6.0, 4.0)


def test_pave_beads_hold_the_karat_floor():
    for karat, floor in ((21, .50), (22, .55)):
        made = S.pave_field(patch(), 1.1, karat=karat)
        assert made.meta['bead_d'] >= floor, (karat, made.meta['bead_d'])
        try:
            S.pave_field(patch(), 1.1, karat=karat, bead_d=floor - .03)
            raise AssertionError(f'a bead under {floor} was made in {karat}k')
        except ValueError as e:
            assert f'{karat}k' in str(e), e
    assert S.pave_field(patch(), 1.1, bead_d=.45).meta['bead_d'] == .45     # 18k as before
    try:
        S.pave_field(patch(), 0.9, karat=22)
        raise AssertionError('22k micro pave was made')
    except ValueError as e:
        assert '22k' in str(e), e


def test_milgrain_beads_are_at_least_as_large_as_stuller_draws_them():
    """DQ-021: bead at least 0.4 mm; beads must not touch (PV-017, 0.01)."""
    assert channel_band.MILGRAIN_D >= .4 and channel_band.MILGRAIN_PITCH - channel_band.MILGRAIN_D >= .01


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
