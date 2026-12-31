"""Is the build the piece in the photo? One card, one set of pictures, one rule (agent/JUDGE.md), so that two readings of two
pieces can be compared. Readers grade elements; the rule says yes or no.

    pack(photo, piece, folder)      # the pictures A, B, C and the text for a fresh reader
    pack(.., fit_lens=True)         # the same, A drawn through the photo's own lens
    tally([answers])                # the rule over the readings
    record(sign_off_json, tally([..]), date=.., round=..)     # the verdict of a finished piece, its only home
    settle(sign_off_json, remark_id, "GONE ..", build=..)    # one remark, closed by the judge who raised it
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from functools import cache
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont, ImageOps
import preprocess

from . import corrections as declared

CARD = Path(__file__).resolve().parents[2] / 'agent' / 'JUDGE.md'
CARD_NAME = 'agent/JUDGE.md'        # how a verdict in a sign_off.json says which card was read
GRADES = ('SAME', 'WEAK', 'WRONG', 'MISSING', 'EXTRA', 'UNSEEN')
FAULTS = ('WRONG', 'MISSING', 'EXTRA')
MINOR_FAULTS = 1            # minor elements that may be wrong, missing or extra; the designer's own file had one minor EXTRA
MIN_ELEMENTS = 6            # the card asks for 6 to 14; a reading that names fewer has not looked at the whole piece
NEEDED, READERS = 2, 3
SIDE = 1200                 # px of one picture on a sheet
MARGIN = .06                # of the piece, round it
ANSWER = """Answer with one line per element and nothing before it:
GRADE | main or minor | element | what the photo has | what the build has
Last line: WORST: the one thing to correct first, or "nothing"."""


@cache
def card() -> str:
    """The reader's text, without the way to answer."""
    text = CARD.read_text(encoding='utf-8')
    return text.split('<!-- card -->')[1].split('<!-- /card -->')[0].strip().replace('\\\n', '')


def verdict(elements: list[dict]) -> bool:
    """The rule for one reading of the whole piece. elements: {'grade', 'main': bool, ..}. A main element that is faulty or
    that the reader could not see is no yes, and so is a reading of fewer elements than the card asks for."""
    main = [e for e in elements if e['main'] and e['grade'] in (*FAULTS, 'UNSEEN')]
    minor = [e for e in elements if not e['main'] and e['grade'] in FAULTS]
    return len(elements) >= MIN_ELEMENTS and not main and len(minor) <= MINOR_FAULTS


def unsupported(elements: list[dict], worst: str) -> str | None:
    """Why a reading contradicts itself: it names a thing to correct that no element is graded for (RJ-04)."""
    if worst.strip(' "\'.').lower() in ('', 'nothing') or any(e['grade'] in (*FAULTS, 'WEAK') for e in elements):
        return None
    return f'WORST names {worst!r}, and no element is graded {", ".join(FAULTS)} or WEAK'


def read(answer: str) -> dict:
    """A reader's lines as {'elements', 'worst', 'same_piece'}. Raises when a line is not in the card's form."""
    elements, worst = [], ''
    for line in answer.splitlines():
        line = line.strip().strip('*- ')
        if line.upper().startswith('WORST:'):
            worst = line[6:].strip()
            continue
        cells = [c.strip(' *') for c in line.split('|')]
        if cells[0].upper() not in GRADES:
            continue
        if len(cells) < 4 or cells[1].lower() not in ('main', 'minor'):
            raise ValueError(f'not "GRADE | main or minor | element | photo | build": {line!r}')
        elements.append({'grade': cells[0].upper(), 'main': cells[1].lower() == 'main', 'element': cells[2],
                         'photo': cells[3], 'build': ' '.join(cells[4:])})
    if not elements:
        raise ValueError('no graded element in this answer')
    if why := unsupported(elements, worst):
        raise ValueError(why)
    return {'elements': elements, 'worst': worst, 'same_piece': verdict(elements)}


def _same(reading: dict) -> str:
    """What two copies of one answer share, whatever their spacing."""
    return ' '.join(json.dumps([reading['worst'], reading['elements']], sort_keys=True).replace('\\n', ' ').split())


