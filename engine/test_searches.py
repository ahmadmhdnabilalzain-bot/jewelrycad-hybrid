"""Run: PYTHONPATH=. uv run python test_searches.py"""
from pathlib import Path

from bench import know, searches
from bench.reading import load, parse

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


def test_a_part_keeps_its_family_and_the_piece_searches_its_kind():
    element = {'name': 'shank.plain', 'count': 1, 'technique': 'plain', 'role': 'main'}
    reading = parse({'kind': 'ring.band', 'worn': 'on a finger', 'metal': '18k yellow', 'size': 'US 7',
                     'elements': [element]}, 'r.yaml')
    asked = {s.key: s.question for s in searches.questions(reading)}
    assert asked['element1.part'] == 'shank plain'
    for key in ('piece.metal', 'piece.weight', 'piece.size'):
        assert 'ring band' in asked[key], key


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
