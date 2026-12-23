"""A session plays the agent with no key: every tool from the command line, readers as separate sessions that answer
files, the same checker and the same handed-over folder. Only the pictures of the checker are stood in for (Blender).

    PYTHONPATH=engine python engine/test_jeweller_play.py
"""
import contextlib
import hashlib
import io
import json
import tempfile
import threading
import time
from pathlib import Path

from PIL import Image

import test_jeweller as at
from bench import look
from jeweller import play

SIX = [{'grade': 'SAME', 'main': i == 0, 'element': f'e{i}', 'photo': 'p', 'build': 'b'} for i in range(6)]


def run(*argv, stdin='') -> tuple[int, str]:
    out, real = io.StringIO(), play.sys.stdin
    play.sys.stdin = io.StringIO(stdin)
    try:
        with contextlib.redirect_stdout(out):
            code = play.main([str(a) for a in argv])
    finally:
        play.sys.stdin = real
    return code, out.getvalue()


def a_job(d: Path, *more) -> Path:
    at.a_photo(d / 'sent.png')
    code, said = run('start', d / 'job', '--photo', d / 'sent.png', '--kind', 'ring', '--diameter', '17.35', *more)
    assert code == 0 and 'pages.md' in said, said
    return d / 'job'


def readers(job: Path, stop: threading.Event, answered: list):
    """Stands where the reader sessions stand: answers every ask through the `answer` command."""
    while not stop.is_set():
        for ask in sorted(job.glob('readers/ask_*')):
            if (ask / 'prompt.md').is_file() and not (ask / 'answer.json').exists():
                assert list(ask.glob('picture_*')), ask
                text = json.dumps({'elements': SIX, 'worst': 'nothing', 'workmanship': 'nothing'})
                assert run('answer', ask, '-', stdin=text)[0] == 0
                answered.append((ask / 'prompt.md').read_text(encoding='utf-8'))
        time.sleep(.1)


def test_a_session_builds_hands_over_and_gets_the_same_folder():
    real, matt = look.beside_photo, look.matt
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    stop, answered = threading.Event(), []
    try:
        with tempfile.TemporaryDirectory() as d:
            job = a_job(Path(d))
            pages = (job / 'pages.md').read_text(encoding='utf-8')
            assert 'hand_over' in pages and 'inner diameter mm: 17.35' in pages
            for name, text in (('build.py', at.LIGHT_BUILD % 17.35), ('reading.yaml', at.READING), ('lessons.yaml', '[]\n')):
                code, said = run(job, 'write', '-', stdin=json.dumps({'path': name, 'text': text}))
                assert code == 0, said
            thread = threading.Thread(target=readers, args=(job, stop, answered))
            thread.start()
            code, said = run(job, 'hand_over', json.dumps({'notes': 'one weight'}))
            stop.set()
            thread.join()
            assert code == 0 and 'Accepted' in said, said
            result = json.loads((job / 'result.json').read_text(encoding='utf-8'))
            assert result['status'] == 'delivered' and result['dollars'] == 0 and result['model'] == 'session', result
            assert Path(result['files']['stl']).is_file() and (Path(result['folder']) / 'FACTORY.md').is_file()
            assert len(answered) == 2, 'two agreeing readings decide'
            assert run(job, 'read', json.dumps({'path': 'build.py'}))[0] != 0, 'a closed job takes no more tools'
    finally:
        stop.set()
        look.beside_photo, look.matt = real, matt


def test_a_start_names_its_photo_and_its_clock_cannot_be_reset():
    with tempfile.TemporaryDirectory() as d:
        job = a_job(Path(d))
        info = json.loads((job / 'play.json').read_text(encoding='utf-8'))
        assert info['photo_sha256'] == hashlib.sha256((Path(d) / 'sent.png').read_bytes()).hexdigest(), info
        code, said = run('start', job, '--photo', Path(d) / 'sent.png', '--kind', 'ring', '--diameter', '17.35')
        assert code != 0 and 'already' in said, said
        assert json.loads((job / 'play.json').read_text(encoding='utf-8')) == info


def test_a_refused_photo_leaves_a_job_that_can_be_counted():
    """No background declines a job at the start (the founder's row 50); the session declines a photo it cannot read, and
    that answer is on disk with the job's clock and photo."""
    with tempfile.TemporaryDirectory() as d:
        Image.effect_noise((600, 600), 90).convert('RGB').save(Path(d) / 'noise.png')
        job = Path(d) / 'job'
        code, said = run('start', job, '--photo', Path(d) / 'noise.png', '--kind', 'ring', '--diameter', '17.35')
        assert code == 0, said
        assert run(job, 'write', '-', stdin=json.dumps({'path': 'lessons.yaml', 'text': '[]\n'}))[0] == 0
        code, said = run(job, 'stop', json.dumps({'reason': 'photo', 'needed': 'a sharp photo'}))
        assert 'closed' in said, (code, said)
        assert json.loads((job / 'play.json').read_text(encoding='utf-8'))['photo_sha256']
        result = json.loads((job / 'result.json').read_text(encoding='utf-8'))
        assert result['status'] == 'needs_better_photo' and result['needed'] == 'a sharp photo', result


def test_the_session_is_held_to_the_agents_limits():
    with tempfile.TemporaryDirectory() as d:
        job = a_job(Path(d))
        code, said = run(job, 'form', json.dumps({'picture': 'photo.png', 'path': 'a.glb'}))
        assert code == 1 and 'forms' in said, 'a session never buys a form'
        code, said = run(job, 'read', json.dumps({'path': '../play.json'}))
        assert code == 1, said
        code, said = run('answer', job / 'readers' / 'ask_001', '-', stdin='x')
        assert code != 0, 'an answer to nothing'
        info = json.loads((job / 'play.json').read_text(encoding='utf-8'))
        (job / 'play.json').write_text(json.dumps(info | {'started': info['started'] - 3601}), encoding='utf-8')
        code, said = run(job, 'read', json.dumps({'path': 'photo.png'}))
        assert code == 3 and 'time' in said, said
        assert json.loads((job / 'result.json').read_text(encoding='utf-8'))['status'] == 'not_finished'


if __name__ == '__main__':
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and callable(f)]
    for name, fn in tests:
        fn()
        print('ok', name, flush=True)
    print(f'{len(tests)} tests passed; sandbox {"on" if at.WALLS else "NOT INSTALLED"}')
