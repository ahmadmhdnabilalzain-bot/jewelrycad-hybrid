"""met446732's parts() for the live bench: one change rebuilds one part. Whether the parts together have the castings'
outline is not tested here: the castings take 2 minutes and 4.5 GB. Compared by hand when the parts were written: 0.998.

    python agent/pieces/met446732/test_parts.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'engine'))
from bench import live  # noqa: E402


def module():
    return live._load(HERE / 'build.py')


def keys(m) -> dict:
    return {p.name: live.digest(p.make, p.args, p.material, p.smooth, root=HERE) for p in m.parts(None)}


def rebuilt(change) -> list:
    m = module()
    before = keys(m)
    change(m)
    after = keys(m)
    return [n for n in before if before[n] != after[n]]


def test_the_parts_are_named():
    assert list(keys(module())) == ['heads', 'hoop', 'clasp', 'pins']


def test_a_change_of_the_chasing_rebuilds_the_heads_alone():
    assert rebuilt(lambda m: setattr(m, 'HAMMER', m.HAMMER * 2)) == ['heads']


def test_a_change_of_the_openings_rebuilds_the_hoop_alone():
    assert rebuilt(lambda m: setattr(m, 'NARROWS', m.NARROWS + .01)) == ['hoop']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
