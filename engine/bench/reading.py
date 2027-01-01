"""The reading: what the agent saw on the photo, in the names of the vocabulary. The design brief is made from it.

    kind: ring.halo                 # an id of taxonomy.yaml piece_types, or only the family (`brooch`) when no id fits
    worn: on the ring finger
    metal: 18k yellow
    size: US 7                      # or `not given`
    elements:
      - {name: head.halo, count: 1, technique: pave.bead_set, role: main, stones: 16,
         made_of: stone, relief: 0.4, lies: 'over the shank'}
      - {name: not in the vocabulary, words: knotted silk cord, count: 1, technique: plain, role: minor}
    writing: no                     # is writing (letters, a name, a mark) on the photo: yes, no or cannot tell
    questions: ['is the back of the head open?']
    corrections:                    # parts no real piece could have, replaced (bench.corrections,
      - {part: clasp, element: box clasp, shows: a ring with no way to open, why: it cannot be opened,
         built: a box clasp of the same width, asked: no, box: [412, 610, 486, 668]}    # agent/skills/impossible_details.md)
                                    # links that run into each other also give `chain` (bench.chain_mend)

`name` is an id of the vocabulary (a part, or a motif, technique or style), `technique` a vocabulary id or one of the
`constructions` of agent/brief_map.yaml, `stones` how many stones that element holds (left out: none).

Three questions decide most wrong first builds; answer them for every element, from the photo enlarged (the brief lists
what is left open):
    made_of  stone | grain (a metal bead or line that only looks set) | wire | leaf | sheet | solid
    relief   how high it stands against its own width: 0 flat, 0.5 a dome, 1 as high as it is wide
    openings the outline of each opening that shows metal behind it, in photo pixels: [[[x, y], [x, y], [x, y], ..], ..]. No
             mask finds these; bench.shut_opening refuses a build that is closed there. Openings that show the ground
             need no trace
    widened  yes: openings the photo shows narrower than casting keeps open (0.4 mm) are built at 0.4 mm, and the customer
             is told; left out, such an opening is refused
    lies     what it lies over or under, and what grows out of what ('over the band', 'under nothing')
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import yaml

from . import corrections, safe_yaml, vocabulary
from .know import ROOT

BRIEF_MAP = ROOT / 'agent/brief_map.yaml'
OUTSIDE = 'not in the vocabulary'
ROLES = ('main', 'minor')
MARKED = re.compile(r'letter|writing|inscri|engrav|hallmark|maker|monogram|initial', re.I)
LONGEST_FIELD = 200
MOST_POINTS = 60        # of one traced opening
MOST = {'elements': 30, 'questions': 30, 'openings': 40}      # in one reading: the brief has one page for them
REQUIRED = ('kind', 'worn', 'metal', 'size', 'elements')
OPTIONAL = ('questions', 'words', 'writing', 'corrections')   # words: what the piece is, when its kind is outside the vocabulary
ELEMENT_REQUIRED = ('name', 'count', 'technique', 'role')
ELEMENT_OPTIONAL = ('words', 'stones', 'made_of', 'relief', 'lies', 'widened', 'openings')
WRITING = ('yes', 'no', 'cannot tell')     # left out: cannot tell
MADE_OF = ('stone', 'grain', 'wire', 'leaf', 'sheet', 'solid')


class ReadingError(ValueError):
    """Says what is wrong with the reading file, where, and what would be right."""


@dataclass(frozen=True)
class Element:
    name: str                       # vocabulary id, or OUTSIDE
    words: str                      # the reader's own words, for an element outside the vocabulary
    count: int
    technique: str
    role: str
    stones: int = 0
    made_of: str = ''
    relief: float | None = None
    lies: str = ''
    widened: bool = False         # its openings under the casting floor are built at the floor
    openings: tuple = ()          # outlines ((x, y), ..) in photo pixels, of those that show metal behind them

    @property
    def unanswered(self) -> tuple[str, ...]:
        answers = {'made_of': self.made_of, 'relief': self.relief, 'lies': self.lies}
        return tuple(name for name, answer in answers.items() if answer in ('', None))

    @property
    def said(self) -> str:
        return f'{self.words} ({OUTSIDE})' if self.name == OUTSIDE else self.name


@dataclass(frozen=True)
class Reading:
    kind: str
    worn: str
    metal: str
    size: str
    elements: tuple[Element, ...]
    questions: tuple[str, ...] = ()
    words: str = ''
    writing: str = 'cannot tell'
    corrections: tuple = ()     # bench.corrections.Correction

    @property
    def said(self) -> str:
        return f'{self.words} ({OUTSIDE})' if self.kind == OUTSIDE else self.kind

    @property
    def family(self) -> str:
        return self.kind.split('.')[0]

    @property
    def stones(self) -> int:
        return sum(e.stones for e in self.elements)


def constructions() -> dict:
    return yaml.safe_load(BRIEF_MAP.read_text(encoding='utf-8'))['constructions']


def _fields(given, required, optional, where: str) -> dict:
    if not isinstance(given, dict):
        raise ReadingError(f'{where}: must be a mapping of {", ".join(required)}')
    missing = [k for k in required if given.get(k) in (None, '')]
    unknown = [k for k in given if k not in (*required, *optional)]
    if missing or unknown:
        raise ReadingError(f'{where}: missing {missing}, unknown {unknown}; the fields are {[*required, *optional]}')
    return given


def _scalar(value, where: str, field: str) -> str:
    """One plain line of text: a job's file may not smuggle structure or a long text into a brief or a message."""
    if not isinstance(value, (str, int, float)) or len(str(value)) > LONGEST_FIELD:
        raise ReadingError(f'{where}: {field} must be one text of at most {LONGEST_FIELD} characters')
    return str(value)


