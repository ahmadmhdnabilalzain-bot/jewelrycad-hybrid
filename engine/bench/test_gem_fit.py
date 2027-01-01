"""Run from engine/: PYTHONPATH=. uv run --no-sync python bench/test_gem_fit.py"""
import pickle
import tempfile
from dataclasses import replace
from types import SimpleNamespace

import manifold3d as m3d
import numpy as np
import trimesh

import export
import seats
from bench import checklist, gem_fit, pave
from cad import heads

SIZES = (0.9, 1.5, 3.0)


def _head(fn, d):
    part = fn('round', d, d, karat=18)
    solid = lambda s: s if isinstance(s, m3d.Manifold) else seats.cq_to_manifold(s)
    metal = solid(part.shape)
    for cut in part.cutters:
        metal -= solid(getattr(cut, 'solid', cut))
    return metal, part.stones[0]


def _pave(d, at=(0.0, 0.0)):
    """One pave seat in a plate, cut by bench.pave's own cutter, the stone as bench.pave places it."""
    plate = m3d.Manifold.cube((d * 3, d * 3, d), True).translate((*at, -d / 2 + .02))
    laid = SimpleNamespace(d=[d], frames=[seats.frame_at((*at, .02), (0, 0, 1))])
    stone = export.Stone('round', (d,), (*at, 0.0), (0, 0, 1), 'pave')
    return plate - pave._cutters(laid, [d])[0], stone


def _built(d):
    return {'bezel': _head(heads.bezel_head, d), 'claw': _head(heads.claw_head, d), 'pave': _pave(d)}


def _shrunk(stone, by):
    from cad import quality
    s = quality._export_stone(stone)
    return export.Stone('round', (s.size_mm[0] * by,), tuple(s.position), tuple(s.direction), s.setting)


def test_a_seat_is_recorded_once_however_often_the_solid_is_rebuilt():
    metal, _ = _pave(1.5)
    half = m3d.Manifold.cube((50, 50, 50), True).translate((25, 0, 0))
    for _ in range(3):                                   # weld through a trimesh, work on two parts, put them together
        metal = seats.trimesh_to_manifold(seats.manifold_to_trimesh(metal))
        metal = (metal ^ half) + (metal - half)
    assert len(seats.read_seats(metal)) == 1, len(seats.read_seats(metal))


def test_the_librarys_own_seats_pass():
    for d in SIZES:
        for kind, (metal, stone) in _built(d).items():
            assert gem_fit.problems(metal, [stone]) == [], (d, kind, gem_fit.problems(metal, [stone]))


def test_a_gem_3_percent_small_in_its_seat_is_refused_for_every_setting():
    for d in SIZES:
        for kind, (metal, stone) in _built(d).items():
            got = gem_fit.problems(metal, [_shrunk(stone, .97)])
            assert len(got) == 1 and 'too small for its seat' in got[0], (d, kind, got)


def _flat(outline='pear', L=4.7, W=2.8, turn=25.0, deep=.42):
    """A plate with the seat of one flat-backed stone, and the stone lying in it."""
    pose = seats.frame_at((.3, -.2, -deep), (0, 0, 1), (np.cos(np.radians(turn)), np.sin(np.radians(turn)), 0))
    plate = m3d.Manifold.cube((12, 12, 2), True).translate((0, 0, -1))
    metal = seats.manifold_to_trimesh(plate - seats.place(seats.flat_seat_cutter(outline, L, W, 4), pose))
    return metal, export.Stone('cabochon', (L, W), tuple(pose[:3, 3]), (0, 0, 1), 'bezel', tuple(pose[:3, 0]),
                               extra={'outline': outline, 'dome_mm': .7, 'table': .85})


def test_a_flat_backed_stone_of_any_outline_is_read_off_its_own_seat():
    for outline in seats.FLAT_OUTLINES:
        size = (3.0, 3.0) if outline in ('round', 'princess') else (3.4, 2.4)
        metal, stone = _flat(outline, *size)
        assert gem_fit.check(metal, [stone]) == ([], []), (outline, gem_fit.check(metal, [stone]))


def test_a_flat_backed_stone_of_another_size_height_place_or_outline_is_refused():
    metal, stone = _flat()
    x, y, z = stone.position
    planted = {'another size': replace(stone, size_mm=(4.5, 2.7)), 'above': replace(stone, position=(x, y, z + .1)),
               'beside': replace(stone, position=(x + .3, y, z)), 'tilted': replace(stone, direction=(0, .1, 1))}
    for said, wrong in planted.items():
        got = gem_fit.problems(metal, [wrong])
        assert len(got) == 1 and said in got[0], (said, got)
    other = replace(stone, extra=stone.extra | {'outline': 'marquise'})
    assert gem_fit.check(metal, [other])[1], 'a marquise is not read off a pear seat'


HAND_CUT = ((-2.0, -.6), (-1.2, -1.1), (.9, -1.0), (1.8, -.5), (2.1, .3), (1.2, 1.1), (-.7, 1.2), (-1.8, .5))


