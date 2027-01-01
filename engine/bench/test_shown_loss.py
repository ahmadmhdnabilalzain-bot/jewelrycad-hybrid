"""Run: uv run python engine/bench/test_shown_loss.py (a lighter version never shows that metal is gone: the channel under an
open head stays shut, a plain ring gives up what it gave before, and each kind of piece is looked at from its own sides)."""
import json
import sys
import tempfile
import tracemalloc
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export  # noqa: E402
import lighten  # noqa: E402
import seats  # noqa: E402
from bench import checklist, shown_loss, versions  # noqa: E402
from bench.camera import facing  # noqa: E402
from bench.look import gems  # noqa: E402
from bench.checklist import Order  # noqa: E402
from bench.piece import Piece  # noqa: E402

BORE = 8.675
RING = Order('ring', '18k', inner_diameter_mm=2 * BORE)
BANGLE = Order('bracelet', '18k', bangle=True)
PENDANT = Order('pendant', '18k')


def photo(tilt=(0.0, 0.0)):
    return facing((1600, 1600), .05, (800, 800), tilt)


def rod(start, end, radius: float) -> trimesh.Trimesh:
    return trimesh.creation.cylinder(radius, segment=(start, end), sections=128)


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


def test_enamel_opaque_stones_and_a_face_up_brilliant_hide_what_clear_enamel_shows():
    piece = pendant()
    lighter = cut(piece.metal, rod((0, 5, -1), (0, 5, 2), 1.4))
    lid = rod((0, 5, 2), (0, 5, 2.5), 1.5)
    stone = export.Stone('round', (3.1,), (0, 5, 3.0))
    assert seen_by(replace(piece, fills=(('enamel_blue', lid),)), lighter) == set()
    assert seen_by(replace(piece, findings=(('plate', lid),)), lighter) == set()
    assert seen_by(replace(piece, stones=[replace(stone, material='onyx')]), lighter) == set()
    assert seen_by(replace(piece, fills=(('enamel_clear_flux', lid),)), lighter) == {'photo', '+Z'}
    assert seen_by(replace(piece, stones=[stone]), lighter) == set(), 'total internal reflection sends every ray back'


def test_a_clear_stone_that_windows_still_shows_the_metal_behind_it():
    """Tipped over, the same brilliant lets rays out through its pavilion; a step cut crystal does so even face up."""
    piece = pendant()
    lighter = cut(piece.metal, rod((0, 5, -1), (0, 5, 2), 1.4))
    for stone in (export.Stone('round', (3.1,), (0, 5, 3.0), direction=(np.sin(.7), 0, np.cos(.7))),
                  export.Stone('emerald', (3.4, 2.6), (0, 5, 3.0), material='rock_crystal')):
        assert '+Z' in seen_by(replace(piece, stones=[stone]), lighter), stone


def _stone_rays(stone, seed: int) -> tuple:
    """A stone's mesh, and rays at it: straight down through every 0.05 mm, random ones from a lens near and far, and rays at
    its corners and along its edges, where two facets are met at once."""
    mesh = gems([stone])[0]
    size, rng = float(max(stone.dims)), np.random.default_rng(seed)
    axis = np.arange(-size / 2, size / 2, 0.11)
    x, y = (a.ravel() for a in np.meshgrid(axis, axis))
    straight = np.column_stack([x, y, np.full(len(x), 10.0)]), np.tile([0.0, 0.0, -1.0], (len(x), 1))
    corners = mesh.vertices[rng.choice(len(mesh.vertices), 150)]
    edges = mesh.vertices[mesh.edges_unique[rng.choice(len(mesh.edges_unique), 150)]].mean(1)
    at = np.vstack([corners, edges, mesh.vertices.mean(0) + rng.uniform(-size / 2, size / 2, (700, 3)) * (1, 1, .2)])
    lens = rng.normal(0, 1, (len(at), 3)) * (size, size, size / 2) + (0, 0, 3 * size)
    lens[::2] *= 20000 / np.linalg.norm(lens[::2], axis=1)[:, None]            # the views of `shown_loss` look from far away
    origins, dirs = np.vstack([straight[0], lens]), np.vstack([straight[1], at - lens])
    dirs = dirs / np.linalg.norm(dirs, axis=1)[:, None]
    return mesh, np.ascontiguousarray(origins), np.ascontiguousarray(dirs)


