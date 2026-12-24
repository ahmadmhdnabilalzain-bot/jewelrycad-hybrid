"""engine/bench/relief.py: strokes with a section, crossings that step over, nested levels, read back from the STL.

    python test_bench_relief.py            # from engine/, no Blender, no network
"""
from __future__ import annotations

import resource
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import numpy as np
import trimesh

import seats
from bench import finish, relief, wires
from bench.patterns import Dome
from bench.relief import Level, Motif, Stroke
from bench.straps import dome
from bench.trace import Finger, Flat, Lifted

BORE, FACE = 17.35, 11.4
_shared: dict = {}


def disc(r, n=120, at=(0, 0)):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([at[0] + r * np.cos(a), at[1] + r * np.sin(a)], 1)


SIGNET = Motif(
    (Level('rim', disc(4.6), 0), Level('trench', disc(3.9), -.6, edge=.25), Level('medallion', disc(2.9), 0, edge=.1)),
    (Stroke('down', [(-.6, 1.9), (-.9, -1.9)], .6, .4, 'chisel', smooth=None),
     Stroke('curl', [(1.3, 1.8), (.7, 0), (1.3, -1.8)], [.4, .7, .4], .4, 'round'),
     Stroke('bar', [(-2.3, -.2), (2.3, .3)], .5, .4, 'flat', over=('down', 'curl'))))


def signet() -> trimesh.Trimesh:
    """A plain ring with a round table, the relief set in it, the finger hole cut last; written and read again."""
    if 'signet' not in _shared:
        band = seats.trimesh_to_manifold(wires.solid(Finger(10), [], wires.RingBand(BORE, 5, 1.6), step=.1))
        table = seats.m3d.Manifold.cylinder(5, 4.8, 4.8, 180).translate((0, 0, FACE - 5))
        ring = relief.laid(seats.manifold_to_trimesh(band + table), Flat(FACE), SIGNET)
        ring = seats.manifold_to_trimesh(seats.trimesh_to_manifold(ring) - wires.finger_hole(BORE))
        _shared['signet'] = written(ring)
    return _shared['signet']


def written(mesh) -> trimesh.Trimesh:
    with tempfile.TemporaryDirectory() as d:
        mesh.export(Path(d) / 'piece.stl')
        return trimesh.load(Path(d) / 'piece.stl')


def found(rows) -> dict:
    return {(r.name, r.what): r.measured for r in rows}


def raises(word, f, *a, **k) -> None:
    try:
        f(*a, **k)
    except ValueError as e:
        assert word in str(e), e
    else:
        raise AssertionError(f'{word!r} was expected')


def test_a_ring_holds_the_depths_that_were_asked():
    rows = relief.depths(signet(), Flat(FACE), SIGNET)
    print(relief.report(rows))
    assert signet().is_watertight and len(seats.trimesh_to_manifold(signet()).decompose()) == 1
    assert all(r.off <= relief.TOLERANCE for r in rows), relief.report(rows)
    assert 'OFF' not in relief.report(rows)


def test_the_sections_are_read_without_the_modules_own_ruler():
    """Heights at places worked out by hand, on the written file."""
    h = lambda *p: relief.skin_height(signet(), Flat(FACE), p)
    rim, trench, medallion = h((4.4, 0), (3.4, 0), (0, 2.6))
    assert np.allclose([rim, trench, medallion], [0, -.6, 0], atol=.01), (rim, trench, medallion)
    x = np.linspace(-.5, .5, 401)
    down = h(*np.stack([-.65 + x, np.full_like(x, 1.2)], 1))                    # the V: straight flanks up to a ridge
    assert abs(down.max() - .4) < .015 and abs(np.interp(.15, x, down) - .2) < .04, down.max()
    assert abs((down > .02).mean() - .6) < .05, 'the V is not 0.6 mm wide at its foot'
    step = h((-.74, -.03))[0] - h((-.82, -.9))[0]
    assert abs(step - relief.OVER_STEP) < .02, f'the bar stands {step:.2f} mm over the stroke it crosses'


def test_strokes_in_one_plane_do_not_step_and_are_named():
    flat = Motif((Level('field', disc(3), 0),), tuple(
        Stroke(n, p, .5, .4, 'flat', smooth=None) for n, p in (('a', [(0, -2), (0, 2)]), ('b', [(-2, 0), (2, 0)]))))
    assert 'cross in one plane' in relief.floors(flat)[0]
    over = Motif(flat.levels, (flat.strokes[0], Stroke('b', [(-2, 0), (2, 0)], .5, .4, 'flat', over=('a',), smooth=None)))
    assert relief.floors(over) == []
    high = [relief.skin_height(relief.plaque(Flat(), m, step=.05), Flat(), [(0, 0)])[0] for m in (flat, over)]
    assert np.allclose(high, [.4, .55], atol=.01), high
    wrong = relief.depths(relief.plaque(Flat(), flat, step=.05), Flat(), over)
    assert any(r.off > .1 for r in wrong if 'step' in r.what), 'a missing step passes the depth check'


