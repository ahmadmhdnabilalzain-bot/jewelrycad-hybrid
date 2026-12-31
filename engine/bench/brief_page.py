"""The page of a design brief: each place quoted once, and the whole held under LIMIT characters however much it is given.

    page = Page(); page.head('## Sizes'); page.quote(lines, tier=THIS); text = page.render()

When the page is over LIMIT, quoted lines give way one at a time: first from the sections over their BUDGETS, there the
least needed tier (WRONG, then THIS element, then GENERAL), within a tier the lowest rank of agent/KNOWLEDGE.md, then the
last one written. A line that gives way is never dropped: the section names its file and heading to read instead, and the
head of the brief counts them. A must line (bench.must: what an M line of agent/CHECKLIST.md rests on) never gives way
and is never shortened.
"""
from __future__ import annotations

import functools
import re
from dataclasses import dataclass

from . import grade, know, must
from .know import SEALED
from .refs import Line, follow, rank

LIMIT = 30_000                              # characters of a whole brief
LONGEST = 400                               # characters of one quoted line
WRONG, THIS, GENERAL = 1, 2, 3              # why a line is there: it stops a piece; its own elements need it; advice
BUDGETS = {'design': 1500, 'kind': 6000, 'elements': 10000, 'conditional': 3500, 'sizes': 1200, 'photo': 2500, 'similar': 1500,
           'wrong': 3000}                   # characters of quoted lines a section keeps before others have to give way


# when the page is too long: everything else gives way before a recipe, and a recipe before a lesson of this piece
FIRST = 2
GIVES_WAY = {'recipe': 1, 'lesson': 0}


class BriefTooLong(ValueError):
    """What may not give way is longer than LIMIT by itself."""


@dataclass
class Quote:
    line: Line
    section: str
    tier: int
    kept: bool                              # may never give way
    order: int
    pointed: bool = False

    def text(self) -> str:
        said = _flat(self.line.text)
        if not self.kept and len(said) > LONGEST:
            said = said[:LONGEST].rsplit(' ', 1)[0] + ' ...'
        graded = ''                                                     # a csv row already says its own
        if grade.FIGURE.search(said) and '[grade ' not in said:
            graded = f' [grade {grade.of_text(self.line.text, self.line.where)}]'
        return f'- [{self.line.kind}] {said}{graded}  ({self.line.where})'


def _flat(text: str) -> str:
    return re.sub(r'\s+', ' ', text).strip()


def short(text: str) -> str:
    text = _flat(text)
    return text if len(text) <= LONGEST else text[:LONGEST].rsplit(' ', 1)[0] + ' ...'


@functools.cache
def _headings(path: str) -> list[tuple[int, str]]:
    lines = (know.ROOT / path).read_text(encoding='utf-8').splitlines()
    return [(n, l.lstrip('#').strip()) for n, l in enumerate(lines, 1) if re.match(r'#{1,6} ', l)]


def _place(line: Line) -> tuple[str, str, str]:
    """(file, heading there, what to find under it): a pointer a reader can follow."""
    path, _, number = line.where.rpartition(':')
    if path.endswith('.md'):
        above = [title for n, title in _headings(path) if n <= int(number)]
        return path, above[-1] if above else '', number
    return path, '', re.split(r'[:(\s]', _flat(line.text), maxsplit=1)[0]


def _pointers(quotes: list[Quote], closed: re.Pattern | None) -> list[str]:
    """One line per file: the headings, and the lines or names under each. A heading naming a left-out piece is dropped.
    Tools are run, not read, and a module's dotted name is its place under engine/: one line holds them all."""
    modules = [_place(q.line)[2] for q in quotes if q.line.where.rpartition(':')[0].endswith('.py')]
    quotes = [q for q in quotes if not q.line.where.rpartition(':')[0].endswith('.py')]
    files: dict[str, dict[str, list[str]]] = {}
    for q in quotes:
        path, heading, item = _place(q.line)
        if closed and closed.search(heading):
            heading = ''
        files.setdefault(path, {}).setdefault(heading, []).append(item)
    out = []
    for path, headings in files.items():
        parts = [f'{h + ": " if h else ""}{", ".join(dict.fromkeys(items))}' for h, items in headings.items()]
        out.append(f'- (not quoted, read there) {path}: {"; ".join(parts)}')
    if modules:
        out.append(f'- (tools under engine/, not quoted) {", ".join(dict.fromkeys(modules))}')
    return out


