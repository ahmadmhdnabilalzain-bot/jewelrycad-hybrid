"""knowledge/open_questions.yaml is complete, and an entry called answered is really found. No test framework."""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

import pool_gaps

sys.path.insert(0, str(pool_gaps.ROOT / 'engine'))
from bench import know  # noqa: E402


def entries() -> list[dict]:
    return yaml.safe_load(pool_gaps.QUESTIONS.read_text(encoding='utf-8'))['questions']


def test_every_weak_decision_is_an_open_question():
    listed = {e.get('row') for e in entries()}
    missing = [k for k, row in pool_gaps.decided().items() if row['grade'] == 'C' and k not in listed]
    assert not missing, missing


def test_every_entry_can_be_printed_and_sorted():
    for e in entries():
        assert e['matters'] in pool_gaps.SEVERITY, e
        assert e['status'] == 'open' or e['status'].startswith(('answered by ', 'cannot be sourced: ')), e
        assert e.get('question') or e['row'] in pool_gaps.decided(), e
    assert pool_gaps.listing(entries(), pool_gaps.decided())


def test_an_answered_question_is_found_by_ask():
    for e in entries():
        if not e['status'].startswith('answered by '):
            continue
        assert closes(e['status'].removeprefix('answered by '), e['asked']), e


def closes(row: str, question: str) -> bool:
    """`ask` returns the line of that row for the question as the agent asked it."""
    for f in know.ask(question):
        name, line = f.where.rsplit(':', 1)
        text = (know.ROOT / name).read_text(encoding='utf-8').splitlines()[int(line) - 1].strip()
        if text == f'{row}:' or text.startswith((f'{row},', f'"{row}",')):
            return True
    return False


def test_closing_is_judged_by_what_ask_finds():
    assert closes('pave_gap', 'distance between pavé stones')
    assert not closes('ear_post', 'distance between pavé stones')


def test_equal_questions_are_joined_and_counted():
    job = {'asked': 10, 'misses': [{'question': 'How deep is a seat?', 'kind': 'ring', 'why': 'none'},
                                   {'question': 'how deep is a  seat', 'kind': 'ring', 'why': 'c_only', 'breaks': True}]}
    merged, counts = pool_gaps.merge([], [job])
    assert len(merged) == 1 and merged[0]['times'] == 2 and merged[0]['matters'] == 'breaks'
    assert counts == {'ring': [10, 1, 1]}
    for bad in ({'asked': 1, 'misses': [{'question': 'x', 'kind': 'ring', 'why': 'meh'}]},
                {'asked': 0, 'misses': [{'question': 'x', 'kind': 'ring', 'why': 'none'}]}):
        try:
            pool_gaps.merge([], [bad])
        except ValueError:
            continue
        raise AssertionError(f'taken: {bad}')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
