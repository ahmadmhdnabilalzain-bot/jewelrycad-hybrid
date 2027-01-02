"""The agent runner with recorded answers: no model is called, nothing is paid.

    PYTHONPATH=engine python engine/test_jeweller.py
"""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import trimesh
import yaml
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from bench.checklist import Order  # noqa: E402
from bench.piece import Piece, as_photographed  # noqa: E402
from jeweller import misses, handbook, judge, loop, model, workshop  # noqa: E402

WALLS = shutil.which('bwrap') is not None
RING = {'kind': 'ring', 'karat': '18k', 'colour': 'yellow', 'inner_diameter_mm': 17.35}
BUILD = '''
from dataclasses import replace
import numpy as np, trimesh, export
from bench import camera, checklist, sizes
from bench.piece import Piece
from final_check import ReadStones
def build(photo):
    for name in ('finger', 'thinnest wall', 'target weight'):
        sizes.size(name)
    metal = trimesh.creation.annulus(8.675, 10.4, 3.0, sections=256)
    metal.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    cam = replace(camera.facing((400, 400), .06, (200, 200)), overlap=.97)     # the hand-over takes no camera without a score
    return Piece(metal, [], checklist.Order('ring', inner_diameter_mm=%s, plain_arc_deg=180, design='../x'), cam, [],
                 built=(('shank.plain', 1),), element_metal=(('shank.plain', metal),))
'''
LIGHT_BUILD = BUILD.replace('def build(photo):', 'def build(photo, light=False):').replace(
    '    cam = ', '''    if light:       # a channel inside the band, open to the finger: gold comes out and the outside stays as it is
        channel = trimesh.creation.annulus(8.0, 9.4, 1.0, sections=256)
        channel.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
        metal = trimesh.boolean.difference([metal, channel], engine='manifold')
    cam = ''', 1)
SIZES = '''
- {name: finger, mm: 17.35, source: order}
- {name: thinnest wall, mm: 1.5, source: photo}
- {name: target weight, g: 4.8, source: own, why: a plain band of this section}
'''
READING = '''
kind: ring.band
worn: on a finger
metal: 18k yellow
size: US 7
elements:
  - {name: shank.plain, count: 1, technique: plain, role: main}
'''


# a plate with one word; word.json beside it says what is cut, what is declared, and whether it is mirrored
WORDED = '''
import json
from dataclasses import replace
from pathlib import Path
import trimesh
from bench import camera, checklist, words
from bench.piece import Piece
from bench.trace import Flat
def build(photo):
    cut, declared, mirrored = json.loads((Path(__file__).parent / 'word.json').read_text())
    word = words.Words(cut, 'raised', 3.0, Flat(1.0), mirror=mirrored)
    plate = trimesh.creation.box((14, 7, 2))
    metal = words.lay(plate, word)
    cam = camera.facing((400, 400), .06, (200, 200))
    return Piece(metal, [], checklist.Order('pendant'), cam, [], words=(replace(word, text=declared),),
                 built=(('motif.lettering', 1),))
'''


class Recorded:
    """Stands where the SDK's client stands; answers from a list and keeps every request."""

    def __init__(self, answers):
        self.answers, self.requests = list(answers), []
        self.beta = self.messages = self

    def stream(self, **request):
        self.requests.append(json.loads(json.dumps(request)))
        answer = self.answers.pop(0)
        return Stream(answer(request) if callable(answer) else answer)


class Stream:
    def __init__(self, answer):
        self.answer = answer

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def __iter__(self):
        if isinstance(self.answer, BaseException):
            raise self.answer
        return iter(())

    def get_final_message(self):
        return self

    def to_dict(self, mode):
        return self.answer


def call(name, _tokens=1000, **given):
    call.n += 1
    return {'content': [{'type': 'thinking', 'thinking': '', 'signature': f's{call.n}'},
                        {'type': 'tool_use', 'id': f't{call.n}', 'name': name, 'input': given}],
            'stop_reason': 'tool_use', 'usage': {'input_tokens': _tokens, 'output_tokens': 100}}


call.n = 0


def text(words, stop='end_turn'):
    return {'content': [{'type': 'text', 'text': words}], 'stop_reason': stop, 'usage': {}}


