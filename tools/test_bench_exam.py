"""Run: uv run python tools/test_bench_exam.py (offline: tiny fake pieces in real child processes: the contract, the
designer-file guard, the match with sign_off.json, broken and endless builds, the table)."""
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / 'engine'))
import bench_exam as B  # noqa: E402
from bench import judging  # noqa: E402

PHOTO = {'path': 'x.png', 'sha256': 'a' * 64}
ROW = {'id': 'p1', 'kind': 'ring', 'photo': PHOTO}
# a plain 1.6 x 3 mm band, US 7: seconds to build and sign off
BUILD = """
import numpy as np
import trimesh
from bench.camera import facing
from bench.checklist import Order
from bench.piece import Piece

def build(photo):
    {extra}
    metal = trimesh.creation.annulus(r_min=8.675, r_max=10.3, height=3.0, sections=128)
    metal.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    order = Order('{kind}', '18k', inner_diameter_mm=17.35, design='p1')
    return Piece(metal, [], order, facing((100, 100), 0.1, (50, 50)), {stones})
"""


def make(tmp: Path, extra='pass', kind='ring', stones='[]', sign_off=None, source=None) -> Path:
    folder = tmp / 'pieces' / 'p1'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'build.py').write_text(source or BUILD.format(extra=extra, kind=kind, stones=stones))
    if sign_off is not None:
        (folder / 'sign_off.json').write_text(json.dumps(sign_off))
    return folder


def exam(tmp: Path, folder: Path, row=ROW, **more) -> dict:
    photo = tmp / 'photo.png'
    Image.new('RGB', (100, 100), 'white').save(photo)
    return B.exam_piece(folder, row, tmp / 'run', fetch=lambda ref, cache: photo, **more)


def has(res: dict, word: str) -> bool:
    return any(word in p for p in res['problems'])


def test_rerun_matches_its_own_sign_off_and_passes_when_judged(tmp):
    folder = make(tmp, sign_off={})
    first = exam(tmp, folder)
    assert has(first, 'sign_off.json: grams') and first['same'] == 'not judged' and not B.passes(first), first
    signed = json.loads((tmp / 'run' / 'rerun' / 'standard' / 'sign_off.json').read_text())
    shape = json.loads((tmp / 'run' / 'result.json').read_text())['rerun']['shape']
    signed['judged'] = read_by(yes=3) | {'worst_difference': 'none', 'build': shape}
    signed['shape'] = shape
    make(tmp, sign_off=signed)
    res = exam(tmp, folder)
    assert not any(p.startswith(('sign_off', 'read ', 'order')) for p in res['problems']), res
    assert res['castable'] == signed['castable'] and res['same'] == 'yes' and res['worst'] == 'none'
    assert B.passes(res) == signed['castable'], res
    make(tmp, sign_off=signed | {'grams': signed['grams'] + 1})
    assert has(exam(tmp, folder), 'sign_off.json: grams')
    make(tmp, sign_off=signed | {'shape': '0' * 16})
    other = exam(tmp, folder)
    assert has(other, 'sign_off.json: shape') and other['same'] == 'judged an older build', other


def notes_with_reading(tmp: Path, technique: str) -> list[str]:
    folder = make(tmp)
    (folder / 'reading.yaml').write_text(
        'kind: ring.band\nworn: on a finger\nmetal: 18k yellow\nsize: US 7\n'
        f'elements:\n  - {{name: openwork.lattice, count: 1, technique: {technique}, role: main}}\n')
    exam(tmp, folder)
    return json.loads((tmp / 'run' / 'rerun' / 'standard' / 'sign_off.json').read_text())['notes']


def test_the_rerun_hands_the_pieces_reading_to_the_sign_off(tmp):
    notes = notes_with_reading(tmp, 'openwork.lattice')
    assert any(n.startswith('standard: ') and 'openings_per_cm2' in n for n in notes), notes


