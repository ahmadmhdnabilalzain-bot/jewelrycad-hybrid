"""Declared corrections: a part the customer's picture shows that no real piece could have, replaced by one that can
(agent/skills/impossible_details.md, founder row 127). The reading carries them (bench.reading), the customer reads them
before paying, and the photo checks and the judges leave out their places.

A declaration is no free pass. It names one part of the reading and one box on the photo; the box is small against the
piece, all boxes together too, and everything outside them is judged by the limits that stand for any piece:

    rows = parse(data['corrections'], {element names}, 'reading.yaml')
    faults(rows, mask)                 # mask: the piece in the photo; a box that is too wide is refused
    excused(rows, shape, photo_size)   # the pixels a comparison leaves out, or None
    for_customer(rows)                 # plain lines for the sheet and the hand-over
    for_judge(rows, photo_size)        # what a judge is told on top of the card
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

PARTS = ('clasp', 'hinge', 'bangle', 'link', 'claw', 'stone', 'pave', 'band', 'pair', 'post', 'bail', 'ear_wire',
         'lettering', 'other')
FIELDS = ('part', 'element', 'shows', 'why', 'built', 'asked', 'box')
MOST = 8
LONGEST = 200
# Of the piece in the photo, by its own pixels AND by the box round it (so that a box over mostly background beside a thin
# piece counts for what it covers). Our judgement, not measured on real orders: a clasp, a few claws or a link fit
BOX_SHARE = 0.10
ALL_SHARE = 0.20
WHOLE = 0.9          # an opening or a hole is left out only when this share of it lies in the boxes


@dataclass(frozen=True)
class Correction:
    part: str
    element: str
    shows: str                      # what the picture shows, in words the customer knows
    why: str                        # why no real piece can be so
    built: str                      # what is made instead
    asked: bool                     # True: the customer must answer `question`; `built` is the proposal
    box: tuple                      # (left, top, right, bottom) in photo pixels
    question: str = ''


def parse(given, elements, where: str) -> tuple[Correction, ...]:
    """The reading's `corrections` list. elements: the names it may point to. Raises ValueError."""
    if given in (None, []):
        return ()
    if not isinstance(given, list) or len(given) > MOST:
        raise ValueError(f'{where}: corrections must be a list of at most {MOST} rows; a picture with more faults than '
                         'that is the customer\'s to settle')
    return tuple(_row(row, elements, f'{where}: correction {n}') for n, row in enumerate(given, 1))


def _row(row, elements, where: str) -> Correction:
    if not isinstance(row, dict):
        raise ValueError(f'{where}: must be a mapping of {", ".join(FIELDS)}')
    missing = [k for k in FIELDS if row.get(k) in (None, '')]
    unknown = [k for k in row if k not in (*FIELDS, 'question')]
    if missing or unknown:
        raise ValueError(f'{where}: missing {missing}, unknown {unknown}; the fields are {[*FIELDS, "question"]}')
    for field in ('part', 'element', 'shows', 'why', 'built', 'question'):
        value = row.get(field, '')
        if not isinstance(value, str) or len(value) > LONGEST or '\n' in value.strip():
            raise ValueError(f'{where}: {field} must be one line of at most {LONGEST} characters')
    if row['part'] not in PARTS:
        raise ValueError(f'{where}: part must be one of {list(PARTS)}, not {row["part"]!r}')
    if row['element'] not in elements:
        raise ValueError(f'{where}: {row["element"]!r} is no element of this reading ({sorted(elements)})')
    if not isinstance(row['asked'], bool):
        raise ValueError(f'{where}: asked must be yes or no')
    if row['asked'] != bool(row.get('question')):
        raise ValueError(f'{where}: a row that asks the customer carries its one `question`, and only such a row')
    if row['part'] == 'lettering' and not row['asked']:
        raise ValueError(f'{where}: letters are never guessed: ask the customer for the exact text (asked: yes)')
    box = row['box']
    if not (isinstance(box, list) and len(box) == 4 and all(type(v) is int for v in box)
            and 0 <= box[0] < box[2] and 0 <= box[1] < box[3]):
        raise ValueError(f'{where}: box must be [left, top, right, bottom] in whole photo pixels, not {box!r}')
    text = {k: str(row.get(k, '')).strip().rstrip('.') for k in ('shows', 'why', 'built')}
    return Correction(row['part'], row['element'], text['shows'], text['why'], text['built'], row['asked'], tuple(box),
                      row.get('question', '').strip())


