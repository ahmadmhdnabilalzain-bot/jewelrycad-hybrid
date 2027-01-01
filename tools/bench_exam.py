"""The bench exam: every hand-built piece rebuilt and signed off again, in one table (analysis/proof_plan brief 20).

    uv run python tools/bench_exam.py --out jobs/bench_exam/r1 [--only rg230,CB17]

For each agent/pieces/<id>/: the photo is fetched by the id's row of analysis/proof_plan/sets/known.yaml, or else by
the piece's own photo.yaml ({kind, photo: {url, sha256}}), build.py's
`build(photo)` (engine/bench/piece.py) runs in a process of its own under the one-hour and memory limits, the result is
signed off again with the stone count the piece read on the photo, and compared with the committed sign_off.json.

A piece PASSES only when the rerun is castable, sign_off.json matches it, no designer file was read and a judge who did
not build it answered "the same piece" about this very shape: `judged.build` equals the record's "shape"
(bench.piece.shape_of, written by tools/sign_record.py) and the rerun must measure the same. Everything else is named in the table's Problems column.

The designer-file guard watches what build.py opens (and names in its source). It notices mistakes, it is no sandbox:
code that hides a read on purpose can get past it.

Debugging: <out>/<id>/<run>/ holds result.json, log.txt and rerun/ (the files of the rerun sign-off).
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import os
import re
import sys
import sysconfig
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
import yaml  # noqa: E402

import gate_rules as GR  # noqa: E402
import launch_gate_local as GL  # noqa: E402
import proof_run as P  # noqa: E402
from bench import judging  # noqa: E402

PIECES = ROOT / 'agent' / 'pieces'
KNOWN = ROOT / 'analysis' / 'proof_plan' / 'sets' / 'known.yaml'
MEM_CAP_GB, KILL_GB = 13.0, 14.0
ONE_WEIGHT_UP_TO_G = 5.0  # agent/METHOD.md: every piece above 5 g is delivered in two weights


def child_env() -> dict:
    """A piece's process. Sign-off stays in one process here (bench.side_by_side): the watchdog adds up the memory of
    the whole tree, shared pages once per process, and would kill a heavy piece that in truth fits."""
    return P.child_env(False) | {'SIGN_OFF_GB': '0'}
# order.kind of each kind a piece may be named by (the set's rows and photo.yaml): every order kind of bench.checklist
# and every family of the taxonomy (test_kinds_edge keeps them in step); a bangle is a bracelet with order.bangle
ORDER_KIND = {'ring': 'ring', 'bracelet': 'bracelet', 'bangle': 'bracelet', 'anklet': 'bracelet', 'necklace': 'necklace',
              'pendant': 'pendant', 'earrings': 'earrings', 'earring': 'earrings', 'brooch': 'brooch',
              'cufflinks': 'cufflinks', 'tie_bar': 'tie_bar', 'head_ornament': 'head_ornament',
              'ornament': 'ornament'}      # an object, not worn: a folder may say so, no customer's order can
DESIGN_SUFFIXES = ('.3dm', '.3dmz', '.stl', '.obj', '.step', '.stp', '.iges', '.igs', '.brep', '.glb', '.gltf', '.ply',
                   '.3mf', '.fbx', '.jcd', '.zip', '.rar', '.7z')
# calls and names that have no place in a build from a photo
SOURCE_SIGNS = re.compile(
    r'holdout|training_(?:originals|pairs)|gh release download|load_3dm|File3dm|importStep|import_step|STEPControl'
    r'|StlAPI_Reader|trimesh\.load|load_mesh'
    r'|[\'"][^\'"\n]*\.(?:3dmz?|stl|obj|step|stp|iges|igs|glb|gltf|ply|3mf|jcd|zip|rar)[\'"]', re.I)
FETCHERS = re.compile(r'\b(gh|curl|wget|unzip|unar|7z)\b')
SIZE_TOLERANCE_MM = 0.05
GRAMS_TOLERANCE = 0.02


# ---------------------------------------------------------------------------------------------------------------
# inside the piece's process
# ---------------------------------------------------------------------------------------------------------------
class Guard:
    """What build.py opened that it must not: designer files, the network, downloaders."""

    def __init__(self, photo: Path):
        self.photo = str(photo.resolve())
        self.seen: list[str] = []
        self.written: set[str] = set()
        self.active = False
        # code and libraries may ship meshes of their own; a designer's file is never among them
        self.libraries = tuple(str(Path(p).resolve()) + os.sep for p in
                               {sys.prefix, sys.base_prefix, sysconfig.get_paths()['purelib'],
                                ROOT / 'engine', ROOT / 'render'})

    def note(self, what: str):
        if what not in self.seen:
            self.seen.append(what)

    def file(self, path, writing: bool):
        if not isinstance(path, (str, bytes, os.PathLike)):
            return
        full = os.path.abspath(os.fsdecode(path))
        if writing:
            self.written.add(full)
        elif (full.lower().endswith(DESIGN_SUFFIXES) and full != self.photo and full not in self.written
                and not full.startswith(self.libraries)):
            self.note(f'read {full.replace(str(ROOT) + os.sep, "")}')

    def hook(self, event: str, args):
        if not self.active:
            return
        if event == 'open':
            path, mode, flags = args
            writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)) or any(c in (mode or '') for c in 'wax+')
            self.file(path, writing)
        elif event == 'socket.connect':
            self.note('opened a network connection')
        elif event in ('subprocess.Popen', 'os.system') and FETCHERS.search(str(args)):
            self.note(f'ran a downloader or unpacker: {str(args)[:120]}')

    def install(self):
        sys.addaudithook(self.hook)
        try:
            import rhino3dm  # reads in C++: no audit event
        except ImportError:
            return
        read = rhino3dm.File3dm.Read

        def watched_read(path, *a):
            if self.active:
                self.file(path, writing=False)
            return read(path, *a)

        rhino3dm.File3dm.Read = staticmethod(watched_read)


def load_build(folder: Path):
    from bench.piece import check_build
    spec = importlib.util.spec_from_file_location('piece_build', folder / 'build.py')
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(folder))
    sys.modules[spec.name] = module  # dataclasses and pickle look a module up by name while it runs
    spec.loader.exec_module(module)
    if not callable(getattr(module, 'build', None)):
        raise TypeError('build.py has no build(photo) function (engine/bench/piece.py)')
    check_build(module.build)                      # before minutes of building, not after the standard sign-off
    return module.build


def reading_of(folder: Path) -> tuple[list | None, list[str]]:
    """(the elements of the piece's reading.yaml, for the standard's notes; why there are none although it has one)."""
    from bench import reading
    said = folder / 'reading.yaml'
    if not said.is_file():
        return None, []
    try:
        return reading.load(said).elements, []
    except reading.ReadingError as e:           # an older reading; the standard only tells, so measure without it
        return None, [f'standard: not said, {e}']


def rebuild(folder: Path, photo: Path, out: Path, guard: Guard, save) -> None:
    """build(photo) under the guard, then both versions signed off (engine/bench/versions.py). save(part) keeps what is
    measured so far: a lightening that runs out of time does not lose the standard version's row."""
    from bench import versions
    from bench.piece import Piece, own_lighter, shape_of
    guard.active = True
    try:
        build = load_build(folder)
        piece, lighter = build(photo), own_lighter(build, photo)
    finally:
        guard.active = False
    if not isinstance(piece, Piece):
        raise TypeError(f'build(photo) returned {type(piece).__name__}, not bench.piece.Piece')
    if piece.photo_stones is None:
        raise ValueError('photo_stones is None: the stones counted on the photo are required ([] for none)')
    elements, unread = reading_of(folder)
    std = versions.standard(piece, out / 'rerun', photo, elements)
    std['notes'] += unread
    save({'rerun': {k: std[k] for k in ('castable', 'failing', 'notes', 'grams', 'size_mm', 'weight', 'rules')} | {
        'shape': shape_of(piece), 'order_kind': piece.order.kind, 'bangle': piece.order.bangle, 'machines': std.get('machines'),
        'stone_plan': std.get('stone_plan')}})
    light, reason = versions.lightweight(piece, std, out / 'rerun', lighter, photo, elements)
    save({'lightweight': light['weight'] if light else None, 'lightweight_reason': reason})
    save(draw_sheet(piece, photo, out / 'sheet'))


