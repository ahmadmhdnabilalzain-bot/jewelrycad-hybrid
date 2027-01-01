"""A setter has to get the stone into its seat and a tool to every claw or bead.

    PYTHONPATH=. uv run --no-sync python bench/test_setter.py        # from engine/, no pytest
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh

import export
import seats
from bench import setter

D = 1.6
TOP = 0.0                   # the girdle's height; the plate's face is level with it


def _stone(x=0.0, **extra):
    return export.Stone('round', (D,), (x, 0.0, TOP), setting='pave', extra=dict(extra))


def _bead(x, y, r=0.22, z=TOP + 0.2):
    return m3d.Manifold.sphere(r, 48).translate((x, y, z))


def _plate(xs, beads=True):
    """A plain band face with one pocket per stone and four beads over each stone's girdle."""
    body = m3d.Manifold.cube((2.6 * len(xs) + 1.0, 3.6, 1.6), True).translate((float(np.mean(xs)), 0, TOP - 0.8))
    for x in xs:
        body -= m3d.Manifold.cylinder(1.2, 0.3 * D, 0.5 * D, 64).translate((x, 0, TOP - 1.2 + 0.03))
    if beads:
        for x in xs:
            for a in (45, 135, 225, 315):
                c, s = np.cos(np.radians(a)), np.sin(np.radians(a))
                body += _bead(x + 0.5 * D * c, 0.5 * D * s)
    return body


def _mesh(man) -> trimesh.Trimesh:
    return seats.manifold_to_trimesh(man)


def _roof(z, half_x=3.0, half_y=2.5, x=0.0):
    """A flat part over the stones, carried by one post behind them (a flower's petals over a band)."""
    roof = m3d.Manifold.cube((2 * half_x, 2 * half_y, 0.5), True).translate((x, 0, z))
    post = m3d.Manifold.cube((2 * half_x, 0.4, z), True).translate((x, half_y - 0.2, TOP + z / 2))
    return roof + post


def test_an_open_row_is_reached():
    xs = (0.0, 2.0, 4.0)
    failing, notes = setter.problems(_mesh(_plate(xs)), [_stone(x) for x in xs])
    assert not failing and not notes, (failing, notes)


def test_a_stone_under_a_low_roof_cannot_go_in():
    """The middle stone of three stands under a part 0.9 over its girdle: neither it nor its beads can be got at."""
    xs = (-4.0, 0.0, 4.0)
    metal = _plate(xs) + _roof(1.4, half_x=2.2, half_y=2.6)
    failing, notes = setter.problems(_mesh(metal), [_stone(x) for x in xs])
    assert any(f.startswith('stone 1 ') and 'cannot be got into its seat' in f for f in failing), failing
    assert any(f.startswith('stone 1 ') and 'reaches' in f for f in failing), failing
    assert not any(f.startswith(('stone 0 ', 'stone 2 ')) for f in failing), failing


# What "reaches" means, for a setter to settle (rg154's beads): the pusher may lean up to 30 degrees from the stone's axis
# (setter.LEAN_DEG), its tip touches the top of the claw or bead (the highest TOP_MM = 0.25 of it, at most BEAD_HIGH = 0.5
# over the girdle) on whichever side it comes from, not on the bead's own axis alone.
def test_one_bead_out_of_reach():
    """A lug lies close over one bead only: that bead cannot be formed, the other three can."""
    lug = (m3d.Manifold.cube((0.9, 0.9, 0.45), True).translate((0.5 * D * 0.707 + 0.12, 0.5 * D * 0.707 + 0.12, 0.66))
           + m3d.Manifold.cube((0.4, 2.0, 0.45), True).translate((1.15, 1.4, 0.72))
           + m3d.Manifold.cube((0.4, 0.4, 1.0), True).translate((1.15, 2.1, 0.3))
           + m3d.Manifold.cube((0.4, 0.7, 0.4), True).translate((1.15, 1.85, -0.1)))
    failing, _ = setter.problems(_mesh(_plate((0.0,)) + lug), [_stone()])
    assert len(failing) == 1 and '1 of 4' in failing[0], failing


