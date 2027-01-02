"""The quick check refuses only what the full sign-off refuses, in the sign-off's own words, and names the place.

    uv run --no-sync python bench/test_quick_check.py      # from engine/, no pytest
"""
from __future__ import annotations

import contextlib
import io
import re
import tempfile
from collections import Counter
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

import castability
import seats
from bench import checklist, finish, quick_check
from bench.piece import Piece
from cad import pendant_hang

NAMED = re.compile(r' \[body [^\]]*\]')             # what quick_check adds behind a place


def _box(size, at=(0, 0, 0)) -> m3d.Manifold:
    return m3d.Manifold.cube(size, True).translate(at)


def _piece(metal: trimesh.Trimesh, centre, fills=(), findings=()) -> Piece:
    order = checklist.Order('pendant', design='quick', bail=checklist.Bail(centre, 'Z', 1.0), length_mm=15.7)
    return Piece(metal=metal, stones=[], order=order, camera=None, photo_stones=[], fills=tuple(fills),
                 findings=tuple(findings))


def _sound() -> tuple[m3d.Manifold, tuple]:
    """A plate with a loop and a boss: both checks pass it."""
    hung = pendant_hang.hang(_box([10, 12, 1.5]), 'fixed', plane='face', chain_width=1.0)
    return hung.metal + _box([4, 4, 6], (0, -3, 0)), tuple(hung.dims['centre'])


mesh = seats.manifold_to_trimesh


def _good() -> Piece:
    metal, at = _sound()
    tile = _box([1.5, 1.5, .5], (3, 3, .5))
    return _piece(mesh(metal - tile), at, [('enamel_blue', mesh(tile))])


def _thin_plate() -> Piece:
    metal, at = _sound()
    return _piece(mesh(metal + _box([8, 6, .10], (8.9, 0, 0))), at)


def _stray_body() -> Piece:
    metal, at = _sound()
    return _piece(mesh(metal + _box([1, 1, 1], (9, 4, 0))), at)


def _many_faults() -> Piece:
    """A stray body, two closed shells never united, a coarse dome, a fill in solid metal and one in the air: one piece,
    because each sign-off takes the better part of a minute."""
    metal, at = _sound()
    metal += _box([1, 1, 1], (9, 4, 0)) + m3d.Manifold.sphere(4, 40).translate((0, -3, 0))
    fills = [('enamel_red', mesh(_box([1, 1, .5], (-3, 4, 0)))),
             ('pearl', mesh(m3d.Manifold.sphere(1, 48).translate((9, 9, 0))))]
    return _piece(trimesh.util.concatenate([mesh(metal), mesh(_box([3, 3, 3], (4.5, 3, 0)))]), at, fills)


def _signed(piece: Piece) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        return checklist.sign_off(piece.metal, piece.stones, piece.order, folder, photo_stones=piece.photo_stones,
                                  findings=piece.findings, fills=piece.fills)


def test_a_sound_piece_passes_both():
    piece = _good()
    rep, told = _signed(piece), []
    assert rep['castable'], rep['failing']
    quick = quick_check.quick_check(piece, told.append)
    assert quick.refused == [] and set(quick.seconds) == {'bodies and overlap', 'coarse turns', 'nicks', 'fills', 'thin metal', 'stone gaps',
                                                    'walls and holes'}
    assert len(told) == 7 and all(': ok' in line for line in told), told


def _refused_by_both(piece: Piece, faults: dict[str, tuple]) -> None:
    """faults: {how the line starts: where}. The quick check says each, and the sign-off says every line it says."""
    refused = quick_check.quick_check(piece).refused
    for said, place in faults.items():
        places = [[float(v) for v in m.groups()] for line in refused if line.startswith(said)
                  for m in quick_check.PLACE.finditer(line)]
        assert any(np.abs(np.subtract(p, place)).max() < 4.2 for p in places), (said, refused)
    rep = _signed(piece)
    assert not rep['castable'], f'the quick check refuses what the sign-off passes: {refused}'
    for line in refused:
        bare = re.sub(r' (\(fill \d+ of the list|; by casting:).*', '', NAMED.sub('', line))
        reject = bare.removeprefix('quality gate: ')           # sign_off puts the gate's rejects on one line
        assert bare in rep['failing'] or (reject != bare and any(reject in f for f in rep['failing'])), (bare, rep['failing'])


def test_a_thin_plate_is_refused_by_both():
    _refused_by_both(_thin_plate(), {'quality gate: gauges: thickness': (8.9, 0, 0), 'machines:': (8.9, 0, 0)})


def test_a_nick_is_refused_by_both():
    metal, at = _sound()
    ball = (.15 ** 2 + .06 ** 2) / .12                                       # 0.3 across and 0.06 deep in the plate's face
    face = .75                                                               # the plate is 1.5 thick
    pit = m3d.Manifold.sphere(ball, 96).translate((3.5, -3.5, face + ball - .06))
    fine = mesh(metal - pit).subdivide_to_size(.1, max_iter=20)              # a face with points to judge by
    _refused_by_both(_piece(fine, at), {'nick:': (3.5, -3.5, .75)})


