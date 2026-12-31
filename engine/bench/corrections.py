"""Declared corrections: a part the customer's picture shows that no real piece could have, replaced by one that can
(agent/skills/impossible_details.md, founder row 127). The reading carries them (bench.reading), the customer reads them
before paying, and the photo checks and the judges leave out their places.

A declaration is no free pass. It names one part of the reading and one box on the photo; the box is small against the
piece, all boxes together too, and everything outside them is judged by the limits that stand for any piece. Inside a box
the build must still be what the photo shows there, loosely (`astray`): a part left out or a lump added is refused.
Stones, the band, a pair, writing and the main form are never changed on our own: those rows only ask, and excuse
nothing. A mend is its own element of the piece: it must be there, sit in its box, and nothing else there may differ. A fault too
wide for a box is never a reason to refuse the photo: it is one question with a proposal, and excuses nothing (`held`).

    rows = parse(data['corrections'], {element names}, 'reading.yaml')
    faults(rows, mask)                 # mask: the piece in the photo; a wide box that asks nothing is sent back
    rows = held(rows, mask)            # which rows may leave their box out of the comparison
    excused(rows, shape, photo_size)   # the pixels a comparison leaves out, or None
    for_customer(rows)                 # plain lines for the sheet and the hand-over
    for_judge(rows, photo_size)        # what a judge is told on top of the card
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy import ndimage

PARTS = ('clasp', 'hinge', 'bangle', 'link', 'claw', 'stone', 'pave', 'band', 'pair', 'post', 'bail', 'ear_wire',
         'lettering', 'other')
FIELDS = ('part', 'element', 'shows', 'why', 'rule', 'built', 'asked', 'box')
OPTIONAL = ('question', 'casting', 'openings')
CHANGES = ('opens', 'closes')                         # the build sees through where the photo does not, or the other way
ASK_ONLY = ('stone', 'band', 'pair', 'lettering')      # the design itself: stones, main form, writing, a maker's mark
CASTINGS = ('one', 'own')                              # own: a body of its own in Piece.parts, named by `element`
MOST = 8
LONGEST = 200
# Of the piece in the photo, by its own pixels AND by the box round it (so that a box over mostly background beside a thin
# piece counts for what it covers). Our judgement, not measured on real orders: a clasp, a few claws or a link fit
BOX_SHARE = 0.10
ALL_SHARE = 0.20
WHOLE = 0.9          # a listed opening or hole is left out only when this share of it lies in that row's box
AT_PX = 4            # a listed point is on an opening within this many px of the compared drawing
# Inside a box, of the photo's piece and of the build alike, this share must lie within NEAR of the box's short side of the
# other. Our judgement, not measured on real orders
NEAR = 0.2
NEAR_SHARE = 0.75
SIT = 0.8            # of the mended element's own silhouette, this share lies in the boxes that name it. Our judgement
SPECK = 10           # px of the compared pictures: smaller differences are edges of the drawing. Our judgement


@dataclass(frozen=True)
class Correction:
    part: str
    element: str
    shows: str                      # what the picture shows, in words the customer knows
    why: str                        # why no real piece can be so, in words the customer knows
    rule: str                       # the rule or the measure it breaks
    built: str                      # what is made instead
    asked: bool                     # True: the customer must answer `question`; `built` is the proposal
    box: tuple                      # (left, top, right, bottom) in photo pixels
    question: str = ''
    casting: str = 'one'
    excuses: bool = True            # its box is left out of the comparison (`held`)
    openings: tuple = ()            # (x, y, 'opens' | 'closes') in photo pixels: the only see-throughs it may change


def parse(given, elements, where: str, fixed=()) -> tuple[Correction, ...]:
    """The reading's `corrections` list. elements: the names it may point to; fixed: those of them that are the design
    itself (main form, stones, writing) and can only be asked about. Raises ValueError."""
    if given in (None, []):
        return ()
    if not isinstance(given, list) or len(given) > MOST:
        raise ValueError(f'{where}: corrections must be a list of at most {MOST} rows; a picture with more faults than '
                         'that is the customer\'s to settle')
    return tuple(_row(row, elements, f'{where}: correction {n}', fixed) for n, row in enumerate(given, 1))


def _row(row, elements, where: str, fixed=()) -> Correction:
    if not isinstance(row, dict):
        raise ValueError(f'{where}: must be a mapping of {", ".join(FIELDS)}')
    missing = [k for k in FIELDS if row.get(k) in (None, '')]
    unknown = [k for k in row if k not in (*FIELDS, *OPTIONAL)]
    if missing or unknown:
        raise ValueError(f'{where}: missing {missing}, unknown {unknown}; the fields are {[*FIELDS, *OPTIONAL]}')
    for field in ('part', 'element', 'shows', 'why', 'rule', 'built', 'question'):
        value = row.get(field, '')
        if not isinstance(value, str) or len(value) > LONGEST or '\n' in value.strip():
            raise ValueError(f'{where}: {field} must be one line of at most {LONGEST} characters')
    if row['part'] not in PARTS:
        raise ValueError(f'{where}: part must be one of {list(PARTS)}, not {row["part"]!r}')
    if row['element'] not in elements:
        raise ValueError(f'{where}: {row["element"]!r} is no element of this reading ({sorted(elements)})')
    if not isinstance(row['asked'], bool):
        raise ValueError(f'{where}: asked must be yes or no')
    if row['element'] in fixed and not row['asked']:
        raise ValueError(f'{where}: {row["element"]!r} is the design itself (main form, stones or writing): only asked '
                         '(asked: yes). A replaced part is an element of its own, role minor')
    if row['asked'] != bool(row.get('question')):
        raise ValueError(f'{where}: a row that asks the customer carries its one `question`, and only such a row')
    if row['part'] == 'lettering' and not row['asked']:
        raise ValueError(f'{where}: letters are never guessed: ask the customer for the exact text (asked: yes)')
    if row['part'] in ASK_ONLY and not row['asked']:
        raise ValueError(f'{where}: a {row["part"]} is the design itself: never changed on our own, only asked (asked: yes)')
    if (casting := row.get('casting', 'one')) not in CASTINGS:
        raise ValueError(f'{where}: casting must be one of {list(CASTINGS)}, not {casting!r}')
    box = row['box']
    if not (isinstance(box, list) and len(box) == 4 and all(type(v) is int for v in box)
            and 0 <= box[0] < box[2] and 0 <= box[1] < box[3]):
        raise ValueError(f'{where}: box must be [left, top, right, bottom] in whole photo pixels, not {box!r}')
    listed = row.get('openings', [])
    if not (isinstance(listed, list) and len(listed) <= MOST and all(
            isinstance(o, dict) and set(o) == {'at', 'change'} and o['change'] in CHANGES and isinstance(o['at'], list)
            and len(o['at']) == 2 and all(type(v) is int for v in o['at'])
            and box[0] <= o['at'][0] < box[2] and box[1] <= o['at'][1] < box[3] for o in listed)):
        raise ValueError(f'{where}: openings must be a list of at most {MOST} {{at: [x, y], change: opens | closes}}, each '
                         'point in photo pixels inside the box')
    text = {k: str(row.get(k, '')).strip().rstrip('.') for k in ('shows', 'why', 'rule', 'built')}
    return Correction(row['part'], row['element'], text['shows'], text['why'], text['rule'], text['built'], row['asked'],
                      tuple(box), row.get('question', '').strip(), casting, row['part'] not in ASK_ONLY and row['element'] not in fixed,
                      openings=tuple((*o['at'], o['change']) for o in listed))


def _shares(mask: np.ndarray):
    """(a function: the share of the piece a mask of boxes covers, by its pixels or by the box round it, the larger)."""
    ys, xs = np.nonzero(mask)
    pixels, around = max(len(xs), 1), float((np.ptp(xs) + 1) * (np.ptp(ys) + 1)) if len(xs) else 1.0
    return lambda boxes: max((boxes & mask).sum() / pixels, boxes.sum() / around)


def _boxed(mask: np.ndarray, c: Correction) -> np.ndarray | None:
    left, top, right, bottom = c.box
    if right > mask.shape[1] or bottom > mask.shape[0]:
        return None
    out = np.zeros(mask.shape, bool)
    out[top:bottom, left:right] = True
    return out


def faults(rows: tuple, mask: np.ndarray) -> list[str]:
    """What the reading must change before anything is built. mask: the piece in the photo, at its own size. Never a
    reason to refuse the photo: a box too wide is sent back to be asked (`asked: yes`), and then excuses nothing."""
    if not rows:
        return []
    share, out, union = _shares(mask), [], np.zeros(mask.shape, bool)
    for n, c in enumerate(rows, 1):
        box = _boxed(mask, c)
        if box is None:
            out.append(f'correction {n} ({c.part}): its box {list(c.box)} reaches outside the photo '
                       f'({mask.shape[1]} x {mask.shape[0]})')
        elif not c.asked:
            union |= box
            if (held_ := share(box)) > BOX_SHARE:
                out.append(f'correction {n} ({c.part}): its box holds {held_:.0%} of the piece, a tenth at most. Box the '
                           'replaced part only; a fault this large is one question to the customer with your proposal '
                           '(asked: yes, question), and nothing is left out for it')
    if not out and (together := share(union)) > ALL_SHARE:
        out.append(f'corrections: their boxes hold {together:.0%} of the piece together, a fifth at most: put the rest to '
                   'the customer as questions (asked: yes)')
    return out


def held(rows: tuple, mask: np.ndarray) -> tuple:
    """The rows with `excuses` set: never for stones, band, pair or writing, nor for a box over the bounds. Rows that ask
    nothing are counted first, so a question never crowds out a mend."""
    if not rows:
        return ()
    share, union, may = _shares(mask), np.zeros(mask.shape, bool), [False] * len(rows)
    for i in sorted(range(len(rows)), key=lambda i: rows[i].asked):
        box = _boxed(mask, rows[i])
        if rows[i].excuses and rows[i].part not in ASK_ONLY and box is not None and share(box) <= BOX_SHARE and share(union | box) <= ALL_SHARE:
            union |= box
            may[i] = True
    return tuple(replace(c, excuses=m) for c, m in zip(rows, may))


def excused(rows: tuple, shape: tuple, photo_size: tuple) -> np.ndarray | None:
    """The excusing boxes as a mask of `shape` (rows, columns) laid over a photo of `photo_size` (width, height); None:
    none."""
    out = np.zeros(shape, bool)
    for c in rows:
        if c.excuses:
            out[_at(c.box, shape, photo_size)] = True
    return out if out.any() else None


def listed(rows: tuple, shape: tuple, photo_size: tuple, ys: np.ndarray, xs: np.ndarray, change: str) -> bool:
    """Is the see-through at these pixels of a `shape` drawing one a mend says it `change`s: its listed point is on it,
    and all but wholly in that row's box."""
    ky, kx = shape[0] / photo_size[1], shape[1] / photo_size[0]
    ys, xs = np.minimum(ys, shape[0] - 1), np.minimum(xs, shape[1] - 1)
    for c in rows:
        if not c.excuses:
            continue
        rows_, columns = _at(c.box, shape, photo_size)
        inside = (ys >= rows_.start) & (ys < rows_.stop) & (xs >= columns.start) & (xs < columns.stop)
        if inside.mean() >= WHOLE and any(
                kind == change and (np.hypot(ys - y * ky, xs - x * kx) <= AT_PX).any() for x, y, kind in c.openings):
            return True
    return False


