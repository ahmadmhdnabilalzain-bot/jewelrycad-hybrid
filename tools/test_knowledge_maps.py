"""Run: uv run python tools/test_knowledge_maps.py (every place of a kind's decision map names rows that exist, and
`ask` does not answer from the map itself)."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
from bench import know  # noqa: E402

MAPS = sorted((ROOT / 'knowledge/coverage').glob('map_*.yaml'))


def test_every_place_names_rows_that_exist_or_an_open_question():
    rows = set(know.decisions())
    opened = {q.get('row') for q in yaml.safe_load((ROOT / 'knowledge/open_questions.yaml').read_text())['questions']}
    assert MAPS
    for path in MAPS:
        for place in yaml.safe_load(path.read_text(encoding='utf-8'))['places']:
            assert place['state'] in ('closed', 'weak', 'open') and place['axes'], (path.name, place)
            if place['state'] == 'open':
                assert set(place['rows']) <= opened and place['rows'], (path.name, place)
            else:
                assert place['rows'] and set(place['rows']) <= rows, (path.name, place['decision'], set(place['rows']) - rows)


def test_ask_does_not_answer_from_a_map():
    facts, *_ = know.index()
    assert not [f.where for f in facts if f.where.startswith('knowledge/coverage/map_')]


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'ok {name}')
