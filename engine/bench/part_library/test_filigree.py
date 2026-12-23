"""Filigree petals: fine wire fill inside rails, on a flat, cupped or curled petal traced in mm.

    cd engine && PYTHONPATH=. ../.venv/bin/python bench/part_library/test_filigree.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability

from bench import patterns, trace, wires
from bench.part_library import filigree
from bench.patterns import check_openings

STEP = .07


def outline(length: float, width: float):
    """A leaf-shaped petal from (0, 0) to (0, length), as a photo would trace it: (outline, base, tip)."""
    t = np.linspace(0, 1, 25)
    half = width / 2 * np.sin(np.pi * t) ** .7 + .6 * (1 - t)
    y = t * length
    right, left = np.stack([half, y], 1), np.stack([-half, y], 1)[::-1]
    return np.vstack([right, left[1:-1]]), (0.0, 0.0), (0.0, length)


def refused(words: str, **kw):
    args = {'length': 12, 'width': 7} | {k: kw.pop(k) for k in ('length', 'width') if k in kw}
    try:
        filigree.petal(*outline(**args), step=STEP, **kw)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {kw}')


def cast(mesh) -> None:
    assert mesh.is_watertight and len(mesh.split()) == 1
    rep, _ = castability.analyse(mesh.triangles, kind='pendant', karat=18, scale=1.0)
    assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']


CASES = {
    'flat small': {'length': 6, 'width': 4, 'cell': 1.2, 'rail': .6},
    'cupped': {'length': 12, 'width': 7, 'cup': 1.2, 'curl': 2.0},
    'domed, grid': {'length': 12, 'width': 8, 'cup': -1.0, 'pattern': 'grid', 'cell': 1.6},
    'large, with a midrib': {'length': 24, 'width': 14, 'cup': 2.5, 'curl': 3.0, 'pattern': 'flower_of_life',
                             'cell': 3.6, 'rail': 1.0, 'wire': .35, 'ribs': [[(0, 0), (0, 24)]]},
    'star, cupped': {'length': 15, 'width': 9, 'cup': 1.5, 'curl': 2.0, 'pattern': 'star', 'cell': 2.8, 'wire': .25,
                     'ribs': [[(0, 0), (0, 15)]]},
    'dense diamond': {'length': 12, 'width': 7, 'cell': .9, 'wire': .25},
}


def build(case: str):
    kw = dict(CASES[case])
    return filigree.petal(*outline(kw.pop('length'), kw.pop('width')), step=STEP, **kw)


def test_the_range_casts_and_stays_open():
    for case, asked in CASES.items():
        metal = build(case)
        cast(metal)
        length, width = asked['length'], asked['width']
        assert abs(np.ptp(metal.vertices[:, 1]) - length) < 1.0, (case, np.ptp(metal.vertices[:, 1]))
        o = outline(length, width)
        face = filigree.surface(*o, asked.get('cup', 0), asked.get('curl', 0))
        frame = patterns.Panel('frame', face, o[0], frame=asked.get('rail', .7))
        alone = wires.solid(face, frame.frame_wires(), step=STEP)
        assert metal.area > 1.4 * alone.area, (case, 'the petal is nearly empty', metal.area / alone.area)
        check_openings(metal, face)


def test_cup_and_curl_move_the_metal():
    flat, bent = build('flat small'), filigree.petal(*outline(6, 4), cup=.8, curl=1.5, cell=1.6, step=STEP)
    top = lambda m: m.vertices[m.vertices[:, 1] > 5.3][:, 2].mean()
    edge = lambda m: m.vertices[(abs(m.vertices[:, 0]) > 1.6) & (m.vertices[:, 1] < 3.5)][:, 2].mean()
    assert top(bent) - top(flat) > 1.0 and edge(bent) - edge(flat) > .3


def test_small_cells_are_merged_into_their_neighbour_and_not_webbed():
    o = outline(12, 7)[0]
    for pattern, cell in (('star', 2.8), ('diamond', .9), ('grid', 1.0)):
        panel = patterns.Panel('p', filigree.surface(*outline(12, 7)), o, frame=.7)
        fill = patterns.lattice(panel, cell, pattern, .25, merge=True)
        assert all(isinstance(w, wires.Wire) for w in fill), (pattern, 'a flat web is left')


def test_the_star_fill_is_dense_and_its_wires_lie_over_each_other():
    star = filigree.petal(*outline(12, 7), pattern='star', cell=2.8, wire=.25, step=STEP)
    plain = filigree.petal(*outline(12, 7), cell=1.6, wire=.28, step=STEP)
    assert star.area > 1.15 * plain.area, star.area / plain.area
    inside = (abs(star.vertices[:, 0]) < 2) & (abs(star.vertices[:, 1] - 6) < 3)
    assert np.ptp(star.vertices[inside, 2]) > .29, np.ptp(star.vertices[inside, 2])     # a flat fill is .25 high


def test_a_twisted_second_rail_and_grain_at_the_crossings():
    ask = {'pattern': 'star', 'cell': 2.8, 'wire': .25, 'step': STEP}
    plain = filigree.petal(*outline(15, 9), **ask)
    corded = filigree.petal(*outline(15, 9), cord=.6, **ask)
    cast(corded)
    assert corded.volume > 1.02 * plain.volume, corded.volume / plain.volume
    grained = filigree.petal(*outline(15, 9), grain=.5, **ask)
    cast(grained)
    crest = lambda m: m.vertices[(abs(m.vertices[:, 0]) < 3) & (abs(m.vertices[:, 1] - 7) < 4)][:, 2].max()
    assert crest(grained) > crest(plain) + .2, (crest(grained), crest(plain))     # the grain stands on the fill
    refused('do not cast', grain=.3)
    refused('too thin', cord=.3)


def test_outside_the_range_it_says_why():
    refused('4 to 30 mm', length=3, width=2)
    refused('4 to 30 mm', length=34, width=20)
    refused('rail', rail=.4)
    refused('0.6 to 1.4 mm are built', rail=.55)
    refused('wire', wire=.2)
    refused('wire', wire=.8)
    refused('cup', cup=2.5)
    refused('curl', curl=8)
    refused('inside the petal', ribs=[[(20, 0), (20, 9)]])
    refused('use a larger cell', pattern='flower_of_life', cell=1.6)
    try:
        patterns.lattice(patterns.round_wall('wall', trace.Finger(9), -3, 3), 2.8, 'star')
    except ValueError as e:
        assert 'not round a whole turn' in str(e), str(e)
    else:
        raise AssertionError('a star round a whole turn was accepted')


def test_a_blunt_end_is_closed_by_a_ball():
    shape = outline(12, 8)                                        # its foot is cut flat, 1.2 mm wide
    metal = filigree.petal(*shape, cell=2.6, rail=.6, step=STEP)
    v = metal.vertices
    foot = v[v[:, 1] < .9]
    assert np.ptp(foot[:, 2]) > 1.0, np.ptp(foot[:, 2])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
