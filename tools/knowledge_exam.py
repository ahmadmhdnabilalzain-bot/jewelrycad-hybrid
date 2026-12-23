"""The knowledge exam (knowledge/exam/): ask the pool each question the way the agent's `ask` tool does, record, tally.

    uv run python tools/knowledge_exam.py record before        writes knowledge/exam/answers_before.yaml
    uv run python tools/knowledge_exam.py show before          prints the open questions with their first 3 answers
    uv run python tools/knowledge_exam.py table before         tallies knowledge/exam/grades_before.yaml per topic
    ... --check                                                the 60 held-back questions instead (only at the end)

Grading is by reading, not by matching words. One grade per question: right (in the first 3 answers), buried (in the pool
but not in the first 3), missing, wrong (the pool says otherwise or contradicts itself).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
from bench import know  # noqa: E402

EXAM = ROOT / 'knowledge' / 'exam'
GRADES = ('right', 'buried', 'missing', 'wrong')
FIRST = 3


def questions(check: bool = False) -> list[dict]:
    """The open questions, or with `check` the held-back ones."""
    all_ = yaml.safe_load((EXAM / 'questions.yaml').read_text(encoding='utf-8'))
    return [q for q in all_ if q['check'] == check]


def answer(question: str) -> list[dict]:
    """The first answers in the order `ask` shows them to the agent."""
    return [{'where': f.where, 'title': f.title, 'text': f.show()} for f in know.ask(question)[:FIRST]]


def record(name: str) -> Path:
    all_ = yaml.safe_load((EXAM / 'questions.yaml').read_text(encoding='utf-8'))
    got = {q['id']: [a['where'] for a in answer(q['q'])] for q in all_}
    path = EXAM / f'answers_{name}.yaml'
    path.write_text(yaml.safe_dump(got, sort_keys=False, width=200), encoding='utf-8')
    return path


def grades(name: str, check: bool = False) -> dict[str, str]:
    all_ = yaml.safe_load((EXAM / f'grades_{name}.yaml').read_text(encoding='utf-8'))
    wanted = [q['id'] for q in questions(check)]
    missing = [i for i in wanted if i not in all_]
    bad = {i: g for i, g in all_.items() if g not in GRADES}
    if missing or bad:
        raise ValueError(f'grades_{name}: ungraded {missing[:5]} ({len(missing)}), unknown grades {bad}')
    return {i: all_[i] for i in wanted}


def table(name: str, check: bool = False) -> str:
    got, by_topic = grades(name, check), {}
    for q in questions(check):
        by_topic.setdefault(q['topic'], []).append(got[q['id']])
    rows = [f'| topic | n | {" | ".join(GRADES)} |', '|---|---|' + '---|' * len(GRADES)]
    for topic, g in [*by_topic.items(), ('ALL', list(got.values()))]:
        rows.append(f'| {topic} | {len(g)} | {" | ".join(str(g.count(k)) for k in GRADES)} |')
    return '\n'.join(rows)


def show(name: str, check: bool = False, only: tuple[str, ...] = ()) -> str:
    seen = yaml.safe_load((EXAM / f'answers_{name}.yaml').read_text(encoding='utf-8'))
    out = []
    for q in questions(check):
        if only and not any(q['id'].startswith(o) for o in only):
            continue
        out.append(f'## {q["id"]} {q["q"]}\n   KEY: {q["answer"]}')
        for where in seen[q['id']]:
            out.append(f'   - {where}: {_said(where)}')
    return '\n'.join(out)


def _said(where: str, limit: int = 230) -> str:
    fact = next((f for f in know.index()[0] if f.where == where), None)
    return f'{fact.title} :: {" ".join(fact.text.split())[:limit]}' if fact else '(gone)'


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('what', choices=('record', 'show', 'table'))
    p.add_argument('name')
    p.add_argument('--check', action='store_true')
    p.add_argument('--only', action='append', default=[], help='id prefix, e.g. settings')
    a = p.parse_args(argv)
    if a.what == 'record':
        print(record(a.name))
    else:
        print(show(a.name, a.check, tuple(a.only)) if a.what == 'show' else table(a.name, a.check))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