def test_a_stone_of_its_own_outline_is_held_to_that_outline():
    """An old stone cut by hand has no named cut: its points are the cut, for the seat, the reading and the plain data."""
    metal, stone = _flat(HAND_CUT, 4.1, 2.3)
    assert gem_fit.check(metal, [stone]) == ([], []), gem_fit.check(metal, [stone])
    back = replace(stone, extra=stone.extra | {'outline': [list(p) for p in HAND_CUT]})        # as a file gives it back
    assert gem_fit.check(metal, [back]) == ([], [])
    (spec, pose), = seats.read_seats(seats.trimesh_to_manifold(metal), None)
    row = [spec[0], [list(p) for p in spec[1]], *spec[2:], pose.tolist()]
    assert seats.seats_from_data([row])[0][0] == spec
    other = replace(stone, extra=stone.extra | {'outline': 'oval'})
    assert gem_fit.check(metal, [other])[1], 'an oval is not read off a hand-cut seat'
    for wrong in ([[0, 0], [1, 1]], [[0, 0], [1, 'x'], [1, 1]], [[0, 0], [1, 99], [1, 1]], [[0, 0], [1, float('nan')], [1, 1]]):
        try:
            seats.seats_from_data([[spec[0], wrong, *spec[2:], pose.tolist()]])
        except ValueError:
            continue
        raise AssertionError(f'{wrong} went through')


def _from_behind(grow=0.0, back=0.0, lean=0.0, front=True, half=False):
    """A plate with a round channel from its back, closed in front by gold in the dome's own shape, and the stone in it: cut
    for a stone `grow` mm wider, the stone `back` mm short of the gold in front, leaning `lean` degrees."""
    stone = export.Stone('cabochon', (6.0, 6.0), (0., 0., 0.), (0., 0., 1.), 'bezel', (1., 0., 0.),
                         extra={'dome_mm': 2.4, 'from_behind': True})
    wide = (6.0 + grow) / 6.0 + .08 / 6.0
    body = seats.trimesh_to_manifold(export.gem_mesh(replace(stone, size_mm=(6.0 + grow, 6.0 + grow)), 720)).scale((1 + .005, 1 + .005, 1)).translate((0, 0, .01))
    way = m3d.Manifold.cylinder(3 + .25, 3 * wide, 3 * wide, 360).translate((0, 0, -3))
    plate = m3d.Manifold.cylinder(4.0, 5, 5, 200).translate((0, 0, -3)) - body - way
    if not front:
        plate -= m3d.Manifold.cylinder(9, 3 * wide, 3 * wide, 360, True)
    if half:
        plate -= m3d.Manifold.cube((9, 9, 9)).translate((0, -4.5, -4.5))
    a = np.radians(lean)
    return seats.manifold_to_trimesh(plate), replace(stone, position=(0., 0., -back), direction=(0., float(np.sin(a)), float(np.cos(a))))


def test_a_stone_put_in_from_behind_is_read_against_the_gold_in_front_of_it():
    metal, stone = _from_behind()
    assert gem_fit.check(metal, [stone]) == ([], []), gem_fit.check(metal, [stone])
    for wrong, said in ((dict(grow=.1), 'too small'), (dict(back=.12), 'below the gold'), (dict(lean=4.0, back=.25), 'tilted')):
        faults, still = gem_fit.check(*(lambda m, s: (m, [s]))(*_from_behind(**wrong)))
        assert any(said in f for f in faults) and not still, (wrong, faults, still)


def test_a_stone_from_behind_with_no_gold_all_round_in_front_stays_open():
    for wrong in (dict(front=False), dict(half=True)):
        metal, stone = _from_behind(**wrong)
        assert gem_fit.check(metal, [stone])[1], wrong
    metal, stone = _from_behind()                      # nobody says it goes in from behind: nothing is read for it
    assert gem_fit.check(metal, [replace(stone, extra={'dome_mm': 2.4})])[1]


def test_a_flat_seat_record_that_was_never_cut_says_nothing():
    metal, stone = _flat()
    solid = seats.manifold_to_trimesh(m3d.Manifold.cube((12, 12, 2), True).translate((0, 0, -1)))
    solid.metadata['seats'] = metal.metadata['seats']
    assert gem_fit.check(solid, [stone])[1]


def test_neighbouring_seats_are_each_read_and_only_the_small_gem_is_named():
    (a, one), (b, two) = _pave(1.5), _pave(1.5, at=(6.0, 0.0))
    got = gem_fit.problems(a + b, [one, _shrunk(two, .92)])
    assert len(got) == 1 and got[0].startswith('stone 1 '), got


