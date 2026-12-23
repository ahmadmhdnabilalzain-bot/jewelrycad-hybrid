"""The lattice shank: two rails round the finger, lattice between them, a solid sizing plate at the back.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_shank.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability

from bench.part_library import shank

CASES = [{'bore': 14.0, 'width': 4.0, 'rail': .8, 'thickness': 1.0, 'cell': 1.6},
         {'bore': 17.3, 'width': 7.0},
         {'bore': 23.0, 'width': 12.0, 'rail': 1.4, 'thickness': 2.0, 'cell': 3.6, 'pattern': 'flower_of_life', 'wire': .4},
         {'bore': 18.0, 'width': 8.0, 'pattern': 'hex', 'cell': 2.2, 'plate': 14.0}]


def refused(words: str, make, *args, **kw):
    try:
        make(*args, **kw)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {args} {kw}')


def test_shanks_over_the_range_cast_and_keep_the_finger():
    for kw in CASES:
        metal = shank.lattice(**kw)
        assert metal.is_watertight and len(metal.split()) == 1
        rep, _ = castability.analyse(metal.triangles, kind='ring', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], (kw, rep['checks'])
        x, y, z = metal.vertices.T
        r = np.hypot(x, z)
        assert r.min() > kw['bore'] / 2 - .03, ('metal in the finger', r.min())
        assert abs(np.ptp(y) - kw['width']) < .25, np.ptp(y)
        assert abs(r.max() - kw['bore'] / 2 - kw.get('thickness', 1.3)) < .15, r.max()
        # solid where a sizer cuts: a section at the very back holds the whole plate
        back = metal.section(plane_origin=(0, 0, 0), plane_normal=(1, 0, 0))
        low = [p for p in back.discrete if p[:, 2].mean() < 0]
        span = np.concatenate(low)[:, 1]
        assert len(low) == 1 and np.ptp(span) > kw['width'] - .25, len(low)


def test_outside_the_range_it_says_why():
    ok = {'bore': 17.3, 'width': 7.0}
    refused('14 to 23', shank.lattice, **ok | {'bore': 12.0})
    refused('4 to 14', shank.lattice, **ok | {'width': 3.0})
    refused('thickness', shank.lattice, **ok | {'thickness': .7})
    refused('rail', shank.lattice, **ok | {'rail': .5})
    refused('between the rails', shank.lattice, 17.3, 4.0, rail=1.4)
    refused('plate', shank.lattice, **ok | {'plate': 3.0})


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