def _at(box: tuple, shape: tuple, photo_size: tuple) -> tuple:
    ky, kx = shape[0] / photo_size[1], shape[1] / photo_size[0]
    left, top, right, bottom = box
    return slice(round(top * ky), round(bottom * ky)), slice(round(left * kx), round(right * kx))


def strayed(rows: tuple, want: np.ndarray, have: np.ndarray, photo_size: tuple, parts: dict, px: float) -> list[str]:
    """Inside the excused boxes: the mended element is there, sits in them, and nothing else differs from the photo.
    parts: element -> its own silhouette on the build's camera (element_metal and bought parts of that name), of one shape
    with want and have. px: how far apart two outlines may run, as everywhere else."""
    mends = [(n, c, _at(c.box, want.shape, photo_size)) for n, c in enumerate(rows, 1) if c.excuses]
    if not mends:
        return []
    out = []
    missing = ndimage.distance_transform_edt(~want) > px if want.any() else np.ones(want.shape, bool)
    lacking = ndimage.distance_transform_edt(~have) > px if have.any() else np.ones(have.shape, bool)
    for n, c, place in mends:
        own = parts.get(c.element)
        if own is None or not own[place].any():
            out.append(f'declared correction {n} ({c.part}): the mended element {c.element!r} is not there: build it in the '
                       'box and hand it in Piece.element_metal (or findings, for a bought part) under that name')
            continue
        boxes = np.zeros(want.shape, bool)
        for _, other, at_ in mends:
            if other.element == c.element:
                boxes[at_] = True
        if (held_ := float((own & boxes).sum()) / own.sum()) < SIT:
            out.append(f'declared correction {n} ({c.part}): {c.element!r} does not sit in its box: {held_:.0%} of it is '
                       f'there ({SIT:.0%} at least). The element named is the replaced part alone')
            continue
        reach = NEAR * min(s.stop - s.start for s in place)
        away = ndimage.distance_transform_edt(~own) > reach
        gone, parts_ = ndimage.label((want & lacking)[place])      # what of the photo is not built: it may be the faulty
        touching = np.unique(gone[~away[place]])                   # part's own rim, never a thing apart from the mend
        apart = (gone > 0) & ~np.isin(gone, touching[touching > 0])
        other = (have & missing & ~own)[place].sum() + apart.sum()
        if other > SPECK:
            out.append(f'declared correction {n} ({c.part}): something other than {c.element!r} differs from the photo '
                       'inside the box. Only the mended part may differ there')
    return out