def test_claw_tips_biting_the_girdle_are_not_read_as_a_seat_and_the_stone_is_said_to_be_unchecked():
    d = 1.6                                     # rg193 and ring008: the girdle well over the seat, only claws beside it
    bite = [m3d.Manifold.cylinder(1, .25, .25, 48, True).translate((.72 * np.cos(a), .72 * np.sin(a), 0))
            for a in (np.pi / 4 + np.arange(4) * np.pi / 2)]
    metal = m3d.Manifold.batch_boolean(bite, m3d.OpType.Add)
    stone = export.Stone('round', (d,), (0, 0, 0), (0, 0, 1), 'seat')
    assert gem_fit.problems(metal, [stone]) == [] and gem_fit.unchecked(metal, [stone]) == 1


def _cup(d, hole, deg):
    """Open claws over a cup: the library's seat cone, the gem's girdle well above the cup's rim (rg193, ring008)."""
    plane = -(seats.girdle_height(d, 'seat') + seats.GEM['girdle'] * d / 2)
    cut = seats.cq_to_manifold(seats.round_seat_cutter(d, d, hole, cone_half_angle_deg=deg), *seats.MELEE_TESS)
    cup = m3d.Manifold.cylinder(.6 * d, .65 * d, .65 * d, 96).translate((0, 0, -.6 * d))
    claws = [m3d.Manifold.cylinder(d, .15 * d, .15 * d, 48, True).translate((.59 * d * np.cos(a), .59 * d * np.sin(a), 0))
             for a in (np.pi / 4 + np.arange(4) * np.pi / 2)]
    metal = cup.translate((0, 0, plane)) - cut.translate((0, 0, plane))
    return metal + m3d.Manifold.batch_boolean(claws, m3d.OpType.Add), export.Stone('round', (d,), (0, 0, 0), (0, 0, 1), 'prong')


def test_a_gem_in_open_claws_is_held_against_the_cone_of_its_cup():
    for d, hole, deg in ((1.6, .45, 47), (.9, .69, 47), (3.0, .45, 50)):
        metal, stone = _cup(d, hole, deg)
        assert gem_fit.problems(metal, [stone]) == [] and gem_fit.unchecked(metal, [stone]) == 0, (d, gem_fit.problems(metal, [stone]))
        for by in (.97, .92):
            got = gem_fit.problems(metal, [_shrunk(stone, by)])
            assert len(got) == 1 and 'too small for its seat' in got[0], (d, by, got)


def _notched(d):
    """Four thin claws, each notched to the stone's girdle: too little metal at any one radius to make a wall."""
    notch = m3d.Manifold.cylinder(2, d / 2 + .03, d / 2 + .03, 128, True)    # the library's clearance
    claws = [m3d.Manifold.cylinder(1, .08 * d, .08 * d, 48, True).translate((.54 * d * np.cos(a), .54 * d * np.sin(a), 0))
             for a in (np.pi / 4 + np.arange(4) * np.pi / 2)]
    return m3d.Manifold.batch_boolean(claws, m3d.OpType.Add) - notch, export.Stone('round', (d,), (0, 0, 0), (0, 0, 1), 'prong')


def test_a_small_gem_pushed_against_one_claw_is_still_refused():
    for d in SIZES[1:]:
        for name, (metal, stone) in (('library', _built(d)['claw']), ('thin', _notched(d))):
            assert gem_fit.problems(metal, [stone]) == [], (d, name, gem_fit.problems(metal, [stone]))
            small = _shrunk(stone, .97)
            for a in [None, *np.arange(8) * np.pi / 4]:
                at = np.array(small.position, float)
                if a is not None:
                    x, y, _ = export._frame(small)
                    at += .015 * d * (np.cos(a) * np.asarray(x) + np.sin(a) * np.asarray(y))
                moved = export.Stone('round', small.size_mm, tuple(at), tuple(small.direction), small.setting)
                assert gem_fit.problems(metal, [moved]), (d, name, a)


def test_a_gem_no_seat_can_be_read_for_holds_the_sign_off():
    d = 1.6                                     # claw tips biting the girdle, nothing under it
    bite = [m3d.Manifold.cylinder(1, .25, .25, 48, True).translate((.72 * np.cos(a), .72 * np.sin(a), 0))
            for a in (np.pi / 4 + np.arange(4) * np.pi / 2)]
    metal = seats.manifold_to_trimesh(m3d.Manifold.batch_boolean(bite, m3d.OpType.Add))
    stone = export.Stone('round', (d,), (0, 0, 0), (0, 0, 1), 'prong')
    with tempfile.TemporaryDirectory() as out:
        report = checklist.sign_off(metal, [stone], checklist.Order('brooch'), out)
    assert any('size, height and tilt not read' in line for line in report['failing']), report['failing']
    assert not report['castable']


def _moved(stone, up=0.0, tilt=0.0):
    x, _, n = (np.asarray(v, float) for v in export._frame(stone))
    t = np.radians(tilt)
    return export.Stone(stone.shape, stone.size_mm, tuple(np.asarray(stone.position, float) + up * n),
                        tuple(n * np.cos(t) + x * np.sin(t)), stone.setting, tuple(x))