def faults(rows: tuple, mask: np.ndarray) -> list[str]:
    """Why these boxes may not be left out of the comparison. mask: the piece in the photo, at its own size."""
    if not rows:
        return []
    ys, xs = np.nonzero(mask)
    pixels, around = len(xs), float((np.ptp(xs) + 1) * (np.ptp(ys) + 1))
    height, width = mask.shape
    out, union = [], np.zeros(mask.shape, bool)
    for n, c in enumerate(rows, 1):
        left, top, right, bottom = c.box
        if right > width or bottom > height:
            out.append(f'correction {n} ({c.part}): its box {list(c.box)} reaches outside the photo ({width} x {height})')
            continue
        union[top:bottom, left:right] = True
        share = max(mask[top:bottom, left:right].sum() / pixels, (right - left) * (bottom - top) / around)
        if share > BOX_SHARE:
            out.append(f'correction {n} ({c.part}): its box holds {share:.0%} of the piece, a tenth at most. Box the '
                       'replaced part only; a fault this large is no correction: ask the customer')
    together = max((union & mask).sum() / pixels, union.sum() / around)
    if not out and together > ALL_SHARE:
        out.append(f'corrections: their boxes hold {together:.0%} of the piece together, a fifth at most: ask the customer')
    return out


def excused(rows: tuple, shape: tuple, photo_size: tuple) -> np.ndarray | None:
    """The boxes as a mask of `shape` (rows, columns) laid over a photo of `photo_size` (width, height); None: none."""
    if not rows:
        return None
    out = np.zeros(shape, bool)
    ky, kx = shape[0] / photo_size[1], shape[1] / photo_size[0]
    for c in rows:
        left, top, right, bottom = c.box
        out[round(top * ky):round(bottom * ky), round(left * kx):round(right * kx)] = True
    return out


def for_customer(rows: tuple) -> list[str]:
    said = []
    for c in rows:
        line = f'Changed from your picture: it shows {c.shows}; {c.why}. '
        line += (f'Please tell us: {c.question} Unless you say otherwise we make {c.built}.' if c.asked
                 else f'We make {c.built} instead.')
        said.append(line)
    return said


def for_judge(rows: tuple, photo_size: tuple, framed: bool = False) -> str:
    """On top of the card, only for a piece with corrections. framed: picture A shows each place in a numbered frame."""
    if not rows:
        return ''
    wide, high = photo_size
    lines = []
    for n, c in enumerate(rows, 1):
        left, top, right, bottom = c.box
        lines.append(f'{n}. {c.part} ({c.element}), from {left / wide:.0%} to {right / wide:.0%} across and '
                     f'{top / high:.0%} to {bottom / high:.0%} down'.replace('%', ' %')
                     + f' of the whole photo. The photo shows {c.shows}; {c.why}. Declared to be built: {c.built}.')
    where = 'Picture A frames each place in red with its number. ' if framed else ''
    return ('DECLARED CHANGES. The customer\'s picture may show a part that no real piece could have; the builder says '
            f'these were replaced, and the customer is told. {where}For an element at such a place, and inside that place '
            'only, grade the build against what is declared to be built: SAME when it is that and as close to the photo as '
            'a working part can be, WRONG when it is anything else. A declaration is not proof: when you see that the '
            "photo's part could in fact be made and would work as it is, grade it WRONG. Every difference outside these "
            'places is graded as always.\n' + '\n'.join(lines))
