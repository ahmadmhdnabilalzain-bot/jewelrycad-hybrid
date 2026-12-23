"""Run: PYTHONPATH=. uv run python test_searches.py"""
from pathlib import Path

from bench import know, searches
from bench.reading import load

READINGS = sorted((Path(__file__).resolve().parents[1] / 'agent/examples/readings').glob('*.yaml'))


def test_every_example_reading_gets_answered_questions_with_stable_keys():
    assert READINGS
    for path in READINGS:
        asked = searches.questions(load(path))
        assert len({s.key for s in asked}) == len(asked), path.name
        for search in asked:
            assert know.ask(search.question, limit=searches.ANSWERS), (path.name, search)


def test_every_element_stone_and_the_wearing_are_asked_about():
    asked = {s.key for s in searches.questions(load(READINGS[0].with_name('ring_halo.yaml')))}
    assert {'element1.part', 'element1.stones', 'element4.sizes', 'piece.wear', 'piece.metal', 'piece.weight'} <= asked


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
