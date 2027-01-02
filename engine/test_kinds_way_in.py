"""Every kind of piece has a way from the order to the hand-over, and a faulty one is refused.

One plain planted piece a kind: the app's order (handed_over.order_of) -> a cut-out photo -> bench.start -> the agent's
hand-over (jeweller/handover.py, with the sign-off of both weights) -> handed_over.signed_off_files. Only the judge's
verdict is written down, because it is a model. Needs Blender.

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_way_in.py [name ..]

One file per few kinds, for the CI shards: test_kinds_way_in_b.py and on take their harness from here.
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import handed_over as H  # noqa: E402
from bench import start  # noqa: E402
from jeweller.__main__ import order_arguments  # noqa: E402
from jeweller.handover import Handover  # noqa: E402
from jeweller.loop import ORDER_FIELDS  # noqa: E402
from jeweller.workshop import Workshop  # noqa: E402

GOLD = (210, 170, 80, 255)
VERDICT = {'same_piece': True, 'differences': [], 'workmanship': 'good', 'worst_difference': '', 'models': []}


def reading(kind: str) -> str:
    return (f'kind: {kind}\nworn: as the kind is\nmetal: 18k yellow\nsize: as ordered\nelements:\n'
            '  - {name: shank.plain, count: 1, technique: plain, role: main}\n')


def photo(to: Path, draw) -> None:
    im = Image.new('RGBA', (800, 800), (0, 0, 0, 0))
    draw(ImageDraw.Draw(im))
    im.save(to)


def circle(cx: float, cy: float, r: float, from_deg: float = 0.0, to_deg: float = 360.0, n: int = 720) -> list:
    a = np.radians(np.linspace(from_deg, to_deg, n, endpoint=to_deg - from_deg < 360))
    return np.round(np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)]), 3).tolist()


FACES = [circle(220, 420, 120), circle(580, 420, 120)]
BAR = [circle(130, 400, 30, 90, 270, 120) + circle(670, 400, 30, -90, 90, 120)]


def drawn(outlines: list, holes: list = (), thick: float = 2.5) -> tuple:
    """(how to draw the cut-out, the elements.yaml the agent writes from it: the same outlines, finely)."""
    def draw(d) -> None:
        for q in outlines:
            d.polygon([tuple(p) for p in q], fill=GOLD)
        for q in holes:
            d.polygon([tuple(p) for p in q], fill=(0, 0, 0, 0))
    said = [{'name': f'body_{i}', 'shape': 'plate', 'points': q, 'holes': list(holes) if i == 0 else [], 'thick_mm': thick}
            for i, q in enumerate(outlines)]
    return draw, yaml.safe_dump({'elements': said})


# what the agent adds to bench.start's draft: how many stones the photo shows and what it built. `extra` is the kind's own
BUILD = """import importlib.util
from dataclasses import replace

from bench import look, sizes

_spec = importlib.util.spec_from_file_location('draft', __file__.replace('build.py', 'draft.py'))
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def build(photo):
    for name in ('thinnest wall', '{long}', 'target weight'):
        sizes.size(name)
    made = m.build(photo)
    made = replace(made, photo_stones=[], built=(('shank.plain', 1),),
                   element_metal=(('shank.plain', made.metal),),
                   camera=replace(made.camera, overlap=look.outline(photo, made.camera, made.metal)['overlap']))
{extra}
    return made
"""


ORDERED_KARAT = {'karat': '18k'}      # every order names its gold: none is guessed


def handed(root: Path, app: dict, size: dict | None, planted: tuple, kind_id: str, thick: float = 2.5,
           extra: str = '') -> tuple[dict, Path]:
    """(the hand-over's report, the job folder) of one planted piece."""
    order = H.order_of(ORDERED_KARAT | app, size)
    job = root / 'job'
    bench = job / 'bench'
    bench.mkdir(parents=True)
    for folder in (job, bench):
        photo(folder / 'photo.png', planted[0])
        (folder / 'order.json').write_text(json.dumps(order), encoding='utf-8')
    start.start(bench)                                  # the draft of an order with no elements yet must run
    (bench / 'elements.yaml').write_text(planted[1], encoding='utf-8')
    for name in ('build.py', 'start.md'):
        (bench / name).unlink()
    start.start(bench)
    (bench / 'build.py').rename(bench / 'draft.py')
    long = 'finger' if order['kind'] == 'ring' else 'length'
    (bench / 'build.py').write_text(BUILD.format(extra=extra, long=long), encoding='utf-8')
    (bench / 'reading.yaml').write_text(reading(kind_id), encoding='utf-8')
    size_mm = order.get('length_mm') or order.get('inner_diameter_mm')
    (bench / 'sizes.yaml').write_text(f'- {{name: thinnest wall, mm: {thick}, source: photo}}\n'
                                      f'- {{name: {long}, mm: {size_mm}, source: order}}\n'
                                      '- {name: target weight, g: 8.0, source: photo}\n', encoding='utf-8')
    shop = Workshop(bench, sandbox=False)
    asked = {k: v for k, v in order.items() if k in ORDER_FIELDS}
    rep = Handover(shop, job / 'photo.png', asked, job / 'handover', lambda *a: VERDICT)('a planted piece')
    if rep['accepted']:
        (job / 'result.json').write_text(json.dumps({'status': 'delivered', 'folder': rep['folder']}), encoding='utf-8')
    return rep, job


def goes_through(app: dict, size: dict | None, planted, kind_id: str, **more) -> dict:
    with tempfile.TemporaryDirectory() as d:
        rep, job = handed(Path(d), app, size, planted, kind_id, **more)
        assert rep['accepted'], rep['reasons']
        _, _, _, wanted, told = H.signed_off_files(job, ORDERED_KARAT | app, size)
        assert wanted['kind'] == json.loads((job / 'order.json').read_text())['kind']
        for version in H.VERSIONS:
            assert told[version]['files']['stl']
        assert H.RENDER_KIND[wanted['kind']]                # the catalogue has views for it
        return rep


def refused(app: dict, size: dict | None, planted, kind_id: str, *said: str, **more) -> None:
    with tempfile.TemporaryDirectory() as d:
        rep, _ = handed(Path(d), app, size, planted, kind_id, **more)
        assert not rep['accepted'], 'accepted, and should have been refused'
        assert all(any(word in r for r in rep['reasons']) for word in said), rep['reasons']


def size(mm: float) -> dict:
    return {'kind': 'length', 'length_mm': mm}


def cli(kind: str) -> None:
    import argparse
    ap = argparse.ArgumentParser()
    order_arguments(ap)
    assert ap.parse_args(['--kind', kind]).kind == kind


def test_cufflinks():
    cli('cufflinks')
    goes_through({'piece_type': 'cufflinks'}, size(16.0), drawn(FACES), 'cufflinks.toggle')
    refused({'piece_type': 'cufflinks'}, size(32.0), drawn(FACES), 'cufflinks.toggle', 'is worn at')


def run(tests: dict) -> None:
    for name, test in list(tests.items()):
        if name.startswith('test_') and (not sys.argv[1:] or name in sys.argv[1:]):
            test()
            print('PASS', name, flush=True)


if __name__ == '__main__':
    run(globals())
