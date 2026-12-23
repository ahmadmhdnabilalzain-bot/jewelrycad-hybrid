"""What the pool could not answer in one job: <job>/misses.yaml, written as each miss happens, so none is lost.

It holds craft questions only, never the customer's words. A hole stops no piece: the builder goes on and says in
applied.yaml what it did (`key: did: what; measured: with what, or no check exists`). The pool session collects the rows.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from bench import grade, lessons

FILE = 'misses.yaml'
SHARE = .03                                             # more than this without any answer is said to us, first
_SAID = re.compile(r'did:\s*(?P<did>.+?)\s*(?:;\s*measured:\s*(?P<measured>.+?))?\s*$', re.DOTALL)


def strength(found) -> str:
    """'none', 'weak' (every figure among the answers is grade C) or 'strong'."""
    def weak(fact) -> bool:
        if said := re.search(r'\[grade ([ABC])\]', fact.text):
            return said.group(1) == 'C'
        return bool(grade.FIGURE.search(fact.text)) and grade.of_text(fact.text, fact.where) == 'C'
    return 'none' if not found else 'weak' if all(map(weak, found)) else 'strong'


def _load(job: Path) -> dict:
    file = job / FILE
    if file.is_file():
        return yaml.safe_load(file.read_text(encoding='utf-8'))
    return {'kind': 'not read yet', 'asked': 0, 'misses': [], 'questions': {}}


def _save(job: Path, kept: dict) -> None:
    """The shape tools/pool_gaps.py reads: kind, asked, misses. `questions` (how each was answered) is ours."""
    how = list(kept['questions'].values())
    kept['asked'] = len(how)
    kept['counts'] = {k: how.count(k) for k in ('strong', 'weak', 'none')}
    kept['counts']['beside'] = sum(r['why'] == 'beside' for r in kept['misses'])
    part = job / f'{FILE}.part'
    part.write_text(yaml.safe_dump(kept, allow_unicode=True, sort_keys=False), encoding='utf-8')
    part.replace(job / FILE)                            # whole or not at all: a crash leaves the last good list


def note(job: Path, question: str, how: str, kind: str, part: str = '', why: str | None = None) -> str | None:
    """Keep one question and how well it was answered. Returns the key of its row when it has one.

    `why`: 'none' no answer, 'weak' only grade C answers, 'beside' the answers are about something else.
    """
    kept = _load(job)
    question = lessons.PHONE.sub(lambda m: '…' if sum(c.isdigit() for c in m[0]) >= lessons.PHONE_DIGITS else m[0], question)
    kept['kind'] = kind
    kept['questions'].setdefault(question, how)
    why = why or (how if how in ('none', 'weak') else None)
    key = None
    if why:
        row = next((r for r in kept['misses'] if r['question'] == question and r['why'] == why), None)
        if row is None:
            row = {'key': part or f'miss{len(kept["misses"]) + 1}', 'question': question, 'why': why, 'kind': kind,
                   'part': part, 'improvised': 'not said', 'check': 'not said'}
            kept['misses'].append(row)
        key = row['key']
    _save(job, kept)
    return key


def settled(job: Path, said: dict) -> list[dict]:
    """The rows with what was improvised and how it was checked, as applied.yaml (`said`) gives them.

    A `file#key` entry there is a decided answer the builder did not follow: it gets its own row.
    """
    kept = _load(job)
    for key, text in said.items():
        if '#' in str(key) and not any(r['key'] == key for r in kept['misses']):
            kept['misses'].append({'key': key, 'question': str(key), 'why': 'beside', 'kind': kept['kind'], 'part': '',
                                   'improvised': 'not said', 'check': 'not said'})
    for row in kept['misses']:
        if m := _SAID.search(str(said.get(row['key'], ''))):
            row['improvised'], row['check'] = m['did'], m['measured'] or 'not said'
    if kept['misses']:
        _save(job, kept)
    return kept['misses']


def to_us(job: Path) -> str | None:
    """The line for our report on the job, never the customer's: too many questions had no answer."""
    kept = _load(job)
    if not kept['asked'] or kept['counts']['none'] <= SHARE * kept['asked']:
        return None
    return f'{kept["counts"]["none"]} of {kept["asked"]} questions had no answer in the pool: see {FILE}'
