"""The judge's card, the reading of an answer and the rule.  python engine/bench/test_judging.py"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import judging

# what readers answered on the signet of agent/JUDGE.md: the designer's own file, and the same file blurred by 0.12 mm
TRUE = """SAME | main | signet outline | broad head | the same
WEAK | main | wolf head | crisp fangs | same profile, softer
SAME | main | border of square blocks | 40 blocks | the same
EXTRA | minor | relief on the far shoulder | clean | a strip shows past the edge
WORST: deepen the shield"""
MELTED = """**SAME** | main | signet outline | broad head | the same
WRONG | main | border | square blocks | a row of round beads
WEAK | minor | rays | thin lines | soft ones
WORST: re-cut the border"""


def test_the_rule_on_real_answers():
    assert judging.read(TRUE)['same_piece'] and not judging.read(MELTED)['same_piece']
    got = judging.tally([TRUE, MELTED, TRUE])
    assert (got['same_piece'], got['yes'], got['of']) == (True, 2, 3) and got['wrong'][1] == ['border (WRONG, main)'], got
    assert not judging.tally([TRUE, MELTED, MELTED])['same_piece']


def test_minor_faults_add_up():
    one = TRUE + '\nMISSING | minor | rivet | two | one'
    assert judging.read(one)['same_piece'] and not judging.read(one + '\nWRONG | minor | rays | thin | thick')['same_piece']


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
        judged = judging.record(path, judging.tally([TRUE, MELTED, TRUE]), date='2026-12-22', round=2)
        assert json.loads(path.read_text(encoding='utf-8')) == {'castable': True, 'judged': judged}
        assert (judged['card'], judged['round'], judged['yes'], judged['of'], judged['same_piece']) == (
            'agent/JUDGE.md', 2, 2, 3, True)
        for wrong in ({'same_piece': False}, {'yes': 1, 'of': 2}, {'of': 4}, {'card': 'by hand'}):
            try:
                judging.check(judged | wrong, str(path))
            except ValueError as e:
                assert str(path) in str(e) and 'judged.' in str(e), e
            else:
                raise AssertionError(f'{wrong} was accepted')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