def test_a_gem_drawn_5_degrees_off_its_seats_axis_is_refused():
    for d in SIZES[1:]:
        built = {k: (m, _shrunk(s, 1.0)) for k, (m, s) in _built(d).items() if k != 'claw'}
        built['cup'] = _cup(d, .45, 47)
        for kind, (metal, stone) in built.items():
            got = gem_fit.problems(metal, [_moved(stone, tilt=5)])
            assert any('tilted' in line for line in got), (d, kind, got)


def test_one_gem_of_a_group_01_mm_high_or_deep_is_named():
    seats_at = [_pave(1.5, (x, 0.0)) for x in (0.0, 5.0, 10.0)]
    metal = m3d.Manifold.batch_boolean([m for m, _ in seats_at], m3d.OpType.Add)
    stones = [s for _, s in seats_at]
    assert gem_fit.problems(metal, stones) == []
    for up in (.1, -.1):
        got = gem_fit.problems(metal, [stones[0], _moved(stones[1], up=up), stones[2]])
        assert any(line.startswith('stone 1 ') and 'higher or lower' in line for line in got), (up, got)
        assert not any(line.startswith(('stone 0 ', 'stone 2 ')) for line in got), (up, got)


def test_a_second_wall_beside_one_seat_at_one_depth_is_no_height_fault():
    """A hinge root 0.2 mm off the stone stands a little inside the basket wall at one depth: a ring of two walls is
    not the seat, and the end link of a tennis bracelet (one root fewer) read 0.008 mm off the others."""
    seats_at = [_pave(4.0, (x, 0.0)) for x in (0.0, 13.0, 26.0)]
    plain = m3d.Manifold.batch_boolean([m for m, _ in seats_at], m3d.OpType.Add)
    stones = [s for _, s in seats_at]
    cutter = pave._cutters(SimpleNamespace(d=[4.0], frames=[seats.frame_at((13.0, 0.0, .02), (0, 0, 1))]), [4.0])[0]
    lip = cutter - cutter.translate((-13.0, 0, 0)).scale((.98, .98, 1.0)).translate((13.0, 0, 0))
    lip ^= m3d.Manifold.cube((3.2, 8.0, .05)).translate((10.0, -4.0, -.66))     # one side of stone 1, one depth
    assert lip.volume() > 0
    metal = plain + lip
    assert gem_fit.problems(metal, stones) == [], gem_fit.problems(metal, stones)
    for up in (.1, -.1):
        got = gem_fit.problems(metal, [stones[0], _moved(stones[1], up=up), stones[2]])
        assert any(line.startswith('stone 1 ') and 'higher or lower' in line for line in got), (up, got)


def _by_hand(d, at=(0.0, 0.0)):
    """A seat no library cutter made: a plain wall round the girdle, so no seat record."""
    ring = m3d.Manifold.cylinder(1, d, d, 96, True) - m3d.Manifold.cylinder(2, d / 2 + .02, d / 2 + .02, 96, True)
    return ring.translate((*at, 0)), export.Stone('round', (d,), (*at, 0.0), (0, 0, 1), 'bezel')


def test_a_gem_whose_height_cannot_be_read_is_a_named_open_line():
    pair = [_by_hand(1.5, (x, 7.0)) for x in (0.0, 5.0)]
    for metal, stones, named in ((pair[0][0], [pair[0][1]], 'stone 0'),
                                 (m3d.Manifold.batch_boolean([m for m, _ in pair], m3d.OpType.Add), [s for _, s in pair], 'stones 0, 1')):
        found, still_open = gem_fit.check(metal, stones)
        assert found == [] and len(still_open) == 1, (found, still_open)
        assert still_open[0].startswith(f'open: {named} (round 1.50 mm): height not read'), still_open
        assert 'section picture' in still_open[0] and '1000 px' in still_open[0]


def test_a_stone_whose_ring_is_not_one_wall_is_still_spoken_for():
    """The row comparison reads one-wall rings only. A stone it cannot read is refused by its own seat record, and
    where the mesh carries none it is a named open line, never silence."""
    pairs = [_pave(1.5, (5.0 * i, 0.0)) for i in range(3)]
    metal = m3d.Manifold.batch_boolean([m for m, _ in pairs], m3d.OpType.Add)
    st = [s for _, s in pairs]
    askew = [st[0], _moved(st[1], up=.1, tilt=16), st[2]]  # no depth of its seat reads as one wall
    assert not any(r and r[3] for r in gem_fit._rings(metal, askew)[1])
    found, _ = gem_fit.check(metal, askew)
    assert any(f.startswith('stone 1') and 'above where its seat was cut for' in f for f in found), found
    for stones, named in ((askew, 'stone 1 (round 1.50 mm): size, height and tilt'),
                          (st[:2], 'stones 0, 1 (round 1.50 mm): height')):  # two: no middle to compare with
        found, still_open = gem_fit.check(metal.as_original(), stones)  # as_original: the seat record is gone
        assert any(named in line and 'not read' in line for line in still_open), (found, still_open)


