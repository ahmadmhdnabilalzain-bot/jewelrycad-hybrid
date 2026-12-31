"""A hung piece at the sign-off is held to the size that was ordered; with no ordered size it is not signed off.

    uv run python engine/bench/test_sign_off_sizes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import manifold3d as m3d  # noqa: E402
from bench import checklist  # noqa: E402
from bench import test_sign_off_complete as common  # noqa: E402


def test_an_earring_pair_is_held_to_the_ordered_length():
    order = checklist.Order('earrings', bodies=2, length_mm=40)
    assert common.about(common.signed(common.drops(150), order), 'earring.length')
    assert not common.about(common.signed(common.drops(40), order), 'earring.length', 'size')


def test_a_pendant_is_held_to_the_ordered_size_bail_or_not():
    order = checklist.Order('pendant', length_mm=20)
    assert not common.about(common.signed(m3d.Manifold.cube([12, 20, 2], True), order), 'pendant.size', 'size')
    assert not common.about(common.signed(m3d.Manifold.cube([12, 24, 2], True), order), 'pendant.size')     # 4 mm of cast bail
    for wrong in (2.0, 200.0):
        assert common.about(common.signed(m3d.Manifold.cube([wrong * 0.6, wrong, 2], True), order), 'pendant.size'), wrong


def test_a_hung_piece_with_no_ordered_size_is_not_signed_off():
    for kind, bodies in (('pendant', 1), ('necklace', 1), ('earrings', 2)):
        man = common.drops(30) if bodies == 2 else m3d.Manifold.cube([12, 20, 2], True)
        assert common.about(common.signed(man, checklist.Order(kind, bodies=bodies)), 'size: not measured'), kind


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