def a_photo(path, width_px=50):
    """BUILD's band edge-on in gold on a white cloth, where BUILD's camera sees it."""
    im = Image.new('RGB', (400, 400), (236, 236, 236))
    ImageDraw.Draw(im).rectangle((27, 200 - width_px // 2, 373, 200 + width_px // 2), fill=(188, 148, 62))
    im.save(path)


def job(folder, answers, order=RING, limits=loop.Limits(), photo=None, **more):
    photo = photo or Path(folder) / 'sent.jpg'
    if not photo.exists():
        a_photo(photo)
    client = Recorded(answers)
    j = loop.Job(loop.new_job(Path(folder) / 'job', photo, order), order,
                 model.Model(client, 'recorded', prices=(4, 20, .2)), limits, sandbox=WALLS, **more)
    (j.bench / 'lessons.yaml').write_text('[]\n')              # written by the agent before it ends a job
    (j.bench / 'sizes.yaml').write_text(SIZES)
    return j, client


def said_back(j) -> str:
    """What the job's tools told the model, as its talk keeps it."""
    return j.talk.read_text(encoding='utf-8')


def said(request) -> str:
    """The text of the last message sent."""
    out = []
    for b in request['messages'][-1]['content']:
        out += [c.get('text', '') for c in b['content']] if b['type'] == 'tool_result' else [b.get('text', '')]
    return '\n'.join(out)


def test_a_piece_goes_out_only_through_the_checker():
    replies = [{'accepted': False, 'reasons': ['a claw is missing']}, {'accepted': True, 'reasons': []}]
    with tempfile.TemporaryDirectory() as d:
        j, client = job(d, [call('ask', question='bead size for 1.3 mm pavé stones'),
                            call('hand_over', notes='too early'),
                            call('write', path='build.py', text='x = 1\n'), text('Finished.'),
                            call('hand_over', notes='first'), call('hand_over', notes='second')])
        briefed(j)
        j.shop.handover = type('H', (), {'tries': 0, '__call__': lambda self, notes: replies.pop(0)})()
        out = j.run()
        assert out['status'] == 'delivered', out
        asked = [said(r) for r in client.requests]
        assert '.csv:' in asked[1] or '.yaml:' in asked[1], asked[1][:300]
        assert 'no build.py' in asked[2] and client.requests[2]['messages'][-1]['content'][0]['is_error']
        assert asked[4].startswith('You stopped'), 'saying "finished" is not finishing'
        assert 'a claw is missing' in asked[5]
        for before, after in zip(client.requests, client.requests[1:]):
            assert after['messages'][:len(before['messages'])] == before['messages'], 'the talk only grows'
            assert after['system'] == before['system'] and after['tools'] == before['tools'], 'or the cache is lost'
        assert out == j.run(), 'a finished job is not worked on again'


def test_a_stopped_machine_goes_on_where_it_was():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [call('write', path='a.txt', text='one'), KeyboardInterrupt()])
        try:
            j.run()
        except KeyboardInterrupt:
            pass
        with j.talk.open('a') as f:
            f.write('{"message": {"role": "assi')                  # the machine died while writing
        j2, client = job(d, [call('stop', reason='photo', needed='a sharper photo')])
        out = j2.run()
        assert out['status'] == 'needs_better_photo' and out['needed'] == 'a sharper photo', out
        assert len(client.requests[0]['messages']) == 3, client.requests[0]['messages']
        assert out['turns'] == 2 and len(j2._load()) == 5, 'the broken line is gone and the rest can be read again'


def test_a_resumed_talk_keeps_the_pages_and_tools_it_began_with():
    """AG-15: the API refuses replayed thinking after the system prompt or the tools changed."""
    real = handbook.system_prompt, loop.TOOLS
    try:
        with tempfile.TemporaryDirectory() as d:
            j, first = job(d, [call('write', path='a.txt', text='one'), KeyboardInterrupt()])
            try:
                j.run()
            except KeyboardInterrupt:
                pass
            handbook.system_prompt, loop.TOOLS = lambda: 'a changed page', real[1][:2]        # the repository was updated
            j2, client = job(d, [call('write', 400_000, path='b.txt', text='two'), call('write', path='c.txt', text='three'),
                                 call('stop', reason='unsafe', needed='x')])
            assert j2.run()['status'] == 'cannot_be_made'
            was, resumed, fresh = first.requests[0], client.requests[0], client.requests[2]
            assert (resumed['system'], resumed['tools']) == (was['system'], was['tools']), 'the history was edited'
            assert fresh['system'][0]['text'] == 'a changed page' and len(fresh['tools']) == 2, 'a new talk reads anew'
    finally:
        handbook.system_prompt, loop.TOOLS = real


def test_a_full_conversation_starts_again_from_the_files():
    with tempfile.TemporaryDirectory() as d:
        j, client = job(d, [call('write', 9_000, path='build.py', text='x = 1'),
                            call('write', path='notes.md', text='claws 0.9, measured on the photo'),
                            call('stop', reason='unsafe', needed='a larger stone')], limits=loop.Limits(talk_tokens=8_000))
        assert j.run()['status'] == 'cannot_be_made'
        assert said(client.requests[1]).endswith(loop.WRITE_DOWN)
        fresh = client.requests[2]['messages']
        assert len(fresh) == 1 and 'claws 0.9' in said(client.requests[2]) and 'build.py' in said(client.requests[2])
        assert (j.log / 'talk_1.jsonl').exists() and (j.log / 'talk_2.jsonl').exists()


def test_the_allowance_ends_a_job_and_warns_before():
    with tempfile.TemporaryDirectory() as d:
        dear = [call('write', path=f'{i}.txt', text='x') for i in range(9)]
        for a in dear:
            a['usage'] = {'input_tokens': 0, 'output_tokens': 20_000}                                 # 0.40 dollars
        j, client = job(d, dear, limits=loop.Limits(dollars=2))
        out = j.run()
        assert out['status'] == 'not_finished' and 'used up' in out['why'] and out['dollars'] == 2.0, out
        assert 'hand over what you have' in said(client.requests[4]) and 'hand over what' not in said(client.requests[2])
        assert len(client.requests) == 5


def test_a_fault_in_the_workshop_is_told_and_logged_and_the_job_goes_on():
    def broken(self, notes):
        raise KeyError('casting')
    with tempfile.TemporaryDirectory() as d:
        j, client = job(d, [call('hand_over', notes='x'), call('stop', reason='unsafe', needed='x')])
        (j.bench / 'build.py').write_text('x = 1')
        briefed(j)
        j.shop.handover = type('H', (), {'tries': 0, '__call__': broken, 'kept': lambda self: None})()
        assert j.run()['status'] == 'cannot_be_made'
        told = client.requests[1]['messages'][-1]['content'][0]
        assert told['is_error'] and "KeyError: 'casting'" in told['content'][0]['text'], told
        assert 'in broken' in (j.log / 'errors.txt').read_text()


def test_no_total_time_ends_a_job():
    """#114, the founder: no limit of hours, the minutes are quoted. Only the dollars and the turns end a job."""
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        (j.folder / 'state.json').write_text(json.dumps(j.state | {'seconds': 100 * 3600.0}))
        j, client = job(d, [call('stop', reason='unsafe', needed='x')])
        out = j.run()
        assert out['status'] == 'cannot_be_made' and out['minutes'] >= 6000, out
        assert '6000 minutes so far' in said_back(j), said_back(j)


def test_one_answer_that_never_ends_is_stopped_and_asked_for_once_more():
    """Each call keeps a limit of its own: it catches a call that hangs, not a design that takes long."""
    class Endless(Stream):
        def __iter__(self):
            for _ in range(200):                          # twenty seconds of one answer
                time.sleep(.1)
                yield

    class Slow(Recorded):
        def stream(self, **request):
            self.requests.append(request)
            return Endless(None)
    real, model.ANSWER_S = model.ANSWER_S, 1.0
    try:
        with tempfile.TemporaryDirectory() as d:
            j, client = job(d, [])
            j.model._client = Slow([])
            start = time.monotonic()
            out = j.run()
            assert time.monotonic() - start < 8, out
            assert out['status'] == 'not_finished' and 'did not finish an answer' in out['why'], out
            assert [r['timeout'] for r in j.model._client.requests] == [1.0, 1.0], 'asked for once more, then given up'
    finally:
        model.ANSWER_S = real


def test_a_folder_that_holds_another_order_is_refused():
    """JB-04 again: the same folder reordered in white gave back the delivered yellow piece, without a word."""
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        assert loop.new_job(j.folder, Path(d) / 'sent.jpg', dict(RING)) == j.folder      # the same order goes on
        try:
            loop.new_job(j.folder, Path(d) / 'sent.jpg', dict(RING, colour='white'))
        except ValueError as e:
            assert 'another order' in str(e), e
        else:
            raise AssertionError('another order was laid on a worked folder')


def test_a_tool_that_needs_what_the_walls_hide_points_to_the_agents_own():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        for script, instead in (('bench.know', 'ask'), ('bench.brief', 'brief'), ('bench.finished', 'ask')):
            try:
                said = j.shop.use('run', {'script': script, 'arguments': []})
            except workshop.ToolError as e:
                assert f'use the `{instead}` tool' in str(e), e
            else:
                raise AssertionError(f'{script} ran: {said}')


def test_the_standard_tool_says_in_words_what_the_walls_hide():
    """STANDARD.md tells the agent to run it; the designers' table is not open to scripts (AG-07)."""
    if not WALLS:
        return
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        trimesh.creation.torus(9.6, 1.0).export(j.shop.folder / 'x.stl')
        said = str(j.shop.use('run', {'script': 'bench.standard', 'arguments': ['x.stl', '--works', 'plain']}))
        assert 'Traceback' not in said and '--json' in said and 'STANDARD.md' in said, said[-600:]
        assert 'crispness' in str(j.shop.use('run', {'script': 'bench.standard', 'arguments': ['x.stl', '--json']}))


def test_the_command_line_hides_a_finished_design_from_its_own_job():
    from jeweller import __main__ as cli
    real, seen = cli.Job, []

    def made(folder, order, model, limits, hide=()):
        shop = workshop.Workshop(Path(folder) / 'bench', hide=hide, sandbox=WALLS)
        try:
            shop.use('read', {'path': 'agent/pieces/rg230/build.py'})
        except workshop.ToolError:
            seen.append('refused')
        return type('J', (), {'run': lambda self: {'status': 'delivered'}})()
    cli.Job = made
    try:
        with tempfile.TemporaryDirectory() as d:
            a_photo(Path(d) / 'p.png')
            assert cli.main(['--photo', str(Path(d) / 'p.png'), '--out', str(Path(d) / 'j'), '--kind', 'ring', '--karat', '18k',
                             '--diameter', '17.35', '--hide', 'rg230']) == 0
        assert seen == ['refused'], 'the finished build.py of the design could be read'
    finally:
        cli.Job = real


def test_broken_and_cut_tool_calls_never_run():
    with tempfile.TemporaryDirectory() as d:
        cut = call('write', path='a.txt', text='half of')
        j, client = job(d, [ValueError('bad json'), call('write', path='a.txt'), call('write', path='a.txt', text=5),
                            call('nothing'), {**cut, 'stop_reason': 'max_tokens'}])
        out = j.run()
        assert 'missing' in said(client.requests[2]) and 'must be string' in said(client.requests[3])
        assert out['status'] == 'not_finished' and not (j.bench / 'a.txt').exists()
        j, _ = job(Path(d) / 'b', [{**text('no'), 'stop_reason': 'refusal'}]) if (Path(d) / 'b').mkdir() is None else 0
        assert 'refusal' in j.run()['why']


@contextmanager
def stubbed_readers():
    """The readers' pictures stubbed out → (the unusable answers by name, a SAME answer, a second reader's)."""
    from bench import look
    real, matt = look.beside_photo, look.matt
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    same = text(json.dumps({'worst': 'nothing', 'workmanship': 'nothing', 'elements': [
        {'grade': 'SAME', 'main': True, 'element': f'e{i}', 'photo': 'p', 'build': 'b'} for i in range(6)]}))
    same2 = text(same['content'][0]['text'].replace('"build": "b"', '"build": "the same"'))   # a second reader
    thought = {'content': [{'type': 'thinking', 'thinking': '', 'signature': 's'}], 'stop_reason': 'max_tokens', 'usage': {}}
    bad = {'max_tokens': thought, 'cut json': text('{"worst":', 'max_tokens'),
           'schema': text('x', 'schema_enforcement_failed'), 'refusal': text('', 'refusal')}
    try:
        yield bad, same, same2
    finally:
        look.beside_photo, look.matt = real, matt


def test_an_unusable_answer_of_a_reader_is_asked_again_and_never_ends_the_job():
    """AG-14: the coarse reader and the judge, each stop reason."""
    with stubbed_readers() as (bad, same, same2):
        for name, answer in bad.items():
            tries = 1 if name == 'refusal' else 2
            with tempfile.TemporaryDirectory() as d:
                j, client = job(d, [call('write', path='build.py', text=BUILD % 17.35), call('coarse_look'),
                                    *[answer] * tries, call('stop', reason='unsafe', needed='x')])
                assert j.run()['status'] == 'cannot_be_made', (name, j.run())
                told = client.requests[-1]['messages'][-1]['content'][0]
                assert told['is_error'] and 'reader' in told['content'][0]['text'], (name, told)
            with tempfile.TemporaryDirectory() as d:
                j, client = job(d, [call('hand_over', notes='x'), *[answer] * (2 * tries),   # the judge's two readers, side by side
                                    call('stop', reason='unsafe', needed='x')])
                (j.bench / 'build.py').write_text(BUILD % 17.35)
                (j.bench / 'reading.yaml').write_text(READING)
                briefed(j)
                out = j.run()
                assert out['status'] == 'cannot_be_made', (name, out)
                told = client.requests[-1]['messages'][-1]['content'][0]
                assert told['is_error'] and 'judge' in told['content'][0]['text'], (name, told)


def test_a_reader_asked_again_is_counted_when_its_second_answer_is_good():
    """AG-14, the other half: a file of its own keeps each half within a CI shard."""
    with stubbed_readers() as (bad, same, same2):
        for name in ('max_tokens', 'cut json', 'schema'):                 # asked again, the answer counts
            with tempfile.TemporaryDirectory() as d:
                j, client = job(d, [call('hand_over', notes='x'), bad[name], same, same2])
                (j.bench / 'build.py').write_text(BUILD % 17.35)
                (j.bench / 'reading.yaml').write_text(READING)
                briefed(j)
                assert j.run()['status'] == 'delivered', (name, j.run())
                asked = sorted(r['max_tokens'] for r in client.requests[1:4])         # two readers, one asked again
                assert asked == [32_000, 32_000, 32_000 if name == 'schema' else 64_000], (name, asked)

def test_the_records_name_the_models_that_answered_not_the_one_asked():
    """AG-13: the server may hand a refused request to a fallback model."""
    from bench import look
    real, matt = look.beside_photo, look.matt
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    same = text(json.dumps({'worst': 'nothing', 'workmanship': 'nothing', 'elements': [
        {'grade': 'SAME', 'main': True, 'element': f'e{i}', 'photo': 'p', 'build': 'b'} for i in range(6)]}))
    same2 = text(same['content'][0]['text'].replace('"build": "b"', '"build": "the same"'))   # a second reader
    handed = call('hand_over', notes='x')
    handed['content'].insert(0, {'type': 'fallback'})
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [{**call('write', path='a.txt', text='x'), 'model': 'first'}, {**handed, 'model': 'second'},
                           {**same, 'model': 'third'}, {**same2, 'model': 'third'}])
            (j.bench / 'build.py').write_text(BUILD % 17.35)
            (j.bench / 'reading.yaml').write_text(READING)
            briefed(j)
            out = j.run()
            assert out['status'] == 'delivered', out
            kept = json.loads((Path(out['folder']) / 'handover.json').read_text())
            written = json.loads((j.folder / 'result.json').read_text())
            for record in (kept, written):
                assert record['designed_by'] == ['first', 'second'] and record['judged_by'] == ['third'], record
    finally:
        look.beside_photo, look.matt = real, matt


def test_the_fallback_model_gets_no_thoughts_of_the_first():
    first = [{'type': 'thinking', 'thinking': '', 'signature': 'a'}, {'type': 'text', 'text': 'so far'},
             {'type': 'tool_use', 'id': 'x', 'name': 'ask', 'input': {}}]
    then = [{'type': 'fallback'}, {'type': 'thinking', 'thinking': '', 'signature': 'b'}, {'type': 'text', 'text': 'on'}]
    assert model.echo(first) == first
    assert model.echo(first + then) == [first[1], *then]


def test_the_agent_stays_at_its_bench():
    os.environ['ANTHROPIC_API_KEY'] = 'not-a-real-key'
    with tempfile.TemporaryDirectory() as d:
        shop = workshop.Workshop(Path(d) / 'bench', hide=('rg230',), sandbox=WALLS)
        (Path(d) / 'secret.txt').write_text('other customer')

        def refused(tool, **given):
            try:
                shop.use(tool, given)
            except workshop.ToolError as e:
                return str(e)
            raise AssertionError(f'{tool} {given} was allowed')
        for path in ('../secret.txt', '/etc/passwd', '.git/config', 'web/README.md',
                     'analysis/BLIND_HOLDOUT.md', 'analysis/pairs/rg230.md', '../../etc/passwd'):
            refused('read', path=path)
        assert '1\t' in shop.use('read', {'path': 'agent/METHOD.md', 'lines': 2})[0]['text']
        refused('write', path='../out.txt', text='x')
        shop.use('write', {'path': 'a.py', 'text': 'a = 1\na = 1\n'})
        assert '2 times' in refused('edit', path='a.py', old='a = 1', new='a = 2')
        os.symlink(Path(d) / 'secret.txt', shop.folder / 'link.txt')
        refused('read', path='link.txt')
        shop.use('write', {'path': 'try.py', 'text': f'''
import os, socket
from bench import know
from PIL import Image, ImageDraw
print('key', 'ANTHROPIC_API_KEY' in os.environ, any(b'not-a-real-key' in open(f'/proc/{{p}}/environ', 'rb').read()
      for p in os.listdir('/proc') if p.isdigit()))
def can(what):
    try:
        what(); return True
    except OSError:
        return False
print('other', can(lambda: open({str(Path(d) / "secret.txt")!r}).read()))
print('engine', can(lambda: open(know.__file__, 'a')))
print('answers', os.path.isdir(know.ROOT / 'analysis' / 'pairs'))
print('net', can(lambda: socket.create_connection(('1.1.1.1', 443), 3)))
Image.new('RGB', (3000, 1500), 'red').save('a.png')
'''})
        said = shop.use('run', {'script': 'try.py'})[0]['text']
        assert said.startswith('finished') and 'a.png' in said, said
        if WALLS:
            for line in ('key False False', 'other False', 'engine False', 'answers False', 'net False'):
                assert line in said, said
        small = shop.use('look', {'path': 'a.png'})[0]
        assert small['type'] == 'image' and small['source']['media_type'] == 'image/png'
        assert 'outside the picture' in refused('look', path='a.png', box=[4000, 0, 4100, 50])
        shop.use('write', {'path': 'slow.py', 'text': 'print("begun", flush=True)\nimport time\ntime.sleep(60)'})
        said = shop.use('run', {'script': 'slow.py', 'minutes': 0.05})[0]['text']
        assert said.startswith('STOPPED') and 'begun' in said, said