def test_a_lone_stone_of_any_cut_is_read_against_its_own_seat_record():
    for shape, L, W in (('round', 1.5, 1.5), ('round', 6.5, 6.5), ('oval', 6.0, 4.0), ('pear', 6.0, 4.0)):
        part = heads.bezel_head(shape, L, W, karat=18)
        metal, stone = _head(heads.bezel_head, W) if shape == 'round' else (None, None)
        if metal is None:
            metal = part.shape if isinstance(part.shape, m3d.Manifold) else seats.cq_to_manifold(part.shape)
            for cut in part.cutters:
                metal -= getattr(cut, 'solid', cut)
            stone = part.stones[0]
        stone = _as_export(stone)
        metal = seats.manifold_to_trimesh(metal)                     # what a build hands to the sign-off
        assert gem_fit.check(metal, [stone]) == ([], []), (shape, W, gem_fit.check(metal, [stone]))
        for planted in (_moved(stone, up=.1), _moved(stone, up=-.1), _moved(stone, tilt=5),
                        export.Stone(shape, tuple(v * .97 for v in stone.size_mm), stone.position, stone.direction,
                                     stone.setting, stone.x_axis)):
            found, still_open = gem_fit.check(metal, [planted])
            assert found and still_open == [], (shape, W, planted, found, still_open)


def test_a_group_moved_as_a_whole_is_caught_by_the_record():
    seats_at = [_pave(1.5, (x, 3.0)) for x in (0.0, 5.0, 10.0)]
    metal = m3d.Manifold.batch_boolean([m for m, _ in seats_at], m3d.OpType.Add)
    stones = [s for _, s in seats_at]
    assert gem_fit.check(metal, stones) == ([], [])
    found, _ = gem_fit.check(metal, [_moved(s, up=.1) for s in stones])
    assert sum('seat was cut for' in line for line in found) == 3, found


def test_a_seat_the_metal_no_longer_shows_is_an_open_line():
    metal, stone = _head(heads.bezel_head, 2.0)
    filled = metal + m3d.Manifold.cylinder(1.6, 1.2, 1.2, 96, True)     # a later tool poured metal into the seat
    found, still_open = gem_fit.check(seats.manifold_to_trimesh(filled), [_as_export(stone)])
    assert any('height' in line for line in still_open), (found, still_open)


def test_claws_opened_for_casting_keep_the_record_of_the_closed_mesh():
    metal, stone = _head(heads.bezel_head, 2.0)
    closed = seats.manifold_to_trimesh(metal)
    cast = closed.copy()
    cast.metadata.clear()                                             # claws.open_claws rebuilds the mesh
    assert gem_fit.check(cast, [_as_export(stone)])[1], 'without the record the height is open'
    assert gem_fit.check(cast, [_as_export(stone)], closed) == ([], [])


def _claw_cast(d=5.5):
    """(as worn, as cast, stone): a square stone in the library's claw seat, a claw over each corner. As cast each claw is
    thicker inwards, with a foot that fills the seat down to 0.4 mm under the girdle: the setter cuts it."""
    box = lambda x, y, z: m3d.Manifold.cube((x[1] - x[0], y[1] - y[0], z[1] - z[0])).translate((x[0], y[0], z[0]))
    r = d / 2
    stone = export.Stone('princess', (d, d), (0, 0, 0), (0, 0, 1), 'prong', (1.0, 0.0, 0.0))
    solid, inner = box((-r - .5, r + .5), (-r - .5, r + .5), (-3.4, -.4)), m3d.Manifold()
    for turn in range(0, 360, 90):
        solid += box((r - .5, r + .5), (r - .5, r + .5), (-3.3, 1.2)).rotate((0, 0, turn))
        inner += box((r - .5, r + .1), (r - .5, r + .1), (-.4, 1.2)).rotate((0, 0, turn))
    girdle = heads.girdle_z('princess', d) + heads.proportions('princess', d)['girdle'] / 2
    seat = heads.seat_cutter('princess', d, d, 4.0, hole_ratio=None).translate((0, 0, -girdle))
    crown = seats.trimesh_to_manifold(export.gem_mesh(stone)).trim_by_plane((0, 0, 1), 0.0)
    worn = solid - seat.trim_by_plane((0, 0, -1), 0.0) - crown
    return worn, worn + (inner ^ solid), stone


def test_a_seat_a_cast_claws_foot_fills_is_read_on_the_metal_as_worn():
    """What is told on the worn metal is told in full: a wrong size, height or tilt is refused there as anywhere."""
    worn, cast, stone = _claw_cast()
    look, metal, said = seats.manifold_to_trimesh(worn), seats.manifold_to_trimesh(cast), []
    assert gem_fit.check(look, [stone]) == ([], []), gem_fit.check(look, [stone])
    assert gem_fit.check(metal, [stone])[1], 'the foot fills the seat: the casting alone cannot say'
    assert gem_fit.check(metal, [stone], look, said) == ([], []), gem_fit.check(metal, [stone], look)
    assert len(said) == 1 and 'stones 1:' in said[0], said
    lean = np.radians(5)
    for name, wrong in (('size', replace(stone, size_mm=(5.3, 5.3))), ('height', replace(stone, position=(0, 0, .1))),
                        ('height', replace(stone, position=(0, 0, -.1))),
                        ('tilt', replace(stone, direction=(np.sin(lean), 0, np.cos(lean))))):
        found, still_open = gem_fit.check(metal, [wrong], look)
        assert found or still_open, name                    # the sign-off refuses on either
        print(f'    {name}: {(found or still_open)[0][:100]}')