def remarks(readings: list[dict]) -> list[dict]:
    """Every objection any reader raised: each element graded faulty or WEAK, and a main one that could not be seen. It
    stays open until that reader closes it (`settle`); no count of other readers does."""
    return [{'id': f'{n}.{i}', **{k: e[k] for k in ('grade', 'main', 'element', 'photo', 'build')}}
            for n, r in enumerate(readings, 1) for i, e in enumerate(r['elements'], 1)
            if e['grade'] in (*FAULTS, 'WEAK') or (e['grade'] == 'UNSEEN' and e['main'])]


def open_remarks(judged: dict) -> list[dict]:
    """The remarks still standing: never closed, or closed on another build than the one the verdict is about."""
    return [r for r in judged['remarks'] if not r.get('closed') or r['closed'].get('build') != judged.get('build')]


def passes(judged: dict) -> bool:
    """The piece passes: at least NEEDED readers, each of the whole piece, and no remark of any of them open."""
    return judged['of'] >= NEEDED and not judged['short'] and not open_remarks(judged)


def tally(answers: list) -> dict:
    """The readings together. answers: the readers' texts, or what `read` made of them. The same answer twice is one reader."""
    readings = list({_same(r): r for r in (read(a) if isinstance(a, str) else a for a in answers)}.values())

    def named(grades) -> list[list[str]]:
        return [[f'{e["element"]} ({e["grade"]}, {"main" if e["main"] else "minor"})' for e in r['elements']
                 if e['grade'] in grades] for r in readings]
    counted = {'yes': sum(r['same_piece'] for r in readings), 'of': len(readings), 'wrong': named(FAULTS),
               'weak': named(('WEAK',)), 'worst': [r['worst'] for r in readings], 'remarks': remarks(readings),
               'short': any(len(r['elements']) < MIN_ELEMENTS for r in readings)}
    return counted | {'same_piece': passes(counted)}


def block(counted: dict, *, date: str | None = None, round: int | None = None) -> dict:
    """The "judged" block of a sign_off.json, from what `tally` counted. None: not recorded."""
    kept = {k: counted.get(k) for k in ('yes', 'of', 'same_piece', 'wrong', 'weak', 'worst', 'remarks', 'short')
            if k in counted}
    return {'card': CARD_NAME, 'date': date, 'round': round} | kept


def check(judged: dict, where: str) -> None:
    """Raises when a card block does not agree with its own count and the rule."""
    def refuse(key: str, expected: str):
        raise ValueError(f'{where}: judged.{key} is {judged.get(key)!r}, expected {expected}')
    if judged.get('card') != CARD_NAME:
        refuse('card', repr(CARD_NAME))
    yes, of = judged.get('yes'), judged.get('of')
    if type(of) is not int or not NEEDED <= of <= READERS:
        refuse('of', f'{NEEDED} to {READERS} readers')
    if type(yes) is not int or not 0 <= yes <= of:
        refuse('yes', f'0 to {of}')
    if 'remarks' in judged:
        if judged.get('same_piece') is not passes(judged):
            refuse('same_piece', f'{passes(judged)}: {len(open_remarks(judged))} remarks are open')
        return
    if max(yes, of - yes) < NEEDED:
        refuse('yes', f'{NEEDED} readers agreeing: {yes} of {of} decides nothing')
    if judged.get('same_piece') is not (yes >= NEEDED):
        refuse('same_piece', f'{yes >= NEEDED}, as {yes} of {of} say yes')


def recount(judged: dict) -> bool | None:
    """The rule of today over a checked block. An older block keeps only what each reader named, never closed: any of it
    holds the piece. None when it keeps no readings. It cannot see what such a block never held (an unseen main element,
    how many elements were read)."""
    if 'remarks' in judged:
        return passes(judged)
    wrong = judged.get('wrong')
    if not (isinstance(wrong, list) and len(wrong) == judged['of'] and all(isinstance(r, list) for r in wrong)):
        return None
    return judged['yes'] >= NEEDED and not any(wrong) and not any(judged.get('weak') or [])


