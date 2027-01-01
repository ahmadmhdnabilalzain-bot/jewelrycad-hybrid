"""tools/sign_record.py: a piece with no photo row, and a builder's own lightweight.

    python tools/test_sign_record.py
"""
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import trimesh

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sign_record as R


def test_a_piece_without_a_photo_row_takes_a_given_photo():
    with tempfile.TemporaryDirectory() as t:
        photo = Path(t) / 'ring.jpg'
        photo.write_bytes(b'x')
        assert R._photo('no_such_piece', photo) == photo.resolve()
    try:
        R._photo('no_such_piece', None)
    except KeyError as e:
        assert 'no_such_piece=PHOTO' in str(e)
    else:
        raise AssertionError('a piece with no row and no photo was accepted')


def test_the_builders_own_lightweight_is_taken():
    def two_weights(photo, light=False):
        return 'light' if light else 'standard'

    def one_weight(photo):
        return 'standard'
    assert R.own_lighter(two_weights, Path('p')) == 'light'
    assert R.own_lighter(one_weight, Path('p')) is None


def test_any_other_second_parameter_is_refused_before_anything_is_built():
    def walls(photo, walls='standard'):
        raise AssertionError('built')

    def third(photo, light=False, step=0.1):
        raise AssertionError('built')
    for build, named in ((walls, 'walls'), (third, 'step')):
        try:
            R.own_lighter(build, Path('p'))
        except TypeError as e:
            assert 'build(photo, light=False)' in str(e) and named in str(e)
        else:
            raise AssertionError(f'{named} was accepted')


def test_every_hand_built_piece_keeps_the_contract():
    pieces = sorted((Path(__file__).resolve().parents[1] / 'agent' / 'pieces').glob('*/build.py'))
    assert len(pieces) > 20
    for path in pieces:
        before, paths = set(sys.modules), list(sys.path)
        try:
            R.bench_exam.load_build(path.parent)      # loading checks the signature; nothing is built
        finally:                                      # pieces have modules of one name (body.py, frame.py)
            for name in set(sys.modules) - before:
                if str(path.parents[1]) in str(getattr(sys.modules[name], '__file__', '')):
                    del sys.modules[name]
            sys.path[:] = paths


def card(build: str) -> dict:
    return {'same_piece': True, 'build': build}


SIGNED = {'castable': True, 'files': {}}


def test_the_verdict_is_bound_to_the_shape_not_to_the_scripts():
    box = trimesh.creation.box((10, 10, 2))
    moved = box.copy()
    moved.vertices[0] += (0, 0, 0.5)
    shape = R.shape_of(SimpleNamespace(metal=box, stones=[]))
    assert shape == R.shape_of(SimpleNamespace(metal=box.copy(), stones=[]))
    assert shape != R.shape_of(SimpleNamespace(metal=moved, stones=[]))
    old = {'shape': shape, 'judged': card(shape)}
    assert R.merged(old, SIGNED, None, 'x', shape)['judged'] == card(shape)
    changed = R.merged(old, SIGNED, None, 'x', R.shape_of(SimpleNamespace(metal=moved, stones=[])))
    assert 'judged' not in changed and changed['shape'] != shape


def test_a_verdict_with_no_known_shape_is_kept_but_not_tied():
    old = {'judged': card('0123456789ab')}                  # a record from before shapes: a digest of the scripts
    record = R.merged(old, SIGNED, None, 'x', 'abcdef0123456789')
    assert record['judged'] == old['judged'] and record['judged']['build'] != record['shape']
    again = R.merged(record, SIGNED, None, 'x', 'abcdef0123456789')        # signed once more: still kept, still untied
    assert again['judged'] == old['judged']


def signed_again(tmp: Path, shapes: list[str]) -> list[dict]:
    """sign() once per shape, the two building processes replaced by their result files."""
    (tmp / 'pieces' / 'p').mkdir(parents=True)

    def steps(command, **_):
        name = command[4]
        result = {'shape': shape, 'report': {'castable': True, 'files': {}}} if name == 'standard' else \
            {'report': None, 'reason': 'x'}
        (tmp / 'out' / 'p' / f'{name}.json').write_text(json.dumps(result), encoding='utf-8')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    real = R.PIECES, R.OUT, R.subprocess.run
    R.PIECES, R.OUT, R.subprocess.run = tmp / 'pieces', tmp / 'out', steps
    try:
        out = []
        for shape in shapes:
            out.append(R.sign('p'))
        return out
    finally:
        R.PIECES, R.OUT, R.subprocess.run = real