def test_no_wall_is_undercut():
    m = relief.plaque(Flat(), SIGNET, step=.05)
    middle = m.triangles_center
    side = (np.abs(m.face_normals[:, 2]) < .5) & (middle[:, 2] > -.58) & (np.hypot(middle[:, 0], middle[:, 1]) < 4.5)
    lean = np.average(m.face_normals[side, 2], weights=m.area_faces[side])
    assert m.face_normals[side, 2].min() > -.02 and lean > .08, (m.face_normals[side, 2].min(), lean)


def test_it_lies_on_every_chart():
    motif = Motif((Level('field', disc(3), 0), Level('pit', disc(2.6), -.35, edge=.1)),
                  (Stroke('a', [(-1.9, 0), (1.9, 0)], .5, .3, 'round'),
                   Stroke('b', [(0, -1.9), (0, 0), (0, 1.9)], [.35, .6, .35], .3, 'chisel', over=('a',))))
    for chart in (Finger(10.4), Flat(1.0), Dome(9, 1.0), Lifted(1.0, dome(6, 1.2))):
        plate = relief.plaque(chart, Motif((Level('plate', disc(3.6), 0),)), below=1.5, step=.05)
        rows = relief.depths(written(relief.laid(plate, chart, motif, below=.9)), chart, motif)
        assert all(r.off <= relief.TOLERANCE for r in rows), f'{chart}\n{relief.report(rows)}'


def test_strokes_and_grooves_go_straight_on_a_band():
    motif = Motif((), (Stroke('raised', [(-1.5, .9), (1.5, .9)], .5, .35, 'round'),
                       Stroke('groove', [(-1.5, -.9), (1.5, -.9)], .5, -.3, 'chisel')))
    band = relief.chart_space.BandChart(8.675)
    u = lambda w, W: np.maximum(np.maximum(np.abs(w) - 2.5, W - 1.7), -W)
    turn = 2 * np.pi * 8.675
    metal = seats.manifold_to_trimesh(relief.chart_space.chart_solid(
        band, lambda U, V, W, sl: u(V, W) + 0 * U, [0, -2.6, -.1], [turn, 2.6, 1.8], .05, periodic=True))
    chart = Finger(8.675 + 1.7)
    rows = relief.depths(written(relief.laid(metal, chart, motif)), chart, motif)
    assert all(r.off <= relief.TOLERANCE for r in rows), relief.report(rows)


def test_a_closed_letter_has_no_seam():
    ring = Motif((Level('field', disc(2.4), 0),), (Stroke('o', np.vstack([disc(1.4, 12), disc(1.4, 12)[:1]]), .5, .4, 'round'),))
    m = relief.plaque(Flat(), ring)
    a = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    h = relief.skin_height(m, Flat(), np.stack([1.4 * np.cos(a), 1.4 * np.sin(a)], 1))
    assert np.ptp(h) < .02 and abs(h.mean() - .4) < .01, (np.ptp(h), h.mean())


def test_only_the_recess_is_blackened():
    region = relief.recess(Flat(FACE), SIGNET, 'trench')
    plain, dark = finish.areas(signet(), [('oxidised', region)])
    skin = dark[0][1]
    up = (skin.face_normals[:, 2] > .99) & (skin.triangles_center[:, 2] < FACE - .55)
    area = skin.area_faces[up].sum()
    floor = np.pi * ((3.9 - .6 * relief.WALL_LEAN) ** 2 - (2.9 + .6 * relief.WALL_LEAN) ** 2)
    assert abs(area - floor) < .12 * floor, f'{area:.1f} of {floor:.1f} mm2 of the trench floor'
    assert skin.bounds[1, 2] < FACE - .1, 'the edges are blackened too'
    assert np.isclose(plain.volume + skin.volume, signet().volume, rtol=1e-4)
    raises('is no recess', relief.recess, Flat(FACE), SIGNET, 'rim')
    raises('things named', relief.recess, Flat(FACE), SIGNET, 'moat')


