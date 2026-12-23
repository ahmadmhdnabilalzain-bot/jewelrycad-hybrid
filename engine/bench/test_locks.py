"""Crest-led locks (bench.locks) on a dome, where every height is known.

    PYTHONPATH=. python bench/test_locks.py
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from bench import locks
from bench.test_clay import DOWN, around, dome, proud, px, raises

AZ = np.linspace(-.5, .5, 30)
CREST = 8 * around(AZ, .45)                       # mm, 6.5 long; the tip is at +az, so 'right' (the lead) is below it


def laid(base, *ls, **kw):
    return locks.on(base, locks.lay(base, base, base.field, ls, DOWN, **kw))


def lock(**kw):
    return locks.Lock(**{'line': CREST, 'back': 1.4, 'lead': .7, 'high': .8, 'root': locks.CRISP, **kw})


def at(c, share, across=0.0) -> float:
    """mm proud at this share of the crest, `across` mm up from it."""
    return float(proud(c, [-.5 + share], .45 + across / 8)[0])


def test_a_lock_stands_as_high_as_asked_and_ends_at_its_widths():
    c = laid(dome(), lock())
    assert abs(at(c, .5) - .8) < .03
    assert abs(at(c, .5, 1.6)) < .02 and abs(at(c, .5, -.95)) < .02, (at(c, .5, 1.6), at(c, .5, -.95))


def test_its_crest_has_no_ripples():
    c = laid(locks.ground(dome()), lock())
    along = np.linspace(-.2, .2, 500)
    for across in (0, .5, -.3):
        h = proud(c, along, .45 + across / 8)
        assert np.ptp(h - np.polyval(np.polyfit(along, h, 3), along)) < .005, (across, np.ptp(h))


def test_the_two_sides_differ():
    c = laid(dome(), lock(back=1.4, lead=1.4))
    assert at(c, .5, .7) < at(c, .5, -.7) - .1, ('the back is hollow, the lead full', at(c, .5, .7), at(c, .5, -.7))


def test_its_height_and_width_run_along_it():
    c = laid(dome(), lock(back=[.4, 1.4, .6], lead=[.3, .7, .4], high=[.4, 1.2, .6]))
    got = [at(c, s) for s in (.2, .5, .8)]
    assert got[1] > max(got[0], got[2]) + .15 and abs(got[1] - 1.2) < .05, got
    assert at(c, .5, 1.0) > .1 > at(c, .15, 1.0)


def test_its_tip_closes():
    c = laid(dome(), lock(tip=1.5, heel=0))
    assert at(c, .995) < .2 and at(c, .7) > .75 and at(c, .02) > .6


def test_the_later_lies_over_the_earlier():
    low = lock(high=1.0)
    over = lock(line=8 * around(AZ, .45 - .5 / 8), back=.5, lead=.5, high=.5)
    both = laid(dome(), low, over)
    assert at(both, .5) > .9 and abs(at(both, .5, -1.0) - at(laid(dome(), over), .5, -1.0)) < .03


def test_a_lock_drawn_off_the_form_is_refused():
    raises('miss the form', laid, dome(), lock(line=[(1, 1), (40, 40)]))


def exact_dome():
    """The dome with every distance written down, not measured: the same input wherever it is built."""
    d = dome()
    cells = np.stack(np.meshgrid(*[d.lo[i] + np.arange(n) * d.step for i, n in enumerate(d.field.shape)], indexing='ij'), -1)
    return replace(d, field=(np.linalg.norm(cells, axis=-1) - 8).astype(np.float32))


def test_it_gives_the_shapes_of_the_sculptors_original():
    """mm proud read from analysis/opus_sculptor/lock.py (claude/opus-sculptor, 3e2f0b6) for this lock on the same input.
    The original's skin lies on this one within 0.01 mm."""
    c = laid(exact_dome(), lock(back=[.4, 1.4, .6], lead=[.3, .7, .4], high=[.5, 1.2, .6], strands=((.55, .16),), root=.3))
    was = {0.1: [0.612, 0.738, 0.375, 0.016], 0.3: [1.001, 1.082, 0.919, 0.465], 0.5: [1.127, 1.199, 1.055, 0.59], 0.7: [1.031, 1.108, 0.953, 0.509], 0.9: [0.64, 0.747, 0.459, 0.022]}
    for share, heights in was.items():
        off = [float(c.distance(((8 + h) * around(-.5 + share, .45 + across / 8))[None])[0])
               for across, h in zip((-.3, 0, .4, .9), heights)]
        assert np.abs(off).max() < .01, (share, off)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