def draw_sheet(piece, photo: Path, out: Path) -> dict:
    """The checker draws the judge's sheet, not the builder. A failed drawing is named; it says nothing of the piece."""
    from bench import look
    try:
        sheet, _ = look.beside_photo(photo, piece, out)
        sheet.save(out / 'sheet.jpg', quality=85)
    except Exception as e:  # noqa: BLE001 - Blender's own words go to the table, the traceback to the log
        traceback.print_exc()
        return {'sheet': None, 'sheet_error': f'{type(e).__name__}: {e}'[:200]}
    return {'sheet': str(out / 'sheet.jpg')}


def child(spec_file: Path) -> int:
    s = json.loads(spec_file.read_text())
    folder, photo, out = Path(s['folder']), Path(s['photo']), Path(s['out'])
    guard = Guard(photo)
    guard.install()
    result = {}

    def save(part: dict):
        result.update(part, reads=guard.seen)
        GR.write_json(out / 'result.json', result)

    try:
        rebuild(folder, photo, out, guard, save)
    except Exception as e:  # noqa: BLE001 - a broken build is the piece's result, its traceback is in the log
        traceback.print_exc()
        save({'error': f'{type(e).__name__}: {e}'[:400]})
    save({})
    return 0


# ---------------------------------------------------------------------------------------------------------------
# judging what came back
# ---------------------------------------------------------------------------------------------------------------
def _not_the_build(tree: ast.Module) -> set[int]:
    """Lines that build() does not run or that are only prose: docstrings, main() and the `if __name__` block."""
    skip = set()
    for node in ast.walk(tree):
        prose = isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
        entry = node in tree.body and (
            (isinstance(node, ast.FunctionDef) and node.name == 'main')
            or (isinstance(node, ast.If) and '__name__' in ast.dump(node.test)))
        if prose or entry:
            skip.update(range(node.lineno, node.end_lineno + 1))
    return skip