def test_set_before_the_part_is_soldered_on_is_said_not_refused():
    metal = _mesh(_plate((0.0,)) + _roof(1.4, half_x=2.2, half_y=2.6))
    failing, notes = setter.problems(metal, [_stone(set_before='the flower')])
    assert not failing, failing
    assert any('before the flower is soldered on' in n for n in notes), notes


def test_a_stone_cast_in_place_needs_no_setter():
    metal = _mesh(_plate((0.0,)) + _roof(1.4, half_x=2.2, half_y=2.6))
    assert setter.problems(metal, [_stone(cast_in_place=True)]) == ([], [])


def test_claws_cast_open_are_formed_on_the_set_form():
    """The stone's way in is read on the metal as cast, the tool's way on the metal with the claws pushed over."""
    cast = _mesh(_plate((0.0,), beads=False))
    as_set = _mesh(_plate((0.0,)))
    assert setter.problems(cast, [_stone()], as_set) == ([], [])


def _walls(gap: float):
    """A stone on a plate between two tall walls, each `gap` outside its girdle."""
    plate = m3d.Manifold.cube((6, 6, 1.0), True).translate((0, 0, TOP - 0.56))
    wall = m3d.Manifold.cube((0.5, 6, 6), True).translate((0.5 * D + gap + 0.25, 0, 2.9))
    return plate + wall + wall.mirror((1, 0, 0))


def test_the_millimetres_to_spare_are_told():
    """The disc leans along the walls but cannot get away from them: what it has to spare is the gap."""
    for gap in (0.05, 0.2):
        row = setter.room(_mesh(_walls(gap)), [_stone()])[0]
        assert abs(row['stone_spare_mm'] - gap) < 0.02, (gap, row)


def test_the_tools_room_is_told_bead_by_bead():
    """A bead between two long walls 0.6 from its middle, their tops about 0.9 over the tool's tip centre: the room is what
    is left of 0.6 beside the tool at that height, 0.24 for the pusher (0.5 tip, 2.4 at 8 mm) and 0.355 for the graver."""
    plate = m3d.Manifold.cube((6, 20, 1.0), True).translate((0, 0, TOP - 0.5))
    wall = m3d.Manifold.cube((0.5, 20, 1.5), True).translate((0.6 + 0.25, 0, 0.75))
    mesh = _mesh(plate + _bead(0.0, 0.0, 0.2) + wall + wall.mirror((1, 0, 0)))
    stone = export.Stone('round', (0.6,), (0.0, 0.25, TOP), setting='pave')
    spare = setter.room(mesh, [stone])[0]['beads'][0]
    assert abs(spare['pusher'] - 0.24) < 0.04 and abs(spare['graver'] - 0.355) < 0.04, spare


def test_under_a_tenth_to_spare_is_a_warning_with_its_place():
    """It passes, but a setter should look: the bead between walls with 0.05 left for the pusher (0.24 at 0.6 off)."""
    plate = m3d.Manifold.cube((6, 20, 1.0), True).translate((0, 0, TOP - 0.5))
    stone = export.Stone('round', (0.6,), (0.0, 0.25, TOP), setting='pave')
    for off, told in ((0.41, 1), (0.6, 0)):
        wall = m3d.Manifold.cube((0.5, 20, 1.5), True).translate((off + 0.25, 0, 0.75))
        rows = setter.room(_mesh(plate + _bead(0.0, 0.0, 0.2) + wall + wall.mirror((1, 0, 0))), [stone])
        assert setter.problems(None, [stone], rows=rows) == ([], []), (off, rows)
        said = setter.close_calls(rows)
        assert len(said) == told, (off, said)
        if told:
            tight = [b for b in rows[0]['touches'] if b['pusher'] < 0.1]
            assert said[0].startswith('warning: stone 0:') and all(str(b['at']) in said[0] for b in tight), said