def test_the_worn_metal_may_not_answer_where_the_casting_has_no_gold_for_it():
    worn, cast, stone = _claw_cast()
    look, r = seats.manifold_to_trimesh(worn), stone.size_mm[0] / 2
    cube = lambda x, y, z: m3d.Manifold.cube((x[1] - x[0], y[1] - y[0], z[1] - z[0])).translate((x[0], y[0], z[0]))
    planted = {'a claw that was never cast': cube((r - .6, r + .7), (r - .6, r + .7), (0, 2)),
               'a claw cast at half its length': cube((r - .6, r + .7), (r - .6, r + .7), (.4, 2)),
               'a casting with the seat cut away on one side': cube((r - .8, r + .1), (-1, 1), (-1.6, 0))}
    for name, gone in planted.items():
        found, still_open = gem_fit.check(seats.manifold_to_trimesh(cast - gone), [stone], look)
        assert found or still_open, name
    metal = seats.manifold_to_trimesh(cast)
    lump = seats.manifold_to_trimesh(cast + cube((-.5, .5), (-.5, .5), (-6, -2.5)))
    assert gem_fit.check(lump, [stone], look)[1], 'a worn look of another piece answers nothing'
    assert gem_fit.check(metal, [replace(stone, setting='bezel')], look)[1], 'only a claw has a foot'


def test_a_wrong_seat_the_casting_shows_is_not_excused_by_the_metal_as_worn():
    worn, _, stone = _claw_cast()
    look = seats.manifold_to_trimesh(worn)
    high = replace(stone, position=(0, 0, .1))
    assert any('above' in line for line in gem_fit.check(look, [high], look)[0]), gem_fit.check(look, [high], look)


def test_a_pave_field_names_the_small_the_large_and_the_unrecorded_stone():
    seats_at = [_pave(1.5, (x, 11.0)) for x in (0.0, 5.0, 10.0, 15.0, 20.0)]
    metal = m3d.Manifold.batch_boolean([m for m, _ in seats_at], m3d.OpType.Add)
    stones = [s for _, s in seats_at]
    assert gem_fit.check(metal, stones) == ([], [])
    by_hand = m3d.Manifold.cylinder(1.6, .2, .75, 96, True).translate((25.0, 11.0, -.6))      # no library cutter
    plate = m3d.Manifold.cube((4.5, 4.5, 1.5), True).translate((25.0, 11.0, -.73))
    metal += plate - by_hand
    drawn = [_shrunk(stones[0], .97), _shrunk(stones[1], 1.03), *stones[2:],
             export.Stone('round', (1.5,), (25.0, 11.0, 0.0), (0, 0, 1), 'pave')]
    found, still_open = gem_fit.check(metal, drawn)
    assert any(line.startswith('stone 0 ') for line in found) and any(line.startswith('stone 1 ') for line in found), found
    assert not any(line.startswith(('stone 2 ', 'stone 3 ', 'stone 4 ')) for line in found), found
    assert len(still_open) == 1 and still_open[0].startswith('open: stone 5 ') and 'height' in still_open[0], still_open


def test_a_mesh_nothing_has_moved_turns_into_a_trimesh_and_keeps_its_seat():
    plain = seats.manifold_to_trimesh(m3d.Manifold.cube((1, 1, 1)))          # the kernel gives it no transforms
    assert plain.metadata['seats'] == []
    cutter = seats.tag_seat(m3d.Manifold.cube((1, 1, 1)), 'round', 'round', 1.0, 1.0)
    (spec, pose), = seats.manifold_to_trimesh(cutter).metadata['seats']
    assert spec == ('round', 'round', 1.0, 1.0, ()) and np.allclose(pose, np.eye(3, 4))


def _seat_only(d):
    """A pave stone on a seat of seats.seat_only: the gem stands over the plane, not under it as bench.pave sets it."""
    frame = seats.frame_at((0, 0, 0), (0, 0, 1))
    metal = seats.apply_settings(m3d.Manifold.cube((d * 3, d * 3, d), True).translate((0, 0, -d / 2)),
                                 [seats.seat_only(d, frame, depth=d)], max_faces=None)
    return metal, export.Stone('round', (d,), (0, 0, seats.girdle_level('round', d)), (0, 0, 1), 'pave')