def astray(rows: tuple, want: np.ndarray, have: np.ndarray, photo_size: tuple) -> list[str]:
    """The excused places where the build is not even loosely what the photo shows: want, have: the piece in the photo and
    the build's silhouette, one shape. A claimed correction hides no missing part and no lump."""
    out, near = [], {}
    for n, c in enumerate(rows, 1):
        if not c.excuses:
            continue
        place = _at(c.box, want.shape, photo_size)
        reach = NEAR * min(s.stop - s.start for s in place)
        shares = []
        for name, a, b in (('want', want, have), ('have', have, want)):
            if not a[place].any():
                shares.append(1.0)
                continue
            if (name, b.shape) not in near:
                near[name, b.shape] = ndimage.distance_transform_edt(~b) if b.any() else np.full(b.shape, np.inf)
            shares.append(float((near[name, b.shape][place][a[place]] <= reach).mean()))
        if min(shares) < NEAR_SHARE:
            out.append(f'at declared correction {n} ({c.part}) the build is not a mend of what the photo shows: '
                       f"{shares[0]:.0%} of the photo's piece there has the build near it and {shares[1]:.0%} of the build "
                       f'there has the photo near it ({NEAR_SHARE:.0%} at least). Replace the part; do not leave it out or '
                       'add to it')
    return out


