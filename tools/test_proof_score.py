"""Run: uv run python tools/test_proof_score.py (offline: the clock, the frozen delivery, the bar and every made-up way
to fail; then one real check of a small ring built here, delivered, tampered with and checked again)."""
import contextlib
import hashlib
import io
import json
import subprocess
import shutil
import sys
import tempfile
from dataclasses import make_dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / 'engine'))
import proof_score as S  # noqa: E402
import numpy as np  # noqa: E402
import proof_score_check as C  # noqa: E402
import trimesh  # noqa: E402
from PIL import Image, ImageDraw

SECRET_ID, SECRET_URL = 'met:999999:0', 'https://photos.invalid/secret-tiger.jpg'

BUILD = '''
import numpy as np
import trimesh

from bench.camera import Camera
from bench.checklist import Order
from bench.piece import Piece


def build(photo):
    band = trimesh.creation.annulus(r_min=8.455, r_max=10.2, height=2.0, sections=180)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    cam = Camera(np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]]), 300.0, 7000.0, 300.0, 300.0, 600, 600)
    return Piece(band, [], Order('ring', inner_diameter_mm=16.91, design='testband'), cam, [])
'''


def refused(fn, *args, word=''):
    try:
        fn(*args)
    except SystemExit as error:
        assert word in str(error), (word, str(error))
        return
    raise AssertionError(f'{fn.__name__} accepted {args}')


def rows_file(tmp: Path, kinds) -> Path:
    rows = []
    for i, kind in enumerate(kinds):
        Image.new('RGB', (600, 600), (250, 250, 250 - i)).save(tmp / f'{i}.png')
        rows.append({'id': f'r{i}', 'kind': kind, 'photo': f'{i}.png', 'size': {'id_mm': 16.91} if kind == 'ring' else None})
    (tmp / 'rows.yaml').write_text(json.dumps(rows))
    return tmp / 'rows.yaml'


def ring_photo(path: Path, blue: int):
    """The band of BUILD as its camera sees it (7000 px focal, 300 mm away, face on): a gold ring on white."""
    photo = Image.new('RGB', (600, 600), (250, 250, blue))
    draw = ImageDraw.Draw(photo)
    for mm, colour in ((10.2, (186, 140, 60)), (8.455, (250, 250, blue))):
        px = mm * 7000 / 300
        draw.ellipse([300 - px, 300 - px, 300 + px, 300 + px], fill=colour)
    photo.save(path)


def whole_piece(first: str) -> str:
    """A reading of as many elements as the card asks, the first graded `first` and the others SAME."""
    grades = [first] + ['SAME'] * 5
    return '\n'.join(f'{g} | main | element {i} | there | there' for i, g in enumerate(grades))


def made_up(run: Path, code: str, minutes=10.0, problems=(), yes=3, lightweight='0.2 % could come out'):
    """A photo delivered and checked without running a build: what the checker and the readers would have left."""
    folder = run.parent / f'delivery_{code}'
    folder.mkdir(exist_ok=True)
    (folder / 'build.py').write_text('')
    S.start(run, code, now=lambda: 1000.0)
    S.deliver(run, code, folder, now=lambda: 1000.0 + 60 * minutes)
    block = {'castable': True, 'failing': [], 'grams': 4.0, 'printers': ['a'], 'casters': ['b']}
    result = {'problems': list(problems), 'standard': block}
    result |= {'lightweight_reason': lightweight} if isinstance(lightweight, str) else {'lightweight': lightweight}
    S._write(run / 'checks' / code / 'result.json', result)
    (run / 'checks' / code / 'card.txt').write_text('card')
    if yes is not None:
        texts = [whole_piece("SAME" if i < yes else "WRONG") for i in range(3)]
        texts = [t.replace('there | there', f'there | there, as reader {i} saw it')   # one answer twice is one reader
                 + ('\nWORST: nothing' if i < yes else '\nWORST: element 0') for i, t in enumerate(texts)]
        files = [run.parent / f'{code}_{i}.txt' for i in range(3)]
        for f, text in zip(files, texts):
            f.write_text(text)
        S.answers(run, code, files)