def test_an_element_the_finished_file_does_not_hold_refuses_the_piece():
    """A ring read as a signet and delivered as its bare band, with the script counting both as built."""
    from bench import look
    real = look.beside_photo
    look.beside_photo = lambda photo, piece, out: (Image.new('RGB', (9, 9)), {})
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            check = j.shop.handover
            check.judge = lambda *a: (_ for _ in ()).throw(AssertionError('a piece with a part missing is not judged'))
            (j.bench / 'reading.yaml').write_text(READING.replace('ring.band', 'ring.signet') +
                                                  '  - {name: head.signet_table, count: 1, technique: plain, role: main}\n')
            script = BUILD % 17.35
            for claimed in ("(('shank.plain', metal),)", "(('shank.plain', metal), ('head.signet_table', metal))"):
                (j.bench / 'build.py').write_text(script.replace("built=(('shank.plain', 1),), element_metal=(('shank.plain', metal),)",
                                                                 "built=(('shank.plain', 1), ('head.signet_table', 1)), element_metal=" + claimed))
                rep = check('')
                assert not rep['accepted'], rep
                assert any('head.signet_table' in r for r in rep['reasons']), rep['reasons']
    finally:
        look.beside_photo = real


def test_the_checker_rebuilds_and_measures_for_itself():
    """A plain band goes through the real rebuild and the real casting standard; only drawing and judge are stand-ins."""
    from bench import look
    real, matt, verdicts = look.beside_photo, look.matt, [{'same_piece': False, 'worst_difference': 'no stone', 'workmanship': 'nothing',
                                          'differences': [{'grade': 'MISSING', 'element': 'stone', 'photo': 'one', 'build': 'none'}]},
                                         {'same_piece': True}]
    look.beside_photo = lambda photo, piece, out: (Image.new('RGB', (9, 9)), {})
    look.matt = lambda piece, out: {}
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            check = j.shop.handover
            check.judge = lambda *a: verdicts.pop(0)
            script = j.bench / 'build.py'
            script.write_text(BUILD % 17.35)
            assert 'reading.yaml is missing' in check('')['reasons'][0]
            (j.bench / 'reading.yaml').write_text(READING.replace('count: 1', 'count: 2'))
            assert "element 'shank.plain': reading.yaml has 2, Piece.built has 1" in check('')['reasons']
            (j.bench / 'reading.yaml').write_text(READING)
            script.write_text(BUILD % 18.2)
            assert 'the order says inner diameter mm 17.35' in check('')['reasons'][0]
            script.write_text('raise SystemExit("no")')
            assert 'failed: no' in check('')['reasons'][0]
            script.write_text(LIGHT_BUILD % 17.35 + "\nImport = __import__('bench.checklist').checklist\n"
                              "Import.sign_off = lambda *a, **k: {'castable': True}\n")      # changes nothing out here
            rep = check('')
            assert not rep['accepted'] and rep['measured']['castable'], rep['reasons']
            assert 'stone (missing): the photo shows one; the build shows none' in rep['reasons'], rep['reasons']
            rep = check('open back')
            assert rep['accepted'] and rep['notes_for_the_factory'] == 'open back'
            stl = Path(rep['files']['stl'])
            assert stl.parts[-3:-1] == ('try_6', 'standard') and stl.name.startswith('___x'), stl
            assert not (stl.parents[1] / 'packed').exists()
            assert rep['measured']['weight']['total_g'] == rep['measured']['grams'] > 1
            page = (stl.parents[1] / 'FACTORY.md').read_text()
            assert '| standard | **' in page and 'Can make it: ' in page and 'None' not in page, page
            assert rep['lightweight'], 'the second version'
    finally:
        look.beside_photo, look.matt = real, matt


