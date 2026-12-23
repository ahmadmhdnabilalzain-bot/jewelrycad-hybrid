"""tools/sign_record.py: a piece with no photo row, and a builder's own lightweight.

    python tools/test_sign_record.py
"""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import trimesh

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


def card(build: str) -> dict:
    return {'same_piece': True, 'build': build}


SIGNED = {'castable': True, 'files': {}}


def test_the_verdict_is_bound_to_the_shape_not_to_the_scripts():
    box = trimesh.creation.box((10, 10, 2))
    moved = box.copy()
    moved.vertices[0] += (0, 0, 0.5)
    shape = R.shape_of(SimpleNamespace(metal=box, stones=[]))
    assert shape == R.shape_of(SimpleNamespace(metal=box.copy(), stones=[]))
    assert shape != R.shape_of(SimpleNamespace(metal=moved, stones=[]))
    old = {'shape': shape, 'judged': card(shape)}
    assert R.merged(old, SIGNED, None, 'x', shape)['judged'] == card(shape)
    changed = R.merged(old, SIGNED, None, 'x', R.shape_of(SimpleNamespace(metal=moved, stones=[])))
    assert 'judged' not in changed and changed['shape'] != shape


def test_a_verdict_with_no_known_shape_is_kept_but_not_tied():
    old = {'judged': card('0123456789ab')}                  # a record from before shapes: a digest of the scripts
    record = R.merged(old, SIGNED, None, 'x', 'abcdef0123456789')
    assert record['judged'] == old['judged'] and record['judged']['build'] != record['shape']
    again = R.merged(record, SIGNED, None, 'x', 'abcdef0123456789')        # signed once more: still kept, still untied
    assert again['judged'] == old['judged']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