def line_of(run: Path, code: str) -> str:
    text, _ = S.report(run)
    return next(row for row in text.splitlines() if row.startswith(f'| {code} |'))


def test_every_way_to_fail(tmp):
    run = tmp / 'run'
    S.new(run, None, rows_file(tmp, ['ring'] * 7))
    made_up(run, 'p01')
    made_up(run, 'p02', minutes=60.5)
    made_up(run, 'p03', yes=1)
    made_up(run, 'p04', yes=None)
    made_up(run, 'p05', problems=['no lightweight version and no reason why none is safe'], lightweight='')
    S.start(run, 'p06', now=lambda: 0.0)                  # handed out, never delivered
    assert line_of(run, 'p01').endswith('| pass |'), line_of(run, 'p01')
    assert line_of(run, 'p02').endswith('| pass |'), 'long is no failure (#114)'
    for code, word in (('p03', 'card: 1/3'), ('p04', 'no card readings'),
                       ('p05', 'no reason why none is safe'), ('p06', 'not delivered'), ('p07', 'never handed out')):
        assert word in line_of(run, code), (word, line_of(run, code))
    text, passed = S.report(run)
    assert not passed and '2 of 7 photos pass' in text and 'not a run on the sealed photos' in text


def test_the_clock_and_the_files_cannot_be_redone(tmp):
    run = tmp / 'run'
    S.new(run, None, rows_file(tmp, ['ring', 'ring']))
    refused(S.deliver, run, 'p01', tmp, word='never handed out')
    made_up(run, 'p01')
    refused(S.start, run, 'p01', word='does not restart')
    refused(S.deliver, run, 'p01', tmp, word='not replaced')
    refused(S.answers, run, 'p01', [], word='not asked again')
    refused(S.answers, run, 'p02', [], word='no pack')
    made_up(run, 'p02', yes=None)
    one = tmp / 'one.txt'
    one.write_text('SAME | main | ring | a ring | a ring')
    refused(S.answers, run, 'p02', [one, one, one], word='one reading')
    (run / 'delivered' / 'p01' / 'build.py').write_text('changed')
    assert 'changed after its time was taken' in line_of(run, 'p01')
    refused(S.new, run, None, tmp / 'rows.yaml', word='never restarted')
    refused(S.new, S.ROOT / 'data' / 'run', None, tmp / 'rows.yaml', word='inside the repository')


def test_the_bank_gives_no_name_or_link_away(tmp):
    bank = tmp / 'bank'
    photo = bank / 'photos' / 'sealed' / (SECRET_ID.replace(':', '_') + '.jpg')
    photo.parent.mkdir(parents=True)
    Image.new('RGB', (64, 64), 'white').save(photo)
    row = {'id': SECRET_ID, 'sha256': hashlib.sha256(photo.read_bytes()).hexdigest(), 'kind': 'ring',   # as the bank writes it
           'difficulty': 'complex', 'image_url': SECRET_URL}
    fake = tmp / 'fake_bank.py'
    fake.write_text(f'print({json.dumps(json.dumps(row))})\n')
    old_tool, old_dir, old_record = S.PHOTO_BANK, S.photo_bank.bank_dir, S.photo_bank.SPENT
    S.PHOTO_BANK, S.photo_bank.bank_dir, S.photo_bank.SPENT = fake, lambda: bank, tmp / 'spent.txt'
    try:
        run = tmp / 'run'
        S.new(run, 'sealed', None)
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            S.main(['start', str(run), 'p01'])
            S.main(['report', str(run)])
    finally:
        spent = S.photo_bank.read_spent()
        S.PHOTO_BANK, S.photo_bank.bank_dir, S.photo_bank.SPENT = old_tool, old_dir, old_record
    out = said.getvalue() + (run / 'report.md').read_text()
    for secret in ('999999', 'secret-tiger', SECRET_URL):
        assert secret not in out, secret
    assert (run / 'photos' / 'p01.jpg').is_file()
    kept = ''.join(f.read_text() for f in run.rglob('*.json'))
    assert '999999' not in kept and SECRET_URL not in kept, kept
    assert SECRET_ID in (bank / 'used.jsonl').read_text()          # shown once: never in another proof
    assert list(spent) == [row['sha256']], 'and the record that survives the machine'


