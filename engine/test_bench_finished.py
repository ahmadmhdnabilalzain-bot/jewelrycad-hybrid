"""The index of finished pieces is read from their folders (brief 23, A5). Run: python test_bench_finished.py"""
from __future__ import annotations

import contextlib
import json
import tempfile
from pathlib import Path

from bench import (
    checklist,
    finished,
    judging,
    vocabulary,
)


SHAPE = 'f' * 16


def card(passed: bool) -> dict:
    element = {'grade': 'SAME', 'main': True, 'element': 'band', 'photo': 'a band', 'build': 'a band'}
    elements = [element] * judging.MIN_ELEMENTS + ([] if passed else [element | {'grade': 'WRONG'}])
    return judging.block(judging.tally([{'elements': elements, 'worst': str(i), 'same_piece': passed}
                                        for i in range(judging.READERS)])) | {'build': SHAPE}


@contextlib.contextmanager
def pieces_in(files: dict[str, dict[str, str]], stamped: bool = True):
    """A temporary pieces folder holding the given files, in place of the real one."""
    real = finished.PIECES
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'agent/pieces'
        root.mkdir(parents=True)
        for piece, contents in files.items():
            (root / piece).mkdir()
            for name, text in contents.items():
                if name == 'sign_off.json' and text != '{':             # signed under the rules as they are now
                    data = json.loads(text)
                    text = json.dumps({'rules': checklist.rules_version()} | data if stamped else data)
                (root / piece / name).write_text(text, encoding='utf-8')
        finished.PIECES = root
        try:
            yield root
        finally:
            finished.PIECES = real


def by_id() -> dict[str, finished.Finished]:
    return {p.id: p for p in finished.index()}


def test_every_piece_is_indexed_with_a_family():
    found = by_id()
    folders = {f.name for f in finished.PIECES.iterdir() if (f / 'NOTES.md').is_file()}
    assert folders and folders <= set(found), folders - set(found)
    assert not [i for i, p in found.items() if p.family not in finished.FAMILY_WORDS]
    assert not [i for i, p in found.items() if not p.elements <= set(vocabulary.parts())]


def test_every_line_can_be_opened():
    for piece in finished.index():
        assert len(piece.hard) <= 3, piece.id
        for line in (piece.title, *piece.hard):
            name, n = line.where.rsplit(':', 1)
            text = (finished.ROOT / name).read_text(encoding='utf-8').splitlines()
            assert line.text and 1 <= int(n) <= len(text), (piece.id, line.where)


def test_a_left_out_piece_stays_out_however_it_is_written():
    assert 'CB04' not in {p.id for p in finished.index(('cb04',))}


def test_a_build_of_a_sealed_design_is_never_offered():
    offered = [p.id for p, _ in finished.most_like('necklace', {'motif.butterfly', 'pave.bead_set'}, n=10)]
    assert 'H5' not in offered, offered


def test_facts_read_in_the_notes():
    found = by_id()
    assert found['rg158'].castable is True
    assert found['rg158'].family == 'ring' and 'shank.split' in found['rg158'].elements
    sunflower = found['sunflower']
    assert sunflower.judged == 'not the same piece' and found['CB17'].castable is False     # signed castable since 31 December, and not the same piece
    assert {'filigree', 'twisted_wire.rope', 'granulation'} <= sunflower.elements
    assert {'bench.wires', 'seats'} <= set(sunflower.tools)
    assert found['H5'].family == 'necklace' and 'cad.heads' in found['H5'].tools
    assert found['met446732'].family == found['CB21'].family == 'bracelet'
    assert found['neck10010'].family == 'pendant' and found['N6'].family == 'earring'
    assert found['N7'].judged == 'not judged by the card' and found['N7'].castable is False
    assert 'cad.bracelets.seat' in found['CB23'].tools and 'joints.hinge' in found['CB23'].tools   # named, no build.py
    assert 'bench.crevices' not in found['met238030'].tools
    assert not finished.EVERY_BUILD & {t for p in found.values() for t in p.tools}


