"""Change one ordered size and the piece follows: the ring size, a stone or the length, with no new design.

    python -m bench.follow <piece>/build.py [photo.png] out/          (from engine/)

The ordered sizes are the rows of sizes.yaml named `finger`, `length` and `stone ...`. Each is changed on a copy of the
piece (finger by two US sizes, length by 10 mm, a main stone by 0.5 mm, a melee stone by 0.1 mm), build.py is run again
and signed off in full. What the photo was read at is its own row (`photo finger`, `photo stone`) and never changes:
the camera and every traced length stay, and only what hangs on the ordered size moves. Claw, bead, wall and hallmark
rows are millimetres of gold and never change either.

First it reads build.py for sizes that are written twice (`written_twice`); that alone takes a second.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import math
import re
import shutil
import sys
from pathlib import Path

import yaml

from bench import checklist, sizes

US_SIZE_MM = 0.8128                 # inner diameter from one US ring size to the next (knowledge ring_sizes_us.csv)
MELEE_UNDER = 2.0                   # mm: a smaller stone steps by 0.1, a larger one by 0.5
ANGLES = (90.0, 120.0, 180.0, 270.0, 360.0)
PITCH_PLAY = 0.04                   # how far a link may differ from the photo's to make the length come out
RECORD = 'follows.yaml'              # what the last run found, kept beside build.py
SMALL = 4.0                         # mm: under this a literal repeats a size only under that size's name
NAMES = {'finger': r'BORE|FINGER|(^|_)ID($|_)', 'length': r'LEN', 'stone': r'STONE|PAVE|MELEE|GEM|_D($|_)'}


def _kind(row: str) -> str | None:
    return row if row in ('finger', 'length') else 'stone' if row.startswith('stone') else None


def _ordered(rows: list[dict]) -> list[tuple[str, str, float]]:
    return [(r['name'], _kind(r['name']), float(r['mm'])) for r in rows if _kind(r['name']) and 'mm' in r]


def changes(rows: list[dict]) -> list[tuple[str, float, float]]:
    """(row, mm now, mm to try) for every ordered size."""
    step = {'finger': lambda v: 2 * US_SIZE_MM, 'length': lambda v: 10.0,
            'stone': lambda v: 0.1 if v < MELEE_UNDER else 0.5}
    return [(name, mm, round(mm + step[kind](mm), 3)) for name, kind, mm in _ordered(rows)]


def links_for(length: float, photo_pitch: float, clasp: float) -> tuple[int, float]:
    """(links, pitch) for a bracelet or necklace of `length` with `clasp` mm of clasp: the number of links keeps the
    pitch nearest the photo's, and the pitch then follows from the length. Never type a pitch."""
    n = round((length - clasp) / photo_pitch)
    pitch = (length - clasp) / n if n >= 3 else 0.0
    if abs(pitch / photo_pitch - 1) > PITCH_PLAY:
        raise ValueError(f'{length} mm with a {clasp} mm clasp is no whole number of links near {photo_pitch} mm: change '
                         'the link size or the clasp')
    return n, pitch


# ---------------------------------------------------------------- numbers written twice

def _number(node) -> float | None:
    ok = isinstance(node, ast.Constant) and type(node.value) in (int, float)
    return float(node.value) if ok else None


def _size_row(node) -> str | None:
    """'finger' for the expression size('finger') or sizes.size('finger')."""
    if isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', None)) == 'size' \
            and node.args and isinstance(node.args[0], ast.Constant):
        return node.args[0].value
    return None