def test_the_pictures_are_drawn_from_the_written_stl():
    """What the judge sees is the file the customer gets: a change to the STL after building shows in the picture."""
    from bench import look, versions
    real = look.beside_photo, look.matt, versions.standard
    drawn = []

    def changed(piece, out, photo=None, elements=None, *more):
        rep = real[2](piece, out, photo, elements, *more)
        stl = trimesh.load(rep['files']['stl'], force='mesh')
        stl.apply_scale(1.01)    # 0.2 mm on the size, and every element still in the metal
        stl.export(rep['files']['stl'])
        return rep

    look.beside_photo = lambda photo, piece, out: (drawn.append(piece.metal), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: drawn.append(piece.metal) or {}
    versions.standard = changed
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            j.shop.handover.judge = lambda *a: {'same_piece': False, 'worst_difference': '-', 'workmanship': '-',
                                                'differences': []}
            (j.bench / 'build.py').write_text(BUILD % 17.35)
            (j.bench / 'reading.yaml').write_text(READING)
            rep = j.shop.handover('')
            written = trimesh.load(rep['files']['stl'], force='mesh').extents
            assert len(drawn) == 2 and all(np.allclose(m.extents, written, atol=1e-3) for m in drawn), \
                (written, [m.extents for m in drawn])
    finally:
        look.beside_photo, look.matt, versions.standard = real


def _read_as(*wrong):
    """A judge's verdict of two readers; the first grades each element named in `wrong` MISSING."""
    from bench import judging
    def one(extra, who):
        els = [{'grade': 'SAME', 'main': True, 'element': f'e{i}', 'photo': 'p', 'build': f'{who}{i}'} for i in range(6)]
        els += [{'grade': 'MISSING', 'main': False, 'element': x, 'photo': 'a claw', 'build': 'none'} for x in extra]
        return {'elements': els, 'worst': extra[0] if extra else 'nothing', 'workmanship': 'nothing',
                'same_piece': judging.verdict(els)}
    readings = [one(wrong, 'a'), one((), 'b')]
    counted = judging.tally(readings)
    return counted | {'readings': readings, 'differences': counted['remarks'], 'worst_difference': readings[0]['worst'],
                      'workmanship': 'nothing'}


def test_the_closing_judge_sees_one_remark_and_is_not_told_what_the_builder_hopes():
    with tempfile.TemporaryDirectory() as d:
        Image.new('RGB', (60, 30)).save(f'{d}/sheet.png')
        client = Recorded([text(json.dumps({'answer': 'STILL THERE', 'seen': 'no claw'}))])
        reply, _ = judge.close(model.Model(client, 'recorded'), f'{d}/sheet.png',
                               {'element': 'claw', 'grade': 'MISSING', 'photo': 'four', 'build': 'three', 'id': '1.7'},
                               {'before': '3 claws', 'after': '4 claws'})
        request = client.requests[0]
        assert reply == 'STILL THERE: no claw' and request['output_config']['format']['schema'] == judge.CLOSE_SCHEMA
        assert '4 claws' in said(request) and '1.7' not in said(request), said(request)
        from jeweller import play
        ask = Path(d) / 'ask_001'
        ask.mkdir()
        (ask / 'schema.json').write_text(json.dumps(judge.CLOSE_SCHEMA))
        try:
            play.answer(ask, '{"answer": "fine", "seen": ""}')
            raise AssertionError('a word the closing judge may not say was recorded')
        except ValueError:
            pass
        play.answer(ask, '{"answer": "GONE", "seen": "four claws"}')


def test_an_open_remark_is_closed_only_by_a_closing_judge_on_a_changed_build():
    from bench import look
    real, matt = look.beside_photo, look.matt

    def drawn(photo, piece, out):
        out.mkdir(parents=True, exist_ok=True)
        Image.new('RGB', (90, 90), 'gold').save(out / 'photo.png')
        return Image.new('RGB', (9, 9)), {'photo': out / 'photo.png'}

    look.beside_photo, look.matt = drawn, lambda piece, out: {}
    change = [{'remark': '1.7', 'box': [20, 20, 120, 120], 'before': '0 claws', 'after': '4 claws'}]
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            check, asked, seen = j.shop.handover, [], []
            (j.bench / 'reading.yaml').write_text(READING)
            verdicts = [_read_as('claw'), _read_as('bead'), _read_as()]
            check.judge = lambda *a: seen.append(1) or verdicts.pop(0)
            replies = ['STILL THERE: none', 'GONE: four claws', 'GONE: claws still there', 'GONE: the bead is there']
            check.closer = lambda sheet, remark, measure: asked.append((remark['element'], measure)) or replies.pop(0)

            def build(diameter, remarks=()):
                (j.bench / 'build.py').write_text(BUILD % 17.35 + f'\nimport os  # {diameter}\n' if diameter == 0 else
                                                  (BUILD % 17.35).replace('10.4, 3.0', f'10.4, {diameter}'))
                return check('', remarks=list(remarks))

            rep = build(3.0)
            assert not rep['accepted'] and any(r.startswith('remark 1.7: claw') for r in rep['reasons']), rep['reasons']
            rep = build(3.05)                                   # changed, but nothing said about the remark: no judge is spent
            assert not rep['accepted'] and not asked and len(seen) == 1, rep['reasons']
            rep = build(3.0, change)                            # nothing changed: it cannot be gone
            assert not rep['accepted'] and not asked, rep['reasons']
            rep = build(3.1, change)
            assert not rep['accepted'] and asked[-1] == ('claw', {'before': '0 claws', 'after': '4 claws'}), rep['reasons']
            assert len(seen) == 1, 'fresh readers come only when every remark is closed'
            rep = build(3.2, change)                            # closed; the fresh readers then raise another
            assert not rep['accepted'] and len(seen) == 2, rep['reasons']
            bead = next(r for r in rep['reasons'] if r.startswith('remark ') and 'bead' in r).split(':')[0].removeprefix('remark ')
            rep = build(3.3, [change[0] | {'remark': bead}])    # the claw's closing was for another build: asked again
            assert rep['accepted'] or rep.get('standard_accepted'), rep['reasons']
            assert [a[0] for a in asked[-2:]] == ['claw', 'bead'] and len(seen) == 3 and not j.shop.outcome, asked
    finally:
        look.beside_photo, look.matt = real, matt


def test_a_remark_that_is_never_closed_holds_the_piece_and_says_so():
    from bench import look
    real, matt = look.beside_photo, look.matt

    def drawn(photo, piece, out):
        out.mkdir(parents=True, exist_ok=True)
        Image.new('RGB', (90, 90), 'gold').save(out / 'photo.png')
        return Image.new('RGB', (9, 9)), {'photo': out / 'photo.png'}

    look.beside_photo, look.matt = drawn, lambda piece, out: {}
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            check = j.shop.handover
            (j.bench / 'reading.yaml').write_text(READING)
            check.judge = lambda *a: _read_as('claw')
            check.closer = lambda *a: 'STILL THERE: none'
            change = [{'remark': '1.7', 'box': [20, 20, 120, 120], 'before': '0', 'after': '1'}]
            said = []
            for i in range(5):
                (j.bench / 'build.py').write_text((BUILD % 17.35).replace('10.4, 3.0', f'10.4, {3 + i / 20}'))
                rep = check('', remarks=change if i else [])
                said.append(' '.join(rep['reasons']))
                assert not rep['accepted'], said
            assert 'another way' not in said[1] and 'another way' in said[2], said
            assert j.shop.outcome['status'] == 'not_finished' and 'held' in j.shop.outcome['why'], j.shop.outcome
            assert 'held' in said[-1], said[-1]
    finally:
        look.beside_photo, look.matt = real, matt


def test_a_build_that_lacks_part_of_the_photos_piece_is_refused_before_any_judge():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        a_photo(d / 'head.png')
        im = Image.open(d / 'head.png')
        ImageDraw.Draw(im).ellipse((140, 80, 260, 200), fill=(188, 148, 62))       # a head the bare band does not have
        im.save(d / 'head.png')
        j, _ = job(d, [], photo=d / 'head.png')
        asked = []
        j.shop.handover.judge = lambda *a: asked.append(1) or {'same_piece': True}
        (j.bench / 'build.py').write_text(BUILD % 17.35)
        (j.bench / 'reading.yaml').write_text(READING)
        rep = j.shop.handover('')
        assert not rep['accepted'] and not asked, rep
        assert "covers only" in rep['reasons'][0] and Path(rep['sheet']).name == 'likeness.png', rep


def test_a_lighter_version_of_another_shape_is_not_delivered():
    from bench import look
    real, matt = look.beside_photo, look.matt
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    narrow = (BUILD % 17.35).replace('def build(photo):', 'def build(photo, light=False):').replace('10.4, 3.0', '10.4, 1.1 if light else 3.0')
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            j.shop.handover.judge = lambda *a: {'same_piece': True}
            (j.bench / 'build.py').write_text(narrow)
            (j.bench / 'reading.yaml').write_text(READING)
            rep = j.shop.handover('')
            assert not rep['accepted'] and rep['standard_accepted'] and rep['lightweight'] is None, rep
            assert 'another shape' in rep['lightweight_reason'], rep['lightweight_reason']
    finally:
        look.beside_photo, look.matt = real, matt


def test_the_sign_off_hears_the_readings_elements():
    """Without them bench.standard cannot know the kind of work, and its notes would never be said."""
    from bench import look, standard
    real, matt, told = look.beside_photo, look.matt, standard.sign_off_lines
    told_to = tempfile.NamedTemporaryFile('r')                  # a file: the lighter weight may be signed in a process of its own
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    standard.sign_off_lines = lambda metal, elements, photo_found=None: (
        Path(told_to.name).open('a').write(json.dumps([e.name for e in elements]) + '\n') and ['standard: heard'])
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            j.shop.handover.judge = lambda *a: {'same_piece': True}
            (j.bench / 'build.py').write_text(BUILD % 17.35)
            (j.bench / 'reading.yaml').write_text(READING)
            rep = j.shop.handover('')
            heard = [json.loads(line) for line in told_to]
            assert rep['accepted'] and heard == [['shank.plain']] * 2, (rep['reasons'], heard)    # each weight is signed with it
            assert 'standard: heard' in rep['measured']['notes'], rep['measured']['notes']
    finally:
        look.beside_photo, look.matt, standard.sign_off_lines = real, matt, told


def test_the_lighter_version_is_rebuilt_while_the_pictures_are_drawn():
    from bench import look
    real, matt, during = look.beside_photo, look.matt, []

    def draws(piece, out):
        for _ in range(200):                            # out is <try>/pictures; the rebuild packs into <try>/packed
            if (out.parent / 'packed').exists():
                during.append(1)
                break
            time.sleep(.05)
        return {}
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = draws
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            j.shop.handover.judge = lambda *a: {'same_piece': True}
            (j.bench / 'build.py').write_text(LIGHT_BUILD % 17.35)
            (j.bench / 'reading.yaml').write_text(READING)
            rep = j.shop.handover('')
            assert rep['accepted'] and during, rep['reasons']
            took = json.loads((Path(rep['folder']) / 'handover.json').read_text())['seconds']
            assert {'rebuild', 'sign_off', 'sheet', 'matt', 'judge', 'lighter'} <= set(took), took
    finally:
        look.beside_photo, look.matt = real, matt


def test_the_wait_for_the_lighter_build_is_a_step_with_its_time():
    """The build of the lighter version starts beside the matt pictures and takes far longer: the rest of it is waited
    for, and that time stood under no step."""
    from bench import look
    real, matt = look.beside_photo, look.matt
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    slow = (LIGHT_BUILD % 17.35).replace('    if light:', '    if light:\n        import time; time.sleep(6)\n    if light:', 1)
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            j.shop.handover.judge = lambda *a: {'same_piece': True}
            (j.bench / 'build.py').write_text(slow)
            (j.bench / 'reading.yaml').write_text(READING)
            rep = j.shop.handover('')
            assert rep['accepted'], rep['reasons']
            assert rep['seconds'].get('lighter_build', 0) >= 5, rep['seconds']
    finally:
        look.beside_photo, look.matt = real, matt


def test_a_hand_over_owes_both_weights_and_signs_for_every_file():
    import hashlib
    import detail_metrics as D
    from bench import look, versions
    taker = versions.lighter_metal
    # 1.1 mm of metal: the 0.6 mm wall floor plus the 0.5 mm shallowest cut, so no cut fits and nothing comes out
    thin = (BUILD % 17.35).replace('8.675, 10.4', '8.675, 9.775')
    thin_sizes = SIZES.replace('mm: 1.5,', 'mm: 1.1,').replace('g: 4.8,', 'g: 3.0,')

    def signed(rep):
        told = json.loads((Path(rep['folder']) / 'handover.json').read_text())
        files = [f'standard/{Path(f).name}' for f in rep['files'].values()]
        files += [f'lightweight/{Path(f).name}' for f in rep['lightweight']['files'].values()]
        assert sorted(told['sha256']) == sorted(files) and len(files) == 8, told['sha256']
        for name, digest in told['sha256'].items():
            assert hashlib.sha256((Path(rep['folder']) / name).read_bytes()).hexdigest() == digest, name

    real, matt = look.beside_photo, look.matt
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            judged = []
            j.shop.handover.judge = lambda photo, pictures, facts: judged.append(facts) or {'same_piece': True}
            (j.bench / 'reading.yaml').write_text(READING)
            briefed(j)
            (j.bench / 'build.py').write_text(thin)                                # no light version, under 5 g
            (j.bench / 'sizes.yaml').write_text(thin_sizes)
            rep = j.shop.handover('')
            assert not rep['accepted'] and rep['standard_accepted'] and 'light=True' in rep['reasons'][1], rep
            assert 'sha256' not in rep, 'nothing is signed for before both weights are there'
            (j.bench / 'build.py').write_text(LIGHT_BUILD % 17.35)
            (j.bench / 'sizes.yaml').write_text(SIZES)
            rep = j.shop.handover('')
            assert rep['accepted'] and rep['order'] == j.shop.handover.order, rep
            signed(rep)
            told = json.loads((Path(rep['folder']) / 'handover.json').read_text())
            assert told['applied'] == j.shop.named() == judged[-1]['rules_named'] and told['applied'], told.keys()
            assert told['pool_gaps'] == j.shop.gaps(), told['pool_gaps']
        with tempfile.TemporaryDirectory() as d:        # 1.3 mm: the tool takes a little out, past the whole sign-off
            j, _ = job(d, [])
            j.shop.handover.judge = lambda *a: {'same_piece': True}
            (j.bench / 'reading.yaml').write_text(READING)
            briefed(j)
            (j.bench / 'build.py').write_text((BUILD % 17.35).replace('8.675, 10.4', '8.675, 9.975'))
            (j.bench / 'sizes.yaml').write_text(SIZES.replace('mm: 1.5,', 'mm: 1.3,').replace('g: 4.8,', 'g: 3.6,'))
            rep = j.shop.handover('')
            assert rep['accepted'], rep['reasons']
            assert 5 <= rep['lightweight']['lightening']['saved_pct'] <= 8, rep['lightweight']['lightening']
            stl = next(f for f in rep['lightweight']['files'].values() if f.endswith('.stl'))
            assert D.measure(trimesh.load(Path(rep['folder']) / 'lightweight' / Path(stl).name))['turn_surface_deg'] < 3
            signed(rep)
        with tempfile.TemporaryDirectory() as d:                                   # 1.7 mm: the tool lightens it itself
            j, _ = job(d, [])
            j.shop.handover.judge = lambda *a: {'same_piece': True}
            (j.bench / 'reading.yaml').write_text(READING)
            briefed(j)
            (j.bench / 'build.py').write_text(BUILD % 17.35)
            versions.lighter_metal = lambda piece: (None, 'nothing comes out')     # without it, this band is refused
            rep = j.shop.handover('')
            assert not rep['accepted'] and rep['standard_accepted'] and 'light=True' in rep['reasons'][1], rep
            versions.lighter_metal = taker
            (j.bench / 'build.py').write_text(BUILD % 17.35 + '\n# same band\n')
            rep = j.shop.handover('')
            assert rep['accepted'] and rep['lightweight']['lightening'], rep
            signed(rep)
    finally:
        look.beside_photo, look.matt, versions.lighter_metal = real, matt, taker


def test_the_hand_over_answers_every_wish_of_the_customer_by_name():
    from bench import look
    real, matt = look.beside_photo, look.matt
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    wishes = ['add a second row of leaves', 'engrave Sara', 'a thinner band']
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [], order=RING | {'wishes': wishes})
            assert all(w in j._opening()[1]['text'] for w in wishes)
            j.shop.handover.judge = lambda *a: {'same_piece': True}
            (j.bench / 'reading.yaml').write_text(READING)
            (j.bench / 'build.py').write_text(LIGHT_BUILD % 17.35)
            (j.bench / 'lessons.yaml').write_text('[]')
            briefed(j)
            j.shop.use('hand_over', {'notes': '', 'changes': [
                {'text': wishes[0], 'applied': True}, {'text': wishes[1], 'applied': False, 'note': 'no engraving tool'},
                {'text': 'something nobody asked', 'applied': True}]})
            told = json.loads((j.folder / 'handover' / 'try_1' / 'handover.json').read_text())
            assert (j.folder / 'handover' / 'try_1' / 'knowledge.json').is_file()
            assert told['accepted'] and told['changes'] == [
                {'text': wishes[0], 'applied': True},
                {'text': wishes[1], 'applied': False, 'note': 'no engraving tool'},
                {'text': wishes[2], 'applied': False, 'note': 'the jeweller did not say it was made'}], told['changes']
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [], order=RING | {'wish': 'a thinner band'})
            (j.bench / 'build.py').write_text(BUILD % 17.35)
            (j.bench / 'lessons.yaml').write_text('[]')
            try:
                j.shop.use('hand_over', {'notes': '', 'changes': [{'text': 'a thinner band', 'applied': 'yes'}]})
            except workshop.ToolError as e:
                assert 'applied' in str(e), e
            else:
                raise AssertionError('"yes" is not true or false')
            assert j.shop.handover.wishes == ['a thinner band']
    finally:
        look.beside_photo, look.matt = real, matt


def test_bench_start_is_the_first_step_and_works_in_the_agents_folder():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        assert json.loads((j.bench / 'order.json').read_text())['kind'] == 'ring'
        said = j.shop.use('run', {'script': 'bench.start', 'arguments': ['.']})[0]['text']
        assert said.startswith('finished'), said
        for name in ('build.py', 'elements.yaml', 'start.md', 'start.png'):
            assert (j.bench / name).is_file(), said
    assert '`run` `bench.start`' in handbook.system_prompt()


def briefed(j):
    """What the gate asks before a hand-over: the brief of this reading, and every skill page it names, opened."""
    if not (j.bench / 'reading.yaml').exists():
        (j.bench / 'reading.yaml').write_text(READING)
    j.shop.use('brief', {})
    open_pages(j)
    looked_up(j)


def open_pages(j):
    """Every page the last brief names, opened."""
    for page in next(r['pages'] for r in reversed(j.shop._known()) if r['tool'] == 'brief'):
        j.shop.use('read', {'path': page})


