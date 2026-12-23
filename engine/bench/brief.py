"""The design brief of a piece: everything the repository holds about this kind and these elements, each line quoted with
its file and line. Nothing is written here: agent/brief_map.yaml says where to look.

    python -m bench.brief reading.yaml                      (from engine/; as the agent: the `brief` tool)
    python -m bench.brief reading.yaml --without ring008    leave a finished piece out (an exam on that piece)

The reading is described in bench/reading.py. What the repository cannot answer is listed under Gaps, never filled in.
Lines are tagged with their rank of agent/KNOWLEDGE.md (rule, recipe, research, lesson, tool); the photo and the order
come before all of them, and where two lines conflict the higher rank wins.
"""
from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field

import yaml

from . import finished, lessons, vocabulary
from .know import SEALED
from .reading import BRIEF_MAP, OUTSIDE, Element, Reading, ReadingError, load
from .refs import BrokenRef, Line, follow, rank

LONGEST = 380                               # characters of one quoted line
SIMILAR = 3                                 # finished pieces shown
KIND_PARTS = (('recipe', 'How it is put together'), ('sizes', 'Sizes'), ('shank', 'Shank'), ('floors', 'Floors'), ('weight', 'Weight'),
              ('hangs', 'How it hangs'), ('closes', 'How it closes'), ('comfort', 'Comfort'), ('bought', 'Bought, not cast'),
              ('skills', 'Pages'), ('tools', 'Tools'))


def brief_map() -> dict:
    return yaml.safe_load(BRIEF_MAP.read_text(encoding='utf-8'))


KARAT = re.compile(r'\b(14|18|21|22)\s*(?:k|kt|ct|carat|karat)\b', re.IGNORECASE)
US_SIZE = re.compile(r'\bUS\s*(\d+(?:\.\d+)?)\b', re.IGNORECASE)
DEFAULT_KARAT = '18'                        # engine_defaults default_metal
SOFT_KARATS = ('21', '22')
NEEDED = {'ring': ('shank', 'weight'), 'bracelet': ('weight',), 'necklace': (), 'pendant': (), 'earring': (),
          'brooch': ()}                     # what a family's brief says it lacks when no row is for this kind


def _table_size(us: str) -> str | None:
    """The size as the table writes it (7.0 is 7); None when the table has no row for it."""
    size = f'{float(us):g}' if len(us) < 8 else us
    try:
        follow(f'knowledge/reference/ring_sizes_us.csv#{size}')
    except BrokenRef:
        return None
    return size


def filled(refs: list[str], reading: Reading) -> list[str]:
    """Pointers with the order's own karat and US size put in; a pointer whose value the order does not give is dropped."""
    karat = KARAT.search(reading.metal)
    us = US_SIZE.search(reading.size)
    values = {'{karat}': karat.group(1) if karat else DEFAULT_KARAT, '{us}': _table_size(us.group(1)) if us else None}
    out = []
    for ref in refs:
        for name, value in values.items():
            if name in ref:
                ref = ref.replace(name, value) if value else ''
        if ref:
            out.append(ref)
    return out


def covers(prefix: str, name: str) -> bool:
    """`head.prong` covers head.prong_4; `bail` covers bail.hinged; `ring` covers ring.halo."""
    return name == prefix or name.startswith((prefix + '.', prefix + '_'))