@contextmanager
def every_facet():
    """The stone's tree as one box round all its facets: the plain search, with the same arithmetic."""
    kept, shown_loss.LEAF = shown_loss.LEAF, 10 ** 9
    try:
        yield
    finally:
        shown_loss.LEAF = kept


def test_a_stones_rays_try_few_of_its_facets_and_answer_as_trying_them_all():
    for k, (shape, size) in enumerate((('round', (1.5,)), ('round', (5.0,)), ('oval', (6, 4)), ('marquise', (6.5, 3.26)),
                                       ('emerald', (5, 3.5)), ('heart', (4, 4)), ('pear', (5, 3.2)))):
        turn = trimesh.transformations.rotation_matrix(0.3 * k, (1, 1, 1))[:3, :3]
        stone = export.Stone(shape, size, (3.0 * k, -2.0, 1.0), tuple(turn[:, 2]), 'prong', tuple(turn[:, 0]), 'diamond')
        mesh, origins, dirs = _stone_rays(stone, k)
        origins = np.ascontiguousarray(origins @ turn.T + stone.position)
        dirs = np.ascontiguousarray(dirs @ turn.T)
        tris, normals = np.ascontiguousarray(mesh.triangles, float), np.ascontiguousarray(mesh.face_normals, float)
        given = (origins, dirs, tris, normals, 2.417, np.asarray(stone.position, float), turn[:, 2])
        out, tried, segments = shown_loss._traced(*given)
        some = [(origins[i], dirs[i] / np.linalg.norm(dirs[i]), tris) for i in range(0, len(dirs), 3)]
        hits = [shown_loss._nearest_hit(*ray) for ray in some]
        with every_facet():
            out_all, tried_all, segments_all = shown_loss._traced(*given)
            assert [shown_loss._nearest_hit(*ray) for ray in some] == hits, shape    # face and distance, to the bit
        assert np.array_equal(out, out_all) and segments == segments_all, shape
        assert tried < tried_all / 5 and tried < segments * len(tris) / 5, (shape, tried / segments, len(tris))
        assert 0 < out.sum() < len(out), shape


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


def test_a_builders_lighter_piece_that_shows_is_refused_and_an_old_one_goes():
    piece, thinner = (Piece(band(BORE, r, 4.0), [], RING, photo(), []) for r in (10.5, 10.2))
    for signed in (True, False):                                     # refused for what shows; before any look
        with tempfile.TemporaryDirectory() as out:
            old = Path(out) / 'lightweight' / 'old.stl'
            old.parent.mkdir()
            old.write_text('an earlier run')
            rep, reason = versions.lightweight(piece, {'castable': signed}, out, lighter=thinner)
            assert rep is None and not old.parent.exists(), 'a refused version still lies there to be delivered'
        assert not signed or ('shows that metal is gone' in reason and '+Z' in reason), reason


def measured(standard: Piece, metal) -> dict[str, float]:
    return {loss.view: loss.area_mm2 for loss in shown_loss.find(standard, replace(standard, metal=metal))}


def block(size=(16, 16, 4), **more) -> Piece:
    return Piece(box(size, (0, 0, size[2] / 2)), [], PENDANT, photo(), [], **more)


def test_the_limits_are_where_the_text_says():
    """A flat front cut 0.05 deep passes and 0.08 does not; a spot of 0.08 mm2 passes and one of 0.14 does not."""
    piece = block()
    def spot(radius, deep):
        return measured(piece, cut(piece.metal, rod((3, 3, 4 - deep), (3, 3, 5), radius)))
    assert spot(1.0, .05) == {}
    assert np.isclose(spot(1.0, .08)['+Z'], np.pi, rtol=.05)
    assert spot(.16, .5) == {} and set(spot(.21, .5)) == {'photo', '+Z'}


def test_a_step_is_measured_square_to_the_skin():
    """A roof of 60 degrees that went back 0.05 mm lies 0.10 further off along the ray: still no loss; 0.08 is one."""
    turn = trimesh.transformations.rotation_matrix(np.radians(60), (0, 1, 0))
    def roof(back):
        return cut(box((16, 16, 8), (0, 0, 0)), box((60, 14, 20), (0, 0, 10 - back)).apply_transform(turn))
    piece = Piece(roof(0.0), [], PENDANT, None, [])
    assert '+Z' not in measured(piece, roof(.05)) and '+Z' in measured(piece, roof(.08))


