"""What earlier jobs taught, by element of the vocabulary. The files and their rules: agent/lessons/README.md.

A lesson is not a rule. It is `checked` when a test reproduces it or two pieces showed it; until then it is 'seen once'.
"""
from __future__ import annotations

import ast
import re
import reprlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import Path

import yaml

from . import safe_yaml, vocabulary
from .know import ROOT, words

POOL = ROOT / 'agent/lessons/pool.yaml'
TEXT_FIELDS = ('what', 'seen', 'cause', 'cure', 'proof', 'element')
FIELDS = (*TEXT_FIELDS, 'piece', 'pieces', 'checked_by')
TEST_REF = re.compile(r'(engine/(?:\w+/)*\w+\.py)::(test_\w+)')
MOST_CHARS = 300                                  # a field says one thing; job files are not trusted
PIECE_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}')
SIZE_WORDS = re.compile(r'\b(big|large|small)\b')        # know.words drops these, but 'too big' is not 'too small'
PRIVATE = {
    'an email address': re.compile(r'[\w.+-]+@[\w-]+\.\w[\w.-]*'),
    'a web address': re.compile(r'https?://|\bwww\.|\b[\w-]+\.(?:com|net|org|io|shop|il|uk)\b', re.IGNORECASE),
    'an image file name': re.compile(r'\.(?:jpe?g|png|heic|webp|gif|tiff?|bmp)\b', re.IGNORECASE),
    'an order or invoice number': re.compile(r'\b(?:order|invoice|customer|client)\s*(?:no\.|number|id|ref)?\s*[:#]?\s*\d{3,}',
                                             re.IGNORECASE),
    'a customer name': re.compile(r"\b(?:customer|client)(?:'s)? name\b|\b(?:Mr|Mrs|Ms|Dr)\.\s+[A-Z]"),
}
PHONE = re.compile(r'(?<![\w.,])\+?\(?\d[\d ()-]*\d(?!\w|[.,]\d)|\b\d{3}\.\d{3}\.\d{4}\b')
PHONE_DIGITS = 8


class LessonError(ValueError):
    """A lessons file that must not be read, said with its file, entry and field."""


@dataclass(frozen=True)
class Lesson:
    what: str
    seen: str
    cause: str
    cure: str
    proof: str
    element: str
    pieces: tuple[str, ...]
    checked_by: str | None
    where: str                                    # path:line of the entry

    @property
    def checked(self) -> bool:
        return (self.checked_by is not None and names_a_test(self.checked_by)) or len(self.pieces) >= 2

    @property
    def status(self) -> str:
        return 'checked' if self.checked else 'seen once'


def names_a_test(ref: str) -> bool:
    """Whether `engine/x.py::test_name` is a test function that stands in the repository."""
    said = TEST_REF.fullmatch(ref)
    if not said or not (ROOT / said[1]).is_file():
        return False
    tree = ast.parse((ROOT / said[1]).read_text(encoding='utf-8'))
    return any(isinstance(n, ast.FunctionDef) and n.name == said[2] for n in tree.body)


def _private_detail(text: str) -> str | None:
    for kind, pattern in PRIVATE.items():
        if pattern.search(text):
            return kind
    if any(sum(c.isdigit() for c in m[0]) >= PHONE_DIGITS for m in PHONE.finditer(text)):
        return 'a phone number'
    return None


