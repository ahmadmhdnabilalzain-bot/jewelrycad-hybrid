"""What an M (must) line of agent/CHECKLIST.md rests on: the line itself, and the places it names in backticks.

    must.rests_on(line)      # a refs.Line: True, and a brief may neither cut it nor shorten it

Nothing is listed here by hand: a new M line, or a new file named on one, is covered as soon as it is written. A name is a
file (`gold_production/engine_defaults.yaml`), a module (`castability`, `bench.hanging`, `cad/quality`) or a function of
a module (`checklist.check_bail`); `§8` after a file holds only the lines under that heading.
"""
from __future__ import annotations

import functools
import re

from . import know
from .refs import Line

CHECKLIST = 'agent/CHECKLIST.md'
NAMED = re.compile(r'`([^`]+)`(?:\s*§\s*(\d+))?')
ENGINE_FOLDERS = ('engine/', 'engine/bench/')


def _must_bullets(text: str) -> list[tuple[int, int, str]]:
    """(first line, last line, text) of every `- [ ] M` bullet with its indented continuation."""
    lines, out = text.splitlines(), []
    for n, line in enumerate(lines, 1):
        if not line.startswith('- [ ] M '):
            continue
        last = n
        while last < len(lines) and lines[last].startswith('      '):
            last += 1
        out.append((n, last, ' '.join(lines[n - 1:last])))
    return out


def _file_of(name: str) -> str | None:
    """The repository file a backticked name means; None when it means no file."""
    if name.endswith(('.md', '.yaml', '.csv')):
        for folder in ('', 'agent/', 'knowledge/expert/'):
            if (know.ROOT / folder / name).is_file():
                return folder + name
        return None
    parts = name.replace('/', '.').split('.')
    for stem in ('/'.join(parts), '/'.join(parts[:-1])):           # a module, or a function of one
        for folder in ENGINE_FOLDERS:
            if stem and (know.ROOT / folder / f'{stem}.py').is_file():
                return f'{folder}{stem}.py'
    return None


@functools.cache
def places() -> tuple[tuple[str, int, int], ...]:
    """(file, first line, last line) of everything an M line rests on."""
    out: list[tuple[str, int, int]] = []
    for first, last, text in _must_bullets((know.ROOT / CHECKLIST).read_text(encoding='utf-8')):
        out.append((CHECKLIST, first, last))
        for name, section in NAMED.findall(text):
            path = _file_of(name)
            if path:
                out.append((path, *_span(path, section)))
    return tuple(dict.fromkeys(out))


def _span(path: str, section: str) -> tuple[int, int]:
    """The lines of a file, or of its heading numbered `section`."""
    lines = (know.ROOT / path).read_text(encoding='utf-8').splitlines()
    if not section:
        return 1, len(lines)
    heads = [(n, l) for n, l in enumerate(lines, 1) if l.startswith('## ')]
    for i, (n, line) in enumerate(heads):
        if line.startswith(f'## {section}.'):
            return n, heads[i + 1][0] - 1 if i + 1 < len(heads) else len(lines)
    raise ValueError(f'{CHECKLIST}: names {path} §{section}, and that file has no such heading')


def rests_on(line: Line) -> bool:
    path, _, number = line.where.rpartition(':')
    return any(path == file and first <= int(number) <= last for file, first, last in places())
