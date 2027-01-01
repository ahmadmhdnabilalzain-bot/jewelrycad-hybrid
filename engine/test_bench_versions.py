"""Run: uv run python engine/test_bench_versions.py (two versions of a finished piece: a heavy band gives up gold and
both files pass the same sign-off rules; a thin one stays one version with the reason; stones are weighed apart)."""
import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import export  # noqa: E402
from bench import split, versions  # noqa: E402
from bench.camera import facing  # noqa: E402
from bench.checklist import Order  # noqa: E402
from bench.piece import Piece  # noqa: E402
from jeweller import factory  # noqa: E402


def band(r_out: float, width: float) -> Piece:
    """A plain US 7 band: finger axis +Y."""
    metal = trimesh.creation.annulus(r_min=8.675, r_max=r_out, height=width, sections=192)
    metal.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    order = Order('ring', '18k', inner_diameter_mm=17.35, design='band')
    return Piece(metal, [], order, facing((100, 100), 0.1, (50, 50)), [])


def test_weights_are_marked_and_add_up():
    w = versions.weights(10.0, 0.5)
    assert w['total_g'] == 10.5 and w['polished_g'] == 9.775 and w['melt_g'] == [20.0, 22.0]
    assert w['polished_g_range'] == [9.7, 9.85] and set(versions.SOURCES) == {'polished_g', 'melt_g'}


def test_stones_are_zirconia_unless_they_say_otherwise():
    stone = export.Stone('round', (3.0,), (0, 0, 0))
    cz, diamond = versions.stones_grams([stone], 'cz'), versions.stones_grams([stone], 'diamond')
    assert cz > diamond * 1.5, (cz, diamond)  # zirconia is that much denser
    named = export.Stone('round', (3.0,), (0, 0, 0), material='pink_sapphire')
    assert versions.stones_grams([named], 'cz') == versions.stones_grams([named], 'diamond')


def test_a_lighter_version_keeps_the_stones_of_the_standard():
    row = [export.Stone('round', (1.2,), (i * 1.5, 0, 0)) for i in range(4)]
    assert versions.stones_changed(row, row[::-1]) is None and versions.stones_changed([], []) is None
    nudged = [replace(row[0], position=(0.02, 0, 0)), *row[1:]]
    assert versions.stones_changed(row, nudged) is None
    assert '3 stones, the standard 4' in versions.stones_changed(row, row[:3])
    assert 'has no twin' in versions.stones_changed(row, [replace(row[0], position=(0, 0.3, 0)), *row[1:]])
    assert 'has no twin' in versions.stones_changed(row, [replace(row[0], size_mm=(1.1,)), *row[1:]])
    piece = replace(band(10.5, 4.0), stones=row)
    try:
        versions.lightweight(piece, {'castable': True}, 'unused', lighter=replace(piece, stones=row[:3]))
    except ValueError as e:
        assert 'reuse the layout' in str(e)
    else:
        raise AssertionError('another set of stones was taken as the lighter version')


def test_a_thin_band_is_one_version_with_the_reason(tmp):
    rep = versions.two_versions(band(9.9, 2.5), tmp)
    assert rep['standard']['castable'], rep['standard']['failing']
    assert rep['lightweight'] is None and rep['lightweight_reason'], rep
    assert not (tmp / 'lightweight').exists() and json.loads((tmp / 'versions.json').read_text())['lightweight'] is None


def test_the_builders_own_lighter_piece_is_signed_like_the_standard(tmp):
    enamel = trimesh.creation.annulus(r_min=10.51, r_max=10.8, height=1.5, sections=192)
    enamel.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    heavy, light = (replace(band(r, 4.0), fills=(('enamel_blue', enamel),), remarks=('fire the enamel after casting',))
                    for r in (10.5, 10.45))
    rep = versions.two_versions(heavy, tmp, lighter=light)
    assert rep['standard']['castable'] and rep['lightweight']['castable'], rep['standard']['failing']
    assert rep['lightweight']['grams'] < rep['standard']['grams'] and rep['lightweight']['lightening']['strategy'] == 'built lighter'
    for v in (rep['standard'], rep['lightweight']):
        low, high = v['weight']['enamel_g_estimate']
        assert np.isclose(low, enamel.volume * .0024, atol=.01) and high > low
        assert v['weight']['total_g'] == v['weight']['cast_g'] and v['remarks'] == ['fire the enamel after casting']
    none = versions.lightweight(heavy, rep['standard'], tmp / 'same', lighter=heavy)
    assert none[0] is None and '0.0 %' in none[1]