def test_committing_the_spent_record_keeps_the_engine_frozen(tmp):
    repo = tmp / 'repo'
    (repo / 'engine').mkdir(parents=True)

    def git(*args):
        subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@t', *args], check=True,
                       capture_output=True)

    def commit(path, text):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
        git('add', '-A')
        git('commit', '-m', path)

    git('init')
    commit('engine/a.py', '1')
    root, S.ROOT = S.ROOT, repo
    try:
        frozen = S.engine_state()
        commit('analysis/proof_plan/photos/spent.txt', 'x')
        assert S.engine_state() == frozen, 'a record of spent photos is not the engine'
        commit('engine/a.py', '2')
        assert S.engine_state() != frozen
    finally:
        S.ROOT = root


def test_the_bar_is_sixty_of_sixty(tmp):
    photos = {f'p{i:02d}': {'kind': S.proof_run.KINDS[i % 6], 'difficulty': 'complex', 'refusal': False}
              for i in range(60)}
    data = {'split': 'sealed', 'rehearsal': False, 'engine': 'abc', 'photos': photos}
    lines = [{'problems': []} for _ in range(60)]
    assert S.bar(data, lines, 'abc') == []
    assert any('1 of 60' in w for w in S.bar(data, [{'problems': ['x']}, *lines[1:]], 'abc'))
    assert any('frozen' in w for w in S.bar(data, lines, 'def'))
    assert any('frozen' in w for w in S.bar(data | {'engine': 'abc+changes'}, lines, 'abc+changes'))
    assert any('round1' not in w and 'sealed' in w for w in S.bar(data | {'split': 'round1'}, lines, 'abc'))
    fewer = dict(list(photos.items())[1:])
    assert any('10 photos of each kind' in w for w in S.bar(data | {'photos': fewer}, lines, 'abc'))
    plain = {k: v | {'difficulty': 'simple'} for k, v in photos.items()}
    assert any('40 are needed' in w for w in S.bar(data | {'photos': plain}, lines, 'abc'))


def test_a_crashed_or_slow_check_is_a_failure(tmp):
    run = tmp / 'run'
    S.new(run, None, rows_file(tmp, ['ring', 'ring']))
    (tmp / 'd').mkdir()
    for code in ('p01', 'p02'):
        S.start(run, code)
        S.deliver(run, code, tmp / 'd')
    S.check(run, ['p01'], command=lambda spec: [sys.executable, '-c', 'raise SystemExit(3)'])
    S.check(run, ['p02'], command=lambda spec: [sys.executable, '-c', 'import time; time.sleep(30)'], limit_s=1)
    assert 'exit 3' in line_of(run, 'p01') and 'did not finish' in line_of(run, 'p02')


def test_the_build_cannot_write_its_own_pass(tmp):
    run, folder = tmp / 'run', tmp / 'd'
    S.new(run, None, rows_file(tmp, ['ring']))
    folder.mkdir()
    (folder / 'build.py').write_text('import os\nfrom pathlib import Path\n\n\ndef build(photo):\n'
                                     '    Path("result.json").write_text(\'{"problems": []}\')\n    os._exit(0)\n')
    (folder / 'versions.json').write_text('{"standard": {}}')
    S.start(run, 'p01')
    S.deliver(run, 'p01', folder)
    S.check(run, [])
    assert 'pass |' not in line_of(run, 'p01') and 'the check stopped' in line_of(run, 'p01'), line_of(run, 'p01')


def test_a_bangle_and_a_length_are_held_to_the_order(tmp):
    from bench.checklist import Order

    class Built:
        def __init__(self, **order):
            self.order = Order(**order)
    order = S.order_of('bangle', None)
    assert C.held_to_order(Built(kind='bracelet', bangle=True), order).length_mm == 180
    for built, asked, word in ((Built(kind='bracelet'), order, 'the order is a bangle'),
                               (Built(kind='necklace'), S.order_of('necklace', None), 'what length it built')):
        try:
            C.held_to_order(built, asked)
        except C.Refused as error:
            assert word in str(error), error
        else:
            raise AssertionError(word)


