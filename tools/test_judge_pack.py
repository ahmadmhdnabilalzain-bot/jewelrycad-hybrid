"""tools/judge_pack.py --light draws the lighter weight's own file, or says why there is none. python tools/test_judge_pack.py"""
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge_pack  # noqa: E402

RECORD = {'files': {'stl': 'a.stl'}, 'lightweight': {'files': {'stl': 'b.stl'}}}


@dataclass(frozen=True)
class Piece:
    metal: trimesh.Trimesh
    as_set: object = None


def box(size):
    return trimesh.creation.box([size] * 3)


def two_weights(photo, light=False):
    return Piece(box(1.0 if light else 2.0))


def one_weight(photo):
    return Piece(box(2.0), as_set=box(2.0))


def test_each_weight_is_drawn_from_its_own_file():
    out = Path('out')
    piece, stl = judge_pack.version(RECORD, two_weights, None, out, False)
    assert stl == out / 'standard' / 'a.stl' and round(piece.metal.volume, 3) == 8
    piece, stl = judge_pack.version(RECORD, two_weights, None, out, True)
    assert stl == out / 'lightweight' / 'b.stl' and round(piece.metal.volume, 3) == 1


def test_gold_taken_out_of_the_standard_is_missing_from_the_set_claws_too():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'lightweight').mkdir()
        box(1.5).export(Path(d) / 'lightweight' / 'b.stl')
        piece, _ = judge_pack.version(RECORD, one_weight, None, Path(d), True)
    assert abs(piece.metal.volume - 1.5 ** 3) < 1e-3 and abs(piece.as_set.volume - 1.5 ** 3) < 1e-3, piece.as_set.volume


def test_no_lighter_version_is_said_with_its_reason():
    try:
        judge_pack.version({'files': {'stl': 'a.stl'}, 'lightweight_reason': 'nothing to take out'}, two_weights, None, Path('out'), True)
    except SystemExit as e:
        assert 'nothing to take out' in str(e)
        return
    raise AssertionError('a pack without a lighter version')


if __name__ == '__main__':
    for name, f in list(globals().items()):
        if name.startswith('test_'):
            f()
            print('ok', name)