def test_the_verdict_is_the_one_of_the_record():
    """Read from the records themselves: a piece that is judged again must not need a new test."""
    said, found = {True: 'same piece', False: 'not the same piece', None: 'not judged by the card'}, by_id()
    seen = set()
    for piece in found.values():
        path = finished.PIECES / piece.id / 'sign_off.json'
        judged = json.loads(path.read_text()).get('judged') if path.exists() else None
        if path.exists() and not (isinstance(judged, dict) and 'same_piece' not in judged):
            seen.add(judged and judged['same_piece'])
            assert piece.judged == said[judged and judged['same_piece'] and judging.recount(judged)], piece.id   # today's rule
    assert seen >= {True, False}


NOTES = """# A wide signet ring with milgrain, no filigree
1. Counted on the photo: a split band and a halo. There are no granules.
2. Still differs: the edge is soft.
3. Judged by hand: NOT the same piece.
4. Second round, three readers: same piece, 3 of 3.
"""


def test_a_new_piece_is_found_and_without_hides_it():
    with pieces_in({'new1': {'NOTES.md': NOTES, 'sign_off.json': json.dumps({'standard': {'castable': True}})}}):
        (piece,) = finished.index()
        assert piece.id == 'new1' and piece.family == 'ring' and piece.castable is True
        assert {'milgrain', 'shank.split', 'head.halo'} <= piece.elements
        assert not {'filigree', 'granulation'} & piece.elements
        assert piece.judged == 'not judged by the card'                 # prose is no verdict
        assert [x.where for x in piece.hard] == ['agent/pieces/new1/NOTES.md:3']
        assert finished.index(without=('new1',)) == []
        assert finished.most_like('ring', {'milgrain'}, without=('new1',)) == []


def piece_of(family: str, said: str, passed: bool, hard: int = 0) -> dict[str, str]:
    differs = ''.join(f'Still differs: edge {i}.\n' for i in range(hard))
    return {'NOTES.md': f'# A {family}\nIt has {said}.\n{differs}',
            'sign_off.json': json.dumps({'castable': True, 'judged': card(passed)})}


def ranked(family: str, elements: set[str], n: int = 3) -> list[str]:
    return [p.id for p, _ in finished.most_like(family, elements, n=n)]


def test_a_rare_shared_part_outweighs_a_common_one():
    ring = lambda said: piece_of('ring', said, passed=True)
    with pieces_in({'a': ring('milgrain'), 'b': ring('milgrain'), 'c': ring('granulation'), 'd': ring('nothing')}):
        found = finished.most_like('ring', {'milgrain', 'granulation'}, n=4)
        assert [(p.id, shared) for p, shared in found] == [
            ('c', ('granulation',)), ('a', ('milgrain',)), ('b', ('milgrain',))]


def test_passed_pieces_come_first_then_one_lesson():
    with pieces_in({'refused_near': piece_of('ring', 'milgrain and granulation', passed=False, hard=1),
                    'refused_far': piece_of('ring', 'milgrain', passed=False, hard=3),
                    'refused_mute': piece_of('ring', 'milgrain and granulation', passed=False),
                    'passed': piece_of('pendant', 'milgrain', passed=True)}):
        assert ranked('ring', {'milgrain', 'granulation'}, n=4) == ['passed', 'refused_near']
        assert ranked('ring', {'milgrain'}, n=1) == ['passed']


def test_the_shared_element_weighs_more_than_the_family():
    with pieces_in({'ring_bare': piece_of('ring', 'nothing', passed=True),
                    'pendant_shares': piece_of('pendant', 'milgrain', passed=True),
                    'ring_refused': piece_of('ring', 'granulation', passed=False, hard=1)}):
        assert ranked('ring', {'milgrain'}) == ['pendant_shares']
        assert ranked('ring', {'granulation'}) == ['ring_refused']      # nothing passed shares it: the lesson alone
        assert ranked('ring', set()) == []


def test_family_then_lessons_order_equal_shares():
    with pieces_in({'a_pendant': piece_of('pendant', 'milgrain', passed=True, hard=2),
                    'b_ring': piece_of('ring', 'milgrain', passed=True),
                    'c_ring': piece_of('ring', 'milgrain', passed=True, hard=1)}):
        assert ranked('ring', {'milgrain'}) == ['c_ring', 'b_ring', 'a_pendant']


