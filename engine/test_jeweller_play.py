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
from jeweller.loop import Limits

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
    code, said = run('start', d / 'job', '--photo', d / 'sent.png', '--kind', 'ring', '--karat', '18k', '--diameter', '17.35', *more)
    assert code == 0 and 'pages.md' in said, said
    return d / 'job'


def readers(job: Path, stop: threading.Event, answered: list):
    """Stands where the reader sessions stand: answers every ask through the `answer` command."""
    while not stop.is_set():
        for ask in sorted(job.glob('readers/ask_*')):
            if (ask / 'prompt.md').is_file() and not (ask / 'answer.json').exists():
                assert list(ask.glob('picture_*')), ask
                six = [SIX[0] | {'build': f'b, as reader {len(answered)} saw it'}, *SIX[1:]]   # RJ-07: one answer twice is one reader
                text = json.dumps({'elements': six, 'worst': 'nothing', 'workmanship': 'nothing'})
                assert run('answer', ask, '-', stdin=text)[0] == 0
                answered.append((ask / 'prompt.md').read_text(encoding='utf-8'))
        time.sleep(.1)


def _known(job: Path) -> list[dict]:
    return json.loads((job / 'knowledge.json').read_text(encoding='utf-8'))


def open_pages(job: Path) -> list[str]:
    """The gate: every page the last brief names is opened. The pages."""
    named = next(r['pages'] for r in reversed(_known(job)) if r['tool'] == 'brief')
    for page in named:
        assert run(job, 'read', json.dumps({'path': page}))[0] == 0, page
    return named


def looked_up(job: Path) -> None:
    """The gate: the pool searched for every part, one answer of each search read and written down as applied."""
    assert run(job, 'knows')[0] == 0
    applied = {}
    for search in next(r for r in _known(job) if r['tool'] == 'knows')['searches']:
        if search['places']:
            path, line = search['places'][0].rsplit(':', 1)
            assert run(job, 'read', json.dumps({'path': path, 'first_line': int(line), 'lines': 1}))[0] == 0
            applied[search['key']] = f"{search['places'][0]} the gauge this line gives"
    code, said = run(job, 'write', '-', stdin=json.dumps({'path': 'applied.yaml', 'text': json.dumps(applied)}))
    assert code == 0, said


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
            for name, text in (('build.py', at.LIGHT_BUILD % 17.35), ('reading.yaml', at.READING), ('sizes.yaml', at.SIZES), ('lessons.yaml', '[]\n')):
                code, said = run(job, 'write', '-', stdin=json.dumps({'path': name, 'text': text}))
                assert code == 0, said
            code, said = run(job, 'hand_over', json.dumps({'notes': 'nothing looked up'}))
            assert code == 1 and '`brief`' in said, said
            assert run(job, 'brief')[0] == 0
            assert 'agent/skills/shanks.md' in open_pages(job)
            code, said = run(job, 'hand_over', json.dumps({'notes': 'pool not searched'}))
            assert code == 1 and '`knows`' in said, said
            looked_up(job)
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
        code, said = run('start', job, '--photo', Path(d) / 'sent.png', '--kind', 'ring', '--karat', '18k', '--diameter', '17.35')
        assert code != 0 and 'already' in said, said
        assert json.loads((job / 'play.json').read_text(encoding='utf-8')) == info


def test_a_refused_photo_leaves_a_job_that_can_be_counted():
    """No background declines a job at the start (the founder's row 50); the session declines a photo it cannot read, and
    that answer is on disk with the job's clock and photo."""
    with tempfile.TemporaryDirectory() as d:
        Image.effect_noise((600, 600), 90).convert('RGB').save(Path(d) / 'noise.png')
        job = Path(d) / 'job'
        code, said = run('start', job, '--photo', Path(d) / 'noise.png', '--kind', 'ring', '--karat', '18k', '--diameter', '17.35')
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
        (job / 'state.json').write_text(json.dumps({'dollars': 0.0, 'turns': Limits.turns, 'reminders': 0, 'talk': 1,
                                                     'talk_tokens': 0, 'tries': 0, 'looks': 0}), encoding='utf-8')
        code, said = run(job, 'read', json.dumps({'path': 'photo.png'}))
        assert code == 3 and 'allowance' in said, said      # turns (and dollars) end a job; time does not (#114)
        assert json.loads((job / 'result.json').read_text(encoding='utf-8'))['status'] == 'not_finished'


def test_one_blender_stays_open_between_commands_until_the_job_ends():
    from bench import live
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        at.a_photo(d / 'ring.png')
        folder = d / 'job'
        play.main(['start', str(folder), '--photo', str(d / 'ring.png'), '--kind', 'ring', '--karat', '18k', '--diameter', '17.35'])
        (folder / 'bench' / 'build.py').write_text(at.BUILD % 17.35)
        (folder / 'bench' / 'sizes.yaml').write_text(at.SIZES)
        bench = live.Bench(folder / 'bench' / 'live', folder / 'bench_live')
        try:
            assert play.main([str(folder), 'bench_look']) == 0
            pid = bench.pid()
            assert bench.alive(), 'the next command finds it open'
            assert play.main([str(folder), 'bench_look', '{"view": "top"}']) == 0 and bench.pid() == pid
            (folder / 'bench' / 'lessons.yaml').write_text('[]')
            assert play.main([str(folder), 'stop', '{"reason": "unsafe", "needed": "a test"}']) == 0
            assert (folder / 'result.json').exists() and not bench.alive(), 'the job has ended, so has its Blender'
        finally:
            bench.close()


def test_a_readers_question_can_travel_to_another_machine():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        readers = play.Readers(d / 'readers')
        readers.wait_s = 0                                      # nobody answers here
        picture = {'type': 'image', 'source': {'media_type': 'image/png', 'data': 'iVBORw0KGgo='}}
        try:
            readers.say([{'content': [picture, {'type': 'text', 'text': 'which is it?'}]}], 'You are a jeweller.')
        except play.NoAnswer:
            pass
        ask = d / 'readers' / 'ask_001'
        assert play.main(['ask-pack', str(ask), str(d / 'out')]) == 0
        names = sorted(f.name for f in (d / 'out').iterdir())
        assert names == ['picture_00.png', 'prompt.md', 'schema.json'], names
        prompt = (d / 'out' / 'prompt.md').read_text()
        assert '[look at picture_00.png]' in prompt and str(d) not in prompt, prompt
        (d / 'out' / 'answer.txt').write_text('the first')
        assert play.main(['answer', str(ask), str(d / 'out' / 'answer.txt')]) == 0
        assert play.main(['ask-pack', str(ask), str(d / 'out')]) == 1, 'nothing is packed over another question'


if __name__ == '__main__':
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and callable(f)]
    for name, fn in tests:
        fn()
        print('ok', name, flush=True)
    print(f'{len(tests)} tests passed; sandbox {"on" if at.WALLS else "NOT INSTALLED"}')
