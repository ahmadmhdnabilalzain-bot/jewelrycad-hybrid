"""Run: uv run python tools/test_check_lighter.py (the check on written files says whether a lighter one shows)."""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import check_lighter  # noqa: E402

BUILD = '''
import trimesh
from bench.camera import facing
from bench.checklist import Order
from bench.piece import Piece


def build(photo):
    return Piece(trimesh.creation.box((9, 9, 3)), [], Order('pendant', design='plate'), facing((400, 400), .05, (200, 200)), [])
'''


def ran(*args) -> tuple[int, dict]:
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = check_lighter.main([str(a) for a in args])
    return code, json.loads(said.getvalue())


def test_the_two_files_are_compared_through_the_build(tmp: Path):
    (tmp / 'build.py').write_text(BUILD, encoding='utf-8')
    plate = trimesh.creation.box((9, 9, 3))

    def without(z: float) -> trimesh.Trimesh:
        return trimesh.boolean.difference(
            [plate, trimesh.creation.box((4, 4, 2), trimesh.transformations.translation_matrix((0, 0, z)))], engine='manifold')
    for name, metal in (('standard', plate), ('back', without(-1.5)), ('front', without(1.5))):
        metal.export(tmp / f'{name}.stl')
    common = tmp / 'build.py', tmp / 'standard.stl'
    code, said = ran(*common, tmp / 'back.stl', '--photo', tmp / 'photo.png')
    assert code == 0 and said['shows'] == [] and said['views']['judged'][0] == 'photo', said
    code, said = ran(*common, tmp / 'front.stl', '--photo', tmp / 'photo.png')
    assert code == 1 and [x['view'] for x in said['shows']] == ['photo', '+Z'], said
    assert np.isclose(said['shows'][0]['area_mm2'], 16, atol=.5) and said['shows'][0]['deepest_mm'] == 1.0, said


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as t:
        test_the_two_files_are_compared_through_the_build(Path(t))
    print('ok')
