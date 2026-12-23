"""The score of the jobs of `python -m jeweller.play`: every photo of the set counts, whatever folders are shown.

Run: uv run python tools/test_proof_jobs.py (made-up job folders; one real session job with the pictures stood in for).
"""
import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import threading
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1] / 'engine')]

import photo_bank  # noqa: E402
import proof_jobs as J  # noqa: E402

ID_MM = 16.91


def sha(name: str) -> str:
    return hashlib.sha256(name.encode()).hexdigest()


def set_file(tmp: Path, *names, **more) -> Path:
    rows = [{'id': n, 'kind': 'ring', 'size': {'id_mm': ID_MM}, 'photo': {'sha256': sha(n)}} | more.get(n, {})
            for n in names]
    (tmp / 'set.yaml').write_text(json.dumps({'designs': rows}))
    return tmp / 'set.yaml'


def job(tmp: Path, name: str, photo: str, status='delivered', minutes=40.0, started=1000.0, grams=8.0, yes=2,
        light=True, order=None, readers=2) -> Path:
    """What a job of jeweller.play leaves behind."""
    folder = tmp / 'jobs' / name
    folder.mkdir(parents=True)
    order = order or {'kind': 'ring', 'karat': '18k', 'inner_diameter_mm': ID_MM, 'length_mm': None, 'bangle': False}
    (folder / 'play.json').write_text(json.dumps({'order': order, 'started': started, 'minutes': 60,
                                                  'photo_sha256': sha(photo)}))
    if status is None:                                    # the session stopped, or its time ran out unnoticed
        return folder
    out = folder / 'handover' / 'try_1'
    files = {}
    for version in ('standard', 'lightweight'):
        (out / version).mkdir(parents=True)
        (out / version / 'ring.stl').write_text('solid')
        files[version] = {'stl': f'/elsewhere/{version}/ring.stl'}     # a job folder may have been copied here
    rep = {'accepted': status == 'delivered', 'reasons': [], 'measured': {'castable': True, 'grams': grams},
           'files': files['standard'], 'verdict': {'same_piece': yes >= 2, 'yes': yes, 'of': max(readers, 2)},
           'lightweight': {'weight': {'total_g': 6.0}, 'files': files['lightweight']} if light else None,
           'lightweight_reason': None if light else 'no thick back'}
    (out / 'handover.json').write_text(json.dumps(rep))
    for n in range(1, readers + 1):
        ask = folder / 'readers' / f'ask_{n:03d}'
        ask.mkdir(parents=True)
        (ask / 'schema.json').write_text('{}')
        (ask / 'answer.json').write_text('{"text": "x"}')
    (folder / 'result.json').write_text(json.dumps({'status': status, 'minutes': minutes, 'folder': f'/elsewhere/try_1',
                                                    'why': 'the time is over'}))
    return folder


def scored(tmp: Path, set_path: Path, now=10_000.0) -> tuple[str, bool]:
    (tmp / 'jobs').mkdir(exist_ok=True)
    return J.report(set_path, [tmp / 'jobs'], now=now)


def line(text: str, name: str) -> str:
    return next(row for row in text.splitlines() if row.startswith(f'| {name} |'))


def test_every_photo_of_the_set_counts(tmp):
    s = set_file(tmp, 'a', 'b', 'c')
    job(tmp, 'ja', 'a')
    stopped = job(tmp, 'jb', 'b', status=None)
    text, passed = scored(tmp, s)
    assert not passed and '1 of 3 photos pass' in text, text
    assert 'no result' in line(text, 'b') and 'never run' in line(text, 'c'), text
    shutil.rmtree(stopped)                                             # leaving a failed job out buys nothing
    text, passed = scored(tmp, s)
    assert not passed and '1 of 3 photos pass' in text, text


def test_all_good_passes_and_without_a_record_of_hand_out_is_practice(tmp):
    s = set_file(tmp, 'a')
    job(tmp, 'ja', 'a', minutes=60.0)
    text, passed = scored(tmp, s)
    assert passed and '1 of 1 photos pass' in text and 'practice' in text, text
    assert '8.00' in line(text, 'a') and '6.00' in line(text, 'a') and '| 60.0 |' in line(text, 'a'), text


def test_every_way_a_job_fails(tmp):
    cases = {'late': ({'minutes': 61.0}, 'over one hour'),
             'ran_out': ({'status': 'not_finished'}, 'not_finished: the time is over'),
             'one_weight': ({'status': 'standard_only'}, 'standard_only'),
             'not_same': ({'yes': 1}, 'same piece'),
             'nobody_read': ({'readers': 0}, 'readers'),
             'heavy_one_weight': ({'light': False}, 'no lightweight'),
             'other_size': ({'order': {'kind': 'ring', 'karat': '18k', 'inner_diameter_mm': 20.0, 'bangle': False}}, 'order'),
             'other_kind': ({'order': {'kind': 'pendant', 'karat': '18k', 'bangle': False}}, 'order')}
    s = set_file(tmp, *cases)
    for name, (how, _) in cases.items():
        job(tmp, name, name, **how)
    text, passed = scored(tmp, s)
    assert not passed and f'0 of {len(cases)} photos pass' in text, text
    for name, (_, why) in cases.items():
        assert why in line(text, name), (why, line(text, name))


def test_a_light_piece_may_have_one_weight(tmp):
    s = set_file(tmp, 'a')
    job(tmp, 'ja', 'a', light=False, grams=4.9)
    assert scored(tmp, s)[1]