def _check_text(value: object, field: str, at: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LessonError(f'{at}, field {field}: must be text that says something, got {reprlib.repr(value)}')
    if len(value) > MOST_CHARS:
        raise LessonError(f'{at}, field {field}: {len(value)} characters; at most {MOST_CHARS}')
    private = _private_detail(value)
    if private:
        raise LessonError(f'{at}, field {field}: holds {private}; a lesson carries no customer or order detail')
    return value.strip()


def _check_element(element: str, at: str) -> None:
    known = {**vocabulary.kinds(), **vocabulary.parts()}
    if element not in known:
        near = ', '.join(vocabulary.nearest(element, known)) or 'none close'
        raise LessonError(f'{at}, field element: {element!r} is not in the vocabulary; nearest: {near}')


def _check_pieces(entry: dict, at: str) -> tuple[str, ...]:
    if ('piece' in entry) == ('pieces' in entry):
        raise LessonError(f'{at}, field piece: give `piece` (one id) or `pieces` (a list), exactly one of them')
    field = 'piece' if 'piece' in entry else 'pieces'
    given = [entry[field]] if field == 'piece' else entry[field]
    if not isinstance(given, list) or not given:
        raise LessonError(f'{at}, field {field}: must name at least one piece')
    ids = [_check_text(g, field, at) for g in given]
    for piece in ids:
        if not PIECE_ID.fullmatch(piece):
            raise LessonError(f'{at}, field {field}: {piece!r} is not an opaque id (letters, digits, - and _)')
    return _union(ids)


def piece_id(name: str, at: str) -> str:
    """`name` as a piece id, refused as one written in a lessons file would be."""
    return _check_pieces({'piece': name}, at)[0]


def _lesson(entry: object, at: str, where: str) -> Lesson:
    if not isinstance(entry, dict):
        raise LessonError(f'{at}: an entry is a mapping of {", ".join(FIELDS)}')
    for field in entry:
        if field not in FIELDS:
            raise LessonError(f'{at}, field {str(field)[:40]}: no such field; there are {", ".join(FIELDS)}')
    said = {f: _check_text(entry.get(f), f, at) for f in TEXT_FIELDS}
    if not re.search(r'\d', said['proof']):
        raise LessonError(f'{at}, field proof: the measurement that proves it must contain a number')
    if not words(said['cause']):
        raise LessonError(f'{at}, field cause: has no word to tell it from another cause')
    _check_element(said['element'], at)
    test = entry.get('checked_by')
    if test is not None:
        test = _check_text(test, 'checked_by', at)
        if not names_a_test(test):
            raise LessonError(f'{at}, field checked_by: {test!r} is no test in the repository (engine/x.py::test_name)')
    return Lesson(**said, pieces=_check_pieces(entry, at), checked_by=test, where=where)


def read(path: Path) -> list[Lesson]:
    """The validated lessons of a job's file, or of any file that is not trusted."""
    return _read(path, safe_yaml.text_of)


def read_pool(path: Path = POOL) -> list[Lesson]:
    """The pool's lessons. A person keeps the pool, and it grows, so it has no size cap."""
    return _read(path, lambda p: p.read_text(encoding='utf-8'))


def _read(path: Path, text_of: Callable[[Path], str]) -> list[Lesson]:
    path = Path(path).resolve()
    name = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()
    try:
        text = text_of(path)
        entries = safe_yaml.parse(text)
        root = yaml.compose(text, Loader=yaml.SafeLoader)        # safe once parsed; only for the line numbers
    except (OSError, ValueError, RecursionError, KeyError, IndexError, AttributeError, yaml.YAMLError) as error:
        raise LessonError(f'{name}: {str(error)[:200]}') from error
    if not isinstance(entries, list):
        raise LessonError(f'{name}: must be a list of lessons ([] for a job that taught none)')
    out = []
    for n, (node, entry) in enumerate(zip(root.value, entries, strict=True), 1):
        out.append(_lesson(entry, f'{name}: entry {n}', f'{name}:{node.start_mark.line + 1}'))
    return out


def pool() -> list[Lesson]:
    """None where the pool is not there: the sandbox of an exam hides it."""
    return read_pool() if POOL.is_file() else []


def for_element(element: str) -> list[Lesson]:
    """The pool's lessons on an element, on what it is part of and on its own parts; checked ones first."""
    found = [x for x in pool()
             if x.element == element or x.element.startswith(f'{element}.') or element.startswith(f'{x.element}.')]
    return sorted(found, key=lambda x: not x.checked)


def _union(ids: Iterable[str]) -> tuple[str, ...]:
    """Each piece once, however its id is capitalised: one piece must never count as two."""
    first: dict[str, str] = {}
    for piece in ids:
        first.setdefault(piece.lower(), piece)
    return tuple(first.values())


def key(lesson: Lesson) -> tuple:
    """What makes two entries one lesson: the element and the cause in normalised words."""
    return lesson.element, tuple(words(lesson.cause)), tuple(SIZE_WORDS.findall(lesson.cause.lower()))


def merge(old: list[Lesson], new: list[Lesson]) -> list[Lesson]:
    """One lesson per element and cause. The first telling is kept; pieces and a test are added to it."""
    merged: dict[tuple, Lesson] = {}
    for lesson in (*old, *new):
        have = merged.get(key(lesson))
        if have is None:
            merged[key(lesson)] = replace(lesson, pieces=_union(lesson.pieces))
        else:
            merged[key(lesson)] = replace(have, pieces=_union((*have.pieces, *lesson.pieces)),
                                          checked_by=have.checked_by or lesson.checked_by)
    return list(merged.values())
