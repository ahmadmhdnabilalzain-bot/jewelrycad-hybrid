"""engine/handed_over.py: a job folder the jeweller agent handed over reaches the app as a delivery it sells.

The folder is made here by the real hand-over (engine/jeweller/handover.py) from the public worked example
agent/pieces/rg230, with its stone: the checker builds it, measures it and writes both versions. Only the judge's
verdict is written down, because it is a model. The catalogue renders are the product's own, only drawn at 512 px so
that a test can afford them. It needs Blender and Node 22.6 or newer.

    PYTHONPATH=engine uv run python engine/test_handed_over.py
"""
import functools
import hashlib
import io
import importlib.util
import json
import zipfile
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

import contract as C
import field_report as FR
from jeweller import handbook
import handed_over as H
from bench import brief, know, look, reading, searches
import render as R
import saved_work
import deadline as clock
from deadline import PICTURES_SECONDS
import jeweller.loop as L
from jeweller.form import Forms
from jeweller.handover import Handover
from jeweller.loop import ORDER_FIELDS
from jeweller.model import Meter
from jeweller.workshop import Workshop

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
from contract_loopback import LoopbackApp

RG230 = ROOT / 'agent/pieces/rg230'
ORDER = {'kind': 'ring', 'karat': '18k', 'colour': 'rose', 'inner_diameter_mm': 17.35, 'stone': 'cz'}
PARAMS = {'piece_type': 'ring', 'karat': '18k', 'gold_colour': 'rose', 'stone_type': 'cz', 'weight_version': 'recommended',
          'size': {'kind': 'ring', 'system': 'US', 'value': '7', 'inner_diameter_mm': 17.35}}
READING = """kind: ring.band
worn: on the ring finger
metal: 18k rose
size: US 7
elements:
  - {name: shank.plain, count: 1, technique: plain, role: main}
  - {name: head.bezel, count: 1, technique: setting.bezel_tube, role: main, stones: 1}
"""
# the worked example's build(), with what an agent adds: what it built, and a lighter version. rg230's own light=True thins the
# band, which shows from outside, so here gold comes out of the finger's side only, on the arc the photo does not see
BUILD = """import importlib.util
from dataclasses import replace

import manifold3d as m3d

from bench import sizes

_spec = importlib.util.spec_from_file_location('rg230', {example!r})
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def build(photo, light=False):
    for name in ('finger', 'thinnest wall', 'target weight', 'stone', 'bezel wall'):
        sizes.size(name)
    if light:       # 0.12 deep and 0.7 wide, 20 to 115 degrees round the finger from the stone
        ring = m3d.CrossSection([[(8.4, -.35), (m.BORE / 2 + .12, -.35), (m.BORE / 2 + .12, .35), (8.4, .35)]])
        channel = ring.revolve(360, 95.0).rotate((0, 0, -70)).rotate((-90, 0, 0))
        seat = m.seat
        m.seat = lambda: (lambda setting, cut: (setting, cut + channel))(*seat())
    made = m.build(photo)
    return replace(made, order=replace(made.order, opened_back=light), built=(('shank.plain', 1), ('head.bezel', 1)))
"""
# the same build() on a smaller body, for the tests that hand a piece over (here and in test_handed_over_folder.py)
SMALL_BUILD = BUILD.replace('def build(photo, light=False):', """# rg230's own head (its seat, its stone, its camera) on a plain band, without the curls: their skin on a fine grid made
# one hand-over take over 20 minutes. Every step of it still runs, for one stone and both weights
def small(shank=None):
    wheel = lambda r: m3d.Manifold.cylinder(3.0, r, circular_segments=256, center=True)     # test_jeweller's band
    band = (wheel(10.4) - wheel(m.BORE / 2)).rotate((90, 0, 0))
    low = m.BORE / 2 + .3
    tube = m3d.Manifold.cylinder(m.TUBE_TOP - low, m.TUBE_R, circular_segments=180).translate((0, 0, low))
    setting, cut = m.seat()
    man = ((band + tube) - cut).refine_to_length(.08)      # flat cuts only: the gate asks for edges under 0.1 mm
    at = setting.stones[0][1]
    gem = m.export.Stone('round', (m.STONE,), tuple(at[:3, 3] + at[:3, 2] * m.seats.girdle_level('round', m.STONE)),
                         tuple(at[:3, 2]), 'bezel', tuple(at[:3, 0]))
    collet = m3d.Manifold.cylinder(6, m.TUBE_R + .01, circular_segments=180).translate((0, 0, m.LOW))
    own = [('shank.plain', m.seats.manifold_to_trimesh(man - collet)),
           ('head.bezel', m.seats.manifold_to_trimesh(man ^ collet))]
    return m.seats.manifold_to_trimesh(man), [gem], own, m.seats.manifold_to_trimesh(m.rubbed(man))


m.solid, m.plain = small, lambda shank: {{'plain_arc_deg': 120}}      # the seat's hole opens the band under the stone


def build(photo, light=False):""")
SIZES = """
- {name: finger, mm: 17.35, source: order}
- {name: thinnest wall, mm: 1.0, source: photo}
- {name: target weight, g: 5.0, source: photo}
- {name: stone, mm: 1.5, source: photo}
- {name: bezel wall, mm: 0.4, source: photo}
"""
VERDICT = {'same_piece': True, 'differences': [], 'workmanship': 'good', 'worst_difference': '', 'models': []}