def source_signs(folder: Path) -> list[str]:
    found = []
    for f in sorted(folder.rglob('*.py')):
        text = f.read_text(errors='replace')
        try:
            skip = _not_the_build(ast.parse(text))
        except SyntaxError:
            skip = set()  # the build fails on it anyway; scan every line
        for n, line in enumerate(text.splitlines(), 1):
            if n not in skip and (m := SOURCE_SIGNS.search(line.split('#')[0])):
                found.append(f'{f.relative_to(folder)}:{n} names {m[0]}')
    return found


def mismatches(committed: dict, rerun: dict) -> list[str]:
    """Where sign_off.json does not say what the rerun measured."""
    out = []
    if committed.get('shape') and committed['shape'] != rerun['shape']:
        out.append(f"shape {committed['shape']} committed, {rerun['shape']} rerun")
    if committed.get('rules') != rerun.get('rules'):
        out.append(f"outdated: signed under rules {committed.get('rules')}, these are {rerun.get('rules')}")
    if committed.get('castable') != rerun['castable']:
        out.append(f"castable {committed.get('castable')} committed, {rerun['castable']} rerun")
    a, b = committed.get('failing') or [], rerun['failing']
    if not isinstance(a, list) or {str(f).split(':')[0] for f in a} != {f.split(':')[0] for f in b}:
        out.append(f'failing checks differ ({a!s:.80} committed, {len(b)} rerun)')
    grams = committed.get('grams')
    if not isinstance(grams, (int, float)) or abs(grams - rerun['grams']) > GRAMS_TOLERANCE:
        out.append(f"grams {grams} committed, {rerun['grams']} rerun")
    size = committed.get('size_mm')
    if not (isinstance(size, list) and len(size) == 3 and all(isinstance(x, (int, float)) for x in size)
            and all(abs(x - y) <= SIZE_TOLERANCE_MM for x, y in zip(size, rerun['size_mm']))):
        out.append(f"size_mm {size} committed, {rerun['size_mm']} rerun")
    return out


