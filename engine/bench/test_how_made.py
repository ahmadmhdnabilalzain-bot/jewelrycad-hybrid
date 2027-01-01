"""The spec sheet says how the piece is made: how many castings and bought parts, the table of parts, the steps in their
order and what ruins the piece, in plain words, from what the piece declares; a fact it lacks is said to be missing.

    uv run python engine/bench/test_how_made.py
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import manifold3d as m3d

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import export  # noqa: E402
import seats  # noqa: E402
from bench import checklist, how_made, split  # noqa: E402
from cad.bracelets import model  # noqa: E402
from bench.test_sign_off_complete import ring  # noqa: E402

MISSING = 'not stated: ask the designer'


def signed(man, order: checklist.Order, **more) -> tuple[dict, str, str, int]:
    """(report, the PDF's words, the words of the section alone, the (width, height) of each picture in the PDF)."""
    with tempfile.TemporaryDirectory() as d:
        rep = checklist.sign_off(seats.manifold_to_trimesh(man), [], order, d, photo_stones=[], **more)
        pdf = rep['files']['pdf']
        text = ' '.join(subprocess.run(['pdftotext', pdf, '-'], capture_output=True, text=True, check=True).stdout.split())
        images = subprocess.run(['pdfimages', '-list', pdf], capture_output=True, text=True, check=True).stdout
        images = [tuple(map(int, line.split()[3:5])) for line in images.splitlines()[2:]]
    assert how_made.TITLE in text and how_made.AFTER_TITLE in text, text[:2000]
    return rep, text, text.split(how_made.TITLE, 1)[1].split(how_made.AFTER_TITLE)[0], images


def squashed(text: str) -> str:
    return ''.join(text.split())


def before(text: str, *words: str) -> None:
    at = [text.find(w) for w in words]
    assert -1 not in at and at == sorted(at), (words, at, text)


def test_a_plain_ring_is_one_casting_and_says_why_one_is_enough():
    rep, text, said, images = signed(ring(1.4, width=3.0), checklist.Order('ring', inner_diameter_mm=17.35, design='band'))
    assert 'Cast in 1 piece' in said and 'One casting is enough' in said, said
    assert squashed(Path(rep['files']['stl']).name) in squashed(said), said
    before(said, 'Wax', 'Cast in 18k', 'Polish', 'Check', '750')
    assert not [w for w in ('fit the parts', 'Solder', 'Set the stones', 'hinge', 'Fit the bought') if w in said], said
    before(text, 'Estimated metal weight', how_made.TITLE, how_made.AFTER_TITLE, 'Casting and hallmark')


def test_two_soldered_parts_are_numbered_pictured_and_joined_by_name_before_the_polish():
    low = m3d.Manifold.cube([8, 8, 3], True)
    high = m3d.Manifold.cube([5, 5, 2], True).translate([0, 0, 2.5])
    parts = tuple((n, seats.manifold_to_trimesh(m)) for n, m in (('seat', low), ('crown', high)))
    rep, _, said, images = signed(low + high, checklist.Order('pendant', length_mm=8, joint='soldered', design='two'), parts=parts)
    assert 'Cast in 2 pieces (2 different)' in said, said
    for name in ('seat', 'crown'):
        assert squashed(Path(rep['files'][f'stl_{name}']).name) in squashed(said), said
    before(said, 'Cast in 18k', 'dry', 'Pre-polish', 'Solder seat to crown', 'Polish', 'Check')
    assert (900, 1020) in images, images                 # the parts picture (bench.split.apart) is in the PDF


def test_loose_bodies_with_no_castings_declared_are_a_remark_and_no_guess():
    two = m3d.Manifold.cube([6, 6, 2], True)
    rep, _, said, _ = signed(two + two.translate([12, 0, 0]), checklist.Order('pendant', length_mm=18))
    assert '2 separate pieces' in said and MISSING in said and 'Cast in 1 piece' not in said, said
    assert [n for n in rep['notes'] if n.startswith('how made:') and MISSING in n], rep['notes']


def test_the_named_bodies_of_an_assembly_are_listed_and_pictured_though_no_castings_are_declared():
    arc, arm = m3d.Manifold.cube([10, 4, 2], True), m3d.Manifold.cube([6, 4, 2], True).translate([12, 0, 0])
    assembly = model.Piece('bangle_hinged', [('arc', arc), ('arm', arm)], 0, 0, links=[('arc', 'arm')])
    rep, _, said, images = signed(arc + arm, checklist.Order('bracelet', bangle=True, length_mm=22), assembly=assembly)
    assert 'Cast in 2 pieces (2 different)' in said and 'arc' in said and 'arm' in said, said
    assert 'one STL file' in said and (900, 1020) in images, (said, images)
    assert [r for r in rep['remarks'] if r.startswith('how made: 2 loose bodies')], rep['remarks']


def data(order, **more) -> dict:
    metal = seats.manifold_to_trimesh(more.pop('man', m3d.Manifold.cube([8, 8, 2], True)))
    return how_made.build(order, metal, **more)


def words(found: dict) -> str:
    return ' '.join([found['headline'], *(str(v) for row in found['rows'] for v in row.values()),
                     *found['steps'], *found['warnings']])


def test_a_bought_pin_is_listed_with_what_orders_it_and_how_it_is_kept():
    pin = seats.manifold_to_trimesh(m3d.Manifold.cylinder(8, 0.4, 0.4, 24))
    bought = [{'item': 'hinge pin wire', 'spec': 'Ø0.80 x 8 mm, hard 18k', 'qty': 1, 'note': 'peen both ends'}]
    assembly = model.Piece('bangle_hinged', [('top', None), ('bottom', None)], 0, 0, bought=bought,
                           hinges=[SimpleNamespace(moves=('top',), removed=())],
                           notes=['fit the clasp arms into their box after casting', 'band 7 x 3 mm, plain'])
    found = data(checklist.Order('bracelet', bangle=True, length_mm=200), findings=(('hinge_pin', pin),), assembly=assembly)
    said = words(found)
    assert 'plus 1 bought or hand-made part' in said and 'Ø0.80 x 8 mm' in said and 'peen both ends' in said, said
    assert found['designer'] == ['fit the clasp arms into their box after casting'] and 'length 200 mm' in said, (found['designer'], said)
    assert 'made from wire or sheet by hand' in said and 'moves freely' in said and not found['missing'], (said, found['missing'])
    bare = data(checklist.Order('bracelet', bangle=True, length_mm=200), findings=(('hinge_pin', pin),))
    assert MISSING in words(bare) and any('hinge pin' in m for m in bare['missing']), bare['missing']


def test_stones_go_in_before_or_after_the_joint_as_the_piece_says_and_a_hardened_spring_takes_no_heat():
    low, high = m3d.Manifold.cube([8, 8, 3], True), m3d.Manifold.cube([5, 5, 2], True).translate([0, 0, 2.5])
    parts = tuple((n, seats.manifold_to_trimesh(m)) for n, m in (('seat', low), ('crown', high)))
    order = checklist.Order('pendant', length_mm=8, joint='soldered')
    stones = [export.Stone('round', (2.0, 2.0), (0, 0, 2), setting='bezel', extra={'set_before': 'crown'}),
              export.Stone('oval', (3.0, 2.0), (0, 0, 4), setting='claw')]
    spring = SimpleNamespace(state='hardened')
    assembly = model.Piece('locket', [], 0, 0, closures=[SimpleNamespace(name='clasp', spring=spring, moves=('crown',))])
    found = data(order, man=low + high, plan=split.given_plan(order, parts), stones=stones, assembly=assembly)
    said = ' '.join(found['steps'])
    before(said, '1 round', 'Solder seat to crown', 'Harden', 'Polish', '1 oval')
    assert any('no heat' in w.lower() and 'clasp' in w for w in found['warnings']), found['warnings']
    assert any('heat shield' in w for w in found['warnings']), found['warnings']


def test_a_part_soldered_on_goes_in_before_any_stone_and_a_long_note_is_not_repeated():
    post = seats.manifold_to_trimesh(m3d.Manifold.cylinder(11, 0.45, 0.45, 24))
    note = 'solder each post 0.5 mm deep in its button, then a small fillet all round'
    backs = 'bought, not cast: 2 posts and their 2 screw backs from one maker'
    found = data(checklist.Order('earrings', bodies=2, length_mm=8), stones=[export.Stone('round', (6.5,), (0, 0, 1))],
                 findings=(('screw_post_L', post), ('screw_post_R', post)), remarks=(backs, note))
    steps = ' '.join(found['steps'])
    before(steps, '2 x screw post', 'Polish', 'Set the stones')
    assert note not in steps and note in found['designer'] and not found['missing'], (steps, found['missing'])
    assert 'shown in the model' in found['headline'], found['headline']      # the designer's lines name more to buy
    pins = data(checklist.Order('ring', inner_diameter_mm=18), findings=(('pin left', post), ('pin right', post)),
                remarks=('Join: 1. Pins in. 2. Fix each pin by laser.', 'WEIGHT: 12 g, with feeders the caster works out.'))
    steps = ' '.join(pins['steps'])
    assert steps.count('pin left') == 1 and 'Fix each pin' not in steps and 'WEIGHT' not in steps, steps
    assert "designer's order" in steps and 'by heat' not in steps, steps
    washer = data(checklist.Order('ring', inner_diameter_mm=18), findings=(('washer', post),),
                  remarks=('Put the washer on the bezel. Then laser the pin.',))
    assert 'by heat' not in ' '.join(washer['steps']), washer['steps']


def test_a_thread_holds_its_parts_a_hardening_asked_for_is_a_step_and_a_bangle_has_its_size():
    rod = seats.manifold_to_trimesh(m3d.Manifold.cylinder(12, 0.9, 0.9, 24))
    thread = SimpleNamespace(name='screw of endbar_left', moves=('endbar_left',), holds='thread', spring=None,
                             thread=SimpleNamespace(male='barpin_left'))
    assembly = model.Piece('bangle_hinged', [], 58.0, 58.0, closures=[thread])
    found = data(checklist.Order('bracelet', bangle=True), findings=(('barpin_left', rod),), assembly=assembly,
                 stones=[export.Stone('cabochon', (4.0, 3.0), (0, 0, 1), material='ruby_cz', setting='bezel')],
                 remarks=('Clasp box: age hardening is NOT optional. All soldering first, then harden, then polish.',))
    steps = ' '.join(found['steps'])
    before(steps, 'Harden', 'Polish.', 'ruby cz')
    assert 'screw thread' in words(found) and 'inner size 58 mm' in steps and not found['missing'], (steps, found['missing'])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
