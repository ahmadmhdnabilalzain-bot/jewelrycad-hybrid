"""Builders that clamped or built something else without a word (findings FF-11, FF-12): each now says so or builds it.

    python -P engine/cad/test_no_silent.py
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cadquery as cq  # noqa: E402

from cad import ornaments as O  # noqa: E402
from cad import shanks as C  # noqa: E402

US7 = 17.3


def refused(make, words: str):
    try:
        make()
    except ValueError as e:
        assert words in str(e), e
    else:
        raise AssertionError(f'built without a word: {words}')


def test_an_open_milgrain_run_is_one_piece():
    for length in (.5, 1.0, 1.5, 2.0, 5.0):
        run = np.array([[0.0, 0, 0], [length, 0, 0]])
        got = O.milgrain(run, .5, closed=False)
        solids = len(got.shape.Solids()) if hasattr(got.shape, 'Solids') else 1
        assert solids == 1, f'{length} mm: {solids} loose beads groups'


def test_a_clamped_engraving_says_what_it_cut():
    block = cq.Solid.makeBox(10, 6, 2)
    line = np.array([[1.0, 3, 2], [9, 3, 2]])
    deep = O.engrave(block, [line], width=.05, depth=.9)
    assert 'asked 0.05 x 0.9' in deep.meta['note'] and '0.25 x 0.25' in deep.meta['note'], deep.meta
    assert 'note' not in O.engrave(block, [line], width=.3, depth=.25).meta


def test_a_cuff_opens_at_the_head_by_what_was_asked():
    p = C.ShankParams('cuff', 50.8, family='wide', cuff_gap_mm=28.0)
    v = C.to_mesh(C.build(p)[0].shape, chord=.05).vertices
    x, y = v[:, 0], v[:, 1]
    assert not ((np.abs(x) < 5) & (y > 0)).any(), 'metal at the head: the opening is elsewhere'
    assert ((np.abs(x) < 5) & (y < 0)).any(), 'the bottom is closed'
    inner = np.hypot(x, y)[y > 0]
    ends = v[(y > 0) & (np.abs(np.abs(x) - np.abs(x[y > 0]).min()) < .05)]
    assert abs(2 * np.abs(ends[:, 0]).min() - 28.0) < 1.5 and len(inner), 2 * np.abs(ends[:, 0]).min()


def test_a_shank_that_cannot_be_built_as_asked_says_why():
    refused(lambda: C.build(C.ShankParams('multirow', US7, family='thin', rows=3, head_gap_deg=40.0)), 'head_gap_deg')
    refused(lambda: C.build(C.ShankParams('spiral', US7, family='thin', width_bottom=1.6, width_top=3.0)), 'taper')
    assert math.isclose(C.build(C.ShankParams('spiral', US7, family='thin', width_bottom=1.6, width_top=1.6))[0]
                        .shape.Volume(), C.build(C.ShankParams('spiral', US7, family='thin', width_bottom=1.6))[0]
                        .shape.Volume())


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
