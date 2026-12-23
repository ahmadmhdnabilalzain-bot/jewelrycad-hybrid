"""The judge's card, the reading of an answer and the rule.  python engine/bench/test_judging.py"""
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import judging, look

# after what readers answered on the signet of agent/JUDGE.md: the designer's own file, and the same file blurred by 0.12 mm
TRUE = """SAME | main | signet outline | broad head | the same
WEAK | main | wolf head | crisp fangs | same profile, softer
SAME | main | border of square blocks | 40 blocks | the same
SAME | main | band | plain, flat | the same
SAME | minor | shoulder scrolls | two | the same
EXTRA | minor | relief on the far shoulder | clean | a strip shows past the edge
WORST: deepen the shield"""
TRUE_AGAIN = TRUE.replace('deepen the shield', 'nothing')              # a second reader of the same build
MELTED = """**SAME** | main | signet outline | broad head | the same
WRONG | main | border | square blocks | a row of round beads
SAME | main | band | plain, flat | the same
WEAK | minor | rays | thin lines | soft ones
SAME | minor | shoulder scrolls | two | the same
SAME | minor | shield | flat field | the same
WORST: re-cut the border"""
SIX = '\n'.join(f'SAME | main | element {i} | there | the same' for i in range(6))


def test_one_readers_open_remark_holds_the_piece_whatever_the_count():
    claw = SIX + '\nMISSING | minor | claw | four claws | three\nWORST: set the fourth claw'
    got = judging.tally([SIX, SIX.replace('the same', 'alike'), claw])
    assert got['yes'] == 3 and got['same_piece'] is False, got
    assert [(r['id'], r['element']) for r in got['remarks']] == [('3.7', 'claw')]
    assert judging.tally([SIX, SIX.replace('the same', 'alike')])['same_piece']


def test_a_remark_is_closed_only_by_its_judge_and_a_fresh_reading_does_not_wipe_it():
    claw = SIX + '\nMISSING | minor | claw | four claws | three\nWORST: set the fourth claw'
    clean = [SIX, SIX.replace('the same', 'alike')]
    said = {'date': '2026-12-23', 'finish': 'as delivered'}
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / 'sign_off.json'
        path.write_text('{}', encoding='utf-8')
        assert not judging.record(path, judging.tally([*clean, claw]), round=1, build='a', **said)['same_piece']
        again = judging.record(path, judging.tally(clean), round=2, build='b', **said)
        assert not again['same_piece'] and [r['id'] for r in again['remarks']] == ['held 1/3.7'], again
        for bad in ({'reply': 'GONE', 'build': 'a', 'shown': 'x.jpg'}, {'reply': 'GONE', 'build': 'b'},
                    {'reply': 'ACCEPT', 'build': 'b'}, {'reply': 'fine by me', 'build': 'b'}):
            try:
                judging.settle(path, 'held 1/3.7', **bad)
                raise AssertionError(f'{bad} closed a remark')
            except ValueError:
                pass
        assert not judging.settle(path, 'held 1/3.7', 'STILL three claws', build='b')['same_piece']
        done = judging.settle(path, 'held 1/3.7', 'GONE', build='b', shown='claw.jpg')
        assert done['same_piece'] and judging.recount(done) is True
        assert judging.open_remarks(done | {'build': 'c'}), 'closed on another build is open again'


def test_the_rule_on_real_answers():
    assert judging.read(TRUE)['same_piece'] and not judging.read(MELTED)['same_piece']
    got = judging.tally([TRUE, MELTED, TRUE_AGAIN])
    assert (got['same_piece'], got['yes'], got['of']) == (False, 2, 3) and got['wrong'][1] == ['border (WRONG, main)'], got
    assert not judging.tally([TRUE, MELTED, MELTED.replace('re-cut', 'cut')])['same_piece']


def test_minor_faults_add_up_and_an_extra_part_is_one():
    assert judging.read(TRUE)['same_piece'], 'one minor EXTRA passes'
    for grade in ('MISSING', 'WRONG', 'EXTRA'):
        assert not judging.read(TRUE + f'\n{grade} | minor | rivet | two | one')['same_piece'], grade


def test_a_main_element_nobody_could_see_is_no_yes():
    assert judging.read(SIX)['same_piece']
    assert not judging.read(SIX + '\nUNSEEN | main | head | a wolf | hidden')['same_piece']
    assert judging.read(SIX + '\nUNSEEN | minor | hallmark seat | ? | ?')['same_piece']


def test_a_reading_with_fewer_elements_than_the_card_asks_is_no_yes():
    assert not judging.read('\n'.join(SIX.splitlines()[:5]))['same_piece']


def test_the_same_answer_twice_is_one_reader():
    got = judging.tally([SIX, SIX + '\n', MELTED])
    assert (got['yes'], got['of'], got['same_piece']) == (1, 2, False), got