def test_a_small_saving_is_offered_and_said_and_a_bigger_piece_is_not(tmp):
    """Founder row 122: a light version is offered also where it saves little, with the grams and the percent."""
    heavy, light = band(10.5, 4.0), band(10.492, 4.0)                  # under 1 % of the gold
    rep, reason = versions.lightweight(heavy, {'castable': True}, tmp, lighter=light)
    assert rep, reason
    how = rep['lightening']
    assert 0 < how['saved_pct'] < 100 * versions.MIN_SAVING and 0 < how['saved_g'] < .1, how
    assert f"{how['saved_g']:.2f} g" in how['says'] and '%' in how['says'] and 'very little' in how['says'], how
    for worse in (heavy, band(10.55, 4.0)):                            # nothing comes out, or gold goes in
        rep, reason = versions.lightweight(heavy, {'castable': True}, tmp, lighter=worse)
        assert rep is None and 'saves' in reason, (rep, reason)


def test_the_number_and_the_sentence_say_the_same_share_where_a_part_is_bought(tmp):
    """The signet: 37.6 in saved_pct, 36.7 % in the words beside it. The one share is of the finished piece's grams."""
    post = trimesh.creation.cylinder(radius=1.0, height=8.0, transform=trimesh.transformations.translation_matrix((0, 0, 20)))
    heavy, light = (replace(band(r, 4.0), findings=(('post', post),)) for r in (10.5, 10.45))
    bought = split.bought_parts(heavy.order, heavy.metal, heavy.findings)[0]
    kept = versions.checklist.sign_off
    versions.checklist.sign_off = lambda *_, **__: {'castable': True, 'failing': [], 'grams': 5.0, 'bought_g': bought}
    try:
        (tmp / 'lightweight').mkdir()
        rep, reason = versions.lightweight(heavy, {'castable': True}, tmp, lighter=light)
    finally:
        versions.checklist.sign_off = kept
    assert rep, reason
    how = rep['lightening']
    assert f"({how['saved_pct']:.1f} %)" in how['says'], how
    finished = 5.0 + bought + how['saved_g']                      # the standard's: its casting and its bought post
    assert abs(how['saved_pct'] - 100 * how['saved_g'] / finished) < 0.2, how


def test_a_builder_that_can_take_nothing_out_ends_in_words_not_in_an_error(tmp):
    """A station bracelet has no lighter build: the builder hands back the same piece. Where the checker's own hollowing
    finds nothing either, the light version is the signed standard's own files and says so in words. Where it does find
    gold, an unchanged piece is still refused."""
    thin, heavy = band(9.9, 2.5), band(10.5, 4.0)
    rep = versions.two_versions(thin, tmp, lighter=thin)
    light, std = rep['lightweight'], rep['standard']
    assert std['castable'] and light and rep['lightweight_reason'] is None, rep['lightweight_reason']
    assert light['castable'] and light['grams'] == std['grams']
    how = light['lightening']
    assert how['says'] == versions.NOTHING_LIGHTER == 'nothing to take out without it being seen or too thin', how
    assert how['saved_g'] == 0 and set(light['files']) == set(std['files'])
    for key, path in light['files'].items():
        assert Path(path).is_relative_to(tmp / 'lightweight') and Path(path).exists(), (key, path)
        if Path(path).is_file():
            assert Path(path).read_bytes() == Path(std['files'][key]).read_bytes(), key
    page = factory.page(thin, std, light, None, '')
    assert versions.NOTHING_LIGHTER in page and 'No lightweight version' not in page, page[:600]
    assert versions.NOTHING_LIGHTER not in factory.page(thin, std, light | {'lightening': {'strategy': 'built lighter', 'says': 'saves 0.10 g'}}, None, '')
    refused, reason = versions.lightweight(heavy, {'castable': True}, tmp / 'lazy', lighter=heavy)
    assert refused is None and '0.0 %' in reason, ('a lazy build passed', reason)


def test_the_reading_brings_the_designers_notes_and_changes_nothing_else(tmp):
    """bench.standard only tells: with the reading's elements its lines are added to the notes, and that is all."""
    lattice = [{'name': 'openwork.lattice', 'technique': 'openwork.lattice'}]
    bare = versions.standard(band(9.9, 2.5), tmp / 'bare')
    told = versions.standard(band(9.9, 2.5), tmp / 'told', elements=lattice)
    said = [n for n in told['notes'] if n.startswith('standard:')]
    assert any('openings_per_cm2' in n for n in said), told['notes']
    assert not any(n.startswith('standard:') for n in bare['notes']), bare['notes']
    assert [n for n in told['notes'] if n not in said] == bare['notes']
    assert (told['castable'], told['failing']) == (bare['castable'], bare['failing'])