def _collet(d):
    top = seats.frame_at((0, 0, 0), (0, 0, 1))
    setting = seats.collet_setting(d, top, height=1.4, sink=0.0, host_depth=1.0)
    metal = seats.apply_settings(m3d.Manifold.cube((d * 3, d * 3, 2), True).translate((0, 0, -1)), [setting], max_faces=None)
    seat = setting.stones[0][1]
    return metal, export.Stone('round', (d,), tuple(seat[:3, 3] + seat[:3, 2] * seats.girdle_height(d, 'collet')),
                               tuple(seat[:3, 2]), 'bezel', tuple(seat[:3, 0]))


def test_every_library_cutter_of_a_round_seat_is_recorded():
    for make in (_seat_only, _collet):
        metal, stone = make(1.5)
        assert gem_fit.check(metal, [stone]) == ([], []), (make.__name__, gem_fit.check(metal, [stone]))
        up = replace(stone, position=tuple(np.add(stone.position, (0, 0, .1))))
        assert any('above where its seat was cut for' in line for line in gem_fit.check(metal, [up])[0]), make.__name__


def test_a_pickled_mesh_keeps_its_record():
    metal, stone = _pave(1.5)
    assert gem_fit.check(pickle.loads(pickle.dumps(seats.manifold_to_trimesh(metal))), [stone]) == ([], [])


def test_a_mesh_made_anew_has_lost_its_record_and_the_open_line_says_so():
    metal, stone = _pave(1.5)
    kept = seats.manifold_to_trimesh(metal)
    anew = trimesh.Trimesh(kept.vertices, kept.faces, process=False)
    open_lines = gem_fit.check(anew, [stone])[1]
    assert open_lines and all('no seat record' in line and "metadata['seats']" in line for line in open_lines), open_lines
    assert not any('no seat record' in line for line in gem_fit.check(kept, [stone])[1])


def _forged(metal, stone, shift):
    """The record and the gem both moved by `shift` mm; the metal is as cut."""
    mesh = seats.manifold_to_trimesh(metal)
    mesh.metadata['seats'] = [(spec, pose + np.column_stack([np.zeros((3, 3)), shift])) for spec, pose in mesh.metadata['seats']]
    return mesh, replace(stone, position=tuple(np.add(stone.position, shift)))


def test_a_record_the_metal_does_not_bear_out_passes_nothing():
    for make in (_seat_only, _collet, _pave):
        metal, stone = make(1.5)
        assert gem_fit.check(seats.manifold_to_trimesh(metal), [stone]) == ([], []), make.__name__
        for shift in ((0, 0, .7), (0, 0, .1), (0, 0, -.1), (.3, 0, 0)):          # higher, lower, beside
            faults, still_open = gem_fit.check(*[(m, [s]) for m, s in [_forged(metal, stone, shift)]][0])
            assert faults or still_open, (make.__name__, shift)


def test_a_seat_cut_with_no_stone_handed_over_is_refused_by_name():
    (one, gem), (two, _) = _collet(1.5), _pave(1.5, (8.0, 0.0))
    faults, _ = gem_fit.check(seats.manifold_to_trimesh(one + two), [gem])
    assert any('1.5' in line and 'no stone' in line for line in faults), faults


def test_a_seat_in_thin_wire_claws_is_a_seat_and_one_recorded_too_high_is_not():
    from bench.part_library import woven
    metal, _ = woven.claws(6.5, 6)
    (spec, pose), = metal.metadata['seats']
    high = pose.copy()
    high[:, 3] += .1 * pose[:, 2]
    assert len(gem_fit.bare_seats(metal, [], [(spec, pose)])) == 1
    assert not gem_fit.bare_seats(metal, [], [(spec, high)])


def test_a_record_from_outside_is_checked_at_the_edge():
    metal, _ = _collet(1.5)
    spec, pose = seats.manifold_to_trimesh(metal).metadata['seats'][0]
    good = [*spec[:4], list(spec[4]), pose.tolist()]
    (got, at), = seats.seats_from_data([good])
    assert got == spec and np.allclose(at, pose)
    for bad in (['mould', *good[1:]], [good[0], 'blob', *good[2:]], [*good[:2], float('nan'), *good[3:]],
                [*good[:5], (np.asarray(pose) * 1.3).tolist()], good[:3], 'seat'):
        try:
            seats.seats_from_data([bad])
        except ValueError as e:
            assert 'seat record' in str(e), e
        else:
            raise AssertionError(bad)


def test_a_weld_through_a_trimesh_keeps_the_record():
    metal, stone = _pave(1.5)
    welded = seats.trimesh_to_manifold(seats.manifold_to_trimesh(metal)).simplify(.0001)     # as rg154 welds
    assert gem_fit.check(seats.manifold_to_trimesh(welded), [stone]) == ([], [])
    moved = welded.translate((2.0, 0, 0))                                                   # and moved after it
    there = replace(stone, position=tuple(np.add(stone.position, (2.0, 0, 0))))
    assert gem_fit.check(seats.manifold_to_trimesh(moved), [there]) == ([], [])


def _as_export(stone):
    from cad import quality
    return quality._export_stone(stone)