def test_the_pictures_are_drawn_from_the_written_file():
    """A reader judges what the customer gets: the STL, not the mesh still in memory."""
    @dataclass
    class Built:
        metal: trimesh.Trimesh

    class Drawn(Exception):
        pass

    def beside(photo, piece, out, **k):
        raise Drawn(float(piece.metal.extents.max()))

    real, look.beside_photo = look.beside_photo, beside
    try:
        with tempfile.TemporaryDirectory() as tmp:
            trimesh.creation.box((3, 3, 3)).export(Path(tmp) / 'piece.stl')
            for written, width in ((None, 1.0), (Path(tmp) / 'piece.stl', 3.0)):
                try:
                    judging.pack(Image.new('RGB', (8, 8)), Built(trimesh.creation.box((1, 1, 1))), Path(tmp) / 'out',
                                 written=written)
                except Drawn as e:
                    assert abs(e.args[0] - width) < 1e-6, (written, e.args[0])
    finally:
        look.beside_photo = real


def test_an_answer_out_of_form_is_no_verdict():
    for bad in ('SAME PIECE: yes', 'WRONG | border | square blocks | beads'):
        try:
            judging.read(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    assert not judging.read('UNSEEN | main | everything | blurred | blurred')['same_piece'], 'seeing nothing is no yes'


def test_the_card_is_whole():
    card = judging.card()
    assert all(f' {g}:' in card for g in judging.GRADES) and 'two of three' not in card and '\\' not in card, card


def test_the_pack():
    from bench.test_looks import plaque
    with tempfile.TemporaryDirectory() as d:
        photo = np.zeros((160, 240, 4), np.uint8)
        photo[30:130, 20:220] = 200
        Image.fromarray(photo).save(f'{d}/photo.png')
        said = judging.pack(f'{d}/photo.png', plaque(), f'{d}/judge', size=200)
        assert all(f'{d}/judge/{k}.jpg' in said for k in 'ABC') and said.startswith(judging.card())
        a, c = Image.open(f'{d}/judge/A.jpg'), Image.open(f'{d}/judge/C.jpg')
        assert a.size == c.size and a.width > 2 * a.height, (a.size, c.size)


def test_the_rule_is_right_on_every_recorded_reading_of_a_known_case():
    answers = sorted((Path(__file__).resolve().parents[2] / 'analysis' / 'judge_card' / 'answers').glob('*.txt'))
    assert len(answers) >= 20
    for path in answers:
        assert judging.read(path.read_text(encoding='utf-8'))['same_piece'] == ('__same_' in path.name), path.name


def test_the_verdict_is_recorded_in_the_sign_off_and_a_wrong_count_is_refused():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / 'sign_off.json'
        path.write_text('{"castable": true}', encoding='utf-8')
        counted = judging.tally([TRUE, MELTED, TRUE_AGAIN])
        try:
            judging.record(path, counted, date='2026-12-22', round=2)
            raise AssertionError('a verdict without the build digest was recorded')
        except ValueError as e:
            assert 'build' in str(e), e
        try:
            judging.record(path, counted, date='2026-12-22', round=2, build='0' * 64)
            raise AssertionError('a verdict that does not say which finish was shown was recorded')
        except ValueError as e:
            assert 'finish' in str(e), e
        assert json.loads(path.read_text(encoding='utf-8')) == {'castable': True}
        judged = judging.record(path, counted, date='2026-12-22', round=2, build='0' * 64, finish='plain polished gold')
        assert judged['finish'] == 'plain polished gold'
        assert json.loads(path.read_text(encoding='utf-8')) == {'castable': True, 'judged': judged}
        assert (judged['card'], judged['round'], judged['yes'], judged['of'], judged['same_piece']) == (
            'agent/JUDGE.md', 2, 2, 3, False)
        for wrong in ({'same_piece': True}, {'yes': 4}, {'of': 4}, {'card': 'by hand'}):
            try:
                judging.check(judged | wrong, str(path))
            except ValueError as e:
                assert str(path) in str(e) and 'judged.' in str(e), e
            else:
                raise AssertionError(f'{wrong} was accepted')


def test_a_worst_thing_that_no_element_carries_refuses_the_reading():
    """RJ-04: a reader saw damage at the back, wrote it as WORST and graded it UNSEEN, so no fault was counted."""
    lines = ''.join(f'SAME | main | part {i} | p | b\n' for i in range(5)) + 'UNSEEN | minor | the back | p | a hole\n'
    try:
        judging.read(lines + 'WORST: close the hole in the back')
    except ValueError as e:
        assert 'WORST' in str(e)
    else:
        raise AssertionError('a reading with a named fault and none counted was taken')
    assert judging.read(lines + 'WORST: nothing')['same_piece']
    assert judging.read(lines.replace('SAME | main | part 0', 'WEAK | main | part 0') + 'WORST: deepen part 0')['same_piece']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
