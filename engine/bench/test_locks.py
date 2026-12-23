"""Crest-led locks (bench.locks) on a dome, where every height is known.

    PYTHONPATH=. python bench/test_locks.py
"""
from __future__ import annotations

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
    c = laid(dome(), lock())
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


def test_it_gives_the_shapes_of_the_sculptors_original():
    """mm proud read from analysis/opus_sculptor/lock.py (claude/opus-sculptor, efd3749) for this lock. With the ripple
    mend taken out, this module gives that skin to 0.000 mm; the mend itself moves it up to 0.078 on a steep flank."""
    c = laid(dome(), lock(back=[.4, 1.4, .6], lead=[.3, .7, .4], high=[.5, 1.2, .6], strands=((.55, .16),), root=.3))
    was = {.1: [.658, .735, .38, .01], .3: [1.047, 1.113, .977, .492], .5: [1.112, 1.23, 1.142, .589],
           .7: [1.076, 1.138, 1.01, .535], .9: [.673, .739, .447, .001]}
    for share, heights in was.items():                                        # the original's skin lies on this one
        off = [float(c.distance(((8 + h) * around(-.5 + share, .45 + across / 8))[None])[0])
               for across, h in zip((-.3, 0, .4, .9), heights)]
        assert np.abs(off).max() < .08, (share, off)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
