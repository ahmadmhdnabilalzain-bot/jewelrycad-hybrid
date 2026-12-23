"""The questions a reading calls for, so what the brief leaves out is still found before building.

    python -m bench.searches reading.yaml

One question per element (its part, its technique, its stones) and one per metal, weight, wearing and size of the piece.
The hand-over asks each with bench.know.ask and wants the places it answers opened. A key never changes its meaning.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

from bench import know, vocabulary
from bench.reading import OUTSIDE, Reading, ReadingError, load

ANSWERS = 5   # places shown for each question


@dataclass(frozen=True)
class Search:
    key: str
    question: str


def _label(name: str) -> str:
    part = vocabulary.parts().get(name)
    label = part.name.lower() if part else name.rsplit('.', 1)[-1].replace('_', ' ')
    family = name.split('.')[0]
    return label if '.' not in name or family in label else f'{family} {label}'   # `plain` alone finds no shank


def questions(reading: Reading) -> list[Search]:
    """Short questions: a word like `built` or `sizes` in every question pulls in pages about something else."""
    out: list[Search] = []
    for number, element in enumerate(reading.elements, 1):
        key = f'element{number}'
        part = element.words if element.name == OUTSIDE else f'{_label(element.name)} {element.words}'.strip()
        out += [Search(f'{key}.part', part), Search(f'{key}.sizes', f'{part} thickness')]
        if element.technique not in (OUTSIDE, element.name, 'plain'):
            out.append(Search(f'{key}.technique', _label(element.technique)))
        if element.stones:
            out.append(Search(f'{key}.stones', f'{part} stone seat setting'))
    kind = reading.words if reading.kind == OUTSIDE else reading.kind.replace('.', ' ').replace('_', ' ')
    out += [Search('piece.metal', f'{reading.metal} {kind} casting finishing'),
            Search('piece.weight', f'{kind} weight grams'),
            Search('piece.wear', f'{kind} worn comfort catches'),
            Search('piece.size', f'{kind} size diameter length')]
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('reading')
    try:
        reading = load(Path(p.parse_args(argv).reading))
    except ReadingError as e:
        print(f'refused: {e}')
        return 1
    for search in questions(reading):
        print(f'## {search.key}: {search.question}')
        for fact in know.ask(search.question, limit=ANSWERS):
            print(f'- {fact.where}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
