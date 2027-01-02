"""Crest-led locks (bench.locks) on a dome, where every height is known.

    PYTHONPATH=. python bench/test_locks.py
"""
from __future__ import annotations

import time
from dataclasses import replace

import numpy as np
import trimesh

from bench import checklist, clay, facets, locks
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


def toothed():
    base = locks.ground(dome(), 2.0)
    pair = [lock(line=8 * around(AZ, .45 - d / 8), back=1.4, lead=.9, high=h, root=.3, crisp=.07)
            for d, h in ((0, 1.2), (1.6, 1.0))]
    return locks.on(base, locks.lay(base, base, base.field, pair, DOWN), even=.5)


RIM = [(8 * np.array([np.cos(a), np.sin(a), 0]), 1.0) for a in np.linspace(0, 2 * np.pi, 64)]   # where the dome is cut off
RIM += [(np.array([60 ** .5 * np.cos(a), -2, 60 ** .5 * np.sin(a)]), 1.0) for a in np.linspace(0, np.pi, 48)]
RIM += [(np.array([x, -2, 0]), 1.0) for x in np.linspace(-7, 7, 29)]        # the two cut faces meet in a straight edge


def test_the_hand_over_mends_the_valleys_and_moves_nothing_else():
    form = toothed()
    rough = clay.finish(form)[0]
    metal, report = locks.finish(form, wanted=RIM)
    assert facets.teeth(rough, wanted=RIM)['count'] > 20 and facets.teeth(metal, wanted=RIM)['count'] == 0 == report['teeth']
    cube = trimesh.creation.box((4, 4, 4)).subdivide_to_size(.2)
    kept = facets.mend(cube, form.step)
    assert np.linalg.norm(kept.vertices - cube.vertices, axis=1).max() <= form.step + 1e-9
    raises('saw teeth', facets.refuse_teeth, kept)                            # a real edge stays one
    mended = facets.mend(rough, form.step, RIM)
    moved = np.linalg.norm(mended.vertices - rough.vertices, axis=1)
    kinks = [facets.teeth(m, over=35, wanted=RIM)['count'] for m in (rough, mended)]
    assert kinks[1] < kinks[0] / 5, ('the zigzags that the eye sees under 60 degrees go too', kinks)
    assert metal.is_watertight and mended.is_watertight and moved.max() < 2 * form.step and (moved > 1e-6).mean() < .05, (moved.max(), moved.mean())


def test_a_toothed_skin_is_refused_with_its_places():
    rough = clay.finish(toothed())[0]
    raises('saw teeth', facets.refuse_teeth, rough)
    facets.refuse_teeth(rough, wanted=[(rough.centroid, 100)])                # all of it meant: nothing to refuse


def test_punching_mats_the_whole_field_of_a_crown_on_both_halves():
    base = clay._from_mesh(trimesh.creation.icosphere(subdivisions=5, radius=4.0), .07, np.array([[-4.6] * 3, [4.6] * 3]))
    crown = lock(line=4 * around(np.linspace(-.7, .7, 30), .7), back=1.0, lead=.9, high=.6, hollow=0, under=0)
    own = locks.on(base, locks.lay(base, base, np.full(base.field.shape, 10.0, np.float32), [crown], DOWN, mirrored=True))
    form = locks.on(base, locks.lay(base, base, base.field, [crown], DOWN, mirrored=True))
    mesh = clay.punch(form, own, rim=.2).mesh()
    pitted = form.distance(mesh.triangles_center) < -.008
    at, area = mesh.triangles_center[pitted], mesh.area_faces[pitted]
    left, right = (area[side].sum() for side in (at[:, 2] > 0, at[:, 2] < 0))
    assert left > 1 and abs(left - right) < .1 * max(left, right), (left, right)
    for side in (at[:, 2] > 0, at[:, 2] < 0):                                 # no bare strip from end to end
        along = np.histogram(np.arctan2(at[side, 0], np.abs(at[side, 2])), 6, (-.55, .55))[0]
        assert (along > 0).all(), along


def test_the_hand_over_of_a_coarse_form_wobbles_less_than_its_own_grid():
    form, line = bars(.08)
    way = clay._unit(np.array([1.0, .37, .21]))
    ends = [(end * 3.5 * way, 1.7) for end in (-1, 1)]                        # where the bars are cut off
    before, after = (np.median(facets.wobble(m, line, reach=.4)) for m in (clay.finish(form)[0], locks.finish(form, ends)[0]))
    assert after < .75 * before, (before, after)