def test_the_order_of_the_faces_does_not_change_the_answer():
    """rg154's bead read 0.13 or 0.30 by the order of the mesh's faces: a point of the bead itself, between two samples,
    stood in its own tool's way."""
    mesh = _mesh(_plate((-2.4, 0.0, 2.4)))
    stones = [_stone(x) for x in (-2.4, 0.0, 2.4)]
    got = []
    for k in range(6):
        order = np.random.default_rng(k).permutation(len(mesh.faces))
        rows = setter.room(trimesh.Trimesh(mesh.vertices, mesh.faces[order], process=False), stones)
        got.append(sorted((b['at'][0] > 0, round(b['at'][0]), b['at'][1] > 0, b['pusher']) for r in rows for b in r['beads']))
    spread = np.ptp([[b[-1] for b in one] for one in got], axis=0)
    assert spread.max() < 0.03, spread


def test_the_way_in_is_the_cut_outline_not_an_ellipse():
    """A heart's outline lies up to 0.5 mm inside the ellipse of its length by width: metal there is beside its way in.
    A flange high over the stone, too high to be its claws, its hole the outline grown or shrunk."""
    stone = export.Stone('heart', (4.07, 4.07), (0.0, 0.0, TOP), setting='prong', x_axis=(1, 0, 0))
    line = m3d.CrossSection([seats.stone_outline('heart', 4.07, 4.07, 720).tolist()])

    def spare(grow: float) -> float:
        hole = m3d.Manifold.extrude(line.offset(grow, m3d.JoinType.Round, 2.0, 96), 1.0).translate((0, 0, TOP + 2.3))
        flange = m3d.Manifold.cylinder(0.4, 4.0, 4.0, 64).translate((0, 0, TOP + 2.6)) - hole
        return setter.room(_mesh(flange), [stone])[0]['stone_spare_mm']

    assert spare(0.15) >= 0.05, spare(0.15)
    assert spare(-0.3) < -setter.TIP_MM, spare(-0.3)           # planted: over the stone


def test_a_wall_pressed_onto_its_stone_is_tried_all_the_way_round():
    """A flat stone in a shallow tray, its gold pressed onto it. In an open tray the tool gets everywhere; a wall that leans over one side
    of the edge is in its way there, and that place is named."""
    stone = export.Stone('cabochon', (3.0, 3.0), (0, 0, .01), (0, 0, 1), 'bezel', extra={'dome_mm': .8, 'table': .6})
    gem = seats.trimesh_to_manifold(export.gem_mesh(stone, 160))
    def judged(*more):
        block = m3d.Manifold.cube((9, 9, 2.4), True).translate((0, 0, -.8))             # its face 0.4 over the seat
        for m in more:
            block += m
        cast = block - m3d.Manifold.cylinder(4, 1.55, 1.55, 160)
        shut = block - m3d.Manifold.cylinder(4, 1.36, 1.36, 160).translate((0, 0, .01)) - gem.scale((1.01, 1.01, 1.01))
        rows = setter.room(_mesh(cast), [stone], _mesh(shut))
        return rows[0]['beads'], setter.problems(None, None, None, rows)[0]
    beads, failing = judged()
    assert len(beads) == 1 and beads[0]['pusher'] > .1 and not failing, (beads, failing)
    hood = m3d.Manifold.cube((1.2, 4, .5), True).translate((2.05, 0, .95)) + m3d.Manifold.cube((.5, 4, 1.), True).translate((2.7, 0, .6))
    beads, failing = judged(hood)
    assert len(failing) == 1 and beads[0]['at'][0] > 1 and beads[0]['pusher'] < 0, (beads, failing)


def test_the_librarys_own_settings_pass():
    """The claw head, the collet and the pave seat as the part library cuts them, small to large."""
    from bench import test_gem_fit
    for d in test_gem_fit.SIZES:
        for kind, (metal, stone) in test_gem_fit._built(d).items():
            got = setter.problems(_mesh(metal), [stone])
            assert got == ([], []), (d, kind, got)


def _pear_well(cut=(4.7, 2.8)):
    """A pear with a flat back at the bottom of a well cut for a pear of `cut`."""
    plate = m3d.Manifold.cube((12, 12, 2), True).translate((0, 0, -1))
    metal = plate - seats.flat_seat_cutter('pear', *cut, 4).translate((0, 0, -1.2))
    stone = export.Stone('cabochon', (4.7, 2.8), (0, 0, -1.2), (0, 0, 1), 'bezel', (1, 0, 0), extra={'outline': 'pear', 'dome_mm': .7})
    return seats.manifold_to_trimesh(metal), stone


