"""Run: uv run python engine/bench/test_shown_loss.py (a lighter version never shows that metal is gone: the channel under an
open head stays shut, a plain ring gives up what it gave before, and each kind of piece is looked at from its own sides)."""
import json
import sys
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export  # noqa: E402
import lighten  # noqa: E402
from bench import shown_loss, versions  # noqa: E402
from bench.camera import facing  # noqa: E402
from bench.checklist import Order  # noqa: E402
from bench.piece import Piece  # noqa: E402

BORE = 8.675
RING = Order('ring', '18k', inner_diameter_mm=2 * BORE)
BANGLE = Order('bracelet', '18k', bangle=True)
PENDANT = Order('pendant', '18k')


def photo(tilt=(0.0, 0.0)):
    return facing((1600, 1600), .05, (800, 800), tilt)


def rod(start, end, radius: float) -> trimesh.Trimesh:
    return trimesh.creation.cylinder(radius, segment=(start, end), sections=64)


def box(size, at) -> trimesh.Trimesh:
    return trimesh.creation.box(size, trimesh.transformations.translation_matrix(at))


def cut(metal, *tools) -> trimesh.Trimesh:
    return trimesh.boolean.difference([metal, *tools], engine='manifold')


def join(*parts) -> trimesh.Trimesh:
    return trimesh.boolean.union(parts, engine='manifold')


def band(r_in: float, r_out: float, width: float, axis=(0, 1, 0)) -> trimesh.Trimesh:
    metal = trimesh.creation.annulus(r_min=r_in, r_max=r_out, height=width, sections=192)
    metal.apply_transform(trimesh.geometry.align_vectors((0, 0, 1), axis))
    return metal


def headed(width: float = 5.0) -> trimesh.Trimesh:
    return join(band(BORE, 11.5, width), box((9, width, 5), (0, 0, 12.5)))


def seen_by(standard: Piece, metal) -> set[str]:
    return {loss.view for loss in shown_loss.find(standard, replace(standard, metal=metal))}


@contextmanager
def quick(pitch: float):
    """Lightening on a coarse grid, castability and the printer bar taken as passed (test_bench_versions, test_lighten and
    test_lighten_printer run them): what is tested here is where the metal goes, and that takes seconds instead of minutes."""
    kept = lighten.RULES['pitch'], lighten.castability_verdict, lighten.printer_guard
    lighten.RULES['pitch'] = pitch
    lighten.castability_verdict = lambda *_, **__: {'verdict': 'pass', 'passed': True, 'checks': {}}
    lighten.printer_guard = lambda mesh, found: found
    try:
        yield
    finally:
        lighten.RULES['pitch'], lighten.castability_verdict, lighten.printer_guard = kept


def as_it_was(piece: Piece) -> trimesh.Trimesh:
    """What the lightening gives when nobody looks."""
    found = lighten.versions(piece.metal, karat='18k', category=shown_loss.category(piece.order))
    return lighten.to_trimesh(lighten.printer_guard(piece.metal, found)['lightest'].manifold)


def test_a_channel_seen_through_an_open_head_is_left_shut():
    """The photo looks through a window in the shoulder, across the opening, onto the inside of the shank (CB06's nose)."""
    towards = np.array([np.sin(np.pi / 4), 0, np.cos(np.pi / 4)])
    piece = Piece(cut(headed(), rod(5 * towards, 20 * towards, 1.6)), [], RING, photo((0.0, -45.0)), [])
    assert np.allclose(piece.camera.towards_viewer, towards)
    with quick(.2):
        unseen = as_it_was(piece)
        metal, how = versions.lighter_metal(piece)
    assert 'photo' in seen_by(piece, unseen), 'the case must show its channel without the check'
    assert metal is not None, how
    assert not seen_by(piece, metal)
    assert how['saved_pct'] >= 100 * versions.MIN_SAVING and unseen.volume < metal.volume < piece.metal.volume
    first = how['kept_visible'][0]
    assert first[0]['view'] == 'photo' and first[0]['area_mm2'] > 1, first
    assert set(first[0]) == {'view', 'patches', 'area_mm2', 'deepest_mm'}, 'no place on the model in a sign-off'
    json.dumps(how)


def test_a_plain_ring_gives_up_what_it_gave_before():
    piece = Piece(headed(), [], RING, photo(), [])
    with quick(.2):
        metal, how = versions.lighter_metal(piece)
        before = as_it_was(piece)
    assert how['kept_visible'] == [] and np.array_equal(metal.faces, before.faces) and np.array_equal(metal.vertices, before.vertices)


def test_a_bangle_gives_up_what_it_gave_before():
    piece = Piece(band(18.0, 21.0, 5.0), [], BANGLE, photo(), [])
    with quick(.3):
        metal, how = versions.lighter_metal(piece)
        before = as_it_was(piece)
    assert metal is not None, how
    assert how['kept_visible'] == [] and np.array_equal(metal.vertices, before.vertices)


