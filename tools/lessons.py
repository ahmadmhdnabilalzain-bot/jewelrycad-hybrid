"""Collect the lessons of finished jobs for a person to read, merge them into the pool, and say where each belongs.

    python tools/lessons.py collect JOBS_DIR [--write] [--out FILE]   # never writes a file git would take
    python tools/lessons.py merge FILE                                # after a person has read FILE
    python tools/lessons.py propose
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))

from bench import lessons
from bench.know import words

SKILLS = ROOT / 'agent/skills'
JOB_FILES = ('*/lessons.yaml', '*/bench/lessons.yaml')
HEADER = '# The pool of lessons; written by tools/lessons.py. See README.md beside this file.\n'
COLLECTED = ROOT / 'jobs/lessons_collected.yaml'          # jobs/ is in .gitignore
COLLECTED_HEADER = ('# Lessons from customers\' jobs, not yet in the pool. Read every line, delete what names a person or an\n'
                    '# order, then: python tools/lessons.py merge THIS_FILE\n')
PAGES_SHOWN = 2


def read_job(path: Path, job: str) -> list[lessons.Lesson]:
    """A job's lessons as far as a job may be believed: its piece is its folder's name, and it names no test."""
    if path.is_symlink() or not path.is_file():
        raise lessons.LessonError(f'{path}: not a plain file')
    said = lessons.read(path)
    piece = lessons.piece_id(job, f'{path}: job folder name')
    return [replace(x, pieces=(piece,), checked_by=None) for x in said]


def read_jobs(jobs: Path) -> tuple[list[lessons.Lesson], list[str]]:
    """The lessons of every job under a folder, and what is wrong with the files that could not be read."""
    found, bad = [], []
    for path in sorted(p for pattern in JOB_FILES for p in jobs.glob(pattern)):
        try:
            found += read_job(path, path.relative_to(jobs).parts[0])
        except lessons.LessonError as error:
            bad.append(str(error))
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


def dump(pool: list[lessons.Lesson], header: str = HEADER) -> str:
    entries = []
    for x in pool:
        entry = {f: getattr(x, f) for f in lessons.TEXT_FIELDS}
        entry['pieces'] = list(x.pieces)
        if x.checked_by:
            entry['checked_by'] = x.checked_by
        entries.append(entry)
    return header + yaml.safe_dump(entries, sort_keys=False, allow_unicode=True, width=110)


def git(folder: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(['git', '-C', str(folder), *args], capture_output=True, text=True, check=False,
                          env={**os.environ, 'LC_ALL': 'C'})


def why_not_out(out: Path) -> str | None:
    """Why collected lessons may not be written to `out`; None if git would never take the file."""
    out = out.resolve()
    folder = next(p for p in out.parents if p.is_dir())
    inside = git(folder, 'rev-parse', '--is-inside-work-tree')
    if inside.returncode:
        return None if 'not a git repository' in inside.stderr else f'git cannot say: {inside.stderr.strip()}'
    # check-ignore says no for a tracked file, even one that a .gitignore pattern matches
    if inside.stdout.strip() == 'true' and git(folder, 'check-ignore', '-q', str(out)).returncode == 0:
        return None
    return 'git tracks it or would take it; name a gitignored file or one outside the repository'


def changing(old: list[lessons.Lesson], new: list[lessons.Lesson]) -> list[lessons.Lesson]:
    """The jobs' lessons, one per cause, that would add something to the pool."""
    return [x for x in lessons.merge([], new) if changes(old, lessons.merge(old, [x]))]


def collect(jobs: Path, pool_path: Path, out: Path, write: bool) -> int:
    if not jobs.is_dir():
        print(f'collect: {jobs} is not a folder', file=sys.stderr)
        return 2
    refused = why_not_out(out) if write else None
    if refused:
        print(f'collect: will not write {out}: {refused}', file=sys.stderr)
        return 2
    old = lessons.read_pool(pool_path)
    new, bad = read_jobs(jobs)
    print('\n'.join(changes(old, lessons.merge(old, new))) or 'the pool would not change')
    if write:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(dump(changing(old, new), COLLECTED_HEADER), encoding='utf-8')
        print(f'written: {out}\nread it, then: python tools/lessons.py merge {out}')
    else:
        print(f'dry run: nothing written (--write writes {out}, never the pool)')
    for error in bad:
        print(f'BAD, not collected: {error}', file=sys.stderr)
    return 1 if bad else 0


def merge_file(path: Path, pool_path: Path) -> int:
    """Add to the pool the lessons of a file that a person has read."""
    try:
        new = lessons.read(path)
    except lessons.LessonError as error:
        print(f'merge: nothing added: {error}', file=sys.stderr)
        return 1
    old = lessons.read_pool(pool_path)
    merged = lessons.merge(old, new)
    said = changes(old, merged)
    print('\n'.join(said) or 'the pool would not change')
    if said:
        pool_path.write_text(dump(merged), encoding='utf-8')
        print(f'written: {pool_path}')
    return 0


def pages_for(element: str) -> list[str]:
    """The skill pages that name the element's id, or else those with every word of it in one paragraph or list item, most used
    first: two words far apart on a long page say nothing of the element."""
    pages = {p: p.read_text(encoding='utf-8') for p in sorted(SKILLS.glob('*.md'))}
    named = [p for p, text in pages.items() if re.search(rf'{re.escape(element)}\b', text)]
    if not named:
        asked = set(words(element.replace('.', ' ')))
        said = {p: words(text) for p, text in pages.items()}
        using = [p for p, text in pages.items() if any(asked <= set(words(para)) for para in re.split(r'\n\s*\n|\n(?=\s*[-*] )', text))]
        named = sorted(using, key=lambda p: -sum(said[p].count(w) for w in asked))[:PAGES_SHOWN]
    return [p.relative_to(ROOT).as_posix() for p in named]


def propose(pool_path: Path) -> int:
    for lesson in lessons.read_pool(pool_path):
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
    c.add_argument('--write', action='store_true', help='write what was collected to --out')
    c.add_argument('--out', type=Path, default=COLLECTED)
    m = sub.add_parser('merge')
    m.add_argument('file', type=Path)
    sub.add_parser('propose')
    a = p.parse_args(argv)
    try:
        if a.command == 'collect':
            return collect(a.jobs, a.pool, a.out, a.write)
        return merge_file(a.file, a.pool) if a.command == 'merge' else propose(a.pool)
    except lessons.LessonError as error:
        print(f'the pool cannot be read: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