def test_the_manifest_names_the_stone_of_the_order(tmp):
    from bench.checklist import Order

    class Built:
        order = Order('ring')                                   # cubic zirconia until the order says
        stones = [C.export.Stone('round', (1.6,), (0.0, 0.0, 10.0))]        # the builder says nothing: 'diamond'
    delivered = [C.export.Stone('round', (1.6,), (0.0, 0.0, 10.0), material='cz')]
    C.same_stones(C.as_exported(Built), delivered)
    for wrong in (C.export.Stone('round', (1.0,), (0.0, 0.0, 10.0), material='cz'),
                  C.export.Stone('round', (1.6,), (0.0, 0.0, 10.0), material='ruby_cz')):
        try:
            C.same_stones(C.as_exported(Built), [wrong])
        except C.Refused:
            continue
        raise AssertionError(f'{wrong.dims} {wrong.material} passed')


def test_nan_and_a_path_for_a_name_get_nowhere(tmp):
    from bench.checklist import Order

    class Built:
        order = Order('ring', design='../../run/clock/p01')
    assert C.held_to_order(Built, S.order_of('ring', None)).design == C.DESIGN
    nan = C.export.Stone('round', (float('nan'),), (0.0, 0.0, 10.0), material='cz')
    try:
        C.same_stones([C.export.Stone('round', (1.6,), (0.0, 0.0, 10.0), material='cz')], [nan])
    except C.Refused:
        return
    raise AssertionError('a stone of size NaN passed')


def test_a_lighter_version_is_the_same_piece_with_metal_out(tmp):
    box = trimesh.creation.box
    standard = box((10, 10, 10))
    hollow = box((10, 10, 10)).difference(box((6, 6, 6)))
    C.lighter_than(hollow, standard)
    for wrong, word in ((standard, 'not a lighter'), (box((8, 8, 8)), 'not the same piece')):
        try:
            C.lighter_than(wrong, standard)
        except C.Refused as error:
            assert word in str(error), error
        else:
            raise AssertionError(word)


def test_the_colour_is_the_builds_and_a_foreign_kind_is_refused(tmp):
    from bench.checklist import Order

    class Built:
        order = Order('ring', colour='white')
    assert C.held_to_order(Built, S.order_of('ring', None)).colour == 'white'
    try:
        C.held_to_order(Built, {'kind': 'brooch', 'karat': '18k'})
    except C.Refused as error:
        assert "not one of the proof's kinds" in str(error)
    else:
        raise AssertionError('a brooch was taken')


def test_an_stl_that_is_no_closed_solid_is_named_not_crashed_on(tmp):
    ball = trimesh.creation.icosphere(2, 5.0)
    good, holed, junk = tmp / 'good.stl', tmp / 'holed.stl', tmp / 'junk.stl'
    ball.export(good)
    assert len(C.read_metal(good).faces) == len(ball.faces)
    trimesh.Trimesh(ball.vertices, ball.faces[20:]).export(holed)
    junk.write_bytes(good.read_bytes() + b'x')
    for stl, word in ((holed, 'not castable'), (junk, 'does not read')):
        try:
            C.read_metal(stl)
        except C.Refused as error:
            assert word in str(error), error
        else:
            raise AssertionError(word)


def test_the_recheck_searches_for_holes_the_photo_does_not_show(tmp):
    """The engine's sign-off skips that search without a photo, and says so only in a note."""
    asked, real = [], C.versions.standard
    C.versions.standard = lambda piece, out, photo=None: asked.append(photo) or {'castable': False}
    lighter, C.versions.lighter_metal = C.versions.lighter_metal, lambda piece: (trimesh.creation.box((1, 1, 1)), {})
    try:
        piece = C.proof_score_piece.Piece(trimesh.creation.box((2, 2, 2)), [], None, None, [])
        C.lighter_exists(piece, piece.metal, tmp, 'the-photo.png')
    finally:
        C.versions.standard, C.versions.lighter_metal = real, lighter
    assert asked == ['the-photo.png'], asked