def test_each_sign_off_is_stamped_with_its_round_and_minutes():
    with tempfile.TemporaryDirectory() as t:
        first, same, moved = (r['stamp'] for r in signed_again(Path(t), ['a' * 16, 'a' * 16, 'b' * 16]))
    assert (first['round'], same['round'], moved['round']) == (1, 1, 2)
    assert first['first_signed'] == same['first_signed'] == moved['first_signed']
    assert first['minutes'] == 0 and moved['minutes'] >= 0 and moved['sign_minutes'] >= 0


def test_a_resigned_shape_keeps_what_a_judge_holds_and_never_a_yes():
    remark = {'id': '1.1', 'closed': {'build': 'a' * 16}}
    old = {'shape': 'a' * 16, 'judged': {'same_piece': True, 'build': 'a' * 16, 'of': 2, 'short': False, 'remarks': [remark]}}
    judged = R.merged(old, SIGNED, None, 'x', 'b' * 16)['judged']
    assert (judged['same_piece'], judged['build'], judged['remarks']) == (False, 'b' * 16, [remark]), judged


def test_minutes_run_from_the_first_sign_off():
    old = {'shape': 'a', 'stamp': {'round': 3, 'first_signed': '2026-12-23T10:00:00+00:00'}}
    now = dt.datetime(2026, 12, 23, 11, 30, tzinfo=dt.timezone.utc)
    assert R.stamp(old, 'b', 7.25, now) == {'round': 4, 'first_signed': '2026-12-23T10:00:00+00:00',
                                             'signed': '2026-12-23T11:30:00+00:00', 'minutes': 90.0, 'sign_minutes': 7.2}


def test_a_card_verdict_carries_the_round_it_judged():
    with tempfile.TemporaryDirectory() as t:
        folder = Path(t) / 'p'
        folder.mkdir()
        (folder / 'sign_off.json').write_text(json.dumps({'shape': 'c' * 16, 'stamp': {'round': 2}}), encoding='utf-8')
        readings = Path(t) / 'r.json'
        readings.write_text(json.dumps([{'name': 'k', 'answers': [{'elements': [], 'worst': str(i), 'same_piece': True} for i in range(3)]}]),
                            encoding='utf-8')
        real, R.PIECES = R.PIECES, Path(t)
        try:
            R.card(readings, {'k': 'p'}, 'as delivered')
        finally:
            R.PIECES = real
        assert json.loads((folder / 'sign_off.json').read_text(encoding='utf-8'))['judged']['round'] == 2


def test_a_card_on_a_sign_off_with_no_round_is_refused():
    with tempfile.TemporaryDirectory() as t:
        folder = Path(t) / 'p'
        folder.mkdir()
        before = json.dumps({'shape': 'c' * 16})                  # signed before sign-offs were stamped
        (folder / 'sign_off.json').write_text(before, encoding='utf-8')
        readings = Path(t) / 'r.json'
        readings.write_text(json.dumps([{'name': 'k', 'answers': [{'elements': [], 'worst': str(i), 'same_piece': True} for i in range(3)]}]),
                            encoding='utf-8')
        real, R.PIECES = R.PIECES, Path(t)
        try:
            R.card(readings, {'k': 'p'})
        except ValueError as e:
            assert 'round' in str(e), e
        else:
            raise AssertionError('a verdict with no round was written (PC-12)')
        finally:
            R.PIECES = real
        assert (folder / 'sign_off.json').read_text(encoding='utf-8') == before


BAND = """import trimesh, numpy as np
from bench.camera import facing
from bench.checklist import Order
from bench.piece import Piece
def build(photo):
    metal = trimesh.creation.annulus(r_min=8.675, r_max=9.9, height=2.5, sections=192)
    metal.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return Piece(metal, [], Order('ring', '18k', inner_diameter_mm=17.35, design='band'), facing((100, 100), 0.1, (50, 50)), [])
"""


