"""tools/sign_record.py: a piece with no photo row, and a builder's own lightweight.

    python tools/test_sign_record.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sign_record as R


def test_a_piece_without_a_photo_row_takes_a_given_photo():
    with tempfile.TemporaryDirectory() as t:
        photo = Path(t) / 'ring.jpg'
        photo.write_bytes(b'x')
        assert R._photo('no_such_piece', photo) == photo.resolve()
    try:
        R._photo('no_such_piece', None)
    except KeyError as e:
        assert 'no_such_piece=PHOTO' in str(e)
    else:
        raise AssertionError('a piece with no row and no photo was accepted')


def test_the_builders_own_lightweight_is_taken():
    def two_weights(photo, light=False):
        return 'light' if light else 'standard'

    def one_weight(photo):
        return 'standard'
    assert R.own_lighter(two_weights, Path('p')) == 'light'
    assert R.own_lighter(one_weight, Path('p')) is None


def test_the_card_command_records_a_verdict_with_its_finish():
    element = 'SAME | main | element {i} | there | there {r}'
    rows = [{'name': 'k01', 'answers': ['\n'.join(element.format(i=i, r=r) for i in range(6)) for r in range(2)]}]
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'X1').mkdir()
        (Path(tmp) / 'X1' / 'sign_off.json').write_text('{}', encoding='utf-8')
        (Path(tmp) / 'r.json').write_text(json.dumps(rows), encoding='utf-8')
        real = R.PIECES, R.bench_exam.build_digest
        R.PIECES, R.bench_exam.build_digest = Path(tmp), lambda folder: 'd1'
        try:
            R.main(['card', f'{tmp}/r.json', 'k01=X1', '--finish', 'as delivered'])
        finally:
            R.PIECES, R.bench_exam.build_digest = real
        judged = json.loads((Path(tmp) / 'X1' / 'sign_off.json').read_text())['judged']
        assert (judged['same_piece'], judged['finish'], judged['remarks']) == (True, 'as delivered', []), judged


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