def unmade(rows: tuple, part_names) -> list[str]:
    """Rows that say `casting: own` and have no body of their own among the piece's parts."""
    return [f'correction {n} ({c.part}) says casting: own, and no part of the piece is named {c.element!r} (Piece.parts)'
            for n, c in enumerate(rows, 1) if c.casting == 'own' and c.element not in part_names]


def ask(c: Correction) -> dict:
    """One row as the chat before payment puts it."""
    return {'text': f'Your picture shows {c.shows}; {c.why}.', 'question': c.question or 'May we make it that way?',
            'proposal': c.built}


def record(rows: tuple) -> list[dict]:
    """What is kept and shown, one row each: what is seen, why it cannot work, what stands in, the customer's sentence."""
    return [{'part': c.part, 'element': c.element, 'seen': c.shows, 'why': c.why, 'rule': c.rule, 'stands_in': c.built,
             'asked': c.asked, 'casting': c.casting, 'sentence': line, **ask(c)}
            for c, line in zip(rows, for_customer(rows))]


def for_customer(rows: tuple) -> list[str]:
    said = []
    for c in rows:
        line = f'Changed from your picture: it shows {c.shows}; {c.why}. '
        line += (f'Please tell us: {c.question} Unless you say otherwise we make {c.built}.' if c.asked
                 else f'We make {c.built} instead.')
        said.append(line)
    return said


def for_judge(rows: tuple, photo_size: tuple, framed: bool = False) -> str:
    """On top of the card, only for a piece with corrections. framed: the photo and the build show each place in a
    numbered frame."""
    if not rows:
        return ''
    wide, high = photo_size

    def place(n, c):
        left, top, right, bottom = c.box
        return (f'{n}. {c.part} ({c.element}), from {left / wide:.0%} to {right / wide:.0%} across and {top / high:.0%} to '
                f'{bottom / high:.0%} down'.replace('%', ' %') + f' of the whole photo. The photo shows {c.shows}; {c.why}.')
    mends = [f'{place(n, c)} Declared to be built: {c.built}.' for n, c in enumerate(rows, 1) if c.excuses]
    asks = [f'{place(n, c)} The customer is asked: {c.question}' for n, c in enumerate(rows, 1) if not c.excuses]
    where = 'The pictures frame each place in red with its number. ' if framed else ''
    out = []
    if mends:
        out.append('DECLARED CHANGES. The customer\'s picture may show a part that no real piece could have; the builder '
                   f'says these were replaced, and the customer is told. {where}For an element at such a place, and inside '
                   'that place only, grade the build against what is declared to be built: SAME when it is that and as '
                   'close to the photo as a working part can be, WRONG when it is anything else. Any other difference '
                   'inside such a place, however small, counts against the build. A declaration is not proof: when you '
                   "see that the photo's part could in fact be made and would work as it is, grade it WRONG. It never "
                   'covers a change of stones, of the main form or of writing. Every difference outside these places is '
                   'graded as always.\n' + '\n'.join(mends))
    if asks:
        out.append('ASKED OF THE CUSTOMER, not yet answered. Nothing is excused here: grade it as the photo shows it, as '
                   'everywhere else.\n' + '\n'.join(asks))
    return '\n\n'.join(out)