def test_stray_overlap_coarse_and_bad_fills_are_refused_by_both():
    _refused_by_both(_many_faults(), {
        'bodies: 3': (9, 4, 0), 'overlap:': (4.5, 3, 0), 'quality gate: detail': (0, -3, 0),
        'fill enamel_red: 100 %': (-3, 4, 0), 'fill pearl: touches no metal': (9, 9, 0)})


def test_a_thin_blade_is_told_as_the_sign_off_tells_it_by_kind():
    """A 0.15 mm fin 2 mm long is a small dead end to the grading (a tip): it was left out of the quick check. Both now
    list the places under a casting service's floor by shape, blades first."""
    metal, at = _sound()
    fin = _box([2, 0.15, 0.75], (-3, 4, 1.075))
    wire = m3d.Manifold.cylinder(1.6, 0.21, 0.21, 48, True).translate((3, 4, 1.45))
    piece = _piece(mesh(metal + fin + wire), at)
    quick = quick_check.quick_check(piece)
    blades = [line for line in quick.thin if 'blade' in line]
    bars = [line for line in quick.thin if ' bar' in line]
    assert len(blades) == len(bars) == 1 and quick.thin.index(blades[0]) < quick.thin.index(bars[0]), quick.thin
    for line, size, x in ((blades[0], '0.16', -3), (bars[0], '0.42', 3)):      # the place as a number: -2.99 is the fin's too
        assert f'{size} mm at [' in line and abs(float(quick_check.PLACE.search(line)[1]) - x) < .05, line
    notes = _signed(piece)['notes']
    for line in blades + bars:
        assert NAMED.sub('', line) in notes, (line, notes)


def test_a_coarse_turn_names_the_casting_and_the_place():
    metal, _ = _sound()
    lines = quick_check.coarse_turns(mesh(metal + m3d.Manifold.sphere(4, 40).translate((0, -3, 0))))
    assert lines and all('; by casting: ' in line and ' turn at (' in line for line in lines), lines


def test_a_place_is_named_by_body_and_neighbour():
    metal, at = _sound()
    tile = mesh(_box([1, 1, .5], (3, 3, .5)))
    places = quick_check.Places(_piece(mesh(metal + _box([1, 1, 1], (9, 4, 0))), at, [('enamel_red', tile)]))
    line = places.named('wire 0.11 mm at [9.0, 4.0, 0.5] is thin')
    assert 'at [9.0, 4.0, 0.5] [body 2 of 2 by faces' in line and 'from fill 1 enamel_red] is thin' in line, line


def test_fills_checked_one_by_one_give_the_sign_offs_answer():
    """Cut out of its neighbourhood, every fill gets the answer it gets against the whole piece."""
    metal, _ = _sound()
    cells = [_box([.8, .8, .5], (x, y, .5)) for x in (-4, 4) for y in (-4, -2, 0, 2, 4)]
    fills = [('enamel_blue', mesh(c)) for c in cells]
    fills += [('pearl', mesh(m3d.Manifold.sphere(1, 32).translate((x, 12, 9)))) for x in (0, 40)]        # one on a pin
    fills += [('onyx', mesh(_box([1, 1, 1], (3, 5, .75 + .5 + gap)))) for gap in (.1, .3)]
    # the pearl's pin hangs on an arm that meets the metal outside the pearl's neighbourhood
    findings = [('pin', mesh(_box([.6, .6, 9], (0, 12, 4)))), ('arm', mesh(_box([.6, 9, .6], (0, 9.2, -.2)))), ('far', mesh(_box([1, 1, 1], (-30, 0, 0))))]
    body = mesh(metal - m3d.Manifold.batch_boolean(cells[:6], m3d.OpType.Add))
    whole = finish.fill_problems(body, fills, findings)
    single = quick_check.buried_or_loose(_piece(body, (0, 0, 0), fills, findings))
    assert Counter(re.sub(r' \(fill \d+ of.*', '', s) for s in single) == Counter(whole) and len(whole) == 6, (single, whole)
    assert {int(re.search(r'\(fill (\d+) of', s)[1]) for s in single} == {7, 8, 9, 10, 12, 14}, single


def test_a_fill_on_a_chain_of_bought_parts_is_not_called_loose():
    metal, _ = _sound()                                      # the plate ends at y 6
    chain = [(f'link {k}', mesh(_box([.6, 8.2, .6], (0, 10 + 8 * k, 0)))) for k in range(3)]
    fills = [('pearl', mesh(m3d.Manifold.sphere(1, 32).translate((0, 31, 0))))]
    piece = _piece(mesh(metal), (0, 0, 0), fills, chain)
    assert finish.fill_problems(piece.metal, piece.fills, piece.findings) == []
    assert quick_check.buried_or_loose(piece) == []


