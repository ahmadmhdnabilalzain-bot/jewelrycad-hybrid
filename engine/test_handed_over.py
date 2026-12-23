"""engine/handed_over.py: a job folder the jeweller agent handed over reaches the app as a delivery it sells.

The folder is made here by the real hand-over (engine/jeweller/handover.py) from the public worked example
agent/pieces/rg230, with its stone: the checker builds it, measures it and writes both versions. Only the judge's
verdict is written down, because it is a model. It needs Blender and Node 22.6 or newer.

    PYTHONPATH=engine uv run python engine/test_handed_over.py
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

import contract as C
from jeweller.handover import Handover
from jeweller.loop import new_job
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
# the worked example's build(), with the two lines an agent adds: what it built, and a lighter version (a thinner band)
BUILD = """import importlib.util
from dataclasses import replace

_spec = importlib.util.spec_from_file_location('rg230', {example!r})
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def build(photo, light=False):
    if light:
        band = m.wires.RingBand
        m.wires.RingBand = lambda bore, **k: band(bore, **k | {{'thickness': 0.9, 'back_thickness': 0.95}})
    return replace(m.build(photo), built=(('shank.plain', 1), ('head.bezel', 1)))
"""
VERDICT = {'same_piece': True, 'differences': [], 'workmanship': 'good', 'worst_difference': ''}


def photo(to: Path) -> Path:
    """The example's photo: the left half of its committed sheet (bench.look.sheet pastes it at 980/2212), cut out."""
    half = Image.open(RG230 / 'sheet.jpg').convert('RGB').crop((10, 48, 990, 1040))
    im = np.asarray(half.resize((2212, round(992 * 2212 / 980)), Image.LANCZOS))
    alpha = ((im.min(2) < 243) & (im.max(2) > 30)).astype(np.uint8) * 255
    Image.fromarray(np.dstack([im, alpha]), 'RGBA').save(to)
    return to


def handed_over(root: Path) -> Path:
    """The job folder as an agent leaves it: order.json, handover/try_1, result.json."""
    job = new_job(root / 'job', photo(root / 'cut.png'), ORDER)
    (job / 'bench/build.py').write_text(BUILD.format(example=str(RG230 / 'build.py')), encoding='utf-8')
    (job / 'bench/reading.yaml').write_text(READING, encoding='utf-8')
    shop = Workshop(job / 'bench', sandbox=False)
    hand_over = Handover(shop, job / 'photo.png', ORDER, job / 'handover', lambda *a: VERDICT)
    rep = hand_over('the worked example, for the adapter test')
    assert rep['accepted'], rep['reasons']
    (job / 'result.json').write_text(json.dumps({'status': 'delivered', 'folder': rep['folder']}), encoding='utf-8')
    return job


def apps_refusal(result: dict, files: list[dict]) -> str | None:
    """web/lib/engineReports.ts whyNotForSale, the app's own code, on this report."""
    source = (ROOT / 'web/lib/engineReports.ts').read_text(encoding='utf-8')
    rule = re.search(r'export const MIN_RENDERS.*?^}\n', source, re.S | re.M).group(0)
    with tempfile.TemporaryDirectory() as d:
        script = Path(d) / 'rule.mts'
        script.write_text(rule.replace('export ', '') + 'const [b, f] = JSON.parse(process.argv[2]);\n'
                          'console.log(JSON.stringify(whyNotForSale(b, f)));\n', encoding='utf-8')
        out = subprocess.run(['node', '--experimental-strip-types', str(script), json.dumps([result, files])],
                             capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def deliver(job: Path, params: dict, work: Path) -> tuple[LoopbackApp, dict]:
    """`contract.py deliver` against the stand-in app -> (the app, its final report)."""
    server = LoopbackApp()
    run = server.offer('build', (job / 'photo.png').read_bytes(), params)
    os.environ.update(ENGINE_APP_URL=server.url, ENGINE_CALLBACK_SECRET=server.secret)
    work.mkdir(parents=True, exist_ok=True)
    C.deliver(C.App(run, work=work), job, work)
    return server, server.reports[-1]


def test_a_handed_over_folder_is_a_delivery_the_app_sells(job: Path, root: Path):
    server, report = deliver(job, PARAMS, root / 'work')
    assert report['status'] == 'done', report
    result, files = report['result'], report['files']
    assert apps_refusal(result, files) is None
    assert len(result['renders']) >= C.MIN_RENDERS
    assert result['pictures'] == 'workshop' and any('workshop' in n for n in result['checks']['notes'])
    main = Image.open(io.BytesIO(server.files[result['renders'][0]]))
    assert main.convert('RGBA').getpixel((2, 2)) == (255, 255, 255, 255), 'a see-through picture previews black'
    assert all(server.files[f['name']] for f in files), 'every file the report names is uploaded'

    rep = json.loads((job / 'handover/try_1/handover.json').read_text())
    light = rep['lightweight']['weight']['cast_g']
    for karat in ('14k', '18k', '21k', '22k'):
        assert set(result['weights'][karat]) == {'recommended', 'lightest'}
        assert result['weights'][karat]['lightest']['g'] < result['weights'][karat]['recommended']['g']
    assert abs(result['weights']['18k']['recommended']['g'] - rep['measured']['grams']) < 0.01
    assert abs(result['weights']['18k']['lightest']['g'] - light) < 0.01

    names = {f['name'] for f in files}
    versions = result['versions']
    assert result['deliverables'] == versions['recommended'] != versions['lightest']
    assert set(versions['lightest'].values()) <= names
    assert result['factory_page'] in names and result['comparison'] in names

    # the customer who ordered the lighter version gets its files
    _, report = deliver(job, PARAMS | {'weight_version': 'lightest'}, root / 'work_light')
    assert report['status'] == 'done', report
    assert report['result']['deliverables'] == report['result']['versions']['lightest']
    print('ok test_a_handed_over_folder_is_a_delivery_the_app_sells')


def test_a_folder_that_is_not_this_order_is_refused(job: Path, root: Path):
    for wrong in ({'gold_colour': 'white'}, {'karat': '14k'},
                  {'size': {'kind': 'ring', 'system': 'US', 'value': '9', 'inner_diameter_mm': 18.95}}):
        try:
            deliver(job, PARAMS | wrong, root / 'refused')
        except SystemExit as e:
            assert 'not this order' in str(e), e
        else:
            raise AssertionError(f'delivered against {wrong}')
    changed = root / 'changed'
    shutil.copytree(job, changed)
    stl = next((changed / 'handover/try_1/standard').glob('*.stl'))
    import trimesh
    mesh = trimesh.load(stl, force='mesh')
    mesh.apply_scale(1.1)
    mesh.export(stl)
    try:
        deliver(changed, PARAMS, root / 'refused')
    except SystemExit as e:
        assert 'weighs' in str(e), e
    else:
        raise AssertionError('delivered a file the checker never saw')
    print('ok test_a_folder_that_is_not_this_order_is_refused')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        job = handed_over(root)
        test_a_handed_over_folder_is_a_delivery_the_app_sells(job, root)
        test_a_folder_that_is_not_this_order_is_refused(job, root)
