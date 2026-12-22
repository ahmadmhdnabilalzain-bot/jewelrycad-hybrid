"""Collect the lessons of finished jobs into the pool, and say where each checked one belongs.

    python tools/lessons.py collect JOBS_DIR [--write]     # without --write: only say what would change
    python tools/lessons.py propose
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))

from bench import lessons
from bench.know import words

SKILLS = ROOT / 'agent/skills'
JOB_FILES = ('*/lessons.yaml', '*/bench/lessons.yaml')
HEADER = '# The pool of lessons; written by tools/lessons.py. See README.md beside this file.\n'
PAGES_SHOWN = 2


def read_jobs(jobs: Path) -> tuple[list[lessons.Lesson], list[str]]:
    """The lessons of every job under a folder, and what is wrong with the files that could not be read."""
    found, bad = [], []
    for path in sorted(p for pattern in JOB_FILES for p in jobs.glob(pattern)):
        try:
            found += lessons.read(path)
        except (lessons.LessonError, OSError, UnicodeDecodeError) as error:
            bad.append(str(error) if isinstance(error, lessons.LessonError) else f'{path}: {error}')
    return found, bad


def changes(old: list[lessons.Lesson], merged: list[lessons.Lesson]) -> list[str]:
    before = {lessons.key(x): x for x in lessons.merge(old, [])}
    said = []
    for lesson in merged:
        had = before.get(lessons.key(lesson))
        if had is None:
            said.append(f'new ({lesson.status}) {lesson.element}: {lesson.what} [{", ".join(lesson.pieces)}]')
        elif (had.pieces, had.checked_by) != (lesson.pieces, lesson.checked_by):
            said.append(f'{had.status} -> {lesson.status} {lesson.element}: {lesson.what} [{", ".join(lesson.pieces)}]')
    return said


def dump(pool: list[lessons.Lesson]) -> str:
    entries = []
    for x in pool:
        entry = {f: getattr(x, f) for f in lessons.TEXT_FIELDS}
        entry['pieces'] = list(x.pieces)
        if x.checked_by:
            entry['checked_by'] = x.checked_by
        entries.append(entry)
    return HEADER + yaml.safe_dump(entries, sort_keys=False, allow_unicode=True, width=110)


def collect(jobs: Path, pool_path: Path, write: bool) -> int:
    if not jobs.is_dir():
        print(f'collect: {jobs} is not a folder', file=sys.stderr)
        return 2
    old = lessons.read(pool_path)
    new, bad = read_jobs(jobs)
    merged = lessons.merge(old, new)
    said = changes(old, merged)
    print('\n'.join(said) or 'the pool would not change')
    if write and said:
        pool_path.write_text(dump(merged), encoding='utf-8')
        print(f'written: {pool_path}')
    elif said:
        print('dry run: nothing written (--write does)')
    for error in bad:
        print(f'BAD, not collected: {error}', file=sys.stderr)
    return 1 if bad else 0


def pages_for(element: str) -> list[str]:
    """The skill pages that name the element's id, or else those that use every word of it, most used first."""
    pages = {p: p.read_text(encoding='utf-8') for p in sorted(SKILLS.glob('*.md'))}
    named = [p for p, text in pages.items() if re.search(rf'{re.escape(element)}\b', text)]
    if not named:
        asked = set(words(element.replace('.', ' ')))
        said = {p: words(text) for p, text in pages.items()}
        using = [p for p in pages if asked <= set(said[p])]
        named = sorted(using, key=lambda p: -sum(said[p].count(w) for w in asked))[:PAGES_SHOWN]
    return [p.relative_to(ROOT).as_posix() for p in named]


def propose(pool_path: Path) -> int:
    for lesson in lessons.read(pool_path):
        if not lesson.checked:
            continue
        place = lesson.checked_by or ', '.join(pages_for(lesson.element)) or 'no page yet'
        print(f'{lesson.element}: {lesson.what}\n    belongs in: {place}    ({lesson.where})')
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--pool', type=Path, default=lessons.POOL)
    sub = p.add_subparsers(dest='command', required=True)
    c = sub.add_parser('collect')
    c.add_argument('jobs', type=Path)
    c.add_argument('--write', action='store_true')
    sub.add_parser('propose')
    a = p.parse_args(argv)
    try:
        return collect(a.jobs, a.pool, a.write) if a.command == 'collect' else propose(a.pool)
    except lessons.LessonError as error:
        print(f'the pool cannot be read: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
