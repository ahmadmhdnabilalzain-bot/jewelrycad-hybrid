"""Crest-led locks (bench.locks) on a dome, where every height is known.

    PYTHONPATH=. python bench/test_locks.py
"""
from __future__ import annotations

import time
from dataclasses import replace

import numpy as np
import trimesh

from bench import clay, facets, locks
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


def test_crisp_valleys_come_without_saw_teeth_and_the_teeth_are_counted():
    base = locks.ground(dome(), 2.0)
    for crisp in (locks.CRISP, .07):
        pair = [lock(line=8 * around(AZ, .45 - d / 8), back=1.4, lead=.9, high=h, root=.3, crisp=crisp)
                for d, h in ((0, 1.2), (1.6, 1.0))]
        field = locks.lay(base, base, base.field, pair, DOWN)
        meshes = (locks.on(base, field, even=e).mesh() for e in (0, .7))
        rough, even = (facets.teeth(m.submesh([np.linalg.norm(m.triangles_center - 8 * around(0, .4), axis=1) < 3],
                                              append=True)) for m in meshes)          # not the rim of the test's box
        assert even['count'] <= 3 < rough['count'], (crisp, rough['count'], even['count'])
        assert rough['places'] and sum(n for _, n in rough['places']) <= rough['count']


def test_only_a_changed_lock_is_laid_again():
    base, kept = dome(), {}
    a, b = lock(), lock(line=8 * around(AZ, .45 - 1.6 / 8))
    locks.lay(base, base, base.field, [a, b], DOWN, keep=kept)
    b = replace(b, high=1.0)
    again = locks.lay(base, base, base.field, [a, b], DOWN, keep=kept)
    assert np.array_equal(again, locks.lay(base, base, base.field, [a, b], DOWN))
    assert len(kept) == 3, 'a was taken from the last time'


def test_one_sheet_shows_every_view_beside_its_photo():
    from PIL import Image
    photo = Image.new('RGB', (800, 900), 'white')
    base = dome()
    start = time.time()
    sheet = clay.sheet({'front': photo}, {'old': base, 'new': laid(base, lock())}, {'front': DOWN}, box={'front': (200, 300, 600, 600)})
    assert sheet.size == (3 * 400 + 2 * 10, 300 + 30) and time.time() - start < 10


def test_a_ridge_gives_the_originals_narrow_crest():
    c = laid(exact_dome(), lock(high=1.0, ridge=.55))                       # the numbers: lock.py of 8896ffaf
    off = [float(c.distance(((8 + h) * around(0.0, .45 + a / 8))[None])[0]) for a, h in zip((-.3, 0, .4, .9), [0.826, 0.988, 0.82, 0.502])]
    assert np.abs(off).max() < .01, off


def eyed():
    """An eye on the dome, as seen from in front: the ball, the lower lid left to right, the upper right to left."""
    ball = px([0.0], .45)[0]
    lower = px(np.array([-.3, -.15, 0, .15, .3]), np.array([.45, .29, .26, .29, .45]))
    upper = px(np.array([.34, .17, 0, -.17, -.34]), np.array([.46, .63, .66, .63, .46]))
    base = dome()
    return locks.on(base, locks.eye(base, base, base.field, DOWN, ball, lower, upper))


def test_an_eye_is_a_ball_with_two_lids_the_upper_one_higher():
    c = eyed()
    ball = float(proud(c, [0.0], .45)[0])
    low = max(float(proud(c, [0.0], el)[0]) for el in np.linspace(.22, .31, 10))
    up = max(float(proud(c, [0.0], el)[0]) for el in np.linspace(.58, .70, 13))
    assert abs(ball - 1.0) < .06 and up > low + .2 and low > .7, (ball, low, up)
    corner = max(float(proud(c, [a], .455)[0]) for a in (-.34, .34))
    assert corner < ball, 'the lids sink at the corners'