def photo(to: Path) -> Path:
    """The example's photo, stood in for by our own render of it from the photo's camera (980 px of its 2212), cut out."""
    half = Image.open(RG230 / 'own_render.png').convert('RGB')
    im = np.asarray(half.resize((2212, round(992 * 2212 / 980)), Image.LANCZOS))
    alpha = ((im.min(2) < 243) & (im.max(2) > 30)).astype(np.uint8) * 255
    Image.fromarray(np.dstack([im, alpha]), 'RGBA').save(to)
    return to


def own_photo(to: Path) -> Path:
    """The photo of the body that SMALL_BUILD makes: our render of it from the build's camera, cut out."""
    script = to.with_suffix('.py')
    script.write_text(SMALL_BUILD.format(example=str(RG230 / 'build.py')), encoding='utf-8')
    spec = importlib.util.spec_from_file_location('small_body', script)
    made = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(made)
    metal, stones, *_ = made.small()
    px, seen = 1106, made.m.CAMERA
    k = px / seen.width
    cam = replace(seen, focal=seen.focal * k, cx=seen.cx * k, cy=seen.cy * k, width=px, height=px)
    png = look.render(metal, look.gems(stones), cam, to.parent / 'own', 'rose', views=('photo',), size=px)['photo']
    im = np.asarray(look.on_white(png).resize((2212, 2212), Image.LANCZOS))
    alpha = ((im.min(2) < 243) & (im.max(2) > 30)).astype(np.uint8) * 255
    Image.fromarray(np.dstack([im, alpha]), 'RGBA').save(to)
    return to


def handed_over(root: Path) -> Path:
    """The job folder as an agent leaves it: order.json, handover/try_1, result.json."""
    job = root / 'job'
    prepare(job, own_photo(root / 'cut.png').read_bytes(), PARAMS, root / 'work_prepare')
    order = json.loads((job / 'order.json').read_text())
    assert order == ORDER, order
    order = {k: v for k, v in order.items() if k in ORDER_FIELDS}
    (job / 'bench/build.py').write_text(SMALL_BUILD.format(example=str(RG230 / 'build.py')), encoding='utf-8')
    (job / 'bench/reading.yaml').write_text(READING, encoding='utf-8')
    (job / 'bench/sizes.yaml').write_text(SIZES, encoding='utf-8')
    shop = Workshop(job / 'bench', sandbox=False)
    hand_over = Handover(shop, job / 'photo.png', order, job / 'handover', lambda *a: VERDICT)
    rep = hand_over('the worked example, for the adapter test')
    assert rep['accepted'], rep['reasons']
    (job / 'result.json').write_text(json.dumps({'status': 'delivered', 'folder': rep['folder']}), encoding='utf-8')
    return job