def record(sign_off, counted: dict, *, date: str | None = None, round: int | None = None, build: str | None = None,
           finish: str | None = None) -> dict:
    """Writes the verdict into a piece's sign_off.json and returns the block. build: the shape the readers saw, "shape" in that
    sign_off.json (bench.piece.shape_of, written by tools/sign_record.py); a verdict about no known shape is refused. finish:
    what the pictures showed on top of the delivered files (patina, satin, painted inlay, bought parts), or that they showed
    none (PC-09)."""
    path = Path(sign_off)
    if not build:
        raise ValueError(f'{path}: judged.build is missing: give the "shape" of the signed build the readers saw '
                         '(tools/sign_record.py sign writes it)')
    if not finish:
        raise ValueError(f'{path}: judged.finish is missing: say which finish the pictures showed (patina, satin, painted '
                         'inlay, bought parts), or "as delivered"')
    text = path.read_text(encoding='utf-8')
    judged = block(counted, date=date, round=round) | {'build': build, 'finish': finish}
    before = json.loads(text).get('judged')
    if 'remarks' in judged:                  # a fresh reading never wipes what an earlier judge still holds against it
        kept = before.get('remarks', []) if isinstance(before, dict) else []       # closed ones too: see open_remarks
        judged['remarks'] = ([r | {'id': r['id'] if r['id'].startswith('held ') else f'held {before["round"]}/{r["id"]}'}
                              for r in kept] + [r | {'on': build} for r in judged['remarks']])
        judged['same_piece'] = passes(judged)
    check(judged, str(path))
    _write(path, text, judged)
    return judged


def _write(path: Path, text: str, judged: dict) -> None:
    data = json.loads(text) | {'judged': judged}
    path.write_text(json.dumps(data, indent=1) + ('\n' if text.endswith('\n') else ''), encoding='utf-8')


def settle(sign_off, remark: str, reply: str, *, build: str, shown: str | None = None,
           measurement: str | None = None) -> dict:
    """What the judge who raised a remark answers when asked again, and nobody else's word. reply starts with GONE (the
    piece was changed and the judge, shown the place enlarged (`shown`), no longer sees it), ACCEPT (`measurement`, taken
    on the delivered STL against the photo, decides it and the judge accepts) or STILL (it stays; with a measurement
    against it, the piece is held for the lead or a person) or NEW (NEW FAULT HERE: this one is gone and the change put
    another fault at the place, which is opened as a remark of its own). Returns the block as written."""
    path = Path(sign_off)
    text = path.read_text(encoding='utf-8')
    judged = json.loads(text)['judged']
    found = [r for r in judged.get('remarks', []) if r['id'] == remark]
    if len(found) != 1 or not build:
        raise ValueError(f'{path}: no remark {remark!r} to settle, or no build digest')
    one, word = found[0], (reply.split() or [''])[0].strip('.,:;').upper()
    if word == 'STILL':
        one.pop('closed', None)
        one['disputed'] = reply if measurement is None else f'{reply} | measured: {measurement}'
    else:
        if word in ('GONE', 'NEW') and (not shown or build == one.get('on')):
            raise ValueError(f'{path}: {word} needs a changed build and the enlarged picture the judge was shown')
        if word == 'ACCEPT' and not measurement:
            raise ValueError(f'{path}: ACCEPT needs the measurement the judge accepted')
        if word not in ('GONE', 'ACCEPT', 'NEW'):
            raise ValueError(f'{path}: the reply starts with GONE, ACCEPT, STILL or NEW, not {reply[:40]!r}')
        one.pop('disputed', None)
        one['closed'] = {'how': 'measured' if word == 'ACCEPT' else 'changed', 'build': build, 'answer': reply,
                         'shown': shown, 'measurement': measurement}
        if word == 'NEW':
            judged['remarks'].append({k: one[k] for k in ('grade', 'main', 'element', 'photo')}
                                     | {'id': f'{one["id"]}+', 'grade': 'WRONG', 'build': reply, 'on': build})
    judged['build'] = build
    judged['same_piece'] = passes(judged)
    check(judged, str(path))
    _write(path, text, judged)
    return judged


def _crop(photo: Image.Image) -> tuple[int, int, int, int]:
    """The piece's box in a cut-out photo; the whole picture when it is not cut out."""
    if 'A' not in photo.getbands():
        return 0, 0, *photo.size
    ys, xs = np.nonzero(np.asarray(photo.getchannel('A')) > 128)
    m = round(MARGIN * max(np.ptp(xs), np.ptp(ys)))
    return max(0, xs.min() - m), max(0, ys.min() - m), min(photo.width, xs.max() + m), min(photo.height, ys.max() + m)