def judgement(committed: dict, shape: str | None) -> tuple[str, str]:
    """(yes | no | not judged | judged an older build | judged, shape unknown | <yes|no>, no build digest; worst
    difference, or why it is not judged) from sign_off.json's `judged`: only a verdict of the readers, as
    engine/bench/judging.py checks it, and only for the signed shape."""
    j = committed.get('judged')
    if not isinstance(j, dict):
        return 'not judged', ''
    try:
        judging.check(j, 'sign_off.json')
    except ValueError as e:
        return 'not judged', str(e)
    if j.get('pictures') == 'not the files':       # the readers saw what no delivered file carries (PC-09)
        return 'judged on pictures the files do not carry', ''
    worst = j.get('worst_difference') or j.get('worst') or ''
    worst = '; '.join(filter(None, map(str, worst))) if isinstance(worst, list) else str(worst)
    now = judging.recount(j)
    if j['same_piece'] and now is None:
        return 'not judged', 'sign_off.json keeps no readings: read it again'
    said = 'yes' if j['same_piece'] and now else 'no'
    if not j.get('build'):
        return f'{said}, no build digest', worst
    if not shape:
        return 'judged, shape unknown', worst
    return (said, worst) if j['build'] == shape else ('judged an older build', worst)


def read_sign_off(folder: Path) -> tuple[dict, str | None]:
    f = folder / 'sign_off.json'
    if not f.exists():
        return {}, 'no sign_off.json'
    try:
        data = json.loads(f.read_text())
    except ValueError as e:
        return {}, f'sign_off.json is not JSON: {e}'
    return (data, None) if isinstance(data, dict) else ({}, 'sign_off.json is not an object')


def child_command(spec_file: Path) -> list[str]:
    return [sys.executable, str(Path(__file__).resolve()), '_child', str(spec_file)]


def photo_row(folder: Path, rows: dict) -> dict | None:
    """The piece's row of the known set, or else the one it names itself in photo.yaml, or None."""
    if folder.name in rows:
        return rows[folder.name]
    own = folder / 'photo.yaml'
    if not own.exists():
        return None
    row = yaml.safe_load(own.read_text(encoding='utf-8')) or {}
    photo = row.get('photo') or {}
    if row.get('kind') not in ORDER_KIND or not photo.get('url') or not GR.is_sha256(photo.get('sha256')):
        raise ValueError(f'{own}: needs kind (one of {", ".join(ORDER_KIND)}) and photo {{url, sha256 of 64 hex digits}}')
    return row | {'id': folder.name}


def exam_piece(folder: Path, row: dict | None, out: Path, *, limit: float = GR.LIMIT_SECONDS,
               fetch=P.fetch_file) -> dict:
    """One row of the table. `problems` empty and `same` yes is a pass."""
    res = {'id': folder.name, 'kind': row['kind'] if row else '?', 'castable': False, 'notes': [], 'minutes': 0.0,
           'peak_rss_gb': 0.0, 'problems': []}
    committed, broken = read_sign_off(folder)
    res['same'], res['worst'] = judgement(committed, committed.get('shape'))
    if broken:
        res['problems'].append(broken)
    if not (folder / 'build.py').exists():
        res['problems'].append('no build.py')
        return res
    res['problems'] += source_signs(folder)
    if row is None:
        res['problems'].append('id is not in the set and has no photo.yaml: no photo to rebuild from')
        return res
    out.mkdir(parents=True, exist_ok=True)
    try:
        photo = fetch(row['photo'], P.DATA / 'in' / row['id'])
    except P.InputProblem as e:
        res['problems'].append(f'photo: {P.one_line(e)}')
        return res
    spec = out / 'child.json'
    GR.write_json(spec, {'folder': str(folder.resolve()), 'photo': str(Path(photo).resolve()), 'out': str(out.resolve())})
    m = GL.watch(child_command(spec), child_env(), out / 'log.txt', MEM_CAP_GB, KILL_GB, limit)
    res['minutes'], res['peak_rss_gb'] = round(m['seconds'] / 60, 1), m['peak_rss_gb']
    got = P._read_json(out / 'result.json')
    res['problems'] += got.get('reads', [])
    if m['killed']:
        res['problems'].append(f"killed: {m['killed']}")
    elif got.get('error'):
        res['problems'].append(got['error'])
    elif 'rerun' not in got:
        res['problems'].append(f"the build process exited {m['exit']} without a result")
    if 'rerun' in got:
        rerun = got['rerun']
        if judgement(committed, rerun['shape'])[0] == 'judged an older build':     # the rebuild can only take a yes away
            res['same'] = 'judged an older build'
        res['castable'], res['notes'] = rerun['castable'], rerun['notes']
        res.update(weight=rerun['weight'], lightweight=got.get('lightweight'),
                   lightweight_reason=got.get('lightweight_reason'), machines=rerun['machines'],
                   stone_plan=rerun['stone_plan'], sheet=got.get('sheet'), sheet_error=got.get('sheet_error'))
        if rerun['order_kind'] != ORDER_KIND[row['kind']]:
            res['problems'].append(f"order kind {rerun['order_kind']}, the set says {row['kind']}")
        if rerun['bangle'] != (row['kind'] == 'bangle'):  # a bangle is measured inside, not by its builder's length
            res['problems'].append(f"order.bangle is {rerun['bangle']}, the set says {row['kind']}")
        res['problems'] += [f'check: {f}' for f in rerun['failing']]
        if 'lightweight_reason' in got:  # the second weight was tried: the process did not die before it
            res['problems'] += filter(None, [missing_weight(rerun['weight']['cast_g'], got['lightweight'])])
        if not broken:
            res['problems'] += [f'sign_off.json: {x}' for x in mismatches(committed, rerun)]
    return res