def test_a_reading_that_does_not_load_is_said_and_the_piece_is_still_measured(tmp):
    notes_with_reading(tmp, 'no.such.technique')
    notes = json.loads(next((tmp / 'run').rglob('result.json')).read_text())['rerun']['notes']
    assert any(n.startswith('standard: not said, ') and 'no.such.technique' in n for n in notes), notes


def test_mismatches_and_judgement():
    rerun = {'castable': True, 'failing': [], 'grams': 2.0, 'size_mm': [20.6, 3.0, 20.6]}
    assert B.mismatches(dict(rerun), rerun) == []
    assert B.mismatches(rerun | {'grams': 2.01}, rerun) == []
    for change in ({'castable': False}, {'failing': ['casting: wall: 0.2']}, {'grams': None}, {'size_mm': [20, 3, 20]}):
        assert B.mismatches(rerun | change, rerun), change
    for odd in ({'size_mm': ['20', '3', '20']}, {'failing': 5}, {'failing': [1]}):
        assert B.mismatches(rerun | odd, rerun), odd
    now = rerun | {'rules': 'b'}                        # a sign_off.json of other rules says so, whatever it claims
    for old in (rerun, rerun | {'rules': 'a'}):
        assert any('outdated' in x for x in B.mismatches(old, now)), old
    assert B.mismatches(dict(now), now) == []
    said = read_by(yes=1) | {'worst_difference': 'one leaf', 'build': 'd1'}
    assert B.judgement({}, 'd1') == ('not judged', '')
    assert B.judgement({'judged': {'same_piece': 'yes'}}, 'd1')[0] == 'not judged'
    assert B.judgement({'judged': said}, 'd1') == ('no', 'one leaf')
    assert B.judgement({'judged': read_by(yes=3) | {'build': 'd1'}}, 'd2')[0] == 'judged an older build'
    assert B.judgement({'judged': read_by(yes=3)}, 'd2')[0] == 'yes, no build digest'
    assert B.judgement({'judged': said}, None) == ('judged, shape unknown', 'one leaf')


def read_by(yes: int) -> dict:
    """The verdict of three readers, as engine/bench/judging.py records it."""
    element = {'grade': 'SAME', 'main': True, 'element': 'band', 'photo': 'a band', 'build': 'a band'}
    whole = [element] * judging.MIN_ELEMENTS

    def reading(said: bool, i: int) -> dict:                                                   # three readers, three answers
        return {'elements': whole + ([] if said else [element | {'grade': 'WRONG'}]), 'worst': str(i), 'same_piece': said}
    return judging.block(judging.tally([reading(i < yes, i) for i in range(3)]))


def test_a_recorded_yes_is_counted_again_by_the_rule_of_today():
    """A yes of an older rule (RJ-07) counts only if no reader named anything: it was never closed."""
    said = {k: v for k, v in read_by(yes=3).items() if k not in ('remarks', 'short')} | {'build': 'd1'}
    minor, main = ['rim (EXTRA, minor)'], ['slats (EXTRA, main)']
    assert B.judgement({'judged': said}, 'd1')[0] == 'yes'
    assert B.judgement({'judged': said | {'wrong': [minor, [], []]}}, 'd1')[0] == 'no'
    assert B.judgement({'judged': said | {'wrong': [[], [], main]}}, 'd1')[0] == 'no'
    for kept_nothing in (None, [], ['a lobed collar reads badly (one reader)']):
        same, why = B.judgement({'judged': said | {'wrong': kept_nothing}}, 'd1')
        assert same == 'not judged' and 'read it again' in why, (kept_nothing, same, why)


def test_a_yes_that_no_reader_wrote_is_not_judged():
    """TD-01: the player who built the piece cannot type its verdict."""
    for typed in ({'same_piece': True, 'build': 'd1'}, {'same_piece': True, 'build': 'd1', 'card': judging.CARD_NAME},
                  read_by(yes=1) | {'same_piece': True, 'build': 'd1'}):
        same, why = B.judgement({'judged': typed}, 'd1')
        assert same == 'not judged' and 'judged.' in why, (typed, same, why)


