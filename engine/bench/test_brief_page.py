"""The brief can grow: what is added pushes the least needed lines out into pointers, never a must line, never silently.

    uv run python engine/bench/test_brief_page.py
"""
from __future__ import annotations

import re
import sys
from contextlib import contextmanager
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench import brief, brief_page, lessons, must, reading
from bench.know import ROOT
from bench.reading import load
from bench.refs import Line, follow

EXAMPLES = sorted((ROOT / 'agent/examples/readings').glob('*.yaml'))
MUST = 'agent/CHECKLIST.md#Metal?Openings'


@contextmanager
def lessons_added(count: int):
    """Twenty more lessons on whatever the piece has: long ones, as real lessons are."""
    real = lessons.for_element
    more = [lessons.Lesson(what=f'added trouble {i} ' + 'and its long story ' * 15, seen='a job', cause='a cause',
                           cure=f'added cure {i}', proof='a proof', element='ring', pieces=(), checked_by=None,
                           where=f'agent/METHOD.md:{i + 1}') for i in range(count)]
    lessons.for_element = lambda name: [*real(name), *more]
    try:
        yield
    finally:
        lessons.for_element = real


def pointed_names(text: str) -> str:
    return '\n'.join(l for l in text.splitlines() if l.startswith('- (not quoted, read there)'))


def test_a_brief_with_twenty_more_lessons_stays_under_the_limit_and_keeps_every_must_line():
    for path in EXAMPLES:
        before = brief.brief(load(path))
        with lessons_added(20):
            after = brief.brief(load(path))
        assert len(after) < brief_page.LIMIT, f'{path.name}: {len(after)}'
        assert said_or_pointed(after) >= said_or_pointed(before) + 20, f'{path.name}: lines were dropped in silence'
        musts = [l for l in quotes(before) if must.rests_on(Line(l, where(l), 'rule'))]
        assert musts, f'{path.name}: no must line at all'
        lost = [l for l in musts if l not in quotes(after)]
        assert not lost, f'{path.name}: must lines gone: {lost[:2]}'


def said_or_pointed(text: str) -> int:
    counted = re.search(r'^(\d+) lines are only pointed at', text, re.MULTILINE)
    return len(quotes(text)) + (int(counted[1]) if counted else 0)


def quotes(text: str) -> list[str]:
    return [l for l in text.splitlines() if l.startswith('- [')]


def where(quote: str) -> str:
    return quote[quote.rindex('(') + 1:-1]


def test_no_line_is_quoted_twice():
    for path in EXAMPLES:
        said = [l.rsplit('  (', 1)[0] for l in quotes(brief.brief(load(path)))]
        twice = {l for l in said if said.count(l) > 1}
        assert not twice, f'{path.name}: {sorted(twice)[:2]}'


def test_a_must_line_is_never_shortened():
    line = follow(MUST)[0]
    assert must.rests_on(line), line
    page = brief_page.Page()
    page.head('## x', 'kind')
    page.quote([Line(line.text + ' and more' * 100, line.where, line.kind), Line('advice ' * 100, 'agent/METHOD.md:1', 'rule')])
    text = page.render()
    assert text.splitlines()[-2].endswith(f'({line.where})') and line.text + ' and more' * 100 in text.splitlines()[-2], text       # whole; a grade tag may follow
    assert ' ...  (agent/METHOD.md:1)' in text


def test_what_gives_way_is_named_and_counted_and_the_least_needed_goes_first():
    page = brief_page.Page()
    page.head('## Elements', 'elements')
    kinds = (brief_page.WRONG, brief_page.GENERAL)
    for i in range(200):
        page.quote([Line(f'row{i} ' + 'x ' * 150, f'agent/METHOD.md:{i + 1}', 'rule')], kinds[i % 2])
    text = page.render()
    assert len(text) < brief_page.LIMIT
    kept = [int(l.split()[2][3:]) for l in quotes(text)]
    assert all(i % 2 == 0 for i in kept), 'general advice outlived a line about what goes wrong'
    gone = 200 - len(kept)
    assert f'{gone} lines are only pointed at, not quoted (elements {gone})' in text
    assert 'agent/METHOD.md: ' in pointed_names(text)


def test_must_lines_alone_over_the_limit_are_refused_and_not_cut():
    page = brief_page.Page()
    page.head('## x', 'kind')
    page.quote([Line(f'{i} ' + 'y' * 1000, 'agent/CHECKLIST.md:8', 'rule') for i in range(40)])
    try:
        page.render()
    except brief_page.BriefTooLong as e:
        assert 'must lines alone' in str(e)
    else:
        raise AssertionError('a must line was cut')


def test_a_reading_with_too_many_elements_or_questions_is_refused():
    base = yaml.safe_load(EXAMPLES[0].read_text(encoding='utf-8'))
    for what, many in (('elements', base['elements'][:1] * 31), ('questions', ['why?'] * 31)):
        try:
            reading.parse(base | {what: many}, 'r.yaml')
        except reading.ReadingError as e:
            assert f'31 {what}, at most 30' in str(e), e
        else:
            raise AssertionError(f'31 {what} were read')


def test_every_m_line_and_what_it_names_is_covered():
    named = {path for path, _, _ in must.places()}
    assert {'agent/CHECKLIST.md', 'engine/castability.py', 'engine/bench/hanging.py', 'engine/bench/checklist.py',
            'knowledge/expert/gold_production/engine_defaults.yaml', 'analysis/CONVENTIONS.md'} <= named


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
