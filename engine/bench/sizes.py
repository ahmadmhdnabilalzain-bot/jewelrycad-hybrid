"""The sizes that decide a piece stand in sizes.yaml beside build.py, each with its source, and build.py takes them
from there: size("claw wire"). The checker refuses a row that was never taken and a source that was never looked at.

    - {name: finger, mm: 17.35, source: order}
    - {name: thinnest wall, mm: 1.1, source: 'agent/CHECKLIST.md:40'}       # a line `ask` answered or `read` opened
    - {name: target weight, g: 4.8, source: own, why: a solid band of this section}

Numbers of form (curves, positions) stay in build.py. A row whose name starts with "light" belongs to the light build.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

FILE = 'sizes.yaml'
TAKEN: set[str] = set()          # what this run of build.py took
PLACE = re.compile(r'(\S+):(\d+)')


def read(path: Path) -> list[dict]:
    rows = yaml.safe_load(path.read_text(encoding='utf-8'))
    if not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get('name'), str) for r in rows):
        raise ValueError(f'{FILE} is a list of rows {{name, mm or g, source}}')
    return rows


def size(name: str) -> float:
    """The value of one row of the sizes.yaml beside the script that asks."""
    path = Path(sys._getframe(1).f_code.co_filename).parent / FILE
    if not path.is_file():
        raise ValueError(f'write {FILE} beside build.py: the sizes that decide the piece, each with its source')
    rows = {r['name']: r for r in read(path)}
    if name not in rows:
        raise ValueError(f'{FILE} has no row "{name}"; it has: {", ".join(rows)}')
    TAKEN.add(name)
    return float(rows[name].get('mm', rows[name].get('g')))


def _seen(place: str, record: list[dict]) -> bool:
    """Was this file:line answered by `ask`, or inside what `read` opened?"""
    path, line = PLACE.fullmatch(place).groups()
    return any(place in r.get('places', ()) or r.get('path') == path
               and r['first_line'] <= int(line) < r['first_line'] + r['lines'] for r in record)


def faults(rows: list[dict], taken: set[str], kind: str, stones: bool, record: list[dict]) -> list[str]:
    """Why these sizes cannot be signed, in words for the agent; [] when they can. record: the job's knowledge.json."""
    out, names = [], [r['name'] for r in rows]
    for name in ('finger' if kind in ('ring', 'bangle') else 'length', 'thinnest wall', 'target weight'):
        if name not in names:
            out.append(f'{FILE} has no row "{name}"')
    if stones:
        if not any(n.startswith('stone') for n in names):
            out.append(f'{FILE} has no row "stone ..." for the stone sizes')
        if not any(n.startswith(('claw', 'bead', 'bezel')) for n in names):
            out.append(f'{FILE} has no row "claw ..." (or "bead ...", "bezel ...") for what holds the stones')
    for r in rows:
        name, source = r['name'], str(r.get('source', ''))
        if names.count(name) > 1:
            out.append(f'{FILE} lists "{name}" twice')
        if [isinstance(r.get(k), (int, float)) for k in ('mm', 'g')].count(True) != 1:
            out.append(f'"{name}" needs a number as mm or g')
        if name not in taken and not name.startswith('light'):
            out.append(f'build.py never takes "{name}": use bench.sizes.size("{name}"), or remove the row')
        if source == 'own':
            if not str(r.get('why', '')).strip():
                out.append(f'"{name}" is your own decision: give the reason in `why`, one line')
        elif PLACE.fullmatch(source):
            if not _seen(source, record):
                out.append(f'"{name}" cites {source}, which was not asked or opened in this job: `ask` or `read` it first')
        elif source not in ('photo', 'order'):
            out.append(f'"{name}" needs a source: photo, order, own, or the file:line an `ask` answered')
    return list(dict.fromkeys(out))