def test_floors_are_named():
    levels = (Level('field', disc(4), 0),)
    say = lambda *s, more=(): ' '.join(relief.floors(Motif((*levels, *more), s)))
    line = [(-2, 0), (2, 0)]
    assert 'CD-042' in say(Stroke('a', line, .2, .2)) and 'CD-041' in say(Stroke('a', line, .9, .7))
    assert 'CD-040' in say(Stroke('a', line, .9, -.6)) and 'deeper than it is wide' in say(Stroke('a', line, .35, -.45))
    assert 'CD-050' in say(Stroke('a', line, .5, .1))
    assert 'between them' in say(Stroke('a', line, .5, .4), Stroke('b', [(-2, .7), (2, .7)], .5, .4))
    assert 'trench' in say(more=(Level('trench', disc(3), -.6), Level('top', disc(2.6), 0)))
    assert say(Stroke('a', line, .5, .4)) == ''


def test_building_a_relief_says_what_may_not_cast():
    thin = Motif(levels=(Level('field', disc(3), 0),), strokes=(Stroke('hair', [(-2, 0), (2, 0)], .2, .2),))
    with redirect_stdout(StringIO()) as said:
        relief.plaque(Flat(), thin, step=.05)
    assert 'may not cast: hair' in said.getvalue() and 'CD-042' in said.getvalue(), said.getvalue()


def test_a_trench_that_pinches_shut_is_named_not_a_crash():
    waist = ((-4, -2), (-1, -2), (0, -.05), (1, -2), (4, -2), (4, 2), (1, 2), (0, .05), (-1, 2), (-4, 2))
    trench, island = Level('trench', waist, -.8, .1), Level('island', disc(.6, at=(-2.5, 0)), 0)
    field = Level('field', disc(5), 0)
    for levels in ((field, trench), (field, trench, island)):
        found = relief.floors(Motif(levels=levels))
        assert any(f.startswith('trench: 0.00 mm wide on its floor') for f in found), found


def test_a_wrong_order_is_refused():
    field, line = Level('field', disc(4), 0), [(-2, 0), (2, 0)]
    build = lambda levels, *s: relief.plaque(Flat(), Motif(levels, s), step=.05)
    raises('does not cross', build, (field,), Stroke('a', line, .4, .4), Stroke('b', [(-2, 2), (2, 2)], .4, .4, over=('a',)))
    raises('need a wall', build, (field, Level('pit', disc(2), -.2, edge=.3)))
    raises('overlap', build, (field, Level('p', disc(1), -.4), Level('q', disc(1, at=(1, 0)), -.4)))
    raises('crosses the edge', build, (field, Level('pit', disc(1), -.4)), Stroke('a', line, .4, .4))
    raises('runs out', build, (field,), Stroke('a', [(0, 0), (5, 0)], .4, .4, on='field'))
    raises('values of width', build, (field,), Stroke('a', line, [.3, .5, .3], .4))
    raises('off the chart', relief.laid, trimesh.creation.box((12, 12, 4)), Flat(2.2), Motif((field,)))


def refusals(f, *a, **k) -> list[str]:
    """The faults of one refusal, a line each."""
    try:
        f(*a, **k)
    except ValueError as e:
        head, *rest = str(e).split('\n- ')
        assert not rest or head == f'{len(rest)} refusals:', e
        return rest or [head]
    raise AssertionError('a refusal was expected')


def named(found, *words) -> None:
    """Exactly these faults, one for each word, and no other."""
    assert len(found) == len(words) and all(any(w in f for f in found) for w in words), '\n'.join(found)


def test_every_fault_is_named_in_one_refusal():
    motif = Motif(
        (Level('field', disc(5), 0), Level('pit', disc(2), -.2, edge=.3),
         Level('p', disc(1, at=(3.2, 0)), -.4), Level('q', disc(.7, at=(3.9, 0)), -.4)),
        (Stroke('a', [(-1, 0), (1, 0)], [.3, .5, .3], .4),
         Stroke('b', [(-3, .5), (-1, .5)], .4, .4),
         Stroke('c', [(0, -3), (0, -7)], .4, .4, on='field'),
         Stroke('d', [(-1, -1), (1, -1)], .4, .4, 'star'),
         Stroke('e', [(-1, 3), (1, 3)], .4, -.3, over=('a',)),
         Stroke('f', [(-1, 3.8), (1, 3.8)], .4, .4, over=('a', 'gone')),
         Stroke('g', [(-1, -3.5), (1, -3.5)], .4, .4, on='moat')))
    named(refusals(relief.plaque, Finger(3), motif, step=.05),
          'level pit: edge 0.3', 'levels p and q overlap', 'stroke a: 3 values of width for 2 points',
          "stroke b crosses the edge of ['pit']", 'stroke c runs out of the field field', "stroke d: section 'star'",
          'stroke e: a groove climbs over nothing', "0 things named 'gone'", "0 things named 'moat'",
          'at most half the way round the finger')