def apps_refusal(result: dict, files: list[dict]) -> str | None:
    """web/lib/engineReports.ts whyNotForSale, the app's own code, on this report."""
    source = (ROOT / 'web/lib/engineReports.ts').read_text(encoding='utf-8')
    types = (ROOT / 'web/lib/types.ts').read_text(encoding='utf-8')
    rule = re.search(r'export const MIN_RENDERS.*?(?=^function finishBuild)', source, re.S | re.M).group(0)
    weights = re.search(r'^(export )?const WEIGHT_VERSIONS.*?;\n', types, re.S | re.M).group(0)
    with tempfile.TemporaryDirectory() as d:
        script = Path(d) / 'rule.mts'
        script.write_text((weights + rule).replace('export ', '') + 'const [b, f] = JSON.parse(process.argv[2]);\n'
                          'console.log(JSON.stringify(whyNotForSale(b, f)));\n', encoding='utf-8')
        out = subprocess.run(['node', '--experimental-strip-types', str(script), json.dumps([result, files])],
                             capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def serve(params: dict, photo_bytes: bytes) -> tuple[LoopbackApp, str]:
    """The stand-in app holding one build order."""
    server = LoopbackApp()
    run = server.offer('build', photo_bytes, params)
    os.environ.update(ENGINE_APP_URL=server.url, ENGINE_CALLBACK_SECRET=server.secret)
    return server, run


def prepare(job: Path, photo_bytes: bytes, params: dict, work: Path) -> None:
    _, run = serve(params, photo_bytes)
    C.main(['prepare', '--run-id', run, '--job-dir', str(job), '--work', str(work)])


def deliver(job: Path, params: dict, work: Path) -> tuple[LoopbackApp, dict]:
    """`contract.py deliver` against the stand-in app -> (the app, its final report)."""
    server, run = serve(params, (job / 'photo.png').read_bytes())
    work.mkdir(parents=True, exist_ok=True)
    C.deliver(C.App(run, work=work), job, work)
    return server, server.reports[-1]


def refused(job: Path, params: dict, work: Path, *said: str) -> None:
    try:
        deliver(job, params, work)
    except SystemExit as e:
        assert all(w in str(e) for w in said), e
    else:
        raise AssertionError(f'delivered, and should have been refused: {said}')


def with_pictures(job: Path) -> None:
    """The recommended file's catalogue pictures, for a test that takes them as given: it may run on a job of its own."""
    if not (job / 'handover/try_1/catalogue/recommended/drawn.sha256').is_file():
        H.render(job, 'recommended')


def test_a_handed_over_folder_is_a_delivery_the_app_sells(job: Path, root: Path):
    refused(job, PARAMS, root / 'unrendered', 'catalogue renders')        # the workshop's pictures are never sold
    drawn = H.render(job, 'recommended')
    # RJ-01: one 4000 px hero, the rest at the catalogue's size; all at 4000 did not fit the time
    used = {f.stem: json.loads(f.read_text())['preset'] for f in (drawn / 'with_stones').glob('*.json')
            if f.name != 'render_report.json'}
    assert used.pop('hero') == 'final' and used and set(used.values()) == {'catalogue'}, used
    for folder in ('standard', 'lightweight'):                # both keep their seats, and the pictures asked them
        assert json.loads((job / 'handover/try_1' / folder / 'seats.json').read_text()), folder
    seats = json.loads((drawn / 'render_report.json').read_text())['seats']
    assert seats['stones_placed'] == 1 and not seats['empty_seats'] and 'record_line' not in seats, seats
    server, report = deliver(job, PARAMS, root / 'work')
    assert report['status'] == 'done', report
    result, files = report['result'], report['files']
    assert apps_refusal(result, files) is None
    assert len(result['renders']) >= C.MIN_RENDERS and all(n.startswith('with_stones_') for n in result['renders'])
    assert result['renders_metal_only'] and all(n.startswith('metal_only_') for n in result['renders_metal_only'])
    assert all(server.files[f['name']] for f in files), 'every file the report names is uploaded'
    names = {f['name'] for f in files}
    assert {'comparison_photo.png', 'comparison_front.png'} <= names
    assert not any(n.startswith('comparison_') for n in result['renders'] + result['renders_metal_only'])

    rep = json.loads((job / 'handover/try_1/handover.json').read_text())
    light = rep['lightweight']['weight']['cast_g']
    for karat in ('14k', '18k', '21k', '22k'):
        assert result['weights'][karat]['lightest']['g'] < result['weights'][karat]['recommended']['g']
    assert abs(result['weights']['18k']['recommended']['g'] - rep['measured']['grams']) < 0.01
    assert abs(result['weights']['18k']['lightest']['g'] - light) < 0.01

    versions = result['versions']
    assert result['deliverables'] == versions['recommended'] != versions['lightest']
    assert set(versions['lightest'].values()) <= names
    assert result['factory_page'] in names and result['comparison'] in names
    a_change_round_starts_from_it(job, server, root)
    a_factory_report_is_checked_against_it(server, result, root)

    # the customer who ordered the lighter version gets its files, and renders of that file
    lightest = PARAMS | {'weight_version': 'lightest'}
    refused(job, lightest, root / 'unrendered_light', 'catalogue renders')
    H.render(job, 'lightest')
    _, report = deliver(job, lightest, root / 'work_light')
    assert report['status'] == 'done', report
    assert report['result']['deliverables'] == report['result']['versions']['lightest']
    print('ok test_a_handed_over_folder_is_a_delivery_the_app_sells')


def a_change_round_starts_from_it(job: Path, delivered: LoopbackApp, root: Path) -> None:
    """The app sends the next round with what the last delivery saved: the accepted piece is on the bench again, and the
    older pipeline, should it take the design up, leaves it there."""
    saved = delivered.files['work.zip']
    server = LoopbackApp()
    params = PARAMS | {'changes': [{'id': 'c1', 'text': 'thinner scrolls', 'latest': True}]}
    run = server.offer('build', (job / 'photo.png').read_bytes(), params, saved_files=[
        {'name': 'work.zip', 'sha256': hashlib.sha256(saved).hexdigest(), 'url': f'{server.url}/saved'}])
    server.public['saved'] = saved
    os.environ.update(ENGINE_APP_URL=server.url, ENGINE_CALLBACK_SECRET=server.secret)
    again = root / 'round_2'
    C.main(['prepare', '--run-id', run, '--job-dir', str(again), '--work', str(root / 'work_round_2')])
    attempt = job / 'handover/try_1'
    for name in ('build.py', 'reading.yaml'):
        assert (again / 'bench' / name).read_bytes() == (attempt / name).read_bytes(), name
    told = handbook.order_text(json.loads((again / 'order.json').read_text()))     # and the agent is told of them
    assert 'build.py' in told and 'accepted' in told and '`brief`' in told, told
    assert json.loads((again / 'order.json').read_text())['wishes'] == ['thinner scrolls']

    work = root / 'older'
    (work / 'build/accepted').mkdir(parents=True)
    (work / 'build/accepted/build.py').write_text('x')
    saved_work.same_order(work, 'another order')
    assert (work / 'build/accepted/build.py').is_file()
    assert saved_work.archive('build', work, paid_only=True)[0] is not None


def a_factory_report_is_checked_against_it(delivered: LoopbackApp, result: dict, root: Path) -> None:
    """field_report gets what the app keeps of a delivery, the STL and job_report.json, and measures the ordered size."""
    kept = root / 'reported'
    kept.mkdir()
    for name in (result['deliverables']['stl'], 'job_report.json'):
        (kept / name).write_bytes(delivered.files[name])
    said = FR.validate({'report_id': 'a1b2c3d4-0001', 'category': 'size_wrong', 'piece': 'ring'})
    found = FR.run(said, kept)
    assert found['caught'] == 'file_in_tolerance', (found['caught'], found['candidate'])


def copy_of(job: Path, to: Path) -> Path:
    shutil.copytree(job, to)
    return to


def test_a_folder_that_is_not_what_was_signed_off_is_refused(job: Path, root: Path):
    us9 = {'size': {'kind': 'ring', 'system': 'US', 'value': '9', 'inner_diameter_mm': 18.95}}
    for wrong in ({'gold_colour': 'white'}, {'karat': '14k'}, us9):
        refused(job, PARAMS | wrong, root / 'refused', 'not this order')

    edited = copy_of(job, root / 'edited')                    # order.json rewritten after the hand-over to fit
    order = json.loads((edited / 'order.json').read_text()) | {'inner_diameter_mm': 18.95}
    (edited / 'order.json').write_text(json.dumps(order))
    refused(edited, PARAMS | us9, root / 'refused', 'changed after')

    heavier, moved = copy_of(job, root / 'heavier'), copy_of(job, root / 'moved')
    for folder, change in ((heavier, lambda m: m.apply_scale(1.1)), (moved, lambda m: m.apply_translation((1, 0, 0)))):
        stl = next((folder / 'handover/try_1/standard').glob('*.stl'))
        mesh = trimesh.load(stl, force='mesh')
        change(mesh)
        mesh.export(stl)
        refused(folder, PARAMS, root / 'refused', 'changed after')

    held = copy_of(job, root / 'held')          # an open camera line holds the piece for a person
    with_pictures(held)                         # a delivery is composed before it is held: it needs the pictures
    signed = held / 'handover/try_1/standard/sign_off.json'
    said = json.loads(signed.read_text())
    said['remarks'] = [*said['remarks'], 'OPEN: camera not proven: the outline is off']
    signed.write_text(json.dumps(said))
    _, report = deliver(held, PARAMS, root / 'work_held')
    assert report['status'] == 'finalizing' and not report['files'], report          # nothing is sold
    assert report['message'].startswith('OPEN: camera not proven'), report

    lone = copy_of(job, root / 'lone')
    told = lone / 'handover/try_1/handover.json'
    rep = json.loads(told.read_text()) | {'lightweight': None, 'lightweight_reason': 'nothing comes out of it'}
    told.write_text(json.dumps(rep))
    refused(lone, PARAMS, root / 'refused', 'lightweight', 'nothing comes out of it')
    print('ok test_a_folder_that_is_not_what_was_signed_off_is_refused')


def test_pictures_that_run_out_of_time_keep_the_stl(job: Path, root: Path):
    """RJ-01: a render that outlasts its time is stopped, with Blender, and said; the signed-off files stay."""
    slow = copy_of(job, root / 'slow')
    shutil.rmtree(slow / 'handover/try_1/catalogue', ignore_errors=True)          # none may be there to begin with
    stl = next((slow / 'handover/try_1/standard').glob('*.stl'))
    signed, real, mark = stl.read_bytes(), R.render_job, root / 'blender.pid'

    def never_ends(*a, **k):
        child = subprocess.Popen(['sleep', '600'])      # Blender is a process of its own: it must stop too
        mark.write_text(str(child.pid))
        child.wait()

    R.render_job = never_ends
    try:
        began = time.time()
        try:
            H.render(slow, 'recommended', by=began + 5)
        except H.PicturesLate as e:
            assert 'time' in str(e), e
        else:
            raise AssertionError('the pictures outlasted their time and nothing said so')
    finally:
        R.render_job = real
    assert time.time() - began < 60
    assert not os.path.exists(f'/proc/{mark.read_text()}/cwd'), 'the render process is still running'
    assert stl.read_bytes() == signed
    assert not list(slow.rglob('drawn.sha256')), 'an unfinished set must not be sold as drawn'
    print('ok test_pictures_that_run_out_of_time_keep_the_stl')


def test_the_order_goes_in_as_the_customer_left_it(root: Path):
    """A picked variation's picture is the photo; a change that is an order field is applied, any other goes as written."""
    server = LoopbackApp()
    picture = photo(root / 'variation.png').read_bytes()
    server.public['variation'] = picture
    params = {'piece_type': 'bangle', 'karat': '21k', 'gold_colour': None, 'stone_type': None,
              'weight_version': 'lightest', 'size': {'kind': 'length', 'value': '18', 'unit': 'cm'},
              'variation': {'id': 'v1', 'image_url': f'{server.url}/variation', 'spec': None},
              'changes': [{'id': 'c1', 'text': 'white gold', 'latest': True},
                          {'id': 'c2', 'text': 'add a second row of leaves', 'latest': True}]}
    run = server.offer('build', b'the first photo', params)
    server.public['variation'] = picture
    os.environ.update(ENGINE_APP_URL=server.url, ENGINE_CALLBACK_SECRET=server.secret)
    job = root / 'ordered'
    C.main(['prepare', '--run-id', run, '--job-dir', str(job), '--work', str(root / 'work_ordered')])
    order = json.loads((job / 'order.json').read_text())
    assert abs(order.pop('inner_diameter_mm') - 180 / math.pi) < 0.01
    assert order == {'kind': 'bracelet', 'bangle': True, 'karat': '21k', 'colour': 'white', 'stone': 'cz',
                     'wishes': ['add a second row of leaves']}, order
    assert (job / 'bench/photo.png').is_file()
    assert Image.open(job / 'photo.png').tobytes() == Image.open(io.BytesIO(picture)).tobytes()
    os.environ['ENGINE_CALLBACK_SECRET'] = server.secret                    # main() takes it out of the environment
    try:
        C.main(['prepare', '--run-id', run, '--job-dir', str(job), '--work', str(root / 'work_ordered')])
    except SystemExit as e:
        assert 'already' in str(e), e
    else:
        raise AssertionError('a worked folder was silently kept for another order')
    print('ok test_the_order_goes_in_as_the_customer_left_it')


def test_a_job_that_did_not_deliver_is_never_a_refusal_to_the_customer(root: Path):
    ends = (({'status': 'needs_better_photo', 'needed': 'the sides of the ring do not show'}, 'needs_attention'),
            ({'status': 'cannot_be_made', 'needed': 'x' * 400}, 'cannot_be_made'),
            ({'status': 'not_finished', 'why': 'the allowance is used up'}, 'cannot_be_made'),
            ({'status': 'standard_only', 'folder': 'handover/try_1'}, 'finalizing'))
    for n, (made, said) in enumerate(ends):
        job = root / f'ended_{n}'
        job.mkdir()
        photo(job / 'photo.png')
        (job / 'result.json').write_text(json.dumps(made))
        _, report = deliver(job, PARAMS, root / f'work_ended_{n}')
        assert report['status'] == said and not report.get('files'), (made['status'], report)
        if said == 'needs_attention':
            assert report['message'] == made['needed'] and report['result']['needs_attention']['photo'] is True
        else:
            assert report['result']['finalizing']['eta_minutes'] > 0 and 0 < len(report['message']) <= 300
    assert 'lightweight' in report['message'], 'what is still owed is said'
    print('ok test_a_job_that_did_not_deliver_is_never_a_refusal_to_the_customer')


def test_a_form_bought_for_a_design_is_booked_and_never_bought_again(root: Path):
    """However the job ended, what it bought is booked, comes back to the next job of the design, and counts to its cap."""
    job = root / 'bought'
    (job / 'forms').mkdir(parents=True)
    photo(job / 'photo.png')
    (job / 'result.json').write_text(json.dumps({'status': 'not_finished', 'why': 'the allowance is used up'}))
    (job / 'forms/0123456789abcdef.task.json').write_text(json.dumps({'task_id': 't-1'}))
    (job / 'forms/0123456789abcdef.glb').write_bytes(b'form')
    server, report = deliver(job, PARAMS, root / 'work_bought')
    assert 'tripo/forms/0123456789abcdef.task.json' in server.booked[-1], server.booked
    assert [f['name'] for f in report['files']] == ['work.zip'], report

    saved = server.files['work.zip']
    again = LoopbackApp()
    run = again.offer('build', (job / 'photo.png').read_bytes(), PARAMS | {'karat': '21k'}, records=server.booked[-1],
                      saved_files=[{'name': 'work.zip', 'sha256': hashlib.sha256(saved).hexdigest(), 'url': f'{again.url}/saved'}])
    again.public['saved'] = saved
    os.environ.update(ENGINE_APP_URL=again.url, ENGINE_CALLBACK_SECRET=again.secret)
    C.main(['prepare', '--run-id', run, '--job-dir', str(root / 'next'), '--work', str(root / 'work_next')])
    assert (root / 'next/forms/0123456789abcdef.glb').read_bytes() == b'form'
    assert Forms(root / 'next/forms').bought() == {'0123456789abcdef'}
    print('ok test_a_form_bought_for_a_design_is_booked_and_never_bought_again')


class Scripted:
    """Stands where the model stands: each turn is the next list of tool calls, a dollar apiece; None is a lost machine."""
    name, until = 'scripted', None

    def __init__(self, *turns):
        self.turns, self.meter, self.seen = list(turns), Meter((0, 0, 0)), []

    def say(self, messages, system, tools=(), schema=None, max_tokens=0):
        self.seen.append(len(messages))
        if not self.turns:                                   # the hand-over answers last: say why it was refused
            last = ' | '.join(t['text'] for t in messages[-1]['content'][-1]['content'] if t['type'] == 'text')
            raise AssertionError(f'asked for one turn more; the last answer: {last[:4000]}')
        calls = self.turns.pop(0)
        if calls is None:
            raise RuntimeError('the machine is lost')
        self.meter.dollars += 1
        return {'content': [{'type': 'tool_use', 'id': f'c{len(messages)}_{i}', 'name': name, 'input': given}
                            for i, (name, given) in enumerate(calls)], 'stop_reason': 'tool_use', 'usage': {}}


def build_run(root: Path, name: str, model, **saved) -> tuple[LoopbackApp, dict]:
    server = LoopbackApp()
    saved_zip, picture = saved.pop('zip', None), saved.pop('picture', None)
    if saved_zip:
        saved['saved_files'] = [{'name': 'work.zip', 'sha256': hashlib.sha256(saved_zip).hexdigest(), 'url': f'{server.url}/saved'}]
        server.public['saved'] = saved_zip
    run = server.offer('build', picture or photo(root / 'cut.png').read_bytes(), PARAMS, **saved)
    os.environ.update(ENGINE_APP_URL=server.url, ENGINE_CALLBACK_SECRET=server.secret, ENGINE_AGENT_BUILD='on')
    work = root / name
    work.mkdir()
    out = C.run_stage(C.App(run, work=work), work, model=model)
    os.environ.pop('ENGINE_AGENT_BUILD')
    return server, out


def test_a_replaced_run_makes_no_more_model_calls(root: Path):
    """The customer started again while the agent worked: the app says so, and the next turn is never asked."""
    servers, offer = [], LoopbackApp.offer

    def offered(self, *a, **k):
        servers.append(self)
        return offer(self, *a, **k)

    class Replaced(Scripted):
        def say(self, *a, **k):
            got = super().say(*a, **k)
            servers[-1].current = False
            return got

    turn = [('write', {'path': 'reading.yaml', 'text': READING})]
    model, LoopbackApp.offer = Replaced(turn, turn), offered
    try:
        build_run(root, 'replaced', model)
    except C.NotCurrent:
        pass
    else:
        raise AssertionError('the replaced run went on')
    finally:
        LoopbackApp.offer = offer
        os.environ.pop('ENGINE_AGENT_BUILD', None)
    assert len(model.seen) == 1, f'{len(model.seen)} turns were paid for'
    print('ok test_a_replaced_run_makes_no_more_model_calls')


def test_late_pictures_end_the_run_as_finalizing_with_the_piece_kept(root: Path):
    """JB-05: the files are checked and stamped and the piece saved before the drawing, which gets the run's limit."""
    seen = []

    def late(job_dir, version, by=None):
        seen.append(('drawn', by))
        raise H.PicturesLate('the recommended pictures are not finished; the signed-off files are kept')

    real = H.render, H.keep_accepted, L.Job.run, H.signed_off_files
    H.signed_off_files = lambda job_dir, order, size: seen.append(('verified', None))
    events, say = [], C.say
    C.say = lambda event, **k: events.append(event) or say(event, **k)
    H.render, H.keep_accepted = late, lambda job_dir, to: seen.append(('kept', None))
    L.Job.run = lambda self: {'status': 'delivered'}
    began = time.time()
    try:
        _, out = build_run(root, 'late', Scripted())
    finally:
        H.render, H.keep_accepted, L.Job.run, H.signed_off_files = real
        C.say = say
        os.environ.pop('ENGINE_AGENT_BUILD', None)
    assert out['report']['status'] == 'finalizing', out
    assert 'PICTURES_LATE' in events and 'stage_broke' not in events, events
    assert [what for what, _ in seen] == ['verified', 'kept', 'drawn'], seen
    times = json.loads(next((root / 'late').rglob('times.json')).read_text())
    assert times['files_verified_at'].endswith('Z') and 'pictures' in times['seconds'], times
    assert began + PICTURES_SECONDS <= seen[2][1] <= time.time() + PICTURES_SECONDS, seen     # from when they start
    print('ok test_late_pictures_end_the_run_as_finalizing_with_the_piece_kept')


def test_the_record_says_whether_the_accepted_piece_was_opened(root: Path):
    """A change round must edit the accepted piece: the talk log shows whether it was read before it was written over."""
    def talk(name, *calls):
        (root / name / 'log').mkdir(parents=True)
        lines = [{'message': {'role': 'assistant', 'content': [{'type': 'tool_use', 'name': tool, 'input': given}]}}
                 for tool, given in calls]
        (root / name / 'log/talk_1.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in lines))
        return C.accepted_piece_opened(root / name)

    mine = {'path': 'build.py'}
    assert talk('read_first', ('read', mine), ('edit', mine))
    assert not talk('written_over', ('write', mine), ('read', mine))
    assert not talk('never', ('look', {'path': 'photo.png'}))
    print('ok test_the_record_says_whether_the_accepted_piece_was_opened')


def test_what_a_change_round_moved_is_measured_against_the_accepted_file(job: Path, root: Path):
    """The customer sees first what changed without being asked: how much of the surface moved, and where."""
    band = trimesh.creation.annulus(8.0, 9.5, 2.0, sections=128)
    bead = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
    bead.apply_translation((0.0, 9.5, 0.0))
    same, added = H.moved(band, band), H.moved(band, trimesh.util.concatenate([band, bead]))
    assert all(same[k]['share'] == 0 and same[k]['box'] is None for k in ('new_or_moved', 'gone_or_moved')), same
    assert added['gone_or_moved']['share'] == 0 and 0 < added['new_or_moved']['share'] < 0.2, added
    low, high = added['new_or_moved']['box']
    assert low[1] > 8 and high[1] > 10 and -1.1 < low[0] < high[0] < 1.1, 'and it says where'

    (job / 'handover/try_1/sizes.yaml').write_text('- {name: band.width, mm: 2.0}\n')
    H.keep_accepted(job, root / 'kept')                       # the next round needs the accepted file itself
    assert (root / 'kept/sizes.yaml').is_file(), 'and the sizes its build.py takes its figures from'

    stl = next((job / 'handover/try_1/standard').glob('*.stl'))
    assert (root / 'kept/piece.stl').read_bytes() == stl.read_bytes()
    again = root / 'measured'
    shutil.copytree(job, again, symlinks=True)
    shutil.copyfile(root / 'kept/piece.stl', again / 'accepted.stl')
    assert H.moved_since_accepted(again)['new_or_moved']['share'] == 0
    print('ok test_what_a_change_round_moved_is_measured_against_the_accepted_file')


def test_a_slow_step_of_the_agents_build_ends_in_time_with_the_checked_file_kept(job: Path, root: Path):
    """JB-05: pictures that hang are stopped by the run itself at their own limit, counted from when they start
    (#114: a design that took ten hours still gets them); the order comes to us and the record says where the time went."""
    class Delivered:                                                # the agent is done: what it handed over is there
        def __init__(self, folder, *a):
            self.folder = folder

        def run(self):
            shutil.copytree(job / 'handover', self.folder / 'handover')
            shutil.rmtree(self.folder / 'handover/try_1/catalogue', ignore_errors=True)
            attempt = str(self.folder / 'handover/try_1')
            (self.folder / 'result.json').write_text(json.dumps({'status': 'delivered', 'folder': attempt}))
            return {'status': 'delivered'}

    real_job, real_render = L.Job, R.render_job

    def slow(*a, **k):
        subprocess.run(['sleep', '90'])                             # the planted slow step
        return real_render(*a, **k)

    events, said = [], C.say
    C.say = lambda event, **k: (events.append(event), said(event, **k))
    L.Job, R.render_job = Delivered, slow
    real_limit, clock.PICTURES_SECONDS = clock.PICTURES_SECONDS, 40
    os.environ['ENGINE_STARTED_AT'] = str(time.time() - 10 * 3600)
    try:
        began = time.time()
        server, out = build_run(root, 'slow_run', Scripted())
    finally:
        L.Job, R.render_job, C.say = real_job, real_render, said
        clock.PICTURES_SECONDS = real_limit
        os.environ.pop('ENGINE_STARTED_AT')
        os.environ.pop('ENGINE_AGENT_BUILD', None)
    assert 40 <= time.time() - began < 80, f'the run waited {time.time() - began:.0f} s for the slow step'
    assert out['report']['status'] == 'finalizing', out               # never a failure to the customer
    assert 'PICTURES_LATE' in events, events                          # written in the run's log
    with zipfile.ZipFile(io.BytesIO(server.files['work.zip'])) as z:
        names = z.namelist()
        times = json.loads(z.read('agent/times.json'))
    assert any(n.startswith('agent/handover/try_1/standard/') and n.endswith('.stl') for n in names), names
    assert {'photo_check', 'design', 'pictures'} <= set(times['seconds']), times
    assert {'sign_off', 'judge', 'lighter'} <= set(times['hand_overs'][0]), times
    print('ok test_a_slow_step_of_the_agents_build_ends_in_time_with_the_checked_file_kept')


def test_a_hand_over_step_that_hangs_is_stopped_and_taken_up_again(root: Path):
    """#114: no total time ends a design, so a step that hangs has its own limit. The run ends for us to see, the job
    is not closed, and the next run goes on from the last kept turn without paying for it again."""
    from jeweller import handover
    real = (Handover.check, L.Workshop._lessons_written, L.Workshop._unused, getattr(handover, 'STEP_MINUTES', None))

    def never_signs(self, out, notes):
        shutil.copy(self.workshop.folder / 'build.py', out / 'build.py')    # the real check does this first
        with self._timed('sign_off'):
            subprocess.run(['sleep', '120'])                        # the planted slow step

    Handover.check, L.Workshop._lessons_written, L.Workshop._unused = never_signs, lambda self: None, lambda self: None
    handover.STEP_MINUTES = 5 / 60
    turns = [[('write', {'path': 'build.py', 'text': 'x = 1'})], [('hand_over', {'notes': ''})]]
    try:
        began = time.time()
        first, out = build_run(root, 'hung', Scripted(*turns))
        assert time.time() - began < 80, f'the run waited {time.time() - began:.0f} s for the hung step'
        assert out['report']['status'] == 'finalizing', out      # never a failure to the customer, and we are alerted
        told = [r.get('message') or '' for r in first.reports if r.get('status') == 'finalizing']
        assert told and 'sign_off' in told[-1], first.reports
        with zipfile.ZipFile(io.BytesIO(first.files['work.zip'])) as z:
            names = set(z.namelist())
        assert {'agent/bench/build.py', 'agent/state.json'} <= names and 'agent/result.json' not in names, names

        # the same saved work, on a machine where the step ends: the hand-over asked for is made, then the job goes on
        Handover.check = lambda self, out, notes: {'accepted': False, 'reasons': ['checked']}
        again = Scripted([('stop', {'reason': 'unsafe', 'needed': 'enough'})])
        _, out = build_run(root, 'hung_again', again, zip=first.files['work.zip'])
    finally:
        Handover.check, L.Workshop._lessons_written, L.Workshop._unused = real[:3]
        handover.STEP_MINUTES = real[3]
        os.environ.pop('ENGINE_AGENT_BUILD', None)
    result = json.loads((root / 'hung_again/build/agent/result.json').read_text())
    assert again.seen == [5] and result['turns'] == 3 and result['dollars'] == 3, (again.seen, result)
    talk = (root / 'hung_again/build/agent/log/talk_1.jsonl').read_text()
    assert 'checked' in talk and 'workshop itself failed' not in talk, talk[-2000:]
    print('ok test_a_hand_over_step_that_hangs_is_stopped_and_taken_up_again')


def test_a_mistyped_setting_is_not_taken_for_off():
    os.environ['ENGINE_AGENT_BUILD'] = 'yes'
    try:
        C.agent_build_on()
    except ValueError:
        print('ok test_a_mistyped_setting_is_not_taken_for_off')
    else:
        raise AssertionError('a mistyped setting chose a builder')
    finally:
        os.environ.pop('ENGINE_AGENT_BUILD')


def test_the_agents_build_goes_on_after_a_lost_run_and_pays_nothing_twice(root: Path):
    bought = []

    def buy(picture, name, folder):
        bought.append(name)
        (folder / f'{name}.task.json').write_text(json.dumps({'task_id': 't-1'}))
        sys.modules['tripo_generate'].keep_records()                 # what tripo_generate does before it sends
        assert f'tripo/forms/{name}.task.json' in server_booked(), 'bought before it was booked'
        shutil.copy(ROOT / 'engine/test_handed_over.py', folder / f'{name}.glb')

    servers = []
    server_booked = lambda: servers[-1].booked[-1]
    real, offer, workshop, judge = L.Forms, LoopbackApp.offer, L.Workshop, L.judge
    L.judge = lambda *a: VERDICT

    def offered(self, *a, **k):
        servers.append(self)
        return offer(self, *a, **k)

    L.Forms, LoopbackApp.offer = functools.partial(Forms, buy=buy), offered
    # as the fixture below: the worked example this build reads lies outside what the sandbox shows an agent
    L.Workshop = lambda folder, hide, sandbox, **k: workshop(folder, hide, False, **k)
    try:
        with tempfile.TemporaryDirectory() as d:          # the hand-over asks for the brief's pages to have been opened
            (said := Path(d) / 'reading.yaml').write_text(READING)
            pages = brief.skill_pages(reading.load(said))
            pointed = re.findall(r'^- \(not quoted, read there\) (.+?): ', brief.brief(reading.load(said)), re.M)
            pages = [*pages, *(p for p in pointed if (ROOT / p).is_file() and not p.endswith('.py') and p not in pages)]
            found = {s.key: know.ask(s.question, limit=searches.ANSWERS) for s in searches.questions(reading.load(said))}
        places = {key: facts[0].where.rsplit(':', 1) for key, facts in found.items() if facts}    # the gate's searches
        applied = json.dumps({key: f'{path}:{line} the gauge this line gives' for key, (path, line) in places.items()})
        write = [('write', {'path': 'build.py', 'text': SMALL_BUILD.format(example=str(RG230 / 'build.py'))}),
                 ('write', {'path': 'sizes.yaml', 'text': SIZES}),
                 ('write', {'path': 'reading.yaml', 'text': READING}),
                 ('brief', {}), *(('read', {'path': page}) for page in pages),
                 ('knows', {}), *(('read', {'path': path, 'first_line': int(line), 'lines': 1})
                                  for path, line in places.values()),
                 ('write', {'path': 'applied.yaml', 'text': applied}),
                 ('form', {'picture': 'photo.png', 'path': 'form.glb'})]
        picture = own_photo(root / 'small.png').read_bytes()
        first, out = build_run(root, 'first', Scripted(write, None), picture=picture)
        assert out['report']['status'] == 'finalizing', (out, first.finished)
        assert len(bought) == 1 and first.booked, bought
        again = Scripted([('form', {'picture': 'photo.png', 'path': 'form.glb'}),
                          ('write', {'path': 'lessons.yaml', 'text': '[]'}),
                          ('brief', {}),                                  # no hand-over without it and its pages
                          *(('read', {'path': f'agent/skills/{n}.md'}) for n in ('shanks', 'stones', 'heads')),
                          ('hand_over', {'notes': 'the worked example'})])
        second, out = build_run(root, 'second', again, records=first.booked[-1], zip=first.files['work.zip'], picture=picture)
    finally:
        L.Forms, LoopbackApp.offer, L.Workshop, L.judge = real, offer, workshop, judge
    assert out['report']['status'] == 'done', (out, (root / 'second/engine.log').read_text()[-3000:])
    assert len(bought) == 1, bought
    assert again.seen[0] > 1, 'the first turn was paid for again'
    with zipfile.ZipFile(io.BytesIO(second.files['work.zip'])) as kept:       # both runs' cost, in the saved work
        cost = json.loads(kept.read(next(n for n in kept.namelist() if n.endswith('/cost.json'))))
    assert cost['model']['designer']['calls'] == 3 and cost['outcome'] == 'delivered', cost
    assert cost['sketch_3d']['count'] == 1 and cost['machine_minutes'] > 0 and cost['piece']['kind'], cost
    stages = [r['stage'] for r in second.reports if 'stage' in r]
    assert stages[0] == 'building' and stages[-1] == 'pictures', second.reports
    result = json.loads((root / 'second/build/agent/result.json').read_text())
    assert result['turns'] == 2 and result['dollars'] >= 2, result   # one bill, the lost run's turn in it
    print('ok test_the_agents_build_goes_on_after_a_lost_run_and_pays_nothing_twice')


def small_pictures() -> None:
    for name in ('final', 'catalogue'):
        R.PRESETS[name] = R.PRESETS[name] | {'size': 512, 'samples': 8}


if __name__ == '__main__':     # the tests that take a finished job run in test_handed_over_folder.py: too long together
    small_pictures()
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        test_the_order_goes_in_as_the_customer_left_it(root)
        test_a_job_that_did_not_deliver_is_never_a_refusal_to_the_customer(root)
        test_a_form_bought_for_a_design_is_booked_and_never_bought_again(root)
        test_the_agents_build_goes_on_after_a_lost_run_and_pays_nothing_twice(root)
        test_a_replaced_run_makes_no_more_model_calls(root)
        test_a_hand_over_step_that_hangs_is_stopped_and_taken_up_again(root)
        test_late_pictures_end_the_run_as_finalizing_with_the_piece_kept(root)
        test_the_record_says_whether_the_accepted_piece_was_opened(root)
        test_a_mistyped_setting_is_not_taken_for_off()