def missing_weight(cast_g: float, lightweight: dict | None) -> str | None:
    """Why one file is not the whole delivery; None when it is. No reason typed for a missing second weight counts."""
    if lightweight or cast_g <= ONE_WEIGHT_UP_TO_G:
        return None
    return (f'{cast_g} g and no lightweight version: every piece above {ONE_WEIGHT_UP_TO_G:g} g is delivered in two weights '
            '(agent/METHOD.md)')


def passes(res: dict) -> bool:
    return res['castable'] and not res['problems'] and res['same'] == 'yes'


# ---------------------------------------------------------------------------------------------------------------
def pieces(folder: Path) -> list[Path]:
    return sorted(p for p in folder.glob('*') if p.is_dir() and not p.name.startswith(('.', '_')))


def find_pieces(roots: list[Path], only: str) -> list[tuple[Path, str]]:
    """(folder, 'repo' | 'outside git') of every piece asked for. Pieces of other people's designs are kept outside
    this public repository; the table says which those are, never where they lie."""
    found: dict[str, tuple[Path, str]] = {}
    for root in roots:
        if not root.is_dir():
            raise SystemExit(f'--pieces: {root} is not a folder')
        source = 'repo' if root.resolve() == PIECES.resolve() else 'outside git'
        for folder in pieces(root):
            if folder.name in found:
                raise SystemExit(f'--pieces: {folder.name} is in two folders; which one is meant?')
            found[folder.name] = (folder, source)
    want = only.replace(',', ' ').split()
    if missing := sorted(set(want) - set(found)):
        raise SystemExit(f"--only: no piece folder for {', '.join(missing)}")
    chosen = [found[n] for n in sorted(want or found)]
    if not chosen:
        raise SystemExit(f"no pieces under {', '.join(map(str, roots))}")
    return chosen


def exam_row(folder: Path, rows: dict, out: Path) -> dict:
    """exam_piece that never costs the other pieces their rows: the exam's own crash is this piece's problem."""
    row = None
    try:
        row = photo_row(folder, rows)
        return exam_piece(folder, row, out)
    except Exception as e:  # noqa: BLE001 - reported in the table, traceback on stderr
        traceback.print_exc()
        return {'id': folder.name, 'kind': row['kind'] if row else '?', 'castable': False, 'notes': [], 'minutes': 0.0,
                'same': 'not judged', 'worst': '', 'problems': [f'exam crashed: {type(e).__name__}: {e}'[:400]]}


def grams(w: dict | None) -> str:
    """cast / with stones; polished and to-melt are estimates (engine/bench/versions.py)."""
    if not w:
        return ''
    return (f"{w['cast_g']:.2f} cast, {w['stones_g']:.2f} stones, {w['total_g']:.2f} total; "
            f"~{w['polished_g']:.2f} polished, ~{w['melt_g'][0]:.1f}-{w['melt_g'][1]:.1f} to melt")


