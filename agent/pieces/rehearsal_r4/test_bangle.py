"""The bangle opens, shuts and goes together: run from engine/ with PYTHONPATH=.:../agent/pieces/rehearsal_r4."""
from __future__ import annotations

import build
import hinge
import manifold3d as m3d
import numpy as np

SHARED = 1e-3                          # mm3
PIECE = build.assembled(build.WALL['standard'])
BODY = {name: m for name, m in (*PIECE.parts, *PIECE.hardware)}


def _swing(moving: m3d.Manifold, far: float) -> list:
    return [q for q, v in hinge.swing(moving, BODY['half_ball'], 1, far) if v > SHARED]


def test_each_part_is_one_closed_body():
    for name, m in BODY.items():
        assert m.status() == m3d.Error.NoError and m.volume() > 0, name
        assert sum(abs(p.volume()) > SHARED for p in m.decompose()) == 1, name


def test_no_two_parts_share_metal():
    names = list(BODY)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert (BODY[a] ^ BODY[b]).volume() < SHARED, (a, b)


def test_the_half_swings_free_once_the_pin_is_out():
    assert _swing(BODY['half_head'], hinge.OPEN_DEG) == []


def test_the_pin_keeps_it_shut():
    turned = hinge.swing(BODY['half_head'], BODY['clasp_pin'], 1, 2., .25)
    assert max(v for _, v in turned) > .1


def test_the_pin_draws_out_of_the_parasol_once_the_cap_is_off():
    rest = BODY['half_ball'] + BODY['half_head']
    for t in np.arange(0, 28, .5):
        assert (BODY['clasp_pin'].translate([0, -float(t), 0]) ^ rest).volume() < SHARED, t


def test_the_halves_stand_apart():
    cut = lambda m: m.trim_by_plane([0, 1, 0], 15)
    assert cut(BODY['half_ball']).min_gap(cut(BODY['half_head']), 1.) >= .24


if __name__ == '__main__':
    for name, check in list(globals().items()):
        if name.startswith('test_'):
            check()
            print('ok', name, flush=True)
