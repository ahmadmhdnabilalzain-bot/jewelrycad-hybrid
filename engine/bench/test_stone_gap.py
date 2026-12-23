"""Stones that touch, or stand closer than the setter's gap, fail the quick check and the sign-off.

    uv run --no-sync python bench/test_stone_gap.py        # from engine/, no pytest
"""
from __future__ import annotations

import tempfile
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d

import export
import seats
from bench import checklist, quick_check, stone_gap
from bench.piece import Piece
from cad import pendant_hang

D = 2.0


def _row(*gaps: float) -> list[export.Stone]:
    """Round stones side by side, table up, with these girdle gaps."""
    xs = [0.0]
    for gap in gaps:
        xs.append(xs[-1] + D + gap)
    return [export.Stone('round', (D,), (x, 0.0, 0.0), setting='pave') for x in xs]


def test_floor_and_warning():
    failing, notes = stone_gap.problems(_row(-0.2, 0.0, 0.031, 0.06, 0.2))
    assert len(failing) == 3, failing                                    # overlap, touch, 0.031
    assert sum('touch or overlap' in line for line in failing) == 2, failing
    assert any('are 0.031 mm apart' in line for line in failing), failing
    assert len(notes) == 1 and '0.060 mm apart' in notes[0] and '1 pairs under 0.1' in notes[0], notes


def test_the_setters_gap_itself_passes():
    failing, notes = stone_gap.problems(_row(0.05))
    assert not failing and len(notes) == 1, (failing, notes)
    assert stone_gap.problems(_row(0.1)) == ([], [])
    assert stone_gap.problems(_row()) == ([], []) and stone_gap.problems([]) == ([], [])


def test_height_counts():
    """The gap is between the solids, not between the places seen from above."""
    low = _row()[0]
    over = replace(low, position=(D * 0.6, 0.0, 0.5))
    failing, _ = stone_gap.problems([low, over])
    assert failing and 'touch or overlap' in failing[0], failing
    assert stone_gap.problems([low, replace(over, position=(D * 0.6, 0.0, 3.0))]) == ([], [])


def test_a_long_list_is_counted():
    failing, _ = stone_gap.problems(_row(*[0.0] * 14))
    assert len(failing) == stone_gap.SHOWN + 1 and failing[-1] == 'stones: 4 more pairs under 0.05 mm', failing


def _piece(gap: float) -> Piece:
    """A plate with a loop, two stones standing on it."""
    plate = m3d.Manifold.cube([10, 12, 1.5], True)
    hung = pendant_hang.hang(plate, 'fixed', plane='face', chain_width=1.0)
    stones = [replace(s, position=(s.position[0], 0.0, 0.75)) for s in _row(gap)]
    order = checklist.Order('pendant', design='gap', bail=checklist.Bail(tuple(hung.dims['centre']), 'Z', 1.0))
    return Piece(metal=seats.manifold_to_trimesh(hung.metal), stones=stones, order=order, camera=None, photo_stones=[])


def test_quick_check_refuses_touching_stones():
    refused = quick_check.quick_check(_piece(0.0)).refused
    assert any(line.startswith('stones:') and 'touch or overlap' in line for line in refused), refused
    assert not any(line.startswith('stones:') for line in quick_check.quick_check(_piece(0.3)).refused)


def test_sign_off_fails_on_touching_stones():
    piece = _piece(0.031)
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(piece.metal, piece.stones, piece.order, Path(out))
    assert not rep['castable']
    assert any('are 0.031 mm apart, 0.05 mm needed' in line for line in rep['failing']), rep['failing']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