def test_a_piece_above_5_g_needs_its_second_weight():
    """TD-02: agent/METHOD.md, every piece above 5 g is delivered in two weights; no reason replaces the file."""
    assert 'two weights' in B.missing_weight(53.4, None)
    assert B.missing_weight(53.4, {'cast_g': 30.0}) is None
    assert B.missing_weight(B.ONE_WEIGHT_UP_TO_G, None) is None


def test_a_verdict_read_on_painted_pictures_is_no_yes():
    """PC-09: met238030's readers saw a painted patina and banded agates that no delivered file carries."""
    painted = read_by(yes=3) | {'build': 'd1', 'pictures': 'not the files'}         # as its record said until it was signed anew
    assert B.judgement({'judged': painted}, 'd1')[0] == 'judged on pictures the files do not carry'
    assert B.judgement({'judged': read_by(yes=3) | {'build': 'd1'}}, 'd1')[0] == 'yes'


def test_a_data_change_takes_the_verdict_away(tmp):
    """TD-05: build.py may read a table beside it; the reader's yes is for the shape signed, not for the scripts."""
    source = BUILD.format(extra="height = __import__('json').loads((__import__('pathlib').Path(__file__).parent"
                                " / 'rows.json').read_text())[0]", kind='ring', stones='[]')
    folder = make(tmp, source=source.replace('height=3.0', 'height=height'))
    (folder / 'rows.json').write_text('[3.0]')
    exam(tmp, folder)
    signed = json.loads((tmp / 'run' / 'rerun' / 'standard' / 'sign_off.json').read_text())
    shape = json.loads((tmp / 'run' / 'result.json').read_text())['rerun']['shape']
    make(tmp, source=source.replace('height=3.0', 'height=height'),
         sign_off=signed | {'shape': shape, 'judged': read_by(yes=3) | {'build': shape}})
    assert exam(tmp, folder)['same'] == 'yes'
    (folder / 'rows.json').write_text('[3.4]')
    res = exam(tmp, folder)
    assert res['same'] == 'judged an older build' and has(res, 'sign_off.json: shape'), res


def test_a_photo_row_with_an_outline_gives_the_cut_out(tmp):
    """A build that needs the cut-out, where only the museum's whole picture is public: met447021 could not be built from a
    fresh checkout."""
    from PIL import Image
    Image.new('RGB', (60, 40), (200, 160, 120)).save(tmp / 'whole.png')
    sha = B.P.GR.file_sha256(tmp / 'whole.png')
    folder = make(tmp)
    (folder / 'photo.yaml').write_text(f'kind: ring\nphoto:\n  url: "{(tmp / "whole.png").as_uri()}"\n  sha256: "{sha}"\n'
                                       '  outline_px:\n    - [[10, 5], [50, 5], [50, 35], [10, 35]]\n'
                                       '    - [[20, 15], [30, 15], [30, 25], [20, 25]]\n')
    im = Image.open(B.P.fetch_file(B.photo_row(folder, {})['photo'], tmp / 'in'))
    assert im.size == (60, 40) and im.getpixel((40, 20)) == (200, 160, 120, 255)
    assert [im.getpixel(p)[3] for p in ((5, 20), (25, 20), (12, 8))] == [0, 0, 255]       # ground, opening, piece