def test_the_metal_the_depth_and_the_dishes_are_refused_together():
    motif = Motif((Level('field', disc(3), 0), Level('pit', disc(2), -.6)), (Stroke('a', [(0, 0), (5, 0)], .4, .4, on='pit'),))
    block = trimesh.creation.box((12, 12, 4))
    named(refusals(relief.laid, block, Flat(2.2), motif, below=.5),
          'stroke a runs out', 'leaves no floor under it', 'off the chart')
    named(refusals(relief.plaque, Flat(), Motif((), (Stroke('a', [(0, 0), (1, 0)], .4, .4, 'star'),))),
          'strokes alone', "section 'star'")
    named(refusals(relief.dished, block, Flat(2), (relief.Dish(n, (0, 0), (.2, .2), .5) for n in ('one', 'two'))),
          'dish one', 'dish two')


def test_an_earlier_fault_is_not_reported_twice():
    line = (Stroke('a', [(-1, 0), (1, 0)], .4, .4),)
    bowtie = [(-4, -4), (4, 4), (4, -4), (-4, 4)]
    named(refusals(relief.plaque, Flat(), Motif((Level('field', bowtie, 0), Level('pit', disc(2), -.4)), line)),
          'level field: its outline crosses itself')
    field = Level('field', disc(4), 0)
    named(refusals(relief.plaque, Flat(), Motif((field, Level('trench', disc(2), -.6),
                                                 Level('top', disc(1, at=(1.8, 0)), 0)))), 'trench and top overlap')
    crossing = (Stroke('a', [(0, -2), (0, 2)], -1, .4), Stroke('b', [(-2, 0), (2, 0)], .4, .4, over=('a',)))
    named(refusals(relief.plaque, Flat(), Motif((field,), crossing)), 'stroke a: widths over 0')
    out = Stroke('a', [(0, 0), (6, 0)], .4, .4)
    named(refusals(relief.plaque, Flat(), Motif((field,), (out,))), 'runs out of the field')


def test_a_sunk_level_deeper_than_the_metal_is_not_grown_out_of_the_back():
    def plate(t):
        m = trimesh.creation.box([12, 10, t])
        m.apply_translation([0, 0, -t / 2])
        return m
    box = lambda w, h: [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    motif = Motif(levels=(Level('field', box(8, 6), 0.0), Level('panel', box(6, 4), -0.5)))
    try:
        relief.laid(plate(0.6), Flat(0.0), motif)
    except ValueError as e:
        assert 'under the field' in str(e) and 'below' in str(e), e
    else:
        raise AssertionError('a patch was grown on the back of a thin plate')
    assert relief.laid(plate(2.0), Flat(0.0), motif).bounds[0][2] == -2.0
    assert relief.laid(plate(0.9), Flat(0.0), motif, below=0.9).bounds[0][2] > -0.91     # said by the builder: trusted


def test_a_shadow_gives_the_depth():
    assert np.isclose(relief.depth_from_shadow(1.0, 45), 1.0) and np.isclose(relief.depth_from_shadow(2.24, 15), .6, atol=.01)


def test_a_dish_is_deepest_in_the_middle_and_has_its_size():
    plate = trimesh.creation.box((10, 10, 4))
    cut = written(relief.dished(plate, Flat(2), [relief.Dish('sun', (1.0, -0.5), (1.6, 1.1), 0.7)]))
    at = [(1.0, -0.5), (1.8, -0.5), (2.5, -0.5), (2.7, -0.5), (1.0, 0.5), (1.0, 0.7)]
    h = relief.skin_height(cut, Flat(2), at)
    assert cut.is_watertight and len(cut.split()) == 1
    assert np.isclose(h[0], -0.7, atol=0.01), h                  # the asked depth, in the middle
    assert h[0] < h[1] < h[2] < 0, h                             # dished, not a flat floor
    assert np.isclose(h[3], 0, atol=0.005) and np.isclose(h[5], 0, atol=0.005), h     # outside the oval: the face
    assert h[4] < -0.05, h
    raises('deeper than it is wide', relief.dished, plate, Flat(2), [relief.Dish('pit', (0, 0), (0.2, 0.2), 0.5)])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
    print(f'{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB peak')
