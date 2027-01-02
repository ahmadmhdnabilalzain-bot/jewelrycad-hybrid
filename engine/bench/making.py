"""agent/pieces/<id>/making.yaml (agent/MAKING_YAML.md): what the working guide needs and the code does not carry. It
names no weight and no file; its castings, parts that are not cast and seams are those of the signed record."""
from __future__ import annotations

import re

import numpy as np

TOP = ('version', 'title', 'make', 'mirrored', 'names', 'joins', 'drawings', 'wash_out', 'finish', 'close', 'warnings',
       'tell_customer')
HOW = ('solder', 'laser weld', 'rivet', 'screw', 'press')
GRADES = ('hard', 'medium', 'easy')
FORMS = ('wire', 'sheet', 'tube', 'rod')
ONE = 'piece'                    # the casting's name where the piece is one casting


WEIGHTS = ('standard', 'light')


def of(making: dict, weight: str) -> dict:
    """The making file of one weight: an entry marked `only:` the other weight is left out."""
    ours = lambda entry: (entry or {}).get('only') in (None, weight)
    out = dict(making)
    for key in ('joins', 'wash_out'):
        if key in out:
            out[key] = [x for x in out[key] or () if ours(x)]
    if 'drawings' in out:
        out['drawings'] = {n: d for n, d in (out['drawings'] or {}).items() if ours(d)}
    return out


def _parts(record: dict) -> set:
    return {ONE, *(k[4:] for k in record.get('files', {}) if k.startswith('stl_')), *(record.get('findings') or ())}


def problems(making: dict, record: dict, weight: str | None = None) -> list[str]:
    """What is wrong with a making.yaml against the piece's signed record; [] when nothing is. weight None: `record`
    is the whole sign_off.json, and each weight in it is checked with its own entries. Otherwise it is the record of
    that one weight."""
    entries = [*(making.get('joins') or ()), *(making.get('wash_out') or ()), *(making.get('drawings') or {}).values()]
    out = [f'only: {WEIGHTS[0]} or {WEIGHTS[1]}, not {x["only"]!r}' for x in entries if x and x.get('only') not in (None, *WEIGHTS)]
    # names of the other weight's parts are no strangers
    elsewhere = {n for j in making.get('joins') or () if j.get('only') for n in (j.get('put'), j.get('into'))}
    elsewhere |= {n for n, d in (making.get('drawings') or {}).items() if (d or {}).get('only')}
    if weight:
        return out + _checked(of(making, weight), record, elsewhere)
    light = record.get('lightweight') or None
    if not light and any((x or {}).get('only') == 'light' for x in entries):
        out.append('only: light, and the signed record has no lightweight version')
    known = _parts(record) | (_parts(light) if light else set())
    out += [f'{n!r} is no casting and no part of either signed version' for n in sorted(elsewhere - known)]
    out += _checked(of(making, 'standard'), record, known)
    if light:
        out += [f'lightweight: {line}' for line in _checked(of(making, 'light'), light, known)]
    return out


def _checked(making: dict, record: dict, elsewhere: set) -> list[str]:
    """One weight's entries against one weight's record. elsewhere: names that may stand without being in it."""
    cast = [k[4:] for k in record.get('files', {}) if k.startswith('stl_')] or [ONE]
    other = list(dict.fromkeys(record.get('findings') or ()))
    seams = [(m[1], m[2]) for r in record.get('remarks', ()) if (m := re.match(r'seam: (.+?) to (.+?), faces', r))]
    out = [f'unknown key {k!r}: weights, files and seams are read from the code' for k in making if k not in TOP]
    if making.get('version') != 1 or not isinstance(making.get('make'), int):
        out.append('version: 1 and make: a whole number are needed')
    names = making.get('names') or {}
    out += [f'names: no plain name for {n!r}' for n in (*cast, *other) if not names.get(n)]
    out += [f'names: {n!r} is no casting and no part of the signed record' for n in names
            if n not in (*cast, *other) and n not in elsewhere]
    joined = set()
    for j in making.get('joins') or ():
        a, b, how = j.get('put'), j.get('into'), j.get('how')
        said = f'join {a} to {b}'
        joined.add(frozenset((a, b)))
        out += [f'{said}: {n!r} is no casting and no part of the signed record' for n in (a, b) if n not in (*cast, *other)]
        if how not in HOW or not j.get('where'):
            out.append(f'{said}: how (one of {", ".join(HOW)}) and where are needed')
        if how == 'solder' and j.get('grade') not in GRADES:
            out.append(f'{said}: grade, one of {", ".join(GRADES)}')
        if how in ('solder', 'laser weld') and a in cast and b in cast and not {(a, b), (b, a)} & set(seams):
            out.append(f'{said}: the signed record has no seam there')
    out += [f'joins: the seam {a} to {b} of the signed record has no join' for a, b in seams
            if frozenset((a, b)) not in joined]
    drawings = making.get('drawings') or {}
    out += [f'drawings: {n!r} is not a part of the signed record that is not cast' for n in drawings if n not in other]
    for name in other:
        d = drawings.get(name)
        if not d:
            out.append(f'{name}: no drawing (or bought: the ready-made part to order)')
            continue
        if d.get('bought'):
            continue
        stock = d.get('stock') or {}
        out += [f'{name}: stock.{k} is needed' for k in ('form', 'metal', 'size_mm', 'temper') if not stock.get(k)]
        if stock.get('form') and stock['form'] not in FORMS:
            out.append(f'{name}: stock.form, one of {", ".join(FORMS)}')
        flat = stock.get('form') == 'sheet'
        line = d.get('outline' if flat else 'path')
        if not line or len(line) < 2:
            out.append(f'{name}: {"outline" if flat else "path"}: the points in mm, to be drawn 1:1')
        if not d.get('how'):
            out.append(f'{name}: how: how it is cut and bent')
        if not flat:
            if not d.get('cut_mm'):
                out.append(f'{name}: cut_mm is needed')
            elif line and len(line) > 1:
                long = float(np.linalg.norm(np.diff(np.asarray(line, float), axis=0), axis=1).sum())
                if d['cut_mm'] < long:
                    out.append(f'{name}: cut_mm {d["cut_mm"]} is shorter than its path, {long:.1f} mm')
    out += [f'wash_out: {w.get("casting")!r} is no casting' for w in making.get('wash_out') or () if w.get('casting') not in cast]
    return out