def test_the_photos_own_pixels_do_not_change_what_is_seen():
    piece = block()
    hollow = cut(piece.metal, rod((3, 3, 3), (3, 3, 5), .5))
    for mm_per_px in (.02, .05, .3):
        size = round(20 / mm_per_px)
        seen = measured(replace(piece, camera=facing((size, size), mm_per_px, (size / 2, size / 2))), hollow)
        assert np.isclose(seen['photo'], np.pi / 4, rtol=.05), (mm_per_px, seen)


def test_an_edge_that_moved_over_by_a_ray_is_no_loss():
    piece = block()
    for at in (0, .013, .031):                                       # wherever the edge falls between two rays
        assert measured(piece, cut(piece.metal, box((1, 20, 20), (-8.5 + .045 + at / 100, 0, 0)))) == {}
        assert measured(piece, cut(piece.metal, box((.045, 20, 20), (at, 0, 4)))) == {}, 'a hairline in the skin'
        assert '+Z' in measured(piece, cut(piece.metal, box((.14, 12, 1), (at, 0, 4)))), 'a slit one can see'
    assert '+Z' in measured(piece, cut(piece.metal, box((1, 20, 20), (-8.35, 0, 0))))


def test_what_goes_behind_a_fine_grille_adds_up():
    """Holes of 0.3 mm, each under the limit by itself, over a floor that is taken away; slits, wherever the rays fall."""
    solid, below = box((16, 16, 4), (0, 0, 2)), box((13, 13, 6), (0, 0, 0))
    steps = np.arange(-6, 6.01, .5)
    holes = [box((.3, .3, 2), (x, y, 4)) for x in steps for y in steps]
    grille = Piece(cut(solid, *holes), [], PENDANT, photo(), [])
    (seen,) = [x for x in shown_loss.find(grille, replace(grille, metal=cut(grille.metal, below))) if x.view == '+Z']
    assert seen.patches == 1 and np.isclose(seen.area_mm2, len(holes) * .09, rtol=.05), seen.report()
    for at in (0, .013, .027, .041):
        slit = Piece(cut(solid, *[box((.14, 12, 2), (x + at, 0, 4)) for x in steps]), [], PENDANT, None, [])
        area = measured(slit, cut(slit.metal, below))['+Z']
        assert np.isclose(area, len(steps) * .14 * 12, rtol=.4), (at, area)
    narrow = Piece(cut(solid, *[box((.08, 12, 2), (x, 0, 4)) for x in steps + .02]), [], PENDANT, None, [])
    assert measured(narrow, cut(narrow.metal, below))['+Z'] > 12, 'a floor lost behind slits one ray wide'
    alone = Piece(cut(solid, *[box((.3, .3, 2), (x, 0, 4)) for x in (-4, 0, 4)]), [], PENDANT, None, [])
    (seen,) = [x for x in shown_loss.find(alone, replace(alone, metal=cut(alone.metal, below))) if x.view == '+Z']
    assert seen.patches == 3 and np.isclose(seen.area_mm2, 3 * .09, rtol=.05), 'far spots add up: ' + str(seen.report())
    one = Piece(cut(solid, box((.3, .3, 2), (0, 0, 4))), [], PENDANT, None, [])
    assert measured(one, cut(one.metal, below)) == {}, 'one such spot alone is under the limit'
    specks = Piece(cut(solid, *[box((.04, .04, 2), (x + .011, y + .013, 4)) for x in steps[::2] for y in steps[::2]]),
                   [], PENDANT, None, [])
    assert measured(specks, cut(specks.metal, below)) == {}, 'what one ray alone meets is under what an eye tells apart'


def test_each_earring_of_a_pair_is_looked_at_alone():
    """The side that faces the other earring in the file is seen on the ear; between linked castings it stays hidden."""
    one = box((10, 14, 5), (0, 0, 2.5))
    pair = trimesh.util.concatenate([one.copy().apply_translation((x, 0, 0)) for x in (-10, 10)])
    lighter = cut(pair, box((3, 8, 3), (-5, 0, 2.5)), box((3, 8, 3), (5, 0, 2.5)))
    piece = Piece(pair, [], Order('earrings', bodies=2), photo(), [])
    seen = measured(piece, lighter)
    assert set(seen) == {'-X', '+X'} and np.allclose(list(seen.values()), 24, rtol=.03), seen
    pin = ('pin', rod((-6, 0, 2.5), (6, 0, 2.5), .5))
    linked = replace(piece, order=Order('bracelet', bodies=2), findings=(pin,))
    assert measured(linked, lighter) == {}
    own = tuple(('enamel_blue', box((.2, 8.4, 3.4), (x, 0, 2.5))) for x in (-4.9, 4.9))
    assert measured(replace(piece, fills=own), lighter) == {}, 'each keeps its own enamel'