def test_a_piece_names_its_own_photo_row(tmp):
    """TD-04: a piece outside the known set is examined from the photo row in its own folder."""
    (tmp / 'ring.png').write_bytes(b'photo bytes')
    sha = __import__('hashlib').sha256(b'photo bytes').hexdigest()
    folder = make(tmp)
    assert B.photo_row(folder, {}) is None
    assert B.photo_row(folder, {'p1': ROW}) is ROW
    url = (tmp / 'ring.png').as_uri()
    (folder / 'photo.yaml').write_text(f'kind: ring\nphoto: {{url: "{url}", sha256: {sha}}}\n')
    row = B.photo_row(folder, {})
    assert row['id'] == 'p1' and row['kind'] == 'ring'
    assert B.P.fetch_file(row['photo'], tmp / 'in').read_bytes() == b'photo bytes'
    for bad in ('kind: hat\nphoto: {url: x, sha256: ' + sha + '}\n', 'kind: ring\nphoto: {url: x, sha256: abc}\n',
                'kind: ring\n'):
        (folder / 'photo.yaml').write_text(bad)
        try:
            B.photo_row(folder, {})
        except ValueError as e:
            assert 'photo.yaml' in str(e), e
        else:
            raise AssertionError(bad)
    (folder / 'photo.yaml').write_text(f'kind: ring\nphoto: {{url: "{url}", sha256: "{"0" * 64}"}}\n')
    try:
        B.P.fetch_file(B.photo_row(folder, {})['photo'], tmp / 'other')
    except B.P.InputProblem as e:
        assert 'sha256' in str(e), e
    else:
        raise AssertionError('another file than the row names was accepted')


def test_stone_count_comes_from_the_photo(tmp):
    res = exam(tmp, make(tmp, stones="[__import__('final_check').ReadStones('centre', 'round', 3, 2.0)]"))
    assert has(res, 'check: ') and has(res, 'stone') and not res['castable'], res


def test_a_designer_file_read_is_noticed_however_the_name_is_made(tmp):
    theirs = tmp / 'theirs.3dm'
    theirs.write_bytes(b'x')
    hidden = f"open({str(tmp / 'theirs')!r} + '.' + '3' + 'dm', 'rb').read()"
    res = exam(tmp, make(tmp, extra=hidden))
    assert has(res, 'read ') and has(res, 'theirs.3dm') and not B.passes(res), res
    own = f"p = {str(tmp / 'own.stl')!r}; open(p, 'w').write('x'); open(p).read()"
    assert not has(exam(tmp, make(tmp, extra=own)), 'own.stl read'), 'a file the build wrote itself is its own'


def test_source_signs_skip_comments(tmp):
    folder = make(tmp, source="x = 1  # holdout .3dm\nm = trimesh.load('ref')\ny = 'a/b.STL'\n")
    assert [s.split()[0] for s in B.source_signs(folder)] == ['build.py:2', 'build.py:3']
    assert B.source_signs(make(tmp)) == []


def test_source_signs_leave_prose_and_main_alone(tmp):
    text = '''"""Photo: gh release download v1; never the holdout."""
def build(photo):
    """Not from a .3dm file."""
    return trimesh.load('theirs')

def main():
    trimesh.load('out/own.stl')

if __name__ == '__main__':
    trimesh.load('own.stl')
'''
    assert [s.split()[0] for s in B.source_signs(make(tmp, source=text))] == ['build.py:4']


def test_a_bangle_must_be_ordered_as_one_and_a_crash_keeps_the_table(tmp):
    assert has(exam(tmp, make(tmp, kind='bracelet'), row=ROW | {'kind': 'bangle'}), 'order.bangle is False')
    real, B.exam_piece = B.exam_piece, lambda *a: 1 / 0
    try:
        res = B.exam_row(make(tmp), {'p1': ROW}, tmp / 'run')
    finally:
        B.exam_piece = real
    assert has(res, 'exam crashed: ZeroDivisionError') and '| p1 |' in B.table([res], 'abc'), res


def test_a_second_folder_outside_git_is_examined_and_named(tmp):
    for root, name in (('a', 'p1'), ('b', 'p2'), ('c', 'p1')):
        (tmp / root / name).mkdir(parents=True)
    got = B.find_pieces([tmp / 'a', tmp / 'b'], '')
    assert [(f.name, s) for f, s in got] == [('p1', 'outside git'), ('p2', 'outside git')]
    assert [f.name for f, _ in B.find_pieces([tmp / 'a', tmp / 'b'], 'p2')] == ['p2']
    for roots, only, word in (([tmp / 'a', tmp / 'c'], '', 'two folders'), ([tmp / 'a'], 'p9', 'no piece folder'),
                              ([tmp / 'nope'], '', 'not a folder')):
        try:
            B.find_pieces(roots, only)
        except SystemExit as e:
            assert word in str(e), (word, e)
        else:
            raise AssertionError(word)