def test_a_flat_backed_pear_goes_down_its_own_well_and_not_down_a_smaller_one():
    metal, stone = _pear_well()
    assert setter.room(metal, [stone])[0]['stone_spare_mm'] > 0, setter.room(metal, [stone])
    tight, stone = _pear_well((4.4, 2.6))
    assert setter.room(tight, [stone])[0]['stone_spare_mm'] < -setter.TIP_MM


def _framed(plug: bool = False, lip: str = 'standing'):
    """A plate with a channel right through for a flat-backed stone of 8 mm, its front edge cast over the stone's edge; behind
    it a lip that stands in the plate's relief ('standing'), is turned in over the stone's back ('shut') or is not there."""
    def turned(line):
        return m3d.Manifold.revolve(m3d.CrossSection([line]), 180)
    plate = m3d.Manifold.cylinder(3.0, 7.0, 7.0, 180).translate((0, 0, -2.0))
    plate -= m3d.Manifold.cylinder(4.5, 4.04, 4.04, 180).translate((0, 0, -4.0)) + m3d.Manifold.cylinder(3, 3.8, 3.8, 180)
    plate -= m3d.Manifold.cylinder(2.2, 5.0, 5.0, 180).translate((0, 0, -2.1))
    if lip == 'standing':
        plate += turned([(4.04, -.6), (4.42, -.6), (4.42, .15), (4.04, .15)])
    elif lip == 'shut':
        plate += turned([(4.04, -.02), (3.6, -.3), (3.8, -.6), (4.42, -.1), (4.42, .15), (4.04, .15)])
    if plug:
        plate += m3d.Manifold.cylinder(.5, 7.0, 7.0, 180).translate((0, 0, -2.0))
    return seats.manifold_to_trimesh(plate)


def _eight(**extra):
    return export.Stone('cabochon', (8.0, 8.0), (0., 0., 0.), (0., 0., 1.), 'bezel', (1., 0., 0.), extra=extra)


def test_a_stone_that_goes_in_from_behind_is_read_from_behind():
    cast, shut, stone = _framed(), _framed(lip='shut'), _eight(from_behind=True)
    assert setter.problems(cast, [stone], shut)[0] == []
    row = setter.room(cast, [stone], shut)[0]
    assert 0 < row['stone_spare_mm'] < .05 and row['touches'], row     # the burnisher at the lip behind is tried too
    assert setter.problems(_framed(plug=True), [stone], shut)[0]       # shut behind before it is in: it does not go in
    cut = export.Stone('round', (8.0, 8.0), (0., 0., 0.), (0., 0., 1.), 'bezel', (1., 0., 0.), extra={'from_behind': True})
    try:
        setter.room(cast, [cut])
    except ValueError as said:
        assert 'flat-backed' in str(said)
    else:
        raise AssertionError('a faceted stone was read from behind')


def test_gold_in_front_and_none_behind_is_refused():
    stone = _eight(from_behind=True)
    bare = _framed(lip='none')
    for cast, shut in ((bare, None), (bare, bare), (_framed(), None), (_framed(), _framed())):     # a lip left standing holds nothing
        said = setter.problems(cast, [stone], shut)[0]
        assert len(said) == 1 and 'nothing closes over its back' in said[0], said


def test_the_seat_of_a_stone_from_behind_is_read_from_behind():
    from bench import stone_plan

    def said(cast, stone):
        return stone_plan._after_problems(seats.trimesh_to_manifold(cast), [stone])
    stone = _eight(from_behind=True)
    assert said(_framed(), stone) == []
    assert 'no wall stands behind' in said(_framed(lip='none'), stone)[0]
    assert 'stand behind its back' in said(_framed(lip='shut'), stone)[0]
    assert 'no gold in front' in said(_framed(), _replaced(stone, (0., 0., -1.5)))[0]
    assert said(_framed(), _eight())                                   # not marked: read from the front as before, and refused


def _replaced(stone, at):
    import dataclasses
    return dataclasses.replace(stone, position=at)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