def test_the_record_is_signed_with_the_pieces_reading_and_its_photo():
    pieces, out = R.PIECES, R.OUT
    with tempfile.TemporaryDirectory() as t:
        R.PIECES, R.OUT = Path(t) / 'pieces', Path(t) / 'out'
        try:
            (R.PIECES / 'p1').mkdir(parents=True)
            (R.PIECES / 'p1' / 'build.py').write_text(BAND)
            (R.PIECES / 'p1' / 'reading.yaml').write_text(
                'kind: ring.band\nworn: on a finger\nmetal: 18k yellow\nsize: US 7\n'
                'elements:\n  - {name: openwork.lattice, count: 1, technique: openwork.lattice, role: main}\n')
            Image.new('RGB', (100, 100), 'white').save(Path(t) / 'photo.png')
            R.step('p1', 'standard', Path(t) / 'photo.png')
            notes = json.loads((R.OUT / 'p1' / 'standard.json').read_text())['report']['notes']
            assert any(n.startswith('standard: ') and 'openings_per_cm2' in n for n in notes), notes
            assert 'holes through the outside were not checked against a photo' not in notes, notes
        finally:
            R.PIECES, R.OUT = pieces, out


def test_the_card_command_records_a_verdict_with_its_finish():
    element = 'SAME | main | element {i} | there | there {r}'
    rows = [{'name': 'k01', 'answers': ['\n'.join(element.format(i=i, r=r) for i in range(6)) for r in range(2)]}]
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'X1').mkdir()
        (Path(tmp) / 'X1' / 'sign_off.json').write_text(json.dumps({'shape': 'd' * 16, 'stamp': {'round': 1}}), encoding='utf-8')
        (Path(tmp) / 'r.json').write_text(json.dumps(rows), encoding='utf-8')
        real, R.PIECES = R.PIECES, Path(tmp)
        try:
            R.main(['card', f'{tmp}/r.json', 'k01=X1', '--finish', 'as delivered'])
        finally:
            R.PIECES = real
        judged = json.loads((Path(tmp) / 'X1' / 'sign_off.json').read_text())['judged']
        assert (judged['same_piece'], judged['finish'], judged['remarks']) == (True, 'as delivered', []), judged


def run_over(tmp: Path, old: dict, castable: bool, light=None, reason='x', **given) -> tuple[dict, dict]:
    """(the tracked record, every record in the piece's folder) after sign() over `old`, the building replaced."""
    folder = tmp / 'pieces' / 'p'
    folder.mkdir(parents=True)
    (folder / 'sign_off.json').write_text(json.dumps(old), encoding='utf-8')

    def steps(command, **_):
        name = command[4]
        result = {'shape': 'b' * 16, 'report': {'castable': castable, 'grams': 1.0, 'files': {}}} \
            if name == 'standard' else {'report': light, 'reason': reason}
        (tmp / 'out' / 'p' / f'{name}.json').write_text(json.dumps(result), encoding='utf-8')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    real = R.PIECES, R.OUT, R.subprocess.run
    R.PIECES, R.OUT, R.subprocess.run = tmp / 'pieces', tmp / 'out', steps
    try:
        R.sign('p', **given)
    finally:
        R.PIECES, R.OUT, R.subprocess.run = real
    return (json.loads((folder / 'sign_off.json').read_text(encoding='utf-8')),
            {f.name: json.loads(f.read_text(encoding='utf-8')) for f in folder.glob('sign_off*.json')})


PASSED = {'castable': True, 'shape': 'a' * 16, 'grams': 5.0, 'lightweight': {'castable': True, 'grams': 4.0}}


def test_a_failing_run_never_writes_over_a_passing_record():
    with tempfile.TemporaryDirectory() as t:
        tracked, files = run_over(Path(t), PASSED, castable=False)
    assert tracked == PASSED, tracked
    assert files['sign_off.failed.json']['castable'] is False and set(files) == {'sign_off.json', 'sign_off.failed.json'}


def test_a_lighter_version_that_stops_passing_is_a_failing_run_too():
    with tempfile.TemporaryDirectory() as t:
        tracked, files = run_over(Path(t), PASSED, castable=True,
                                  reason='the lighter metal (scoop) fails the sign-off: wall')
    assert tracked == PASSED and 'sign_off.failed.json' in files, files


def test_a_trial_run_is_written_beside_even_when_it_passes():
    with tempfile.TemporaryDirectory() as t:
        tracked, files = run_over(Path(t), PASSED, castable=True, light={'castable': True, 'files': {}}, trial=True)
    assert tracked == PASSED and files['sign_off.trial.json']['shape'] == 'b' * 16, files