def _row(pictures: list[Image.Image], side: int) -> Image.Image:
    fitted = [ImageOps.contain(p, (side, side)) for p in pictures]
    out = Image.new('RGB', (sum(p.width for p in fitted) + 20 * (len(fitted) - 1), max(p.height for p in fitted)), 'white')
    x = 0
    for p in fitted:
        out.paste(p, (x, 0))
        x += p.width + 20
    return out


def _photo_lens(photo, piece, out: Path):
    """The photo's lens, for the maker: said on stderr and kept in lens.json, never in the reader's text."""
    from . import look
    found = look.fit_lens(photo, piece, out / 'views' / 'sharp')
    print(found, file=sys.stderr)
    (out / 'lens.json').write_text(json.dumps(found.to_dict(), indent=1), encoding='utf-8')
    return found.lens


def _framed(picture: Image.Image, rows: tuple) -> Image.Image:
    """The declared places, numbered, in red. picture: of the photo's own size."""
    out = picture.convert('RGB')
    d, wide = ImageDraw.Draw(out), max(3, max(out.size) // 250)
    font = ImageFont.load_default(size=max(14, max(out.size) // 30))
    for n, c in enumerate(rows, 1):
        d.rectangle(c.box, outline=(255, 0, 0), width=wide)
        d.text((c.box[0] + wide, c.box[1] + wide), str(n), fill=(255, 0, 0), font=font)
    return out


def pack(photo, piece, out_dir, size: int = 1000, fit_lens: bool = False, lens_on=None, written=None,
         corrections: tuple = ()) -> str:
    """Writes A.jpg, B.jpg and C.jpg into out_dir and returns the text to give, word for word, to each fresh reader.
    fit_lens: the photo is soft with depth; draw the build in A through the photo's own lens (bench.lens). There is no lens to
    hand in: it is fitted here or refused (lens.NoLens). B and C stay sharp, so that no blur hides melted relief.
    lens_on: the piece the lens is read on when it is not this one: the true file, for a melted copy of it (analysis/judge_card).
    written: the delivered STL; its metal is drawn instead of the piece's mesh in memory, so a reader judges what is sold.
    corrections: the reading's (bench.corrections): their places are framed in A and said after the card."""
    from . import look
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'lens.json').unlink(missing_ok=True)
    if written:
        piece = replace(piece, metal=trimesh.load(written, force='mesh'))
    lens = _photo_lens(photo, lens_on or piece, out) if fit_lens else None
    made = look.beside_photo(photo, piece, out / 'views', size=size, lens=lens)[1] | look.matt(piece, out / 'views', size=size)
    shot = preprocess.open_photo(photo)
    box = _crop(shot)

    def seen(name: str) -> Image.Image:
        return look.on_white(made[name]).resize(shot.size, Image.LANCZOS).crop(box)
    pair = [look.on_white(shot), look.on_white(made['photo']).resize(shot.size, Image.LANCZOS)]
    if corrections:
        pair = [_framed(p, corrections) for p in pair]
    _row([p.crop(box) for p in pair], SIDE).save(out / 'A.jpg', quality=92)
    _row([look.on_white(p) for v, p in made.items() if v != 'photo' and v not in look.MATT_LIGHTS], 800).save(out / 'B.jpg', quality=92)
    _row([seen(v) for v in look.MATT_LIGHTS], SIDE).save(out / 'C.jpg', quality=92)
    where = '\n'.join(f'Picture {k}: {out / k}.jpg' for k in 'ABC')
    told = declared.for_judge(corrections, shot.size, framed=True)
    return f'{card()}{chr(10) * 2 + told if told else ""}\n\nLook only at these three pictures and open no other file:\n{where}\n\n{ANSWER}'


def elements_schema() -> dict:
    """The same answer as JSON, for a model that is asked through the API."""
    text = {'type': 'string'}
    element = {'grade': {'type': 'string', 'enum': list(GRADES)}, 'main': {'type': 'boolean'}, 'element': text, 'photo': text,
               'build': text}
    return {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': list(element),
                                       'properties': element}}


if __name__ == '__main__':          # python -m bench.judging answer_1.txt answer_2.txt ..
    print(json.dumps(tally([Path(p).read_text(encoding='utf-8') for p in sys.argv[1:]]), indent=1))
