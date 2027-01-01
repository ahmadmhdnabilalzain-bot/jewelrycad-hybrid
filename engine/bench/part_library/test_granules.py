"""Granulation packed by the part: a granulated dome, and a field of grain on a flat or cupped traced leaf.

    cd engine && PYTHONPATH=. ../.venv/bin/python bench/part_library/test_granules.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability

from bench import machines, strands
from bench.part_library import filigree, granules

LEAF = ([(0, 0), (2.6, 2), (3.4, 5), (2.4, 8), (0, 11), (-2.4, 8), (-3.4, 5), (-2.6, 2)], (0, 0), (0, 11))
DOMES = [{'across': 6, 'rise': 2, 'granule': .45}, {'across': 12, 'rise': 5}, {'across': 20, 'rise': 4, 'granule': 1.0}]


def refused(words: str, make, *args, **kw):
    try:
        make(*args, **kw)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {args} {kw}')


def cast(mesh) -> None:
    assert mesh.is_watertight and len(mesh.split()) == 1
    rep, _ = castability.analyse(mesh.triangles, kind='pendant', karat=18, scale=1.0)
    assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']


def takes(metal) -> tuple[int, int]:
    """How many of the printers and of the casting machines refuse it."""
    answers = machines.table(metal, SimpleNamespace(kind='pendant', karat='18k'))
    return (len(answers['printers']) - len(machines.usable_printers(answers)),
            sum(a['answer'] != 'yes' for a in answers['casters'].values()))


def test_every_machine_takes_packed_grain_and_half_refuse_it_unfused():
    """Grain that touches, nearly touches or overlaps a little: fused it goes through every machine, and only fused."""
    real = granules.packed
    for granule, pitch in ((.4, .9), (.5, .95), (.6, 1.0), (1.0, .95), (1.0, 1.05)):
        granules.PITCH, was = pitch, granules.PITCH
        try:
            assert takes(granules.dome(8, 3, granule=granule)[0]) == (0, 0), (granule, pitch)
        finally:
            granules.PITCH = was
    try:
        granules.packed = lambda name, chart, places, on, granule: [strands.granules(name, places, on, granule)]
        refuse, _ = takes(granules.dome(8, 3, granule=.5)[0])
    finally:
        granules.packed = real
    assert refuse >= 3, f'unfused grain is refused by {refuse} printers only: does the measure still see the pits?'


def test_domes_are_full_of_grain_and_cast():
    for kw in DOMES:
        metal, places = granules.dome(**kw)
        cast(metal)
        assert takes(metal)[1] == 0, kw
        d = kw.get('granule', .6)
        assert abs(np.ptp(metal.vertices[:, 0]) - kw['across']) < 2.2 * d
        assert abs(metal.vertices[:, 2].max() - kw['rise']) < .3 * d, metal.vertices[:, 2].max()
        gaps = np.linalg.norm(places[:, None] - places[None], axis=2) + 9 * np.eye(len(places))
        assert gaps.min() > .99 * d, 'two granules run into each other'
        cap = np.pi * ((kw['across'] / 2) ** 2 + kw['rise'] ** 2)          # the cap over the grain
        assert len(places) * d * d > .5 * cap, ('the dome is bare in places', len(places) * d * d / cap)


def test_fields_fill_a_traced_leaf_flat_and_cupped():
    for face in (None, filigree.surface(*LEAF, cup=1.0, curl=1.5)):
        metal, places = granules.field(LEAF[0], face=face, rail=.7)
        cast(metal)
        assert takes(metal) == (0, 0), face
        assert len(places) > 60, len(places)


def test_outside_the_range_it_says_why():
    refused('4 to 30 mm', granules.dome, 3, 1)
    refused('4 to 30 mm', granules.dome, 40, 8)
    refused('rise', granules.dome, 10, 8)
    refused('do not cast', granules.dome, 10, 3, granule=.3)
    refused('too large', granules.dome, 5, 2, granule=1.2)
    refused('wall', granules.dome, 10, 3, wall=.3)
    refused('no granule fits', granules.field, [(0, 0), (.5, 0), (.5, .5), (0, .5)])
    refused('plate', granules.field, LEAF[0], plate=.3)
    refused('rail', granules.field, LEAF[0], rail=.3)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