def _known(name: str, among: dict, extra: tuple, where: str, what: str) -> str:
    if name in among or name in extra:
        return name
    near = ', '.join(vocabulary.nearest(name, among)) or 'none close'
    raise ReadingError(f'{where}: {name!r} is no {what} of the vocabulary; nearest: {near}. If the vocabulary really has '
                       f'no name for it, write `{OUTSIDE}` and say it in `words`.')


def _whole(value, least: int, where: str, what: str) -> int:
    if type(value) is not int or value < least:
        raise ReadingError(f'{where}: {what} must be a whole number of {least} or more, not {value!r}')
    return value


def _answers(f: dict, where: str) -> dict:
    """The per-element questions that were answered; an answer in another form is refused, not ignored."""
    found = {}
    if 'made_of' in f:
        if f['made_of'] not in MADE_OF:
            raise ReadingError(f'{where}: made_of must be one of {list(MADE_OF)}, not {f["made_of"]!r}')
        found['made_of'] = f['made_of']
    if 'relief' in f:
        if type(f['relief']) not in (int, float) or not 0 <= f['relief'] <= 10:
            raise ReadingError(f'{where}: relief must be a number from 0 (flat) up, height over width, not {f["relief"]!r}')
        found['relief'] = float(f['relief'])
    if 'widened' in f:
        if not isinstance(f['widened'], bool):
            raise ReadingError(f'{where}: widened must be yes or no, not {f["widened"]!r}')
        found['widened'] = f['widened']
    if 'openings' in f:
        found['openings'] = _outlines(f['openings'], where)
    if 'lies' in f:
        found['lies'] = _scalar(f['lies'], where, 'lies')
    return found


def _outlines(given, where: str) -> tuple:
    if not isinstance(given, list):
        raise ReadingError(f'{where}: openings must be a list of outlines')
    _not_too_many(given, 'openings', where)
    for n, outline in enumerate(given, 1):
        if not (isinstance(outline, list) and 3 <= len(outline) <= MOST_POINTS and all(
                isinstance(p, list) and len(p) == 2 and all(type(v) is int and v >= 0 for v in p) for p in outline)):
            raise ReadingError(f'{where}: opening {n} must be 3 to {MOST_POINTS} points [x, y] in whole photo pixels')
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1])) / 2
        if not area:
            raise ReadingError(f'{where}: opening {n} encloses nothing')
    return tuple(tuple(map(tuple, outline)) for outline in given)


def _element(given, where: str) -> Element:
    f = _fields(given, ELEMENT_REQUIRED, ELEMENT_OPTIONAL, where)
    name = _known(_scalar(f['name'], where, 'name'), vocabulary.parts(), (OUTSIDE,), where, 'part')
    if name == OUTSIDE and not f.get('words'):
        raise ReadingError(f'{where}: an element outside the vocabulary needs `words` saying what it is')
    technique = _known(_scalar(f['technique'], where, 'technique'), vocabulary.parts(), (OUTSIDE, *constructions()), where, 'technique')
    if f['role'] not in ROLES:
        raise ReadingError(f'{where}: role must be one of {list(ROLES)}, not {f["role"]!r}')
    return Element(name, _scalar(f.get('words', ''), where, 'words'), _whole(f['count'], 1, where, 'count'), technique, f['role'],
                   _whole(f.get('stones', 0), 0, where, 'stones'), **_answers(f, where))


def _not_too_many(items: list, what: str, source: str) -> None:
    if len(items) > MOST[what]:
        raise ReadingError(f'{source}: {len(items)} {what}, at most {MOST[what]}')