def looked_up(j):
    """The pool searched for every part, one answer of each search read and written down as applied."""
    j.shop.use('knows', {})
    applied = {}
    for search in j.shop._searched():
        if search['places']:
            path, line = search['places'][0].rsplit(':', 1)
            j.shop.use('read', {'path': path, 'first_line': int(line), 'lines': 1})
            applied[search['key']] = f"{search['places'][0]} the gauge this line gives"
    (j.bench / 'applied.yaml').write_text(yaml.safe_dump(applied), encoding='utf-8')


def test_a_change_round_starts_from_the_accepted_piece_or_says_why_not():
    with tempfile.TemporaryDirectory() as d:
        for name, first, why, taken in (('unopened', None, None, False), ('rewritten', 'write', None, False),
                                        ('opened', 'read', None, True), ('afresh', None, 'the wish is another ring', True)):
            (Path(d) / name).mkdir()
            j, _ = job(Path(d) / name, [], order=RING | {'earlier': 'a piece was accepted before', 'wishes': ['thinner']})
            seen = []
            j.shop.handover = type('H', (), {'tries': 0, '__call__': lambda self, notes: seen.append(1) or {
                'accepted': False, 'reasons': ['checked'], 'folder': str(j.folder)}})()
            (j.bench / 'build.py').write_text('accepted = 1')
            (j.bench / 'reading.yaml').write_text(READING)
            if first == 'read':
                j.shop.use('read', {'path': 'build.py'})
            if first == 'write':                              # read only after it was written over: too late
                j.shop.use('write', {'path': 'build.py', 'text': 'x = 1'})
                j.shop.use('read', {'path': 'build.py'})
            j.shop.use('brief', {})
            open_pages(j)
            looked_up(j)
            try:
                j.shop.use('hand_over', {'notes': ''} | ({'afresh': why} if why else {}))
            except workshop.ToolError as e:
                assert not taken and 'build.py' in str(e) and '`afresh`' in str(e), (name, e)
            assert bool(seen) == taken, name
            if why:
                assert any(r.get('why') == why for r in j.shop._known()), 'the reason goes with the piece'


def test_nothing_is_handed_over_before_the_knowledge_was_used():
    def refused():
        try:
            j.shop.use('hand_over', {'notes': ''})
        except workshop.ToolError as e:
            return str(e)
        raise AssertionError('handed over without the knowledge')
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        seen = []
        j.shop.handover = type('H', (), {'tries': 0, '__call__': lambda self, notes: seen.append(1) or {
            'accepted': False, 'reasons': ['checked'], 'folder': str(j.folder)}})()
        j.shop.use('ask', {'question': 'bead size for 1.3 mm pave stones'})
        (j.bench / 'reading.yaml').write_text(READING)
        (j.bench / 'build.py').write_text('x = 1')
        assert '`brief`' in refused()
        j.shop.use('brief', {})
        assert 'agent/skills/shanks.md' in refused()
        j.shop.use('read', {'path': 'agent/skills/shanks.md'})
        (j.bench / 'reading.yaml').write_text(READING.replace('18k', '14k'))
        assert '`brief`' in refused(), 'another reading needs its own brief'
        assert not seen
        j.shop.use('brief', {})
        open_pages(j)
        assert '`knows`' in refused()
        looked_up(j)
        j.shop.use('hand_over', {'notes': ''})
        assert seen == [1]
        record = json.loads((j.folder / 'knowledge.json').read_text())
        tools = [r['tool'] for r in record]
        assert tools[:4] == ['ask', 'brief', 'read', 'brief'] and 'knows' in tools[4:], record
        assert record[0]['question'].startswith('bead') and all(':' in p for p in record[0]['places']), record[0]
        assert 'agent/skills/shanks.md' in record[1]['pages'] and record[2]['path'] == 'agent/skills/shanks.md'
        (j.bench / 'know.py').write_text("import sys\nfrom bench import know\nknow.ask('bead size')\n")
        said = j.shop.use('run', {'script': 'know.py'})[0]['text']
        assert 'FAILED' in said and '`ask` tool' in said, said


def test_the_checker_holds_the_piece_to_its_recorded_sizes():
    from bench import look
    real, matt = look.beside_photo, look.matt
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            j.shop.handover.judge = lambda *a: {'same_piece': True}
            (j.bench / 'reading.yaml').write_text(READING)
            (j.bench / 'build.py').write_text(LIGHT_BUILD % 17.35)
            (j.bench / 'sizes.yaml').unlink()
            rep = j.shop.handover('')
            assert not rep['accepted'] and 'sizes.yaml' in rep['reasons'][0], rep['reasons']
            (j.bench / 'sizes.yaml').write_text(SIZES + '- {name: band width, mm: 3, source: photo}\n')
            rep = j.shop.handover('')
            assert not rep['accepted'] and any('never takes "band width"' in r for r in rep['reasons']), rep['reasons']
            (j.bench / 'sizes.yaml').write_text(SIZES.replace('source: photo', "source: 'agent/CHECKLIST.md:1'"))
            rep = j.shop.handover('')
            assert not rep['accepted'] and any('not asked or opened' in r for r in rep['reasons']), rep['reasons']
            j.shop.use('read', {'path': 'agent/CHECKLIST.md', 'lines': 5})
            rep = j.shop.handover('')
            assert rep['accepted'], rep['reasons']
            told = json.loads((Path(rep['folder']) / 'handover.json').read_text())
            assert [r['name'] for r in told['sizes']] == ['finger', 'thinnest wall', 'target weight'], told['sizes']
            assert (Path(rep['folder']) / 'sizes.yaml').is_file()
            (j.bench / 'sizes.yaml').write_text(SIZES + '- {name: light wall, mm: 1.3, source: photo}\n')
            rep = j.shop.handover('')
            assert not rep['accepted'] and 'light wall' in rep['reasons'][1], rep['reasons']
    finally:
        look.beside_photo, look.matt = real, matt


def test_a_page_that_says_to_cut_the_photo_leads_to_the_cut_tool():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        for script in ('preprocess.py', 'engine/preprocess.py', 'engine/bench/cutout.py', 'bench.cutout'):
            try:
                j.shop.use('run', {'script': script, 'arguments': ['photo.png']})
            except workshop.ToolError as e:
                assert '`cut` tool' in str(e), e
            else:
                raise AssertionError(script)


def test_the_ordered_word_and_seal_reach_the_checker():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [], order=RING | {'ordered_text': 'Sara', 'seal': True})
        assert j.shop.handover.order['ordered_text'] == 'Sara' and j.shop.handover.order['seal'] is True


def test_the_words_of_a_build_come_out_of_the_sandbox_and_are_read_against_the_order():
    from bench import words
    from jeweller import handover
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'build.py').write_text(WORDED)
        cases = (('Sara', 'Sara', False, False, None),                  # (cut, declared, mirrored, seal order, refusal)
                 ('Sara', 'Sara', True, True, None),
                 ('Sana', 'Sana', False, False, 'the order asks for'),
                 ('Alı', 'Ali', False, False, 'does not read back'),     # the dot is missing from the metal
                 ('Sara', 'Sara', False, True, 'not mirrored'),
                 ('Sara', 'Sara', True, False, 'does not ask for a seal'))
        for cut, declared, mirrored, seal, refusal in cases:
            (d / 'word.json').write_text(json.dumps([cut, declared, mirrored]))
            handover.pack(d / 'build.py', d / 'photo.png', d)
            piece = handover.unpack(d, (400, 400))
            assert [(w.text, w.mirror) for w in piece.words] == [(declared, mirrored)], piece.words
            ordered = 'Ali' if declared == 'Ali' else 'Sara'
            said = ' | '.join(words.problems(piece.metal, piece.words, ordered, seal))
            assert (refusal in said) if refusal else not said, (cut, mirrored, seal, said)


def test_lettering_without_the_customers_words_is_a_question_for_the_customer():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        (j.bench / 'reading.yaml').write_text(READING.rstrip() + '\n  - {name: motif.lettering, count: 1, technique: plain, role: minor}\n')
        (j.bench / 'build.py').write_text((BUILD % 17.35).replace("('shank.plain', 1),", "('shank.plain', 1), ('motif.lettering', 1),"))
        rep = j.shop.handover('')
        assert not rep['accepted'] and 'ask the customer' in rep['reasons'][0], rep['reasons']


def test_a_page_the_brief_only_points_to_is_opened_too():
    real = workshop.brief.brief
    workshop.brief.brief = lambda *a: real(*a) + ('- (not quoted, read there) agent/CHECKLIST.md: Metal: walls\n'
                                                  '- (not quoted, read there) engine/nothing_here.yaml: x\n'
                                                  '- (not quoted, read there) engine/bench/lens.py: a tool\n')
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            (j.bench / 'reading.yaml').write_text(READING)
            j.shop.use('brief', {})
            j.shop.use('read', {'path': 'agent/skills/shanks.md'})
            assert 'agent/CHECKLIST.md' in j.shop._unused() and 'nothing_here' not in j.shop._unused()
            assert 'lens.py' not in j.shop._unused(), 'a tool is run, not read'
            j.shop.use('read', {'path': 'agent/CHECKLIST.md'})
            open_pages(j)
            looked_up(j)
            assert j.shop._unused() is None, j.shop._unused()
    finally:
        workshop.brief.brief = real


def test_the_pool_is_searched_for_every_part_and_the_rule_applied_is_named():
    real = workshop.know.ask
    workshop.know.ask = lambda q, **k: [] if 'comfort' in q else real(q, **k)          # one gap in the pool
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            (j.bench / 'reading.yaml').write_text(READING)
            j.shop.use('brief', {})
            open_pages(j)
            assert '`knows`' in j.shop._unused(), j.shop._unused()                       # skipped: stopped
            said = j.shop.use('knows', {})[0]['text']
            assert 'element1.part' in said and 'the pool knows nothing on ring band worn' in said, said
            assert len(said) < 8000, len(said)                                            # places, not pages
            assert 'element1.part' in j.shop._unused() and 'piece.wear' not in j.shop._unused(), j.shop._unused()
            places = {x['key']: x['places'] for x in j.shop._searched()}
            named = {k: f'{v[0]} applied' for k, v in places.items() if v}
            (j.bench / 'applied.yaml').write_text(yaml.safe_dump(named), encoding='utf-8')
            assert 'element1.part' in j.shop._unused(), 'named, never read'
            looked_up(j)
            assert j.shop._unused() is None, j.shop._unused()
            (j.bench / 'applied.yaml').write_text(yaml.safe_dump(named | {'element1.part': 'the walls'}), encoding='utf-8')
            assert 'element1.part' in j.shop._unused(), 'a rule without its place'
            (j.bench / 'reading.yaml').write_text(READING + '\n')
            assert '`brief`' in j.shop._unused()
    finally:
        workshop.know.ask = real


def test_every_bench_name_in_the_pages_imports():
    import importlib.util
    agent = workshop.ROOT / 'agent'
    pages = [agent / 'METHOD.md', agent / 'CHECKLIST.md', *sorted((agent / 'skills').glob('*.md'))]
    named = {(p.name, m) for p in pages for m in re.findall(r'\bbench\.([a-z_]+)\b(?![\w.]*\.yaml)', p.read_text(encoding='utf-8'))}
    gone = [f'{page}: bench.{m}' for page, m in sorted(named) if importlib.util.find_spec(f'bench.{m}') is None]
    assert named and not gone, gone