def test_the_lighter_version_is_told_the_designers_notes_too(tmp):
    lattice = [{'name': 'openwork.lattice', 'technique': 'openwork.lattice'}]
    heavy, light = band(10.5, 4.0), band(10.45, 4.0)     # 0.05: a thinner band that does not show
    light_rep, reason = versions.lightweight(heavy, {'castable': True, 'grams': 99.0}, tmp, lighter=light, elements=lattice)
    assert light_rep and any(n.startswith('standard: ') for n in light_rep['notes']), (light_rep, reason)


def test_a_heavy_band_gives_a_lighter_signed_version(tmp):
    piece = band(12.0, 7.0)
    rep = versions.two_versions(piece, tmp)
    assert rep['standard']['castable'], rep['standard']['failing']
    light = rep['lightweight']
    assert light, rep['lightweight_reason']
    assert light['castable'] and light['weight']['cast_g'] < rep['standard']['weight']['cast_g']
    assert light['lightening']['saved_pct'] >= 100 * versions.MIN_SAVING
    for name in ('standard', 'lightweight'):
        assert list((tmp / name).glob('*.stl')) and list((tmp / name).glob('*.3dm')), name
    out = trimesh.load(rep['lightweight']['files']['stl'])
    assert out.is_watertight and np.allclose(np.ptp(out.bounds, 0), np.ptp(piece.metal.bounds, 0), atol=0.05)


def test_the_lighter_version_is_judged_with_its_own_set_claws(tmp):
    """The gold taken out of the metal is taken out of the form with the claws pushed over too; what they add stays."""
    piece = band(10.5, 6.0)
    claw = trimesh.creation.box((1, 1, 1), trimesh.transformations.translation_matrix((0, 0, 10.9)))
    piece = replace(piece, as_set=trimesh.boolean.union([piece.metal, claw], engine='manifold'))
    lighter = band(10.0, 6.0).metal
    kept = (versions.lighter_metal, versions.checklist.sign_off)
    seen = []

    def sign_off(metal, *_, as_set, **__):
        seen.append((metal, as_set))
        return {'castable': False, 'failing': ['stop here'], 'grams': 1.0}

    try:
        versions.lighter_metal = lambda p: (lighter, {'strategy': 'test', 'saved_pct': 10.0})
        versions.checklist.sign_off = sign_off
        (tmp / 'lightweight').mkdir()
        versions.lightweight(piece, {'castable': True}, tmp)
    finally:
        versions.lighter_metal, versions.checklist.sign_off = kept
    (metal, as_set), = seen
    assert metal is lighter
    extra = piece.as_set.volume - piece.metal.volume
    assert abs(as_set.volume - lighter.volume - extra) < 0.02 * lighter.volume, (as_set.volume, lighter.volume, extra)


def test_the_intake_says_before_payment_whether_a_light_version_is_possible():
    ask = lambda w, t, karat='18k', inner=17.35: versions.light_option(karat, inner, w, t, plain_flat_band=True)  # noqa: E731
    assert ask(4.0, 1.7).answer == 'yes' and ask(3.0, 1.2, inner=14.0).answer == ask(6.0, 2.4, inner=22.0).answer == 'yes'
    assert ask(2.0, 1.7).answer == 'no' and 'wide' in ask(2.0, 1.7).reason
    assert ask(4.0, 1.0).answer == 'no' and 'thick' in ask(4.0, 1.0).reason
    assert ask(2.0, 1.7, karat='22k').answer == 'no'                                       # its floors are higher still
    for unmeasured in (ask(2.5, 1.7), ask(8.0, 1.7), ask(4.0, 1.15), ask(4.0, 2.6), ask(4.0, 1.7, inner=23.0),
                       ask(4.0, 1.7, karat='22k')):
        assert unmeasured.answer == 'design', unmeasured
    assert versions.light_option('18k').answer == 'design'                                 # not a plain band
    try:
        versions.light_option('18k', 17.35, None, 1.7, plain_flat_band=True)
    except ValueError:
        pass
    else:
        raise AssertionError('a band without its width was answered')


def test_what_the_intake_promises_comes_out_and_what_it_refuses_does_not():
    """The corners of the sizes, built and lightened for real."""
    for inner, width, thick in ((14.0, 3.0, 1.2), (22.0, 6.0, 2.4), (17.35, 2.0, 1.7)):
        m = trimesh.creation.annulus(inner / 2, inner / 2 + thick, width, sections=256)
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        metal, how = versions.lighter_metal(Piece(m, [], Order('ring', '18k', inner_diameter_mm=inner), None, []))
        said = versions.light_option('18k', inner, width, thick, plain_flat_band=True).answer
        assert said == ('yes' if metal is not None else 'no'), (inner, width, thick, said, how)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            with tempfile.TemporaryDirectory() as t:
                test(*([Path(t)] if test.__code__.co_argcount else []))
            print(f'{name}: ok', flush=True)