def test_a_fan_is_alike_locks_whose_neighbours_overlap():
    made = locks.fan((400, 400), from_deg=60, to_deg=120, n=4, long=200, px_per_mm=50, high=.8)
    assert len(made) == 4
    tips = np.array([k.line[-1] for k in made], float)
    apart = np.linalg.norm(np.diff(tips, axis=0), axis=1) / 50               # mm between neighbouring tips
    widest = np.array([max(k.back) + max(k.lead) for k in made])
    assert (widest[:-1] > apart).all() and (widest[:-1] < 1.3 * apart).all(), (widest, apart)
    assert all(np.allclose(k.line[0], made[0].line[0], atol=80) for k in made)
    for i in (1, 2, 3):                                                       # all along: wide as the room there is
        apart = np.linalg.norm(np.subtract(made[0].line[i], made[1].line[i])) / 50
        assert apart < made[0].back[i] + made[0].lead[i] < 1.35 * apart, (i, apart, made[0].back[i] + made[0].lead[i])


def toothed():
    base = locks.ground(dome(), 2.0)
    pair = [lock(line=8 * around(AZ, .45 - d / 8), back=1.4, lead=.9, high=h, root=.3, crisp=.07)
            for d, h in ((0, 1.2), (1.6, 1.0))]
    return locks.on(base, locks.lay(base, base, base.field, pair, DOWN), even=.5)


RIM = [(8 * np.array([np.cos(a), np.sin(a), 0]), 1.0) for a in np.linspace(0, 2 * np.pi, 64)]   # where the dome is cut off


def test_the_hand_over_mends_the_valleys_and_moves_nothing_else():
    form = toothed()
    rough = clay.finish(form)[0]
    metal, report = locks.finish(form, wanted=RIM)
    assert facets.teeth(rough, wanted=RIM)['count'] > 20 and facets.teeth(metal, wanted=RIM)['count'] == 0 == report['teeth']
    cube = trimesh.creation.box((4, 4, 4)).subdivide_to_size(.2)
    kept = facets.mend(cube, form.step)
    assert np.linalg.norm(kept.vertices - cube.vertices, axis=1).max() <= form.step + 1e-9
    raises('saw teeth', facets.refuse_teeth, kept)                            # a real edge stays one
    moved = np.linalg.norm(metal.vertices - rough.vertices, axis=1)
    assert metal.is_watertight and moved.max() < 2 * form.step and (moved > 1e-6).mean() < .05, (moved.max(), moved.mean())


def test_a_toothed_skin_is_refused_with_its_places():
    rough = clay.finish(toothed())[0]
    raises('saw teeth', facets.refuse_teeth, rough)
    facets.refuse_teeth(rough, wanted=[(rough.centroid, 100)])                # all of it meant: nothing to refuse


def test_a_place_names_the_lock_that_makes_it():
    base, a, b = dome(), lock(), lock(line=8 * around(AZ, -.2))
    places = [(8 + .5) * around(0.0, el) for el in (-.2, .45)] + [np.array([0, 0, 30.0])]
    assert locks.which(base, base, [a, b], DOWN, places) == [1, 0, None]


def test_the_crests_are_drawn_over_a_photo_from_any_side():
    from PIL import Image
    base, one = dome(), lock()
    photo = Image.new('RGB', (1000, 1000), 'black')
    drawn = np.asarray(locks.overlay(photo, DOWN, base, base, [one], DOWN))
    y, x = np.nonzero(drawn.sum(-1))
    line = DOWN.project(np.array(one.line))[0]                                 # this lock was drawn in mm
    assert len(x) and np.abs(np.median(y) - np.median(line[:, 1])) < 30 and x.min() < line[:, 0].min() + 20


def test_a_pixel_names_its_share_of_the_forms_axis():
    axis = [(-4, 0, 0), (4, 0, 0), (4, 4, 0)]                                # 8 mm, then 4 mm
    for point, share in (((0, 0, 0), 1 / 3), ((4, 2, 0), 5 / 6), ((-9, 0, 0), 0.0)):
        px = DOWN.project(np.array([point], float))[0][0]
        assert abs(locks.share_at(DOWN, axis, px) - share) < .01, point


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