def test_a_real_delivery(tmp):
    """The whole path on a small ring: build, deliver, check from the files, then the same files tampered with."""
    from bench import fit_photo, versions
    good = tmp / 'agent'
    good.mkdir()
    (good / 'build.py').write_text(BUILD)
    versions.two_versions(C.bench_exam.load_build(good)(None), good)
    run = tmp / 'run'
    rows = rows_file(tmp, ['ring', 'ring', 'ring'])
    for i in range(3):      # the photo shows the band BUILD makes: a photo with no piece in it stops the sign-off
        ring_photo(tmp / f'{i}.png', 250 - i)
    S.new(run, None, rows)
    for code, spoil in (('p01', None), ('p02', 'record'), ('p03', 'stl')):
        folder = tmp / f'd_{code}'
        shutil.copytree(good, folder)
        if spoil:                                           # one sign-off each is enough for what these two show
            shutil.rmtree(folder / 'lightweight', ignore_errors=True)
        if spoil == 'record':
            record = json.loads((folder / 'versions.json').read_text())
            record['standard']['grams'] = float('nan')              # no number at all
            record['lightweight'], record['lightweight_reason'] = None, ''
            (folder / 'versions.json').write_text(json.dumps(record))
        if spoil == 'stl':
            stl = next((folder / 'standard').glob('*.stl'))
            mesh = C.final_check.read_stl(stl)
            mesh.apply_scale(0.9)
            mesh.export(stl)
        S.start(run, code)
        S.deliver(run, code, folder)
    S.check(run, [])
    got = {c: json.loads((run / 'checks' / c / 'result.json').read_text()) for c in ('p01', 'p02', 'p03')}
    log = (run / 'checks' / 'p01' / 'check.log').read_text()[-3000:]
    assert got['p01']['problems'] == [], (got['p01'], log)
    assert got['p01']['standard']['castable'] and got['p01']['standard']['printers'], got['p01']
    assert (run / 'checks' / 'p01' / 'pack' / 'A.jpg').is_file()
    assert any('the record says' in p for p in got['p02']['problems']), got['p02']
    assert any('no lightweight version and no reason' in p for p in got['p02']['problems']), got['p02']
    assert any('not the build' in p for p in got['p03']['problems']), got['p03']


def test_a_heavy_piece_with_one_weight_is_not_done(tmp):
    """TD-03: above 5 g the second STL is required; the reason typed for none does not count."""
    delivery, work = tmp / 'delivery', tmp / 'work'
    (delivery / 'standard').mkdir(parents=True)
    work.mkdir()
    (delivery / 'standard' / 'a.stl').write_text('')
    (delivery / 'versions.json').write_text(json.dumps({'standard': {'grams': 53.4}, 'lightweight_reason': 'no time'}))
    (work / 'guard.json').write_text('[]')
    piece = make_dataclass('P', ['photo_stones', 'order', 'metal'])([], None, None)
    stand_ins = {(C.proof_score_piece, 'load'): lambda w: piece, (C, 'held_to_order'): lambda p, o: None,
                 (C, 'replace'): lambda p, **k: p, (C.final_check, 'read_stl'): lambda p: 'metal',
                 (C, 'lighter_exists'): lambda *a: False, (C.judging, 'pack'): lambda *a, **k: 'card'}
    kept = {(where, name): getattr(where, name) for where, name in [*stand_ins, (C, 'check_version')]}
    try:
        for (where, name), stand_in in stand_ins.items():
            setattr(where, name, stand_in)
        for grams, done in ((53.4, False), (4.9, True)):
            C.check_version = lambda *a, grams=grams, **k: {'castable': True, 'grams': grams, 'printers': ['x'],
                                                            'casters': ['y'], 'failing': []}
            got = C.check({'delivery': str(delivery), 'work': str(work), 'out': str(tmp), 'order': {}, 'photo': 'p'})
            assert any('two weights' in p for p in got['problems']) is not done, (grams, got['problems'])
    finally:
        for (where, name), real in kept.items():
            setattr(where, name, real)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            with tempfile.TemporaryDirectory() as folder:
                test(Path(folder))
            print(f'ok {name}', flush=True)