@dataclass
class Page:
    """The brief being written: it quotes each place once, keeps the gaps, and never hands out what is closed."""
    closed: re.Pattern | None = None            # lines naming a piece left out of this brief
    without: tuple[str, ...] = ()               # those pieces
    text: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    said: set[tuple[str, str]] = field(default_factory=set)

    def head(self, title: str) -> None:
        self.text += ['', title]

    def add(self, line: str) -> None:
        self.text.append(line)

    def is_closed(self, line: Line) -> bool:
        return self._closed(f'{line.where} {line.text}')

    def quote(self, lines: list[Line]) -> None:
        lines = [l for l in lines if not self.is_closed(l)]
        fresh = list({(l.where, l.text): l for l in lines if (l.where, l.text) not in self.said}.values())
        if lines and not fresh:
            self.add(f'- (said above: {", ".join(dict.fromkeys(l.where for l in lines))})')
        for l in sorted(fresh, key=rank):
            self.said.add((l.where, l.text))
            self.add(f'- [{l.kind}] {_short(l.text)}  ({l.where})')

    def _closed(self, said: str) -> bool:
        return bool(SEALED.search(said) or (self.closed and self.closed.search(said)))

    def refs(self, label: str, refs: list[str]) -> None:
        lines = [l for r in refs for l in follow(r)]
        if lines and all(self.is_closed(l) for l in lines):
            self.gaps.append(f'{label}: every line names a sealed or left-out piece, so none is quoted')
            return
        self.add(f'{label}:')
        self.quote(lines)


def _short(text: str) -> str:
    text = re.sub(r'\s+', ' ', text).strip()
    return text if len(text) <= LONGEST else text[:LONGEST].rsplit(' ', 1)[0] + ' ...'


def _term(page: Page, term) -> None:
    page.quote([Line(f'{term.name}: {term.definition}' if term.definition else term.name, term.where, 'recipe')])


# ---- the sections ------------------------------------------------------------------------------------------------

def _size_gap(page: Page, reading: Reading) -> None:
    us = US_SIZE.search(reading.size)
    if reading.family == 'ring' and us and not _table_size(us.group(1)):
        page.gaps.append(f'size {reading.size!r}: the ring size table has no row for it')


def _kind(page: Page, reading: Reading, book: dict) -> None:
    page.head(f'## This kind: {reading.kind}')
    if reading.kind in vocabulary.kinds():
        _term(page, vocabulary.kinds()[reading.kind])
    else:
        page.gaps.append(f'kind {reading.kind!r}: the vocabulary has no id for this piece, only its family')
    entries = [body for key, body in book['kinds'].items() if covers(key, reading.kind)]
    if not entries:
        page.gaps.append(f'kind {reading.kind!r}: no standards (sizes, weight, how it is worn) for this family')
    for key, label in KIND_PARTS:
        refs = filled([r for body in entries for r in body.get(key, [])], reading)
        if refs:
            page.refs(label, refs)
        elif key in NEEDED.get(reading.family, ()):
            page.gaps.append(f'kind {reading.kind!r}: no {label.lower()} row is for this kind; rows of other kinds '
                             'are not its standard')
    _size_gap(page, reading)
    _own_weights(page, reading)
    page.refs('Floors for every piece', book['everything']['floors'])
    karat = KARAT.search(reading.metal)
    if karat and karat.group(1) in SOFT_KARATS:
        page.refs(f'{karat.group(1)}k is soft', book['everything']['soft_gold'])


def _entries(element: Element, book: dict) -> list[dict]:
    names = [n for n in (element.name, element.technique) if n != OUTSIDE]
    found = [e for e in book['parts'] if any(covers(m, n) for m in e['match'] for n in names)]
    return found + [book['constructions'][n] for n in names if n in book['constructions']]


def _element(page: Page, number: int, element: Element, book: dict, reading: Reading) -> None:
    stones = f', {element.stones} stones' if element.stones else ''
    page.head(f'### {number}. {element.said} x{element.count}, {element.role}; {element.technique}{stones}')
    _seen(page, element)
    for name in dict.fromkeys((element.name, element.technique)):
        if name in vocabulary.parts():
            _term(page, vocabulary.parts()[name])
    entries = _entries(element, book)
    for key, label, missing in (('rules', 'Rule', 'no rule'), ('skills', 'Skill page', 'no skill page'),
                                ('tools', 'Tool', 'no tool')):
        refs = filled(list(dict.fromkeys(r for e in entries for r in e.get(key, []))), reading)
        if refs:
            page.refs(label, refs)
        else:
            page.gaps.append(f'element {number} ({element.said}): {missing} in agent/brief_map.yaml')


