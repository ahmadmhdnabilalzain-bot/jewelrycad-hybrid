"""tools/sign_record.py: a piece with no photo row, and a builder's own lightweight.

    python tools/test_sign_record.py
"""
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


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