def test_an_empty_bought_part_is_refused_by_name():
    metal, at = _sound()
    nothing = trimesh.Trimesh(np.zeros((0, 3)), np.zeros((0, 3), int))
    try:
        quick_check.Places(_piece(mesh(metal), at, findings=[('jump ring left', nothing)]))
    except ValueError as said:
        assert 'bought part jump ring left: empty mesh' in str(said), said
    else:
        raise AssertionError('an empty bought part passed')


def _bored() -> Piece:
    """Two collars with a .35 wall round a 2 mm bore, and a block with two holes .72 wide drilled 2 deep."""
    metal, at = _sound()
    collar = m3d.Manifold.cylinder(2.5, 1.35, 1.35, 96) - m3d.Manifold.cylinder(2.5, 1.0, 1.0, 96)
    for x in (-3.6, 3.6):
        metal += collar.translate((x, 0, .6))
    block = _box([6, 3, 3], (7.5, 3, .75))
    for x in (6.5, 9.0):
        block -= m3d.Manifold.cylinder(2.1, .36, .36, 48).translate((x, 3, .25))
    return _piece(mesh(metal + block), at)


def test_every_failing_wall_and_hole_is_named_not_only_the_worst():
    piece = _bored()
    refused = quick_check.quick_check(piece).refused
    for name, places in (('wall.hollow', ((-3.6, 0), (3.6, 0))), ('hole.blind_deep', ((6.5, 3), (9.0, 3)))):
        listed = [line for line in refused if line.startswith(f'{name}, place ')]
        assert len(listed) == 2 and all(' mm' in line for line in listed), refused
        at = sorted(tuple(float(v) for v in quick_check.PLACE.search(line).groups())[:2] for line in listed)
        assert np.abs(np.subtract(at, places)).max() < 1.4, (name, at)
    rep = _signed(piece)
    assert not rep['castable'], 'the sign-off passes what the quick check refuses'
    for line in refused:                                   # the first line of each is the sign-off's own
        bare = NAMED.sub('', line)
        if bare.startswith(('wall.hollow:', 'hole.blind_deep:')):
            assert any(bare in said for said in rep['failing']), (bare, rep['failing'])


def test_the_command_checks_the_light_version_too():
    source = ('from bench import test_quick_check as t\n\n\ndef build(photo, light=False):\n'
              '    return t._bored() if light else t._good()\n')
    with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as out:
        (Path(folder) / 'build.py').write_text(source)
        assert quick_check.main(f'{folder}/build.py', 'photo.jpg') == 1
    said = out.getvalue()
    assert '0 refused' in said and 'light version: refused' in said and 'REFUSED hole.blind_deep, place 2 of 2' in said, said


def test_the_command_runs_a_build_and_says_what_it_leaves_out():
    source = 'from bench import test_quick_check as t\n\n\ndef build(photo):\n    return t._stray_body()\n'
    with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as out:
        (Path(folder) / 'build.py').write_text(source)
        assert quick_check.main(f'{folder}/build.py', 'photo.jpg') == 1
    said = out.getvalue()
    assert 'REFUSED bodies: 2' in said and 'not checked:' in said and all(w in said for w in quick_check.NOT_CHECKED), said


def test_the_place_named_for_a_ring_shaped_thin_patch_is_on_the_metal():
    """A thin rim round an opening: the average of its faces is the middle of the opening, where nothing is. A judge's
    reader went there, found a stone and no metal, and took the 0.17 mm for a phantom."""
    washer = m3d.Manifold.cylinder(0.25, 3.0, 3.0, 96, True) - m3d.Manifold.cylinder(1.0, 2.0, 2.0, 96, True)
    said = []
    real = castability.risky_walls
    castability.risky_walls = lambda F, g: said.extend(real(F, g)) or []
    try:
        castability.analyse(mesh(washer).triangles, kind='pendant', karat=18, scale=1.0)
    finally:
        castability.risky_walls = real
    at = [np.array([float(v) for v in m.split(',')]) for line in said for m in re.findall(r'mm at \[([^\]]+)\]', line)]
    assert at, said
    for place in at:
        assert 1.99 <= np.hypot(place[0], place[1]) <= 3.0 and abs(place[2]) <= 0.13, (place, said)


def test_a_drawn_wire_that_is_bought_is_not_held_to_the_cast_wall():
    """Filigree wire and bought posts are soldered on, not poured: they are `findings`, and the wall rule reads what is
    cast. The same wire drawn in the metal is refused."""
    metal, at = _sound()
    wire = m3d.Manifold.cylinder(8.0, .1, .1, 48).rotate((0, 90, 0)).translate((4.8, 0, 0))     # .2 across, 7 mm out
    bought = _piece(mesh(metal), at, findings=[('filigree wire', mesh(wire))])
    assert not [line for line in quick_check.thin_metal(bought)[0] if 'walls under' in line]
    cast = _piece(mesh(metal + wire), at)
    assert [line for line in quick_check.thin_metal(cast)[0] if 'walls under' in line]


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