def test_the_card_block_and_the_weight_are_read():
    by_hand = {'same_piece': True, 'by': 'by hand'}
    sides = {f'standard {side}': {'one_earring_cast_g': 1.5} for side in ('left', 'right')}
    with pieces_in({'a': {'sign_off.json': json.dumps({'judged': card(False), 'standard': {'grams': 4.2}})},
                    'b': {'sign_off.json': json.dumps(sides)},
                    'c': {'sign_off.json': json.dumps({'judged': by_hand, 'same_piece': True})}}):
        a, b, c = finished.index()
        assert (a.judged, a.grams, b.grams, c.grams) == ('not the same piece', 4.2, 3.0, None)
        assert c.judged == 'not judged by the card'


def test_every_card_block_of_the_folders_agrees_with_its_count():
    checked = 0
    for path in sorted(finished.PIECES.glob('*/sign_off.json')):
        judged = json.loads(path.read_text(encoding='utf-8')).get('judged')
        if judged is None:
            continue
        judging.check(judged, str(path))
        assert {'card', 'date', 'round', 'yes', 'of', 'same_piece', 'wrong', 'weak'} <= set(judged), path
        checked += 1
    assert checked


def test_a_withdrawn_piece_is_neither_castable_nor_offered():
    signed = {'castable': True, 'judged': card(True)}
    gone = signed | {'withdrawn': {'reason': 'the claws changed'}}
    notes = '# A ring\nIt has milgrain.\n'
    with pieces_in({name: {'NOTES.md': notes, 'sign_off.json': json.dumps(data)}
                    for name, data in (('gone', gone), ('kept', signed))}):
        assert [(p.castable, p.withdrawn) for p in finished.index()] == [(None, 'the claws changed'), (True, None)]
        assert ranked('ring', {'milgrain'}) == ['kept']
    assert not [p.id for p in finished.index() if p.withdrawn and p.castable is True]


def test_a_record_signed_under_other_rules_is_no_verdict():
    signed = {'castable': True, 'grams': 2.0, 'judged': card(True), 'lightweight_reason': 'no lighter safe option'}
    for old in (signed, signed | {'rules': 'other'}):
        with pieces_in({'CB02': {'sign_off.json': json.dumps(old)}}, stamped=False):
            (piece,) = finished.index()
            assert piece.outdated and piece.withdrawn is None, piece
            assert finished.hard_set_score()[finished.DONE] == [] and 'CB02' in finished.hard_set_score()[finished.NOT_SIGNED]
    with pieces_in({'ringx': {'sign_off.json': json.dumps(signed)}}, stamped=False):
        assert finished.public_table().splitlines()[4].startswith('| ringx | not signed | outdated, sign again |')


def test_a_record_signed_under_these_rules_stands():
    with pieces_in({'new1': {'NOTES.md': NOTES, 'sign_off.json': json.dumps({'castable': True})}}):
        assert not finished.index()[0].outdated


def test_the_score_of_the_hard_set_comes_from_the_blocks():
    signed = {'castable': True, 'grams': 2.0, 'shape': SHAPE, 'judged': card(True),
              'lightweight_reason': 'no lighter safe option'}
    files = {'CB02': signed, 'CB03': signed | {'judged': card(False)}, 'CB04': signed | {'withdrawn': {'reason': 'x'}}}
    with pieces_in({name: {'sign_off.json': json.dumps(data)} for name, data in files.items()}):
        score = finished.hard_set_score()
    assert score[finished.DONE] == ['CB02'] and score[finished.CASTABLE_ONLY] == ['CB03']
    assert {'CB01', 'CB04'} <= set(score[finished.NOT_SIGNED])
    assert sum(map(len, score.values())) == 20
    one_weight = {'CB02': {'castable': True, 'shape': SHAPE, 'judged': card(True)}, 'CB03': signed | {'grams': 20.0}}
    with pieces_in({name: {'sign_off.json': json.dumps(data)} for name, data in one_weight.items()}):
        assert finished.hard_set_score()[finished.ONE_WEIGHT] == ['CB02', 'CB03'], 'a heavy piece needs its lighter version'


def test_a_verdict_is_counted_only_for_the_shape_it_was_given_for():
    signed = {'castable': True, 'grams': 2.0, 'shape': SHAPE, 'judged': card(True), 'lightweight_reason': 'x'}
    no_shape = {k: v for k, v in signed.items() if k != 'shape'}            # signed before shapes were recorded
    score = score_of({'CB02': signed, 'CB03': no_shape, 'CB04': signed | {'shape': '0' * 16}})
    assert score[finished.DONE] == ['CB02']
    assert score[finished.UNTIED] == ['CB03', 'CB04']
    with pieces_in({'a': {'sign_off.json': json.dumps(no_shape)}}):
        assert by_id()['a'].judged == 'same piece'                 # still what the readers said, and offered as that


