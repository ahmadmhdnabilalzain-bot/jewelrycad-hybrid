"""The studs N6 answer once over every seed and pass. A rib planted on one: `test_wall_seeds_n6_rib.py`.

    uv run python test_wall_seeds_n6.py
"""
import importlib.util
from pathlib import Path

import manifold3d as m3d

import export
from test_wall_seeds import lines, refused


def n6():
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('n6', root / 'agent' / 'pieces' / 'N6' / 'build.py')
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    move = [(-build.PAIR_STEP / 2, 0, 0), (build.PAIR_STEP / 2, 0, 0)]
    metal = m3d.Manifold.batch_boolean([build.stud().translate(m) for m in move], m3d.OpType.Add)
    return metal, [export.Stone('round', (build.STONE,), m, (0, 0, 1), 'prong') for m in move]


def test_the_studs_n6_answer_once_and_pass():
    metal, stones = n6()
    assert not refused(lines(metal, stones, 'earring'))


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name, flush=True)