def parse(data, source: str) -> Reading:
    f = _fields(data, REQUIRED, OPTIONAL, source)
    kind = _known(_scalar(f['kind'], f'{source}', 'kind'), vocabulary.kinds(), (OUTSIDE, *vocabulary.families()), f'{source}: kind', 'kind of piece')
    if kind == OUTSIDE and not f.get('words'):
        raise ReadingError(f'{source}: a piece outside the vocabulary needs `words` saying what it is')
    if not isinstance(f['elements'], list) or not f['elements']:
        raise ReadingError(f'{source}: elements must be a list with at least one element')
    _not_too_many(f['elements'], 'elements', source)
    elements = tuple(_element(e, f'{source}: element {n} ({e.get("name", "?") if isinstance(e, dict) else "?"})')
                     for n, e in enumerate(f['elements'], 1))
    questions = f.get('questions') or []
    if not isinstance(questions, list):
        raise ReadingError(f'{source}: questions must be a list')
    _not_too_many(questions, 'questions', source)
    worn, metal, size = (_scalar(f[k], source, k) for k in ('worn', 'metal', 'size'))
    writing = f.get('writing', 'cannot tell')
    writing = {True: 'yes', False: 'no'}.get(writing, writing) if isinstance(writing, bool) else writing   # YAML's yes/no
    if writing not in WRITING:
        raise ReadingError(f'{source}: writing must be one of {", ".join(WRITING)}')
    try:
        names = {(e.words if e.name == OUTSIDE else e.name): e for e in elements}
        fixed = {n for n, e in names.items()
                 if e.role == 'main' or e.stones or 'motif.lettering' in (e.name, e.technique) or MARKED.search(e.words)}
        mended = corrections.parse(f.get('corrections'), set(names), source, fixed)
    except ValueError as e:
        raise ReadingError(str(e)) from e
    return Reading(kind, worn, metal, size, elements, tuple(_scalar(q, source, 'a question') for q in questions),
                   _scalar(f.get('words', ''), source, 'words'), writing, mended)


def ask_before_paying(reading: Reading) -> list[dict]:
    """Everything the customer is asked in the chat before payment, from the reading alone, nothing built:
    {text, question, proposal} for each declared correction, and each open question of the reading."""
    return [corrections.ask(c) for c in reading.corrections] + [{'text': '', 'question': q, 'proposal': ''}
                                                                for q in reading.questions]


def open_lines(reading: Reading, ordered_text: str | None) -> tuple:
    """What the hand-over may not pass over in silence, for the spec sheet (Piece.remarks)."""
    if reading.writing == 'no' or ordered_text:
        return ()
    seen = 'is on the photo' if reading.writing == 'yes' else 'may be on the photo (cannot tell)'
    return (f'OPEN, ask the customer: writing {seen} and the order gives no text. What does it say, and where? '
            'Nothing is lettered until they answer.',)


# the order's kind is one of checklist.Order.kind. A brooch is its own kind; a pendant order still takes a brooch
# reading, for a brooch also worn on a chain
ORDER_FAMILIES = {'brooch': ('brooch',), 'ring': ('ring',), 'bracelet': ('bracelet', 'anklet'), 'necklace': ('necklace',), 'earrings': ('earring',),
                  'pendant': ('pendant', 'brooch'), 'cufflinks': ('cufflinks',), 'tie_bar': ('tie_bar',),
                  'head_ornament': ('head_ornament',)}


def differences(reading: Reading, order_kind: str, built: tuple, photo_stones: int) -> list[str]:
    """Where the piece is not what its own reading says. `built`: (name or words, count) per element the script made."""
    wrong = []
    if reading.family not in ORDER_FAMILIES.get(order_kind, ()):
        wrong.append(f'reading.yaml says {reading.kind}, the order is for a {order_kind}')
    read, made = Counter(), Counter()
    for e in reading.elements:
        read[e.words if e.name == OUTSIDE else e.name] += e.count
    for name, count in built:
        made[name] += count
    for name in sorted(read.keys() | made.keys()):
        if read[name] != made[name]:
            wrong.append(f'element {name!r}: reading.yaml has {read[name]}, Piece.built has {made[name]}')
    if reading.stones != photo_stones:
        wrong.append(f'stones: reading.yaml gives its elements {reading.stones}, photo_stones counts {photo_stones}')
    return wrong


def load(path: Path) -> Reading:
    path = Path(path)
    try:
        data = safe_yaml.load(path)
    except safe_yaml.Unsafe as e:
        raise ReadingError(f'{path.name}: cannot be read: {e}') from e
    return parse(data, path.name)
