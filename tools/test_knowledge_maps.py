"""Run: uv run python tools/test_knowledge_maps.py (every place of a kind's decision map names rows that exist, and
`ask` does not answer from the map itself)."""
import re
import sys
from collections import Counter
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


def test_every_row_is_named_by_a_map_or_listed_as_unmapped():
    named = {k for m in know.maps().values() for p in m['places'] for k in p['rows']}
    listed = yaml.safe_load((ROOT / 'knowledge/coverage/unmapped.yaml').read_text(encoding='utf-8'))['unmapped']
    unmapped = [k for keys in listed.values() for k in keys]
    rows = set(know.decisions())
    assert not rows - named - set(unmapped), f'in no map and not listed: {sorted(rows - named - set(unmapped))}'
    assert set(unmapped) <= rows - named, f'listed but mapped or gone: {sorted(set(unmapped) - (rows - named))}'


def test_the_list_of_unmapped_rows_is_not_an_answer_either():
    assert not [f for f in know.index()[0] if f.where.startswith('knowledge/coverage/unmapped')]


def test_every_map_says_what_it_belongs_to():
    for name, m in know.maps().items():
        assert m['kind'] == name and m['for'] and m['asked'] and m['places'], name


def test_ask_does_not_answer_from_a_map():
    facts, *_ = know.index()
    assert not [f.where for f in facts if f.where.startswith('knowledge/coverage/map_')]


def test_a_cut_answer_keeps_every_number_and_negation_of_its_first_sentence():
    """A shortened answer that loses its number or its 'not' says something else. 48 words is the shortest a page cuts to."""
    facts_of = lambda text: sorted(re.findall(r'\d+(?:\.\d+)?|\b(?:not|never|no)\b', text.lower()))
    lost = []
    for key, (_, row) in know.decisions().items():
        answer = ' '.join(str(row['answer']).split())
        first = re.split(r'(?<=\.) (?=[A-Z])', answer)[0]
        shown = know._row(key, row, 48)
        if Counter(facts_of(first)) - Counter(facts_of(shown.split('\n', 1)[1])):
            lost.append(key)
    assert not lost, f'cut answers that lose a number or a negation: {lost}'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'ok {name}')