def _seen(page: Page, element: Element) -> None:
    seen = [f'made of {element.made_of}' if element.made_of else '',
            '' if element.relief is None else f'relief {element.relief:g} of its width',
            f'lies {element.lies}' if element.lies else '']
    if any(seen):
        page.add(f'Read on the photo: {"; ".join(filter(None, seen))}.')


def _unanswered(page: Page, ordered: list[Element]) -> None:
    """One gap line for all the elements: the questions of bench.reading that the reading left open."""
    open_: dict[tuple, list] = {}
    for number, element in enumerate(ordered, 1):
        if element.unanswered:
            open_.setdefault(element.unanswered, []).append(str(number))
    for asked, numbers in open_.items():
        page.gaps.append(f'reading: {", ".join(asked)} not answered for element {", ".join(numbers)}')


def _stage(element: Element, book: dict) -> int:
    return min((e['stage'] for e in _entries(element, book) if 'stage' in e), default=4)


def _elements(page: Page, reading: Reading, book: dict) -> None:
    page.head('## Elements, in the order of building')
    page.add('Only the first line of a skill page is quoted: read each page named below whole before building it.')
    page.refs('Order', book['everything']['order_of_building'])
    ordered = sorted(reading.elements, key=lambda e: _stage(e, book))
    for number, element in enumerate(ordered, 1):
        _element(page, number, element, book, reading)
    _unanswered(page, ordered)


def _conditional(page: Page, reading: Reading, book: dict) -> None:
    """Stones before or after casting, and the machines, only when the piece calls for them."""
    entries = [e for element in reading.elements for e in _entries(element, book)]
    wanted = (('stones', 'Stones: before or after casting', reading.stones or any(e.get('stones') for e in entries)),
              ('machines', 'Machines: fine detail', any(e.get('fine') for e in entries)))
    for key, title, here in wanted:
        if not here:
            continue
        page.head(f'## {title}')
        for part, label in (('rules', 'Rule'), ('skills', 'Skill page'), ('tools', 'Tool')):
            page.refs(label, book[key][part])


def _names(reading: Reading) -> set[str]:
    return {n for e in reading.elements for n in (e.name, e.technique) if n in vocabulary.parts()}


def _sizes(page: Page, book: dict) -> None:
    page.head('## How sure the sizes are')
    page.refs('From a front photo', book['everything']['size'])


def _photo(page: Page, book: dict) -> None:
    page.head('## Tools for every piece')
    for key, label in (('photo', 'Read the photo'), ('compare', 'Compare and sign off'), ('clean', 'Make it castable'),
                       ('versions', 'Lightweight version')):
        page.refs(label, book['everything'][key])


def _own_weights(page: Page, reading: Reading) -> None:
    """Grams of our own delivered pieces that the readers passed and that share an element: a measure, not a rule."""
    found = [p for p, shared in finished.most_like(reading.family, _names(reading), page.without, SIMILAR)
             if shared and p.family == reading.family and p.grams and p.judged == 'same piece']
    if found:
        page.add('Weight of our own passed pieces of this family with a shared element (measured, not a rule):')
        for p in found:
            page.add(f'  {p.id}: {p.grams:g} g, from agent/pieces/{p.id}/sign_off.json')


def _similar(page: Page, reading: Reading, without: tuple[str, ...]) -> None:
    page.head('## Finished pieces most like it')
    found = finished.most_like(reading.family, _names(reading), without, SIMILAR)
    if not found:
        page.gaps.append('no finished piece shares an element with this one')
    for piece, shared in found:
        castable = {True: 'castable', False: 'NOT castable', None: 'castable not recorded'}[piece.castable]
        page.add(f'**{piece.id}** ({piece.family}; {castable}; {piece.judged}); shares {", ".join(shared) or "the family"}')
        page.quote([piece.title, *piece.hard])
        if piece.tools:
            page.add(f'  built with: {", ".join(piece.tools)}')
        if piece.skills:
            page.add(f'  pages: {", ".join(piece.skills)}')
        page.add(f'  read: agent/pieces/{piece.id}/')