def test_the_wrist_leaves_flat_walls_free():
    """A square bangle's walls are nearest in their middle, where they have no corner."""
    square = cut(box((56, 8, 56), (0, 0, 0)), box((50, 12, 50), (0, 0, 0)))
    for order in (BANGLE, RING):
        piece = Piece(square, [], order, None, [])
        (wrist,) = shown_loss._finger(piece)
        assert (seats.trimesh_to_manifold(wrist) ^ seats.trimesh_to_manifold(square)).volume() == 0
        assert np.isclose(measured(piece, cut(square, box((4, 4, 10), (28, 0, 0))))['+X'], 40, rtol=.03)
    across = join(square, rod((-27, 0, 0), (27, 0, 0), 1))
    assert shown_loss._room(across, np.zeros(3), np.array([0, 1.0, 0])) == 0


def test_metal_that_gave_way_to_enamel_is_gone():
    piece = block()
    enamel = (('enamel_blue', box((6, 6, 1), (0, 0, 3.5))),)
    pit = cut(piece.metal, box((6, 6, 2), (0, 0, 4)))
    lost = shown_loss.find(piece, replace(piece, metal=pit, fills=enamel))
    assert {x.view for x in lost} == {'photo', '+Z'} and np.allclose([x.area_mm2 for x in lost], 36, rtol=.03)
    assert shown_loss.find(replace(piece, metal=pit, fills=enamel), replace(piece, metal=pit, fills=enamel)) == []
    flush = replace(piece, metal=box((16, 16, 4.0002), (0, 0, 2.0001)), fills=enamel)          # rounding decides which is nearer
    assert measured(flush, box((16, 16, 3.9998), (0, 0, 1.9999))) == {}


def test_many_stones_take_no_more_memory_than_few():
    def peak(count):
        pearls = [export.Stone('round', (2,), (x, 0, 5), material='pearl') for x in np.linspace(-14, 14, count)]
        piece = replace(block((30, 30, 4)), stones=pearls, camera=None)
        tracemalloc.start()
        try:
            shown_loss.find(piece, piece)
            return tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
    assert peak(14) < 1.3 * peak(2)


def test_the_report_says_which_views_were_judged():
    piece = block()
    assert shown_loss.judged(piece) == {'judged': ['photo', '+Z', '-X', '+X', '-Y', '+Y'], 'not_judged': []}
    blind = shown_loss.judged(replace(piece, camera=None))
    assert 'photo' not in blind['judged'] and 'photo' in blind['not_judged'][0]


def test_what_shows_is_kept_and_the_rest_signed_through_the_real_sign_off():
    towards = np.array([np.sin(np.pi / 4), 0, np.cos(np.pi / 4)])
    piece = Piece(cut(headed(), rod(5 * towards, 20 * towards, 1.6)), [], RING, photo((0.0, -45.0)), [])
    pitch, lighten.RULES['pitch'] = lighten.RULES['pitch'], .2       # castability, printer bar and files are the real ones
    try:
        with tempfile.TemporaryDirectory() as out:
            rep = versions.two_versions(piece, out)
            written = json.loads((Path(out) / 'versions.json').read_text())
            light = trimesh.load(next((Path(out) / 'lightweight').glob('*.stl')))
    finally:
        lighten.RULES['pitch'] = pitch
    assert rep['lightweight'], rep['lightweight_reason'] or rep['standard']['failing']
    assert written['lightweight']['castable'] and written['lightweight']['lightening']['kept_visible'][0][0]['view'] == 'photo'
    assert written['lightweight_views']['judged'][0] == 'photo'
    assert light.volume < (1 - versions.MIN_SAVING) * piece.metal.volume and not seen_by(piece, light)


def test_what_cannot_be_kept_ends_with_the_reason():
    piece, thinner = (Piece(band(BORE, r, 2.0), [], RING, photo(), []) for r in (10.5, 10.2))
    kept, rounds = versions._lightest, []
    try:
        versions._lightest = lambda p, field: (rounds.append(1) or thinner.metal, {'strategy': 'test'})
        metal, reason = versions.lighter_metal(piece)
    finally:
        versions._lightest = kept
    assert metal is None and len(rounds) == versions.KEEP_ROUNDS and 'still seen to be gone' in reason, reason


def banded(metal) -> Piece:
    return Piece(metal, [], RING, photo((.4, 0)), [], element_metal=(('shank.plain', metal),))