def test_missing_and_damaged_files_are_failures(tmp):
    s = set_file(tmp, 'a', 'b')
    (job(tmp, 'ja', 'a') / 'handover' / 'try_1' / 'standard' / 'ring.stl').unlink()
    (job(tmp, 'jb', 'b') / 'handover' / 'try_1' / 'handover.json').write_text('{')
    text, passed = scored(tmp, s)
    assert not passed and 'STL' in line(text, 'a') and 'cannot be read' in line(text, 'b'), text


def test_a_second_try_does_not_wipe_out_the_first(tmp):
    s = set_file(tmp, 'a')
    job(tmp, 'first', 'a', status='not_finished')
    job(tmp, 'second', 'a', started=5000.0)
    text, passed = scored(tmp, s)
    assert not passed and 'started 2 times' in line(text, 'a'), text


def test_the_hour_runs_from_the_hand_out_in_the_record(tmp):
    s = set_file(tmp, 'a', 'b')
    photo_bank.SPENT.write_text(f'{sha("a")} 1000\n{sha("b")} 1000\n')
    job(tmp, 'ja', 'a', started=1000.0 + 2 * 3600, minutes=10.0)        # a retry in a fresh folder, the first deleted
    job(tmp, 'jb', 'b', started=900.0, minutes=10.0)                    # built before the clock was started
    text, passed = scored(tmp, s)
    assert not passed and '| 130.0 |' in line(text, 'a') and 'over one hour' in line(text, 'a'), text
    assert 'before the photo was handed out' in line(text, 'b') and 'practice' not in text, text


def test_a_photo_to_refuse(tmp):
    s = set_file(tmp, 'a', 'b', a={'expect': 'refusal'}, b={'expect': 'refusal'})
    job(tmp, 'ja', 'a', status='needs_better_photo', minutes=0.0)
    job(tmp, 'jb', 'b')
    text, _ = scored(tmp, s)
    assert line(text, 'a').endswith('| pass |') and 'not refused' in line(text, 'b'), text


def test_a_run_of_proof_score_is_a_set_and_a_stranger_job_is_named(tmp):
    (tmp / 'run.json').write_text(json.dumps({'split': 'sealed', 'photos': {
        'p01': {'sha256': sha('a'), 'kind': 'ring', 'size': {'id_mm': ID_MM}, 'refusal': False}}}))
    job(tmp, 'ja', 'a')
    job(tmp, 'stranger', 'zz')
    text, passed = scored(tmp, tmp / 'run.json')
    assert passed and '1 of 1' in text and 'stranger' in text, text


def test_the_score_shows_what_each_job_looked_up(tmp):
    s = set_file(tmp, 'a', 'b', 'c')
    rows = [{'tool': 'ask', 'question': 'how is a rope\nshank built?', 'places': ['agent/METHOD.md']},
            {'tool': 'brief', 'reading_sha256': 'x', 'pages': ['agent/skills/shanks.md']},
            {'tool': 'read', 'path': 'agent/skills/shanks.md'}]
    (job(tmp, 'ja', 'a') / 'knowledge.json').write_text(json.dumps(rows))
    job(tmp, 'jb', 'b')
    (job(tmp, 'jc', 'c') / 'knowledge.json').write_text('[{"tool": "ask"')
    text, ok = scored(tmp, s)
    assert '- a: asked "how is a rope shank built?"; briefed agent/skills/shanks.md; read agent/skills/shanks.md' in text, text
    assert '- b: no knowledge.json' in text, text
    assert not ok and 'knowledge.json cannot be read' in line(text, 'c'), text


def test_a_job_that_names_no_photo_stops_the_score(tmp):
    s = set_file(tmp, 'a')
    (job(tmp, 'ja', 'a') / 'play.json').write_text(json.dumps({'order': {}, 'started': 0}))
    try:
        scored(tmp, s)
    except SystemExit as e:
        assert 'ja' in str(e)
    else:
        raise AssertionError('scored a job whose photo nobody knows')


def test_a_real_session_job_is_scored(tmp):
    import test_jeweller_play as tp
    from PIL import Image
    from bench import look
    real, matt = look.beside_photo, look.matt
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    stop = threading.Event()
    try:
        folder = tp.a_job(tmp)
        for name, text in (('build.py', tp.at.LIGHT_BUILD % 17.35), ('reading.yaml', tp.at.READING), ('sizes.yaml', tp.at.SIZES), ('lessons.yaml', '[]\n')):
            assert tp.run(folder, 'write', '-', stdin=json.dumps({'path': name, 'text': text}))[0] == 0
        assert tp.run(folder, 'brief')[0] == 0                             # no hand-over without the knowledge
        assert tp.run(folder, 'read', '{"path": "agent/skills/shanks.md"}')[0] == 0
        thread = threading.Thread(target=tp.readers, args=(folder, stop, []))
        thread.start()
        code, said = tp.run(folder, 'hand_over', json.dumps({'notes': 'both weights'}))
        stop.set()
        thread.join()
        assert code == 0 and 'Accepted' in said, said
    finally:
        stop.set()
        look.beside_photo, look.matt = real, matt
    digest = hashlib.sha256((tmp / 'sent.png').read_bytes()).hexdigest()
    s = set_file(tmp, 'a', a={'photo': {'sha256': digest}, 'size': {'id_mm': 17.35}})
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = J.main([str(s), str(folder)])
    assert code == 0 and '1 of 1 photos pass' in out.getvalue(), out.getvalue()
    assert '; read agent/skills/shanks.md' in out.getvalue(), out.getvalue()     # what the real gate recorded


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            with tempfile.TemporaryDirectory() as t:
                record, photo_bank.SPENT = photo_bank.SPENT, Path(t) / 'spent.txt'
                try:
                    test(Path(t))
                finally:
                    photo_bank.SPENT = record
            print(f'ok {name}', flush=True)
