"""tools/sign_record.py: a piece with no photo row, and a builder's own lightweight.

    python tools/test_sign_record.py
"""
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image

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


BAND = """import trimesh, numpy as np
from bench.camera import facing
from bench.checklist import Order
from bench.piece import Piece
def build(photo):
    metal = trimesh.creation.annulus(r_min=8.675, r_max=9.9, height=2.5, sections=192)
    metal.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return Piece(metal, [], Order('ring', '18k', inner_diameter_mm=17.35, design='band'), facing((100, 100), 0.1, (50, 50)), [])
"""


def test_the_record_is_signed_with_the_pieces_reading():
    pieces, out = R.PIECES, R.OUT
    with tempfile.TemporaryDirectory() as t:
        R.PIECES, R.OUT = Path(t) / 'pieces', Path(t) / 'out'
        try:
            (R.PIECES / 'p1').mkdir(parents=True)
            (R.PIECES / 'p1' / 'build.py').write_text(BAND)
            (R.PIECES / 'p1' / 'reading.yaml').write_text(
                'kind: ring.band\nworn: on a finger\nmetal: 18k yellow\nsize: US 7\n'
                'elements:\n  - {name: openwork.lattice, count: 1, technique: openwork.lattice, role: main}\n')
            Image.new('RGB', (100, 100), 'white').save(Path(t) / 'photo.png')
            R.step('p1', 'standard', Path(t) / 'photo.png')
            notes = json.loads((R.OUT / 'p1' / 'standard.json').read_text())['report']['notes']
            assert any(n.startswith('standard: ') and 'openings_per_cm2' in n for n in notes), notes
        finally:
            R.PIECES, R.OUT = pieces, out


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