class Page:
    """The brief being written: it quotes each place once, keeps the gaps, and never hands out what is closed."""

    def __init__(self, closed: re.Pattern | None = None, without: tuple[str, ...] = ()):
        self.closed = closed                        # lines naming a piece left out of this brief
        self.without = without                      # those pieces
        self.section = 'head'
        self.items: list[tuple[str, str | Quote]] = []          # (section, a line of text or a quote)
        self.gaps: list[str] = []
        self.said: set[str] = set()

    def head(self, title: str, section: str | None = None) -> None:
        self.section = section or self.section
        self.add('')
        self.add(title)

    def add(self, line: str) -> None:
        self.items.append((self.section, line))

    def is_closed(self, line: Line) -> bool:
        said = f'{line.where} {line.text}'
        return bool(SEALED.search(said) or (self.closed and self.closed.search(said)))

    def quote(self, lines: list[Line], tier: int = THIS, keep: bool = False) -> None:
        lines = [l for l in lines if not self.is_closed(l)]
        fresh = list({_flat(l.text): l for l in lines if _flat(l.text) not in self.said}.values())
        if lines and not fresh:
            self.add(f'- (said above: {", ".join(dict.fromkeys(l.where for l in lines))})')
        for line in sorted(fresh, key=rank):
            self.said.add(_flat(line.text))
            kept = keep or must.rests_on(line)
            self.items.append((self.section, Quote(line, self.section, tier, kept, len(self.items))))

    def refs(self, label: str, refs: list[str], tier: int = THIS, keep: bool = False) -> None:
        lines = [l for r in refs for l in follow(r)]
        if lines and all(self.is_closed(l) for l in lines):
            self.gaps.append(f'{label}: every line names a sealed or left-out piece, so none is quoted')
            return
        self.add(f'{label}:')
        self.quote(lines, tier, keep)

    def render(self) -> str:
        """The page, under LIMIT. Lines give way here, so it is rendered once."""
        quotes = [item for _, item in self.items if isinstance(item, Quote)]
        while len(text := self._text(quotes)) >= LIMIT:
            candidates = [q for q in quotes if not (q.kept or q.pointed)]
            if not candidates:
                raise BriefTooLong(f'brief: {len(text)} characters with every line that may give way only pointed at; '
                                   f'the must lines alone are {sum(len(q.text()) for q in quotes if q.kept)}')
            used = self._used(quotes)
            worst = max(candidates, key=lambda q: (GIVES_WAY.get(q.line.kind, FIRST), used[q.section] > BUDGETS.get(q.section, 0),
                                                   q.tier, used[q.section] / BUDGETS.get(q.section, 1), rank(q.line), q.order))
            worst.pointed = True
        return text

    def floor(self) -> int:
        """The length of the page with every line that may give way only pointed at: what is left under LIMIT then is
        all the room there is."""
        quotes = [item for _, item in self.items if isinstance(item, Quote)]
        were = [q.pointed for q in quotes]
        for q in quotes:
            q.pointed = not q.kept
        length = len(self._text(quotes))
        for q, was in zip(quotes, were, strict=True):
            q.pointed = was
        return length

    @staticmethod
    def _used(quotes: list[Quote]) -> dict[str, int]:
        used: dict[str, int] = {}
        for q in quotes:
            used[q.section] = used.get(q.section, 0) + (0 if q.pointed else len(q.text()) + 1)
        return used

    def _text(self, quotes: list[Quote]) -> str:
        out: list[str] = []
        pointed = [q for q in quotes if q.pointed]
        for at, (section, item) in enumerate(self.items):
            if isinstance(item, str):
                out.append(item)
            elif not item.pointed:
                out.append(item.text())
            last = at + 1 == len(self.items) or self.items[at + 1][0] != section
            if last:
                out += _pointers([q for q in pointed if q.section == section], self.closed)
        if pointed:
            count: dict[str, int] = {}
            for q in pointed:
                count[q.section] = count.get(q.section, 0) + 1
            where = ', '.join(f'{name} {n}' for name, n in count.items())
            cut = f'{len(pointed)} lines are only pointed at, not quoted ({where}): read them where each section says.'
            out.insert(2, cut)
            out += ['', f'Left out for length: {cut}']                  # said again at the end, where the reading stops
        return '\n'.join(out) + '\n'