def machine_answers(machines: dict | None) -> str:
    """One line from engine/bench/machines.py: per group how many can make it, and which cannot."""
    if not machines:
        return 'not stated'
    said = []
    for group in ('printers', 'casting_process', 'casters'):
        answers = machines.get(group) or {}
        cannot = [name for name, a in answers.items() if a.get('answer') != 'yes']
        said.append(f"{group.replace('_', ' ')} {len(answers) - len(cannot)}/{len(answers)}"
                    + (f" (not: {', '.join(cannot)})" if cannot else ''))
    if machines.get('printers') and machines.get('casting_process'):
        from bench.machines import usable_printers
        said.insert(0, f"printers whose pattern also casts: {', '.join(usable_printers(machines)) or 'none'}")
    return '; '.join(said)


def sheet_cell(r: dict, out_root: Path | None) -> str:
    if r.get('sheet'):
        return os.path.relpath(r['sheet'], out_root) if out_root else Path(r['sheet']).name
    return f"not drawn: {r['sheet_error']}" if r.get('sheet_error') else 'not drawn'


def table(results: list[dict], commit: str, out_root: Path | None = None) -> str:
    def cell(x) -> str:
        return P.one_line(x).replace('|', '/') if x else ''

    L = ['# Bench exam', '', f'**{sum(map(passes, results))} of {len(results)} pieces pass.** Commit {commit}.',
         'Grams of gold in the ordered karat. "~" marks an estimate (sources in engine/bench/versions.py).', '',
         '| Piece | From | Kind | Pass | Castable | Standard g | Lightweight g (or why not) | Machines | Stone plan | Notes | '
         'Minutes | Judged same piece | Worst difference | Sheet | Problems |',
         '|' + '---|' * 15]
    for r in results:
        light = grams(r.get('lightweight')) or cell(r.get('lightweight_reason'))
        L.append(f"| {r['id']} | {r.get('source', 'repo')} | {r['kind']} | {'yes' if passes(r) else 'no'} | {'yes' if r['castable'] else 'no'} | "
                 f"{grams(r.get('weight'))} | {light} | {cell(machine_answers(r.get('machines')))} | "
                 f"{cell(r.get('stone_plan') or 'not stated')} | {cell('; '.join(r['notes']))} | {r['minutes']} | "
                 f"{r['same']} | {cell(r['worst'])} | {cell(sheet_cell(r, out_root))} | "
                 f"{'<br>'.join(cell(p) for p in r['problems'])} |")
    return '\n'.join(L) + '\n'


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['_child']:
        return child(Path(argv[1]))
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', type=Path)
    ap.add_argument('--pieces', type=Path, action='append',
                    help='a folder of pieces; repeat for a second one outside git (default: agent/pieces)')
    ap.add_argument('--set', type=Path, default=KNOWN)
    ap.add_argument('--only', default='')
    a = ap.parse_args(argv)
    roots = a.pieces or [PIECES]
    if not a.out:
        ap.error('--out is required')
    rows = {r['id']: r for r in P.load_set(a.set)}
    chosen = find_pieces(roots, a.only)
    a.out.mkdir(parents=True, exist_ok=True)
    if P.BPY_PYTHON.exists():
        os.environ.setdefault('JEWELRY_BPY_PYTHON', str(P.BPY_PYTHON))
    nonce = f'{int(time.time())}-{os.getpid()}'
    results = []
    for folder, source in chosen:
        res = exam_row(folder, rows, a.out / folder.name / nonce) | {'source': source}
        results.append(res)
        print(f"{res['id']}: {'pass' if passes(res) else 'FAIL'} castable={res['castable']} "
              f"judged={res['same']} {res['minutes']} min | {'; '.join(res['problems'])[:200]}", flush=True)
    commit = (GR._git('rev-parse', '--short', 'HEAD').stdout or '?').strip()
    GR.write_json(a.out / 'exam.json', {'commit': commit, 'results': results})
    (a.out / 'EXAM_TABLE.md').write_text(table(results, commit, a.out))
    print(a.out / 'EXAM_TABLE.md')
    return 0


if __name__ == '__main__':
    sys.exit(main())