def _bindings(tree) -> tuple[dict, dict]:
    """(id of a value node -> the name it is assigned to, name -> that value node), tuple assignments opened."""
    name_of, value_of = {}, {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            pairs = zip(target.elts, node.value.elts) if isinstance(target, ast.Tuple) \
                and isinstance(node.value, ast.Tuple) else [(target, node.value)]
            for name, value in pairs:
                if isinstance(name, ast.Name):
                    value_of[name.id] = value
                    for child in ast.walk(value):
                        name_of[id(child)] = name.id
    return name_of, value_of


def _again(v: float, name: str, row: str, kind: str, mm: float) -> str | None:
    """How the literal v repeats the row's size, or None."""
    if math.isclose(v, mm, abs_tol=1e-6):
        common = v < SMALL or v in ANGLES          # as often an offset, a corner or a turn: only its name tells
        if common and not re.search(NAMES[kind], name.upper()):
            return None
        return f'is size("{row}")'
    forms = {'finger': ((mm / 2, 'finger / 2'), (mm * math.pi, 'finger * pi')),
             'length': ((mm / math.pi, 'length / pi'), (mm / (2 * math.pi), 'length / (2 pi)'))}
    return next((f'is {how}: size("{row}") worked out by hand' for value, how in forms.get(kind, ())
                 if math.isclose(v, value, abs_tol=1e-3)), None)


def _faults_in(tree, ordered) -> list[tuple[int, str]]:
    name_of, value_of = _bindings(tree)
    out, said = [], set()

    def resolved(node):
        return value_of.get(node.id, node) if isinstance(node, ast.Name) else node

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        called = getattr(node.func, 'id', getattr(node.func, 'attr', None))
        if called == 'Order':
            for kw in node.keywords:
                row = {'inner_diameter_mm': 'finger', 'length_mm': 'length'}.get(kw.arg)
                value = resolved(kw.value)
                if row and _number(value) is not None:
                    said.add(id(value))
                    out.append((node.lineno, f'Order({kw.arg}=...) is a typed number: give it size("{row}")'))
        if called == 'fit_ring' and len(node.args) > 1 and _size_row(resolved(node.args[1])) == 'finger':
            out.append((node.lineno, 'fit_ring reads the photo with the ordered size, so every traced length moves when '
                                     'the order changes: add the row "photo finger" and give it that'))
    for node in ast.walk(tree):
        v = _number(node)
        if v is None or id(node) in said:
            continue
        for row, kind, mm in ordered:
            how = _again(v, name_of.get(id(node), ''), row, kind, mm)
            if how:
                out.append((node.lineno, f'{v:g} {how}; take it from the file (another quantity of the same value: '
                                         'give it its own row)'))
                break
    return sorted(out)


def written_twice(folder: Path) -> list[str]:
    """Every place where a script of the piece types an ordered size again, or ties the photo to the order."""
    folder = Path(folder)
    ordered = _ordered(sizes.read(folder / sizes.FILE))
    return [f'{py.name}:{line}: {what}' for py in sorted(folder.glob('*.py')) if not py.name.startswith('test_')
            for line, what in _faults_in(ast.parse(py.read_text(encoding='utf-8')), ordered)]


# ---------------------------------------------------------------- change, build, sign off

def _build(script: Path, photo):
    before = set(sys.modules)
    sys.path.insert(0, str(script.parent))
    try:
        spec = importlib.util.spec_from_file_location(f'follow_{abs(hash(str(script)))}', script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.build(photo)
    finally:
        sys.path.remove(str(script.parent))
        for name in set(sys.modules) - before:          # the next copy imports its own sibling files
            if str(getattr(sys.modules[name], '__file__', '')).startswith(str(script.parent)):
                del sys.modules[name]


def _run(folder: Path, photo, rows: list[dict], out: Path):
    """(piece, sign-off report) of a copy of the piece with these sizes."""
    copy = out / 'piece'
    shutil.copytree(folder, copy, dirs_exist_ok=True)
    (copy / sizes.FILE).write_text(yaml.safe_dump(rows, sort_keys=False), encoding='utf-8')
    piece = _build(copy / 'build.py', photo)
    more = {k: v for k in ('assembly', 'as_set') if (v := getattr(piece, k, None)) is not None}
    more |= {k: v for k in ('parts', 'castings') if (v := getattr(piece, k, ()))}
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out / 'signed', photo_stones=piece.photo_stones,
                             findings=piece.findings, remarks=piece.remarks, **more)
    return piece, rep


def _shape(piece) -> tuple:
    return (round(float(piece.metal.volume), 4), tuple(piece.metal.extents.round(4)),
            tuple(tuple(s.dims) for s in piece.stones))


def _carried(piece, kind: str, new: float) -> list[str]:
    """The new size where the order and the stones must say it."""
    if kind == 'stone':
        return [] if any(abs(max(s.dims) - new) < 0.02 for s in piece.stones) else [f'no stone of {new} mm in the piece']
    field = 'inner_diameter_mm' if kind == 'finger' else 'length_mm'
    said = getattr(piece.order, field)
    return [] if said is not None and abs(said - new) < 1e-3 else [f'the order says {field} {said}, not {new}']


def follow(folder: Path, photo, out: Path) -> list[dict]:
    """[{row, old, new, failures}]: each ordered size changed alone. No failures: the changed order is a checked piece."""
    folder, out = Path(folder).resolve(), Path(out).resolve()
    if out.is_relative_to(folder):
        raise ValueError(f'write outside the piece folder, not into {out}')
    rows = sizes.read(folder / sizes.FILE)
    todo = changes(rows)
    if not todo:
        raise ValueError(f'{sizes.FILE} has no ordered size: add a row "finger", "length" or "stone ..."')
    base, base_rep = _run(folder, photo, rows, out / 'as_ordered')
    done = []
    for i, (name, old, new) in enumerate(todo):
        changed = [dict(r, mm=new) if r['name'] == name else r for r in rows]
        try:
            piece, rep = _run(folder, photo, changed, out / f'change_{i + 1}')
        except Exception as e:          # a build that stops is what this tool is here to report, with its own words
            done.append({'row': name, 'old': old, 'new': new, 'failures': [f'build: {type(e).__name__}: {e}']})
            continue
        still = ['nothing moved: build.py does not take this size where the metal is made'] \
            if _shape(piece) == _shape(base) else []
        failing = [f'also as ordered: {f}' if f in base_rep['failing'] else f for f in rep['failing']]
        done.append({'row': name, 'old': old, 'new': new, 'failures': still + _carried(piece, _kind(name), new) + failing})
    return done


# ---------------------------------------------------------------- what the sheet says

def _as_built(folder: Path) -> str:
    return hashlib.sha256(b''.join((folder / n).read_bytes() for n in ('build.py', sizes.FILE)
                                   if (folder / n).is_file())).hexdigest()


def record(folder: Path, done: list[dict], twice: list[str]) -> None:
    """Keep what one run of `follow` found beside the piece, for its spec sheet."""
    (folder / RECORD).write_text(yaml.safe_dump({
        'as_built': _as_built(folder), 'follows': [r['row'] for r in done if not r['failures']],
        'not': [r['row'] for r in done if r['failures']], 'open': twice}), encoding='utf-8')


def said(folder: Path) -> tuple:
    """The spec sheet's lines on other orders; () when `follow` was never run on this piece."""
    kept = Path(folder) / RECORD
    if kept.is_symlink() or not kept.is_file():
        return ()
    found = yaml.safe_load(kept.read_text(encoding='utf-8'))
    if found['as_built'] != _as_built(Path(folder)):
        return ('Other sizes: the build changed since bench.follow ran; nothing is proven. Never scale the file.',)
    yes, no = (', '.join(map(str, found[k])) or 'none' for k in ('follows', 'not'))
    return (f'Other sizes, built again by build.py (never scale the file). It follows: {yes}. It does not: {no}'
            f'{" (that part is built anew)" if found["not"] else ""}.',)


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        raise SystemExit('usage: python -m bench.follow <piece>/build.py [photo.png] out/')
    script, photo, out = Path(argv[0]), Path(argv[1]).resolve() if len(argv) == 3 else None, Path(argv[-1])
    twice = written_twice(script.parent)
    for line in twice:
        print('WRITTEN TWICE', line)
    bad = bool(twice)
    done = follow(script.parent, photo, out)
    record(script.parent, done, twice)
    for r in done:
        bad |= bool(r['failures'])
        print(f"{r['row']}: {r['old']:g} -> {r['new']:g} mm:", 'follows' if not r['failures'] else 'DOES NOT FOLLOW')
        for failure in r['failures']:
            print('   ', failure)
    return int(bad)


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