def test_an_oval_and_a_pear_are_open_lines_raised_tilted_or_not():
    plate = m3d.Manifold.cube((8, 8, 1), True).translate((0, 0, -1))
    for shape in ('oval', 'pear'):
        stone = export.Stone(shape, (4.0, 3.0), (0, 0, 0), (0, 0, 1), 'prong', (1, 0, 0))
        for drawn in (stone, _moved(stone, up=.1), _moved(stone, tilt=5)):
            found, still_open = gem_fit.check(plate, [drawn])
            assert len(still_open) == 1 and f'({shape}' in still_open[0], (shape, found, still_open)
            assert 'size, height and tilt not read' in still_open[0], still_open


def test_the_sign_off_holds_a_lone_stone_with_a_named_open_line():
    metal, stone = _by_hand(1.5)
    with tempfile.TemporaryDirectory() as out:
        report = checklist.sign_off(seats.manifold_to_trimesh(metal), [stone], checklist.Order('brooch'), out)
    assert any(line.startswith('stones: open: stone 0 ') for line in report['failing']), report['failing']


def test_a_stone_with_no_metal_round_it_is_left_to_the_seating_check():
    far, stone = m3d.Manifold.cube((1, 1, 1)).translate((10, 10, 10)), export.Stone('round', (1.5,), (0, 0, 0))
    assert gem_fit.problems(far, [stone]) == [] and gem_fit.unchecked(far, [stone]) == 1


def test_the_sign_off_refuses_a_gem_too_small_for_its_seat():
    metal, stone = _pave(1.5)
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(seats.manifold_to_trimesh(metal), [_shrunk(stone, .97)], checklist.Order('brooch'), out)
    assert not rep['castable'] and any('too small for its seat' in f for f in rep['failing']), rep['failing']


def _cabochon(L, W):
    """A cabochon's seat sunk in a block, as seats.cabochon_seat cuts it, and the stone handed over for it."""
    seat = seats.cabochon_seat(L, W, seats.frame_at((0, 0, -1.0), (0, 0, 1), (1, 0, 0)))
    block = seats.manifold_to_trimesh(m3d.Manifold.cube((20, 20, 4), True).translate((0, 0, -2)))
    return seats.apply_settings(block, [seat]), export.Stone('cabochon', (L, W), (0.0, 0.0, -1.0), (0, 0, 1), 'seat', (1, 0, 0))


def test_a_cabochon_in_the_seat_cut_for_it_is_read_through_the_hand_over():
    """piece-2: the cutter took the stone's own size while its record said FLAT_FIT of room, so the record met metal."""
    for size in ((6.0, 4.0), (14.0, 10.0)):
        metal, stone = _cabochon(*size)
        assert gem_fit.check(metal, [stone]) == ([], []), (size, gem_fit.check(metal, [stone]))
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(metal, [stone], checklist.Order('brooch'), out,
                                 photo_stones=checklist.read_stones([stone]))
    assert rep['failing'], 'an open ledge holds no stone: the retention gate speaks'   # and it alone, of the stones:
    assert not [f for f in rep['failing'] if 'not read' in f or 'seat was cut' in f or 'its seat' in f], rep['failing']


def test_a_seat_its_record_does_not_bear_out_says_why():
    metal, stone = _cabochon(6.0, 4.0)
    solid = seats.trimesh_to_manifold(metal)
    lip = (m3d.Manifold.cylinder(1.0, 1.0, 1.0, 96, True).scale((3.02, 2.02, 1))
           - m3d.Manifold.cylinder(2.0, 1.0, 1.0, 96, True).scale((2.8, 1.8, 1))).translate((0, 0, -.5))
    found, still_open = gem_fit.check((solid + lip).as_original(), [stone], as_set=metal)
    assert found == [] and len(still_open) == 1, (found, still_open)
    assert 'metal fills' in still_open[0] and 'of the seat its record says is cut' in still_open[0], still_open


def test_whether_a_cutter_lies_on_metal_is_asked_only_of_the_metal_that_near():
    """piece-2: a sunk stone left the sign-off silent for ten minutes, each point of its cutter searching far for the
    nearest metal. Only "within ON_MM?" is asked, and the answer is the one the full search gave."""
    skin = trimesh.creation.icosphere(subdivisions=5, radius=1.2)
    rng = np.random.default_rng(0)
    ways = rng.normal(size=(600, 3))
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    points = ways * rng.choice([1.1993, 1.196, 1.188, 1.205, 1.0], 600)[:, None]     # on it, near it, far under it
    exact = float((trimesh.proximity.closest_point(skin, points)[1] < gem_fit.ON_MM).mean())
    was = trimesh.proximity.closest_point
    trimesh.proximity.closest_point = None                  # the open-ended search is not to be called at all
    try:
        got = gem_fit._on_metal(skin, points)
    finally:
        trimesh.proximity.closest_point = was
    assert abs(got - exact) < 1e-9 and .2 < got < .8, (got, exact)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