def _lessons_of(reading: Reading, without: tuple[str, ...]) -> list:
    """The pool's lessons on these elements. None in an exam (`without`): a job's lesson is filed under the job's name,
    not the design's, so no filter could tell which of them the hidden piece taught."""
    if without:
        return []
    found = {x.where: x for name in sorted(_names(reading) | {reading.kind}) for x in lessons.for_element(name)}
    return [x for x in found.values() if not any(SEALED.search(p) for p in x.pieces)]


def _wrong(page: Page, reading: Reading, book: dict, without: tuple[str, ...]) -> None:
    page.head('## What goes wrong')
    found = _lessons_of(reading, without)
    for lesson in found:
        page.quote([Line(f'({lesson.status}; {lesson.element}) {lesson.what} Cure: {lesson.cure} '
                         f'Proof: {lesson.proof}', lesson.where, 'lesson')])
    if without:
        page.gaps.append('lessons of earlier jobs are not quoted while a piece is left out (an exam)')
    elif not found:
        page.gaps.append('no lesson of an earlier job belongs to these elements yet')
    page.refs('On every piece', book['everything']['usually_wrong'])


def _conflicts(page: Page, reading: Reading, book: dict) -> None:
    """Numbers the repository gives twice for something this piece has: both, and which one rules."""
    here = _names(reading) | {reading.kind}
    live = []
    for c in book['conflicts']:
        if not any(covers(prefix, name) for prefix in c['for'] for name in here):
            continue
        winner, loser = ([l for r in filled(c[side], reading) for l in follow(r)] for side in ('rules', 'over'))
        if not any(page.is_closed(l) for l in winner + loser):
            live.append((c, winner[0], loser[0]))
    if live:
        page.head('## Where two lines differ')
    for c, winner, loser in live:
        page.add(f'{c["about"]}: {c["why"]}.')
        page.add(f'  rules:     {_short(winner.text)}  ({winner.where})')
        page.add(f'  overruled: {_short(loser.text)}  ({loser.where})')


def _questions(page: Page, reading: Reading, book: dict) -> None:
    page.head('## Questions the photo leaves open')
    for q in reading.questions:
        page.add(f'- (the reader) {q}')
    if reading.size.strip().lower() == 'not given':
        page.add('- (the order) no size is given: decide it, and say so in the notes')
    page.refs('Always', book['everything']['open_questions'])


def brief(reading: Reading, without: tuple[str, ...] = ()) -> str:
    hidden = '|'.join(rf'\b{re.escape(w)}\b' for w in without)
    book, page = brief_map(), Page(re.compile(hidden, re.IGNORECASE) if hidden else None, without)
    page.add(f'# Design brief: {reading.kind}, {reading.worn}, {reading.metal}, size {reading.size}')
    page.add('Quoted lines, each with its place. The photo and the order come first; then rule, recipe, research, lesson.')
    _kind(page, reading, book)
    _elements(page, reading, book)
    _conditional(page, reading, book)
    _sizes(page, book)
    _photo(page, book)
    _similar(page, reading, without)
    _wrong(page, reading, book, without)
    _conflicts(page, reading, book)
    _questions(page, reading, book)
    page.head('## Gaps: what the repository does not answer')
    page.text += [f'- {g}' for g in page.gaps] or ['- none found']
    return '\n'.join(page.text) + '\n'


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('reading')
    p.add_argument('--without', action='append', default=[], help='a finished piece to leave out of the brief')
    a = p.parse_args(argv)
    try:
        print(brief(load(a.reading), tuple(a.without)), end='')
    except ReadingError as e:
        print(f'refused: {e}')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