def pair(version: str, left: bool, right: bool) -> dict:
    return {f'{version} left': {'castable': left}, f'{version} right': {'castable': right}}


def score_of(signed: dict[str, dict]) -> dict[str, list[str]]:
    with pieces_in({name: {'sign_off.json': json.dumps(data)} for name, data in signed.items()}):
        return finished.hard_set_score()


def test_a_pair_is_done_only_with_both_sides():
    judged = {'shape': SHAPE, 'judged': card(True)}
    both = judged | pair('standard', True, True)
    score = score_of({'CB02': both | pair('lightweight', True, True),
                      'CB03': both | pair('lightweight', True, False),
                      'CB04': both | {'lightweight left': {'castable': True}, 'lightweight_reason': 'x'},
                      'CB05': judged | pair('standard', True, False) | pair('lightweight', True, True),
                      'CB06': judged | {'castable': True, 'standard left': {'castable': True}}})
    assert score[finished.DONE] == ['CB02']
    assert score[finished.ONE_WEIGHT] == ['CB03', 'CB04']
    assert {'CB05', 'CB06'} <= set(score[finished.NOT_SIGNED])
    assert finished._both_weights(by_id()['CB18'])                     # the real pair


def test_a_broken_side_is_named():
    try:
        score_of({'CB02': {'standard left': {'castable': 'yes'}, 'standard right': {'castable': True}}})
    except ValueError as e:
        assert 'CB02/sign_off.json: standard left.castable' in str(e)
    else:
        raise AssertionError('a castable of "yes" was accepted')


def test_the_public_table_is_read_from_the_records():
    light = {'castable': True, 'grams': 0.8}
    signed = {'castable': True, 'grams': 1.0, 'shape': SHAPE, 'judged': card(True), 'lightweight': light,
              'machines': {'printers': {'a': {'answer': 'yes'}, 'b': {'answer': 'no'}}, 'casters': {}}}
    files = {'ringx': signed, 'ringy': {'castable': False, 'failing': ['flow: thin'], 'withdrawn': {'reason': 'x'},
                       'lightweight_reason': 'the standard does not pass'},
             'CB02': signed, 'met1': signed}
    with pieces_in({name: {'sign_off.json': json.dumps(data)} for name, data in files.items()}):
        lines = finished.public_table().splitlines()
    assert lines[0] == 'public pieces: 2; done 1, standard only 0, judged, shape unknown 0, castable only 0, not signed 1'
    assert lines[4].startswith('| ringx | done | yes | 1 | 0.8 | 1/2 | - | 3/3 | yes |'), lines[4]
    assert lines[5].startswith('| ringy | not signed | withdrawn | - | not signed |') and 'flow: thin' in lines[5]


def test_the_museum_pieces_are_in_the_table():
    signed = {'castable': True, 'grams': 2.0, 'shape': SHAPE, 'judged': card(True),
              'lightweight_reason': 'no lighter safe option'}
    files = {name: {'sign_off.json': json.dumps(signed)} for name in ('CB02', 'met1')}
    files['met2'] = {'build.py': ''}                                   # nothing signed: still part of the set
    with pieces_in(files):
        assert finished.museum_score() == {finished.DONE: ['met1'], finished.ONE_WEIGHT: [], finished.UNTIED: [], finished.CASTABLE_ONLY: [],
                                           finished.NOT_SIGNED: ['met2']}
        header, done, _, _, _, not_signed = finished.score_table().splitlines()
    assert header.endswith('museum pieces: 2')
    assert done.split()[:2] == ['done', '2'] and done.endswith('CB02  met1 (museum)')
    assert not_signed.endswith('met2 (museum)')


def test_a_broken_file_is_named():
    with pieces_in({'bad': {'sign_off.json': '{'}}):
        try:
            finished.index()
        except ValueError as e:
            assert 'bad/sign_off.json' in str(e)
        else:
            raise AssertionError('broken JSON was accepted')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print(name, 'ok')
    print()
    for p in finished.index():
        print(f'{p.id:11} {p.family or "-":9} {p.castable!s:5} {p.judged:19}\n    tools: {" ".join(p.tools)}\n'
              f'    elements: {" ".join(sorted(p.elements))}')