def test_the_search_gate_cannot_be_fooled():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        briefed(j)
        places = {x['key']: x['places'] for x in j.shop._searched() if x['places']}

        def told(named):
            (j.bench / 'applied.yaml').write_text(yaml.safe_dump(named), encoding='utf-8')
            for place in {v.split()[0] for v in named.values()}:             # each one really opened
                path, line = place.rsplit(':', 1)
                j.shop.use('read', {'path': path, 'first_line': int(line), 'lines': 1})
            return j.shop._unused()

        good = {k: f'{v[0]} the gauge this line gives' for k, v in places.items()}
        assert told(good) is None, j.shop._unused()
        assert 'element1.part' in told(good | {'element1.part': places['element1.part'][0]}), 'a place and no rule'
        assert 'element1.part' in told(good | {'element1.part': 'agent/STANDARD.md:3 a line the search never gave'})
        one = places['element1.part'][0]
        same = {k: f'{one if one in v else v[0]} the same words again' for k, v in places.items()}
        shared = {k: [one] for k in places}                                  # the worst case: one line answers every search
        real, j.shop._searched = j.shop._searched, lambda: [{'key': k, 'question': k, 'places': shared[k] + places[k]} for k in places]
        assert 'one line' in told({k: f'{one} the same words again' for k in places}), j.shop._unused()
        j.shop._searched = real
        assert told(good) is None
        named = j.shop.named()
        assert [n['search'] for n in named] == list(good) and all(n['says'] for n in named), named
        assert 'the gauge' not in json.dumps(named), 'the judge gets the pool\'s words, never the builder\'s'


def test_a_line_the_second_jeweller_calls_unrelated_stays_open_until_it_is_settled():
    from bench import look
    real, matt = look.beside_photo, look.matt
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            briefed(j)
            (j.bench / 'build.py').write_text(LIGHT_BUILD % 17.35)
            judged, flags = [], {'element1.part': 'a plain band has no filigree wire'}
            j.shop.handover.judge = lambda photo, pictures, facts: judged.append(facts) or {
                'same_piece': True, 'unrelated': dict(flags)}
            rep = j.shop.handover('')
            assert not rep['accepted'] and 'element1.part' in ' '.join(rep['reasons']), rep['reasons']
            asked = len(judged)
            rep = j.shop.handover('')                                            # the same line, the same words
            assert not rep['accepted'] and len(judged) == asked and 'element1.part' in ' '.join(rep['reasons']), rep
            named = yaml.safe_load((j.bench / 'applied.yaml').read_text())
            named['element1.part'] += ': it is the gauge this band is drawn to'   # an answer: why it bears
            (j.bench / 'applied.yaml').write_text(yaml.safe_dump(named), encoding='utf-8')
            flags.clear()                                                        # and the second jeweller takes it
            rep = j.shop.handover('')
            assert rep['accepted'], rep['reasons']
            answers = judged[-1]['answers']
            assert list(answers) == ['element1.part'] and 'drawn to' in answers['element1.part'], answers
    finally:
        look.beside_photo, look.matt = real, matt


def test_every_question_the_pool_cannot_answer_leaves_a_row():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        said = j.shop.use('ask', {'question': 'zqxv vbnk plmok'})[0]['text']
        assert 'miss1' in said and 'applied.yaml' in said, said
        j.shop.use('ask', {'question': 'zqxv vbnk plmok'})                     # asked again: one row, one question
        kept = yaml.safe_load((j.folder / 'misses.yaml').read_text())
        assert [r['question'] for r in kept['misses']] == ['zqxv vbnk plmok'] and kept['misses'][0]['why'] == 'none', kept
        assert kept['asked'] == 1 and kept['counts'] == {'strong': 0, 'weak': 0, 'none': 1, 'beside': 0}, kept
        assert not (j.bench / 'misses.yaml').exists(), 'the list is outside the folder the agent writes'
        j.shop.use('ask', {'question': 'How big is a cufflink face, and how long is the cufflink from front to back?'})
        j.shop.use('fits', {'answer': 'yes'})
        kept = yaml.safe_load((j.folder / 'misses.yaml').read_text())
        assert kept['asked'] == 2 and kept['counts']['strong'] == 1 and len(kept['misses']) == 1, kept
        (j.bench / 'applied.yaml').write_text("miss1: 'did: a plain 1.0 mm wall; measured: thickness on the last mesh'\n")
        rows = misses.settled(j.folder, j.shop.all_said())
        assert rows[0]['improvised'] == 'a plain 1.0 mm wall' and rows[0]['check'] == 'thickness on the last mesh', rows
        rows = misses.settled(j.folder, {'settings#pave_bead': 'did: 0.3 beads; measured: no check exists'})
        assert (rows[-1]['why'], rows[-1]['improvised'], rows[-1]['check']) == ('beside', '0.3 beads', 'no check exists'), rows


def test_no_answer_fits_is_said_only_after_an_answer_was_read_and_is_kept():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        briefed(j)
        search = next(s for s in j.shop._searched() if s['places'])
        named = yaml.safe_load((j.bench / 'applied.yaml').read_text())
        named[search['key']] = 'none fits: the answers are for another stone; did: took 0.6; measured: no check exists'
        (j.bench / 'applied.yaml').write_text(yaml.safe_dump(named))
        assert j.shop._unused() is None, j.shop._unused()
        rows = [r for r in misses.settled(j.folder, j.shop.all_said()) if r['why'] == 'beside']
        assert [(r['part'], r['improvised'], r['check']) for r in rows] == [(search['key'], 'took 0.6', 'no check exists')], rows
        (j.folder / 'knowledge.json').write_text(json.dumps([r for r in j.shop._known() if r['tool'] != 'read']))
        assert search['key'] in j.shop._unapplied(), 'no offered line was opened'


def test_over_three_percent_without_an_answer_is_said_to_us_first():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        assert misses.to_us(j.folder) is None
        j.shop.use('ask', {'question': 'zqxv vbnk plmok'})
        assert misses.to_us(j.folder).startswith('1 of 1 questions had no answer'), misses.to_us(j.folder)


def test_a_missed_question_reaches_the_pools_open_list_past_a_crash_and_heads_our_report():
    sys.path.insert(0, str(workshop.ROOT / 'tools'))
    import pool_gaps
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        j.shop.use('ask', {'question': 'zqxv vbnk plmok'})                  # asked before the piece is read
        (j.folder / 'misses.yaml.part').write_text('cut off mid-wri')       # the process dies here
        j, _ = job(d, [])                                                   # the job is continued
        (j.bench / 'reading.yaml').write_text(READING)
        j.shop.use('ask', {'question': 'qqrt wwxz'})
        kept = yaml.safe_load((j.folder / 'misses.yaml').read_text())
        entries, counts = pool_gaps.merge([], [kept])
        assert [(e['question'], e['status']) for e in entries] == [('zqxv vbnk plmok', 'open'), ('qqrt wwxz', 'open')], entries
        assert counts == {kept['kind']: [2, 2, 0]} and kept['kind'].startswith('ring'), counts
        j.shop.handover.check = lambda out, notes: {'accepted': False, 'reasons': ['checked']}
        rep = j.shop.handover('')
        assert list(rep)[0] == 'to_us' and rep['to_us'].startswith('2 of 2'), list(rep)[:3]
        assert (Path(rep['folder']) / 'misses.yaml').is_file()


def test_lines_that_do_not_carry_the_question_are_said_to_be_no_answer():
    real = workshop.know.answers
    workshop.know.answers = lambda question, found: []                       # near lines, none that answers
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            said = j.shop.use('ask', {'question': 'bead size for 1.3 mm pave stones'})[0]['text']
            assert said.startswith('NOT IN THE POOL') and 'related only' in said and 'miss1' in said, said[:300]
            kept = yaml.safe_load((j.folder / 'misses.yaml').read_text())
            assert kept['misses'][0]['why'] == 'none' and kept['counts']['none'] == 1, kept
    finally:
        workshop.know.answers = real


def test_an_answer_counts_only_once_the_agent_says_it_fits():
    question = {'question': 'How big is a cufflink face, and how long is the cufflink from front to back?'}
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        kept = lambda: yaml.safe_load((j.folder / 'misses.yaml').read_text())
        said = j.shop.use('ask', question)[0]['text']
        assert 'covers: ' in said and workshop.know.CHECK in said and '`fits`' in said, said[:600]
        assert [r['why'] for r in kept()['misses']] == ['beside'] and kept()['counts']['strong'] == 0, 'no reply: a miss'
        assert misses.to_us(j.folder), 'unjudged is not answered'
        j.shop.use('fits', {'answer': 'yes'})
        assert kept()['misses'] == [] and kept()['counts']['strong'] == 1 and misses.to_us(j.folder) is None, kept()
        for verdict in ('beside', 'weak'):
            j.shop.use('ask', question)
            j.shop.use('fits', {'answer': verdict})
            assert [r['why'] for r in kept()['misses']] == [verdict] and kept()['counts'][verdict] == 1, kept()
            assert kept()['asked'] == 1 and kept()['counts']['strong'] == 0, kept()
        try:
            j.shop.use('fits', {'answer': 'yes'})
        except workshop.ToolError as e:
            assert 'ask' in str(e)
        else:
            raise AssertionError('judged twice')


def test_a_verdict_given_after_a_crash_reaches_the_row():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        j.shop.use('ask', {'question': 'How big is a cufflink face, and how long is the cufflink from front to back?'})
        j, _ = job(d, [])                                                   # the process died; the job is continued
        j.shop.use('fits', {'answer': 'beside'})
        kept = yaml.safe_load((j.folder / 'misses.yaml').read_text())
        assert [r['why'] for r in kept['misses']] == ['beside'] and kept['asked'] == 1, kept


def test_a_row_keeps_its_own_key_when_an_earlier_one_goes():
    with tempfile.TemporaryDirectory() as d:
        j, _ = job(d, [])
        j.shop.use('ask', {'question': 'How big is a cufflink face, and how long is the cufflink from front to back?'})
        j.shop.use('ask', {'question': 'zqxv vbnk plmok'})
        misses.judge(j.folder, 'yes', 'How big is a cufflink face, and how long is the cufflink from front to back?')
        j.shop.use('ask', {'question': 'qqrt wwxz'})
        keys = [r['key'] for r in yaml.safe_load((j.folder / 'misses.yaml').read_text())['misses']]
        assert keys == ['miss2', 'miss3'], keys


def test_a_rebuild_that_hangs_is_stopped_by_its_own_limit():
    from jeweller import handover
    real, handover.REBUILD_MINUTES = handover.REBUILD_MINUTES, 1 / 60
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            (j.bench / 'reading.yaml').write_text(READING)
            (j.bench / 'build.py').write_text('import time\ntime.sleep(60)')
            began = time.monotonic()
            said = j.shop.handover('')['reasons'][0]
            assert 'build.py ran out of time' in said and time.monotonic() - began < 20, said
    finally:
        handover.REBUILD_MINUTES = real