def test_the_hand_over_evens_the_triangles_without_moving_the_form():
    from trimesh.proximity import closest_point
    form, _ = bars(.04)                                                      # fine enough to be handed over as it is
    way = clay._unit(np.array([1.0, .37, .21]))
    ends = [(end * 3.5 * way, 1.7) for end in (-1, 1)]
    rough, metal = clay.finish(form, rounds=0)[0], locks.finish(form, ends)[0]   # rough: the grid's own triangles

    def turned(m):                                                    # the smooth skin: a face on a crease leans by right
        crisp = m.face_adjacency_edges[m.face_adjacency_angles > np.radians(facets.MEND_DEG)]
        smooth = ~np.isin(m.faces, crisp).any(1)
        cos = (m.face_normals * form.normal(m.triangles_center)).sum(1)[smooth]
        return np.percentile(np.degrees(np.arccos(np.clip(cos, -1, 1))), 95)

    assert turned(metal) < .9 * turned(rough), (turned(rough), turned(metal))  # a mirror shows each face's lean
    assert metal.is_watertight and np.abs(form.distance(facets.even(rough, form).vertices)).max() < .01, 'points stay on the form'
    shift = closest_point(rough, metal.vertices[::7])[1].max()
    assert shift < .05, f'no line on the piece may move: {shift}'


def test_a_sculpted_piece_that_skipped_the_hand_over_is_refused_by_sign_off():
    import tempfile
    base = dome()
    form = locks.on(base, locks.lay(base, base, base.field, [lock()], DOWN), even=1.0)
    order = checklist.Order('pendant', design='head')
    for finished, skin in ((False, lambda: clay.finish(form)[0]), (True, lambda: locks.finish(form, wanted=RIM)[0])):
        metal = skin()
        with tempfile.TemporaryDirectory() as out:
            said = [f for f in checklist.sign_off(metal, [], order, out)['failing'] if 'locks.finish' in f]
        assert bool(said) != finished, (finished, said)


def bars(step: float, wave: float = 0.0):
    """Two round bars side by side, their valley along a line tilted to the grid; wave: mm the valley swings, 0.6 mm long."""
    way, side = clay._unit(np.array([1.0, .37, .21])), clay._unit(np.array([-.37, 1.0, 0]))
    up = np.cross(way, side)
    lo, n = np.array([-4.5, -3.0, -2.5]), np.ceil(np.array([9.0, 6.0, 4.5]) / step).astype(int)
    g = np.stack(np.meshgrid(*(lo[k] + step * np.arange(n[k]) for k in range(3)), indexing='ij'), -1)
    s, u, h = g @ way, g @ side, g @ up
    u = u + wave * np.sin(2 * np.pi * s / .6)
    bar = lambda at: np.hypot(u - at, h) - .9
    field = np.maximum(np.minimum(bar(-.7), bar(.7)), np.abs(s) - 3.5)
    return clay.Clay(field.astype(np.float32), lo, step), np.array([-3 * way + .55 * up, 3 * way + .55 * up])


def test_the_wobble_of_an_edge_is_measured_along_it():
    straight, waved = (facets.wobble(form.mesh(), line, reach=.4) for form, line in (bars(.03, w) for w in (0.0, .03)))
    assert np.median(np.abs(straight)) < .004 < .012 < np.median(np.abs(waved)), (np.median(np.abs(straight)), np.median(np.abs(waved)))
    assert .02 < np.percentile(np.abs(waved), 95) < .04


# In use: the sculptor finds what to mend at a tooth by it. Do not remove it as unused.
def test_a_place_names_the_lock_that_makes_it():
    base, a, b = dome(), lock(), lock(line=8 * around(AZ, -.2))
    places = [(8 + .5) * around(0.0, el) for el in (-.2, .45)] + [np.array([0, 0, 30.0])]
    assert locks.which(base, base, [a, b], DOWN, places) == [1, 0, None]


def test_the_photos_lines_are_compared_with_the_builds_own_in_mm():
    from PIL import Image
    base, a, b = dome(), lock(), lock(line=8 * around(AZ, -.1))
    px_ = lambda line: DOWN.project(np.asarray(line, float))[0]
    crest = px_(np.array(a.line) * (8 + a.high) / 8)
    arc = [(400 + 400 * np.cos(t), 700 - 400 * np.sin(t)) for t in np.linspace(1.2, 1.9, 9)]      # the ball's own rim
    traced = {'fold': crest, 'fold, 1 mm off': crest - [0, 50], 'outline top': arc}
    said, drawn = locks.compare(Image.new('RGB', (800, 900)), DOWN, traced, base, base, [a, b], DOWN, form=base)
    off = {k: v['median_mm'] for k, v in said['traced'].items()}
    assert off['fold'] < .1 and abs(off['fold, 1 mm off'] - 1) < .1 and off['outline top'] < .15, off
    assert said['traced']['fold']['lock'] == 0 and said['untraced_locks'] == [1], 'a strand the photo does not have'
    assert drawn.size == (800, 900)


def test_without_locks_the_compare_reads_crests_and_valleys_off_the_form():
    from PIL import Image
    base, a = dome(), lock()
    form = laid(base, a)
    crest = DOWN.project(np.array(a.line) * (8 + a.high) / 8)[0][4:-8]
    traced = {'fold': crest, 'fold, 1 mm off': crest - [0, 50], 'valley on the crest': crest}
    said, _ = locks.compare(Image.new('RGB', (800, 900)), DOWN, traced, None, None, [], None, form=form)
    off = {k: v['median_mm'] for k, v in said['traced'].items()}
    assert off['fold'] < .15 and abs(off['fold, 1 mm off'] - 1) < .2, off
    assert off['valley on the crest'] > .4, 'a crest is no valley'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