def test_machines_and_sheet_read_as_one_line():
    m = {'printers': {'a': {'answer': 'yes'}, 'b': {'answer': 'no'}}, 'casters': {'c': {'answer': 'yes'}}}
    assert B.machine_answers(m) == 'printers 1/2 (not: b); casting process 0/0; casters 1/1'
    assert B.machine_answers(None) == 'not stated'
    assert B.sheet_cell({'sheet': '/o/p1/1/sheet.jpg'}, Path('/o')) == 'p1/1/sheet.jpg'
    assert B.sheet_cell({'sheet_error': 'no Blender'}, None) == 'not drawn: no Blender'


def test_broken_pieces_say_what_is_wrong(tmp):
    for source, word in (('def build(photo):\n    raise ValueError("no camera")\n', 'no camera'),
                         ('def build(photo):\n    return 1\n', 'not bench.piece.Piece'),
                         ('x = 1\n', 'no build(photo)')):
        assert has(exam(tmp, make(tmp, source=source)), word), word
    assert has(exam(tmp, make(tmp, stones='None')), 'photo_stones is None')
    assert has(exam(tmp, make(tmp, kind='pendant')), 'order kind pendant')
    assert has(exam(tmp, make(tmp), row=None), 'not in the set')
    (tmp / 'pieces' / 'p1' / 'build.py').unlink()
    assert has(exam(tmp, tmp / 'pieces' / 'p1'), 'no build.py')


def test_a_build_py_with_a_dataclass_loads(tmp):
    """A dataclass looks its module up in sys.modules while the class is made: an unregistered module crashed."""
    folder = tmp / 'piece'
    folder.mkdir()
    (folder / 'build.py').write_text('from __future__ import annotations\nfrom dataclasses import dataclass\n\n\n'
                                     '@dataclass(frozen=True)\nclass Size:\n    mm: float = 1.0\n\n\n'
                                     'def build(photo):\n    return Size()\n')
    assert B.load_build(folder)(None).mm == 1.0


def test_an_endless_build_is_stopped(tmp):
    res = exam(tmp, make(tmp, source='import time\ndef build(photo):\n    time.sleep(60)\n'), limit=2)
    assert has(res, 'killed: wall time'), res


def test_table_counts_passes_and_keeps_its_columns():
    r = {'id': 'p1', 'kind': 'ring', 'castable': True, 'notes': ['a | b'], 'minutes': 1.0, 'same': 'yes', 'worst': '',
         'problems': []}
    text = B.table([r, r | {'id': 'p2', 'problems': ['check: x']}], 'abc')
    assert '**1 of 2 pieces pass.**' in text and 'a / b' in text
    assert {line.count('|') for line in text.splitlines() if line.startswith('|')} == {16}


def test_a_piece_signs_off_in_one_process_under_the_watchdog():
    assert B.child_env()['SIGN_OFF_GB'] == '0'


# The file as one took over 20 minutes on GitHub: these run from test_bench_exam_b.py, every other test from here.
PART_B = ('test_rerun_matches_its_own_sign_off_and_passes_when_judged', 'test_a_designer_file_read_is_noticed_however_the_name_is_made',
          'test_broken_pieces_say_what_is_wrong')


def run(part_b: bool = False) -> None:
    every = {n: f for n, f in globals().items() if n.startswith('test_') and callable(f)}
    for name in PART_B if part_b else [n for n in every if n not in PART_B]:
        with tempfile.TemporaryDirectory() as t:
            every[name](*([Path(t)] if every[name].__code__.co_argcount else []))
        print(f'{name}: ok', flush=True)


if __name__ == '__main__':
    run()