def test_a_heavy_piece_goes_out_in_two_weights_and_is_judged_once():
    """Above 5 g the standard alone is kept, not delivered; what builds the lighter one does not start the judge again."""
    from bench import look
    real, matt, asked = look.beside_photo, look.matt, []
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    heavy = (BUILD % 17.35).replace('10.4, 3.0', '9.75, 9.0')                # too thin for the checker to hollow
    light = heavy.replace('def build(photo):', 'def build(photo, light=False):').replace(      # from inside: the outside stays
        '    cam = ', '''    if light:
        channel = trimesh.creation.annulus(8.5, 8.745, 7.0, sections=256)
        channel.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
        metal = trimesh.boolean.difference([metal, channel], engine='manifold')
    cam = ''', 1)
    try:
        with tempfile.TemporaryDirectory() as d:
            a_photo(Path(d) / 'wide.png', 150)
            j, client = job(d, [call('hand_over', notes='one weight'), text('Done.'), text('Done.')], limits=loop.Limits(reminders=1), photo=Path(d) / 'wide.png')
            check = j.shop.handover
            check.judge = lambda *a: asked.append(1) or {'same_piece': True}
            briefed(j)
            (j.bench / 'build.py').write_text(heavy)
            out = j.run()
            assert out['status'] == 'standard_only' and out['measured']['castable'] and 'without' in out['why'], out
            assert 'is accepted and kept' in said(client.requests[1]) and 'still owed' in said(client.requests[1])
            (j.bench / 'build.py').write_text(light.replace("'../x'), cam", "'../x' if not light else 'y'), cam"))
            rep = check('')
            assert not rep['accepted'] and 'another order than the standard' in rep['reasons'][1], rep['reasons']
            (j.bench / 'build.py').write_text(light)
            rep = check('two weights')
            assert rep['accepted'], rep['reasons']
            assert len(asked) == 1, 'the same standard was judged again'
            assert '/try_3/standard/' in rep['files']['stl'] and Path(rep['files']['stl']).is_file(), rep['files']
            assert rep['lightweight']['weight']['cast_g'] < rep['measured']['weight']['cast_g'] - .2
            assert '| lightweight | **' in (Path(rep['folder']) / 'FACTORY.md').read_text()
            (j.bench / 'build.py').write_text(light.replace('9.75', '9.76'))
            assert check('')['accepted'] and len(asked) == 2, 'a changed standard is judged again'
    finally:
        look.beside_photo, look.matt = real, matt


def test_the_lighter_version_is_signed_off_while_the_judge_looks_and_dropped_when_it_refuses():
    from bench import look, versions
    real = look.beside_photo, look.matt, versions.lightweight
    look.beside_photo = lambda photo, piece, out: (out.mkdir(), (Image.new('RGB', (9, 9)), {}))[1]
    look.matt = lambda piece, out: {}
    try:
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [])
            (j.bench / 'reading.yaml').write_text(READING)
            (j.bench / 'build.py').write_text(BUILD % 17.35)
            check, seen = j.shop.handover, []

            def signing(piece, rep, out, *a, **k):
                (Path(out) / 'signing').write_text('')
                time.sleep(wait)
                return None, 'stopped here by the test'
            versions.lightweight = signing

            def judge_(*_):
                marker = check.out
                until = time.monotonic() + 30
                while time.monotonic() < until and not any(marker.rglob('signing')):
                    time.sleep(.2)
                seen.append(any(marker.rglob('signing')))
                return {'same_piece': same, 'worst_difference': 'x', 'differences': [], 'workmanship': 'y'}
            check.judge = judge_
            same, wait = True, 0
            rep = check('')
            assert seen == [True], 'the lighter sign-off waited for the judge'
            # both weights are owed: with none the standard is kept and the hand-over waits for the lighter one
            assert rep['standard_accepted'] and rep['lightweight_reason'] == 'stopped here by the test', rep
            same, wait = False, 120
            (j.bench / 'build.py').write_text((BUILD % 17.35).replace('3.0', '3.01'))
            began = time.monotonic()
            rep = check('')
            assert not rep['accepted'] and 'not the same piece' in rep['reasons'][0], rep
            assert time.monotonic() - began < 100, 'a refusal waited for the lighter sign-off'
    finally:
        look.beside_photo, look.matt, versions.lightweight = real


def test_a_form_is_paid_once_and_stays_with_the_job():
    sent = []

    def buy(picture, name, folder):
        sent.append(picture)
        (folder / f'{name}.task.json').write_text('{"task_id": "1"}')
        if len(sent) == 1:
            raise workshop.ToolError('still waiting')
        (folder / f'{name}.glb').write_bytes(b'glTF')

    with tempfile.TemporaryDirectory() as d:
        j, client = job(d, [call('form', picture='photo.png', path='head.glb'),
                            call('form', picture='photo.png', path='head.glb'),
                            call('form', picture='../photo.png', path='head.glb'),
                            call('form', picture='photo.png', path='forms/again.glb'), call('stop', reason='photo', needed='x')],
                        limits=loop.Limits(forms=1))
        j.shop.forms.buy = buy
        result = j.run()
        assert 'still waiting' in said(client.requests[1]) and '1 of 1 forms' in said(client.requests[2])
        assert 'outside your job folder' in said(client.requests[3])
        assert len(sent) == 2 and (j.bench / 'forms/again.glb').read_bytes() == b'glTF', 'the same picture is free'
        assert result['dollars'] >= .4 and j.shop.forms.dollars == .4, result
        Image.new('RGB', (9, 9), 'red').save(j.bench / 'other.png')
        try:
            j.shop.use('form', {'picture': 'other.png', 'path': 'b.glb'})
            raise AssertionError('one form more than the job may buy')
        except workshop.ToolError as e:
            assert 'all 1 forms' in str(e)


def test_the_second_reader_is_asked_once_the_first_has_begun_to_answer():
    """Side by side, so the customer waits for one answer and not two; after it has begun, so that the second reads the
    pictures from the cache the first wrote (5 minutes, the cheapest: nobody sends these pictures again)."""
    order, asked = [], threading.Event()

    class Answering(Stream):                              # the first reader's: it begins late and takes long
        def __iter__(self):
            time.sleep(.5)
            order.append('first begins')
            yield {}
            order.append(('second asked meanwhile', asked.wait(10)))

    class Watched(Recorded):
        def stream(self, **request):
            got = super().stream(**request)
            if len(self.requests) == 1:
                return Answering(got.answer)
            order.append('second asked')
            asked.set()
            return got

    def answer(build):                                    # two readers: the same answer twice would count once
        return text(json.dumps({'worst': 'nothing', 'workmanship': 'nothing', 'elements': [
            {'grade': 'SAME', 'main': True, 'element': f'e{i}', 'photo': 'p', 'build': build} for i in range(6)]}))
    with tempfile.TemporaryDirectory() as d:
        Image.new('RGB', (50, 50)).save(f'{d}/p.png')
        client = Watched([answer('b'), answer('the same')])
        got = judge.judge(model.Model(client, 'recorded'), f'{d}/p.png', {'photo': f'{d}/p.png'}, {})
        assert (got['same_piece'], got['of']) == (True, 2), got
        assert order == ['first begins', 'second asked', ('second asked meanwhile', True)], order
        marks = [(r['cache_control']['ttl'], r['system'][0]['cache_control']['ttl']) for r in client.requests]
        assert marks == [('5m', '5m')] * 2 and client.requests[0]['messages'] == client.requests[1]['messages'], marks


def test_the_rule_says_yes_or_no_and_two_readings_settle_it():
    def reading(*grades, worst='the claws'):
        grades = (*grades, *[('SAME', True)] * 3)        # a whole piece: the card asks for six elements at least
        return text(json.dumps({'worst': worst, 'workmanship': 'nothing', 'elements': [
            {'grade': g, 'main': main, 'element': f'e{i}', 'photo': 'p', 'build': 'b'} for i, (g, main) in enumerate(grades)]}))
    good, bad = reading(('SAME', True), ('WEAK', True), ('MISSING', False)), reading(('SAME', True), ('WEAK', False), ('WRONG', True))
    good2 = reading(('SAME', True), ('WEAK', True), ('MISSING', False), worst='the claws, again')     # another reader
    bad2 = reading(('SAME', True), ('WEAK', False), ('WRONG', True), worst='the claws, again')
    with tempfile.TemporaryDirectory() as d:
        Image.new('RGB', (50, 50)).save(f'{d}/p.png')

        def ask(*answers):
            client = Recorded(list(answers))
            return judge.judge(model.Model(client, 'recorded'), f'{d}/p.png', {'photo': f'{d}/p.png'}, {}), client.requests
        no, asked = ask(bad, bad2)
        assert (no['same_piece'], no['yes'], no['of'], len(asked)) == (False, 0, 2, 2), no
        assert no['differences'][0]['grade'] == 'WRONG' and no['worst_difference'] == 'the claws', no
        assert asked[0]['output_config']['format']['schema'] == judge.SCHEMA
        assert asked[0]['messages'] == asked[1]['messages'], 'a reader is never told what the first one said'
        held, asked = ask(good, good2)                     # both say yes; what they named is open and holds the piece
        assert (held['same_piece'], held['yes'], len(asked)) == (False, 2, 2), held
        assert [e['grade'] for e in held['differences'][:2]] == ['MISSING', 'MISSING'], held
        clean = reading(('SAME', True), ('SAME', True), ('SAME', False), worst='nothing')
        other = reading(('SAME', True), ('SAME', False), ('SAME', False), worst='nothing')
        yes, asked = ask(clean, clean, other)
        assert (yes['same_piece'], yes['yes'], yes['differences'], len(asked)) == (True, 2, [], 3), yes
        twice, asked = ask(clean, clean, clean)
        assert (twice['same_piece'], twice['of'], len(asked)) == (False, 1, 3), twice


def test_a_pose_moves_a_casting_but_never_reshapes_it():
    import export
    from bench import camera
    a, b = (trimesh.creation.box((1, 1, 1)).apply_translation((x, 0, 0)) for x in (-3, 3))
    stones = [export.Stone('round', (1.,), (3, 0, .6))]
    turn = trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)) @ np.diag((2., 2, 2, 1))
    cam = camera.facing((9, 9), 1, (4, 4))
    piece = Piece(trimesh.util.concatenate([b, a]), stones, Order('earrings', bodies=2), cam, [], poses=(np.eye(4), turn))
    shown = as_photographed(piece)
    assert np.allclose(shown.metal.bounds, [[-3.5, -1, -1], [7, 1, 1]]), shown.metal.bounds
    assert np.allclose(shown.stones[0].position, (6, -1.2, 0)) and np.allclose(shown.stones[0].size_mm, 2)
    try:
        as_photographed(Piece(piece.metal, [], piece.order, cam, [], poses=(np.eye(4), np.diag((1., 1, 3, 1)))))
    except ValueError:
        return
    raise AssertionError('a stretched picture was allowed')


def test_a_forged_camera_never_leaves_the_sandbox():
    """The script's camera sets the scale of every comparison with the photo, so false numbers are refused as they arrive."""
    from jeweller import handover
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'build.py').write_text(BUILD % 17.35)
        (d / 'sizes.yaml').write_text(SIZES)
        handover.pack(d / 'build.py', d / 'photo.png', d)
        true = json.loads((d / 'piece.json').read_text())
        assert handover.unpack(d, (400, 400)).camera.width == 400
        with np.load(d / 'solids.npz') as solids:
            v, f = solids['metal.v'], solids['metal.f']
            others = {k: solids[k] for k in solids.files if not k.startswith('metal.')}
        np.savez(d / 'solids.npz', **others, **{'metal.v': np.vstack([v, np.full((9 * len(v), 3), 1e6)]), 'metal.f': f})
        metal = handover.unpack(d, (400, 400)).metal
        assert len(metal.vertices) == len(v) and np.allclose(metal.vertices[metal.faces], v[f]), 'stray vertices came along'
        forged = [({name: v}, f'camera {name}') for name in ('focal', 'dist', 'width', 'height') for v in (0, -1, float('nan'), float('inf'))]
        forged += [({'rot': np.diag((1., 1, -1)).tolist()}, 'rotation'), ({'rot': (np.eye(3) * 2).tolist()}, 'rotation'),
                   ({'cx': 1e20}, 'camera cx'), ({'cy': float('nan')}, 'camera cy'),
                   ({'width': 40, 'height': 40}, '40 x 40 px, the photo has 400 x 400')]
        for fields, why in forged:
            (d / 'piece.json').write_text(json.dumps(true | {'camera': true['camera'] | fields}))
            try:
                handover.unpack(d, (400, 400))
            except ValueError as e:
                assert why in str(e), (fields, e)
            else:
                raise AssertionError(f'taken: {fields}')