def test_a_ring_is_not_judged_from_the_finger_nor_from_the_palm():
    wide = join(headed(7.0), box((4, 14, 3), (-10, 0, 0)))           # one side is wider than the other: past it one sees inside
    piece = Piece(cut(wide, rod((0, -20, 0), (0, 20, 0), BORE)), [], RING, photo(), [])
    inside, palm, end = box((2, 12, 2), (-9, 0, 0)), box((2, 2, 1), (0, 0, -11.5)), box((1, 2, 2), (11.5, 0, 0))
    assert seen_by(piece, cut(piece.metal, inside)) == set()
    assert seen_by(piece, cut(piece.metal, palm)) == set()
    assert seen_by(piece, cut(piece.metal, end)) == {'+X'}
    slant = replace(piece, camera=photo((-60.0, 0.0)))              # the photo that looks into the opening does show it
    assert seen_by(slant, cut(piece.metal, box((4, 5, 4), (0, 0, -8)))) == {'photo'}


def test_a_bangle_has_no_back_whichever_way_it_lies():
    for axis in ((0, 1, 0), (0, 0, 1)):
        piece = Piece(band(25.0, 28.4, 7.0, axis), [], BANGLE, None, [])
        wrist = cut(piece.metal, band(24.0, 26.5, 4.0, axis))
        assert seen_by(piece, wrist) == set(), axis
        under = -np.array([0, axis[2], axis[1]])
        assert len(seen_by(piece, cut(piece.metal, box((3, 3, 3), 28.4 * under)))) == 1, axis


def pendant(**more) -> Piece:
    """A domed front over a flat back, with a window down to a floor; the back is open under both or under the dome alone."""
    dome = trimesh.creation.icosphere(subdivisions=5).apply_scale((8, 10, 5))
    plate = cut(dome, box((40, 40, 20), (0, 0, -10)))
    return Piece(cut(plate, rod((0, 5, 1), (0, 5, 9), 1.5)), [], PENDANT, photo(), [], **more)


def test_a_pendants_open_back_is_hidden_until_a_window_shows_it():
    piece = pendant()
    scoop, floor = rod((0, -3, -1), (0, -3, 2), 3), rod((0, 5, -1), (0, 5, 2), 1.4)
    assert seen_by(piece, cut(piece.metal, scoop)) == set()
    assert seen_by(piece, cut(piece.metal, scoop, floor)) == {'photo', '+Z'}
    with quick(.2):
        metal, how = versions.lighter_metal(piece)
    assert metal is not None, how
    assert metal.volume < piece.metal.volume and not seen_by(piece, metal)


def test_enamel_and_opaque_stones_hide_what_a_clear_stone_shows():
    piece = pendant()
    lighter = cut(piece.metal, rod((0, 5, -1), (0, 5, 2), 1.4))
    lid = rod((0, 5, 2), (0, 5, 2.5), 1.5)
    stone = export.Stone('round', (3.1,), (0, 5, 3.0))
    assert seen_by(replace(piece, fills=(('enamel_blue', lid),)), lighter) == set()
    assert seen_by(replace(piece, findings=(('plate', lid),)), lighter) == set()
    assert seen_by(replace(piece, stones=[replace(stone, material='onyx')]), lighter) == set()
    assert seen_by(replace(piece, fills=(('enamel_clear_flux', lid),)), lighter) == {'photo', '+Z'}
    assert seen_by(replace(piece, stones=[stone]), lighter) == {'photo', '+Z'}


def test_a_spot_too_small_or_too_shallow_is_no_loss():
    piece = pendant()
    front = lambda r, deep: cut(piece.metal, rod((0, -3, 5 * np.sqrt(1 - .09) - deep), (0, -3, 9), r))  # noqa: E731
    assert seen_by(piece, front(.4, .3)) >= {'photo', '+Z'}
    assert seen_by(piece, front(.12, .3)) == set() and seen_by(piece, front(.4, .03)) == set()


def test_a_posed_pair_is_looked_at_as_photographed_and_named_as_delivered():
    one = pendant()
    pair = trimesh.util.concatenate([one.metal.copy().apply_translation((x, 0, 0)) for x in (-10, 10)])
    turn = trimesh.transformations.rotation_matrix(np.pi, (0, 1, 0), (10, 0, 0))              # the right one shows its back
    piece = Piece(pair, [], Order('earrings', bodies=2), photo(), [], poses=(np.eye(4), turn))
    scoop = rod((10, -3, -1), (10, -3, 2), 3)
    (loss,) = shown_loss.find(piece, replace(piece, metal=cut(pair, scoop)))
    assert loss.view == 'photo' and np.allclose(loss.points[:, 2], 0, atol=1e-3)               # its flat back, at z = 0
    assert np.allclose(loss.points.mean(0), (10, -3, 0), atol=.05), loss.points.mean(0)


def test_a_builders_lighter_piece_that_shows_is_refused(tmp_path=Path('/nonexistent')):
    piece, thinner = (Piece(band(BORE, r, 4.0), [], RING, photo(), []) for r in (10.5, 10.2))
    rep, reason = versions.lightweight(piece, {'castable': True}, tmp_path, lighter=thinner)
    assert rep is None and 'shows that metal is gone' in reason and '+Z' in reason, reason


def test_what_cannot_be_kept_ends_with_the_reason():
    piece, thinner = (Piece(band(BORE, r, 2.0), [], RING, photo(), []) for r in (10.5, 10.2))
    kept, rounds = versions._lightest, []
    try:
        versions._lightest = lambda p, field: (rounds.append(1) or thinner.metal, {'strategy': 'test'})
        metal, reason = versions.lighter_metal(piece)
    finally:
        versions._lightest = kept
    assert metal is None and len(rounds) == versions.KEEP_ROUNDS and 'still seen to be gone' in reason, reason


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'{name}: ok', flush=True)