def test_a_plain_band_may_be_a_tenth_slimmer_and_no_more():
    """1.8 thick and 4 wide: 0.15 off the thickness and 0.2 off the width are under a tenth each."""
    piece = banded(band(BORE, 10.5, 4.0))
    assert seen_by(piece, band(BORE, 10.35, 3.8)) == set()
    assert seen_by(piece, band(BORE, 10.25, 4.0)), '14 % of the thickness'
    assert seen_by(piece, band(BORE, 10.5, 3.5)), '12 % of the width'
    assert seen_by(replace(piece, element_metal=()), band(BORE, 10.35, 3.8)), 'a piece that does not name its plain band'
    front = cut(piece.metal, cut(band(10.35, 11, 6.0), box((30, 30, 30), (0, 0, -15))))       # a step half way round
    assert seen_by(piece, front), 'an uneven change'


def test_a_slimmer_band_hides_no_fault_and_a_head_is_not_a_band():
    piece, slim = banded(band(BORE, 10.5, 4.0)), band(BORE, 10.35, 4.0)
    drill = lambda r, down: rod((0, 0, 10.5 - down), (0, 0, 13), r)  # noqa: E731  into the face of the band
    assert '+Z' in seen_by(piece, cut(slim, drill(1.0, .25))), 'a dent in a band that got slimmer'
    assert '+Z' in seen_by(piece, cut(slim, drill(.21, 1.0))), 'a new hole of 0.42'
    assert seen_by(piece, cut(slim, box((1.0, 1.0, 1.5), (0, 2.0, 10.35)))), 'a notch out of the edge'
    assert seen_by(piece, join(slim, rod((0, 0, 10.2), (0, 0, 11.3), 1.0))), 'metal that was not there before'
    head = box((6, 4, 3), (0, 0, 11.6))
    crowned = lambda b, h: join(b, h)  # noqa: E731
    with_head = Piece(crowned(piece.metal, head), [], RING, photo((.4, 0)), [],
                      element_metal=(('shank.plain', piece.metal), ('head.signet', head)))
    assert seen_by(with_head, crowned(piece.metal, box((5.7, 4, 3), (0, 0, 11.6)))), 'a slimmer head'


def _closed(sunk: float = 0.0, metal: str | None = None, colour: str = 'yellow', declared: bool = True):
    """A solid block, and the same block hollow with its way out in the face closed by a disc of its own gold."""
    block = box((8, 6, 8), (0, 0, 0))
    hollow = cut(block, box((5, 3, 5), (0, 0, 0)), rod((0, 0, 0), (0, 0, 5), 1.5))
    disc = rod((0, 0, 2.5), (0, 0, 4 - sunk), 1.495)
    if metal:
        disc.metadata['metal'] = metal
    order = Order('pendant', '18k', colour, closed_by=(('disc', 'lasered'),) if declared else ())
    standard = Piece(block, [], Order('pendant', '18k', colour), photo(), [])
    return standard, replace(standard, metal=hollow, order=order, findings=(('disc', disc),))


def test_a_declared_disc_of_the_same_gold_dressed_flush_is_metal():
    assert shown_loss.find(*_closed()) == []


def test_a_closing_disc_left_low_shows():
    assert '+Z' in {x.view for x in shown_loss.find(*_closed(sunk=0.1))}


def test_the_way_out_left_open_shows():
    standard, lighter = _closed()
    assert '+Z' in {x.view for x in shown_loss.find(standard, replace(lighter, findings=()))}


def test_steel_or_another_gold_or_an_undeclared_disc_is_not_metal():
    for made in (dict(metal='steel'), dict(metal='gold_18k_yellow', colour='white'), dict(declared=False)):
        assert '+Z' in {x.view for x in shown_loss.find(*_closed(**made))}, made
    assert shown_loss.find(*_closed(metal='gold_18k_yellow')) == []


def test_the_sheet_names_the_joint_and_a_name_that_is_no_bought_part_fails():
    _, closed = _closed()
    for findings, missing in ((closed.findings, False), ((), True)):
        with tempfile.TemporaryDirectory() as out:
            rep = checklist.sign_off(closed.metal, [], closed.order, out, photo_stones=[], findings=findings)
        assert any(r.startswith('closing plate: disc: lasered in') for r in rep['remarks']), rep['remarks']
        assert ('closed_by: disc is no bought part' in rep['failing']) == missing, rep['failing']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'{name}: ok', flush=True)