def test_a_passing_run_and_a_failing_run_over_a_failing_record_are_recorded():
    for old, castable in ((PASSED, True), ({'castable': False, 'shape': 'a' * 16}, False),
                          (PASSED | {'withdrawn': 'by the judges'}, False)):
        with tempfile.TemporaryDirectory() as t:
            tracked, files = run_over(Path(t), old, castable, light={'castable': True, 'files': {}} if castable else None)
        assert tracked['shape'] == 'b' * 16 and set(files) == {'sign_off.json'}, (old, files)


def test_the_records_written_beside_are_not_tracked_by_git():
    ignored = (Path(R.__file__).resolve().parents[1] / '.gitignore').read_text(encoding='utf-8').split()
    assert 'agent/pieces/*/sign_off.failed.json' in ignored and 'agent/pieces/*/sign_off.trial.json' in ignored


REFUSED = ('the lighter metal (shell) fails the sign-off: walls',              # bench.versions.lightweight's own words
           "the builder's lighter piece saves 0.4 % of the gold",
           "the builder's lighter piece shows that metal is gone: keep the full wall where these views see it (photo: 41.63 mm2)")


def test_the_refusals_tried_here_are_the_ones_the_bench_writes():
    said = (Path(R.__file__).resolve().parents[1] / 'engine/bench/versions.py').read_text(encoding='utf-8')
    for words in ('fails the sign-off: ', "the builder's lighter piece saves", "the builder's lighter piece shows that metal is gone"):
        assert words in said, words


def test_a_piece_that_comes_out_refused_is_told_by_the_exit_code():
    def rc(record):
        was, R.sign = R.sign, lambda *a, **k: record
        try:
            return R.main(['sign', 'x'])
        finally:
            R.sign = was
    good = {'castable': True, 'grams': 1.0, 'lightweight': {'grams': 0.9}, 'lightweight_reason': None}
    assert rc(good) == 0
    assert rc(good | {'lightweight': None, 'lightweight_reason': 'nothing left to take off'}) == 0      # none made: no refusal
    assert rc(good | {'castable': False}) == 1
    for why in REFUSED:
        assert rc(good | {'lightweight': None, 'lightweight_reason': why}) == 1, why


def test_a_refused_lighter_version_never_takes_the_place_of_a_signed_one():
    for why in REFUSED:
        with tempfile.TemporaryDirectory() as t:
            tracked, files = run_over(Path(t), PASSED, castable=True, reason=why)
        assert tracked == PASSED and 'sign_off.failed.json' in files, (why, files)


def test_each_weights_log_holds_its_steps_and_seconds_whether_it_ends_well_or_is_killed():
    """The log was written only after a crash: a run that took two hours said nothing about where the time went."""
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        (tmp / 'pieces' / 'p').mkdir(parents=True)
        child = tmp / 'child.py'
        child.write_text(
            'import json, os, signal, sys\n'
            'name = sys.argv[3]\n'
            'print(f"sign-off: analysis of {name} took 12.5 s")\n'
            f'out = {str(tmp / "out" / "p")!r}\n'
            'if name == "lightweight" and os.path.exists(out + "/kill"):\n'
            '    os.kill(os.getpid(), signal.SIGKILL)\n'
            'result = {"shape": "s", "report": {"castable": True, "files": {}}} if name == "standard" else '
            '{"report": None, "reason": "x"}\n'
            'json.dump(result, open(f"{out}/{name}.json", "w"))\n', encoding='utf-8')
        real = R.PIECES, R.OUT, R.__file__
        R.PIECES, R.OUT, R.__file__ = tmp / 'pieces', tmp / 'out', str(child)
        try:
            R.sign('p')
            logs = {n: (tmp / 'out' / 'p' / f'{n}.log').read_text(encoding='utf-8') for n in R.STEPS}
            (tmp / 'out' / 'p' / 'kill').write_text('')
            try:
                R.sign('p')
            except RuntimeError as error:
                assert 'lightweight.log' in str(error)
            else:
                raise AssertionError('a killed step was taken as signed')
            killed = (tmp / 'out' / 'p' / 'lightweight.log').read_text(encoding='utf-8')
        finally:
            R.PIECES, R.OUT, R.__file__ = real
    for name, log in logs.items():
        assert f'analysis of {name} took 12.5 s' in log and f'sign_record: {name} ' in log and ' s, exit 0' in log, log
    assert 'analysis of lightweight took 12.5 s' in killed and ' s, exit -9' in killed, killed


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