def test_a_planted_link_reaches_nothing_outside():
    """The agent's scripts can leave symbolic links in its folder; this process must neither write nor read through them."""
    from types import SimpleNamespace
    from jeweller import handover
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        bench, outside = d / 'bench', d / 'outside.txt'
        bench.mkdir()
        outside.write_text('mine')
        Image.new('RGB', (9, 9)).save(d / 'photo.png')

        def program(command, minutes, writable=None):
            (writable / 'piece.json').symlink_to(outside)
            (writable / 'solids.npz').write_bytes(b'')
            (bench / 'build.py').write_text('another script')
            return 0, '', 0.
        hand = handover.Handover(SimpleNamespace(folder=bench, program=program), d / 'photo.png', {}, d / 'handover', None)
        (bench / 'photo.png').symlink_to(outside)
        (bench / 'build.py').write_text('this script')
        (bench / 'reading.yaml').write_text(READING)
        rep = hand('')
        assert outside.read_text() == 'mine' and not (bench / 'photo.png').is_symlink()
        assert not rep['accepted'] and 'link' in rep['reasons'][0], rep
        assert (Path(rep['folder']) / 'build.py').read_text() == 'this script', 'the script that ran is the one kept'
        (bench / 'build.py').unlink()
        (bench / 'build.py').symlink_to(outside)
        rep = hand('')
        assert 'link' in rep['reasons'][0] and not (Path(rep['folder']) / 'build.py').exists(), rep


def test_the_brief_comes_from_the_reading_and_a_job_ends_with_its_lessons():
    with tempfile.TemporaryDirectory() as d:
        shop = workshop.Workshop(Path(d) / 'bench', hide=('rg230',), sandbox=WALLS)

        def refused(tool, **given):
            try:
                shop.use(tool, given)
            except workshop.ToolError as e:
                return str(e)
            raise AssertionError(f'{tool} {given} was allowed')
        assert 'write your reading first' in refused('brief')
        shop.use('write', {'path': 'reading.yaml', 'text': READING.replace('shank.plain', 'shank.plian')})
        assert 'shank.plain' in refused('brief')
        shop.use('write', {'path': 'reading.yaml', 'text': READING})
        said = shop.use('brief', {})[0]['text']
        assert said.startswith('# Design brief: ring.band') and 'rg230' not in said, said[:300]
        assert 'characters left out' not in said and '## Gaps' in said                 # the brief is never cut
        assert 'not a file of the workshop' in refused('read', path='agent/lessons/pool.yaml')     # an exam is on
        assert 'lessons.yaml' in refused('stop', reason='photo', needed='x')
        shop.use('write', {'path': 'lessons.yaml', 'text': '- what: x\n'})
        assert 'lessons.yaml' in refused('stop', reason='photo', needed='x')
        shop.use('write', {'path': 'lessons.yaml', 'text': '[]\n'})
        shop.use('stop', {'reason': 'photo', 'needed': 'x'})
        assert shop.outcome['status'] == 'needs_better_photo'


def test_the_workshops_own_tools_and_the_coarse_look():
    """What the Method calls `python -m bench.<name>` runs for the agent, and a rough build gets its fresh reader."""
    with tempfile.TemporaryDirectory() as d:
        j, client = job(d, [
            call('coarse_look'),
            call('write', path='build.py', text=BUILD % 17.35),
            call('run', script='bench.quick_check', arguments=['build.py', 'photo.png']),
            call('run', script='bench.no_such_tool'),
            call('coarse_look'),
            text('WRONG | shank | a twisted band | a plain band\nWORST: twist the band'),      # the reader's answer
            call('stop', reason='unsafe', needed='x')])
        assert j.run()['status'] == 'cannot_be_made'
        first, checked, unknown, reader, after = (client.requests[i] for i in (1, 3, 4, 5, 6))
        assert 'no build.py' in said(first), said(first)
        assert 'thin metal: ok' in said(checked) and 'not checked:' in said(checked), said(checked)
        assert 'no script bench.no_such_tool' in said(unknown), said(unknown)
        assert 'ROUGH build' in reader['system'][0]['text']
        assert [b['type'] for b in reader['messages'][0]['content']] == ['image'], 'the reader sees the sheet, not the talk'
        assert 'twist the band' in said(after) and '3 coarse looks left' in said(after), said(after)
        assert json.loads((j.folder / 'state.json').read_text())['looks'] == 1
        again = loop.Job(j.folder, RING, j.model, sandbox=WALLS)
        assert again.shop.looks == 1, 'a stopped job starts counting again'
        again.shop.looks = workshop.COARSE_LOOKS
        try:
            again.shop.use('coarse_look', {})
        except workshop.ToolError as e:
            assert 'no more coarse looks' in str(e)
        else:
            raise AssertionError('a fifth coarse look')


def test_the_result_says_what_a_run_hid_and_only_if_every_run_of_it_did():
    """tools/round_trip.py refuses a blind build whose result.json has no `hide`."""
    mark = {'names': 1, 'sha256': hashlib.sha256(b'rg230').hexdigest()}       # how many and which, not what: names stay out
    for first, later, told in ((('rg230',), ('rg230',), mark), ((), ('rg230',), {}), (('rg230',), (), {})):
        with tempfile.TemporaryDirectory() as d:
            j, _ = job(d, [call('write', path='a.py', text='x = 1\n')], limits=loop.Limits(turns=1), hide=first)
            assert j.run()['hide'] == (mark if first else {})
            (j.folder / 'result.json').unlink()
            again, _ = job(d, [call('stop', reason='unsafe', needed='x')], hide=later)
            assert again.run()['hide'] == told, (first, later)


def test_the_handbook_is_whole_and_steady():
    assert 'coarse_look` stands for them' in handbook.system_prompt(), 'the pages ask for readers the agent cannot start'
    prompt = handbook.system_prompt()
    for part in ('# The casting standard', 'python -m bench.know', 'agent/skills/wires.md', 'def build(photo: Path, light: bool = False) -> Piece'):
        assert part in prompt, part
    tools = {t['name'] for t in workshop.TOOLS}
    assert all(f'`{t}`' in prompt for t in tools), tools
    assert all(hasattr(workshop.Workshop, f'_{t}') for t in tools)


def test_a_photo_with_a_background_is_cut_out_once_for_agent_and_checker():
    from bench import camera
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        a_photo(d / 'sent.jpg')
        folder = loop.new_job(d / 'job', d / 'sent.jpg', RING)
        for f in (folder / 'photo.png', folder / 'bench' / 'photo.png'):
            assert .1 < camera.photo_mask(f).mean() < .4, f'{f} is not the cut-out piece'
        assert Image.open(folder / 'photo_sent.png').mode == 'RGB' and (folder / 'bench' / 'photo_cut.png').is_file()


def test_a_sharp_photo_on_a_busy_cloth_is_taken_and_the_agent_cuts_it():
    """The founder's row 50: only the photo's quality declines a job, never its background."""
    from bench import camera
    cloth = np.full((400, 400, 3), 40, np.uint8)
    cloth[(np.add.outer(np.arange(400) // 25, np.arange(400) // 25) % 2) == 0] = 220
    im = Image.fromarray(cloth)
    d_ = ImageDraw.Draw(im)
    d_.ellipse((80, 80, 320, 320), fill=(188, 148, 62))
    d_.ellipse((120, 120, 280, 280), fill=(120, 120, 120))                          # through the ring, the cloth again

    def circle(r):
        return [[200 + r * np.cos(t), 200 + r * np.sin(t)] for t in np.linspace(0, 2 * np.pi, 90)]
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        im.save(d / 'cloth.png')
        j, _ = job(d, [], photo=d / 'cloth.png')
        assert 'cut' in j._opening()[1]['text'].lower() and Image.open(j.bench / 'photo.png').mode == 'RGB'
        (j.bench / 'reading.yaml').write_text(READING)
        (j.bench / 'build.py').write_text(BUILD % 17.35)
        assert 'cut' in j.shop.handover('')['reasons'][0], 'an uncut photo is compared with nothing'
        try:
            j.shop.use('cut', {'outline': [circle(120)]})
        except workshop.ToolError as e:
            assert 'build.py' in str(e), e
        else:
            raise AssertionError('the cut was made to suit a build')
        (j.bench / 'build.py').unlink()
        shown = j.shop.use('cut', {'outline': [circle(120)], 'holes': [circle(80)]})
        assert shown[0]['type'] == 'image'
        for f in (j.folder / 'photo.png', j.bench / 'photo.png'):
            mask = camera.photo_mask(f)
            assert abs(mask.sum() / (np.pi * (120**2 - 80**2)) - 1) < .03 and not mask[200, 200], f
        assert np.asarray(Image.open(j.folder / 'photo.png').convert('RGB'))[5, 5][0] == 220, 'readers still see the whole photo'
        (j.bench / 'lessons.yaml').write_text('[]')
        (j.bench / 'build.py').write_text(BUILD % 17.35)
        briefed(j)
        j.shop.use('hand_over', {'notes': ''})
        (j.bench / 'build.py').unlink()
        try:
            j.shop.use('cut', {'outline': [circle(100)]})
        except workshop.ToolError as e:
            assert 'final' in str(e), e
        else:
            raise AssertionError('the cut was changed after the checker had seen a build')


def test_the_designer_is_the_founders_choice_of_model():
    os.environ.pop('JEWELLER_MODEL', None)
    assert model.Model().name == 'claude-opus-5-6'
    assert model.Model(name='another').name == 'another'


# The file as one took over 25 minutes: the slowest tests run from a file of their own, test_jeweller_<part>.py.
# A test named nowhere here runs from this file, so a new one is never left out.
PARTS = {
    'b': (
        'test_an_unusable_answer_of_a_reader_is_asked_again_and_never_ends_the_job',
    ),
    'e': (
        'test_a_reader_asked_again_is_counted_when_its_second_answer_is_good',
    ),
    'f': (
        'test_the_records_name_the_models_that_answered_not_the_one_asked',
        'test_the_hand_over_answers_every_wish_of_the_customer_by_name',
        'test_an_element_the_finished_file_does_not_hold_refuses_the_piece',
        'test_an_open_remark_is_closed_only_by_a_closing_judge_on_a_changed_build',
    ),
    'c': (
        'test_a_hand_over_owes_both_weights_and_signs_for_every_file',
        'test_the_checker_holds_the_piece_to_its_recorded_sizes',
        'test_the_lighter_version_is_rebuilt_while_the_pictures_are_drawn',
        'test_a_lighter_version_of_another_shape_is_not_delivered',
        'test_nothing_is_handed_over_before_the_knowledge_was_used',
        'test_the_brief_comes_from_the_reading_and_a_job_ends_with_its_lessons',
    ),
    'd': (
        'test_a_heavy_piece_goes_out_in_two_weights_and_is_judged_once',
        'test_a_line_the_second_jeweller_calls_unrelated_stays_open_until_it_is_settled',
        'test_the_sign_off_hears_the_readings_elements',
        'test_the_lighter_version_is_signed_off_while_the_judge_looks_and_dropped_when_it_refuses',
        'test_a_change_round_starts_from_the_accepted_piece_or_says_why_not',
        'test_a_piece_goes_out_only_through_the_checker',
    ),
}


def run(part: str | None = None) -> None:
    """Run the tests of one part, or with no part every test that no part names."""
    every = {n: f for n, f in globals().items() if n.startswith('test_') and callable(f)}
    named = {n for names in PARTS.values() for n in names}
    if unknown := sorted(named - set(every)):
        raise NameError(f'PARTS names no such test: {unknown}')
    tests = PARTS[part] if part else [n for n in every if n not in named]
    for name in tests:
        every[name]()
        print('ok', name, flush=True)
    print(f'{len(tests)} tests passed; sandbox {"on" if WALLS else "NOT INSTALLED"}')


if __name__ == '__main__':
    run()
