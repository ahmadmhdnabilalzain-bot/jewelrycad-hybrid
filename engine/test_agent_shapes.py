"""What engine/handed_over.py sends the app for every kind of piece, kept as web/tests/engine/fixtures/agent_deliveries.json
so that the app's own tests (web/tests/engine/agent.spec.ts) read this side's real output, not a hand-written copy.

The job folders are made up (a box for the piece, plain squares for the renders), so no Blender and no model is needed.

    PYTHONPATH=engine uv run python engine/test_agent_shapes.py            # fails when the fixture is out of date
    PYTHONPATH=engine uv run python engine/test_agent_shapes.py --write
"""
import json
import math
import sys
import tempfile
from pathlib import Path

import trimesh
from PIL import Image

import contract as C
import handed_over as H
import weight

FIXTURE = Path(__file__).resolve().parent.parent / 'web/tests/engine/fixtures/agent_deliveries.json'
WISH = 'add a second row of leaves'
# ordered piece_type -> the order's size. The brooch is not an app kind yet (pieces.py), so it goes in as 'auto'.
KINDS = {'pendant': None,                                       # the app takes no size for these two
         'earrings': None,
         'bracelet': {'kind': 'length', 'value': '18', 'unit': 'cm'},
         'bangle': {'kind': 'length', 'value': '18', 'unit': 'cm'},
         'necklace': {'kind': 'length', 'value': '45', 'unit': 'cm'},
         'brooch': None}


def version(folder: Path, height: float) -> dict:
    """A signed-off version's files -> what handover.json says of it."""
    folder.mkdir(parents=True)
    mesh = trimesh.creation.box((10, 10, height))
    mesh.export(folder / 'design.stl')
    files = {'stl': 'design.stl', '3dm': 'design.3dm', 'pdf': 'design.pdf', 'manifest': 'manifest.json'}
    for name in ('design.3dm', 'design.pdf', 'manifest.json'):
        (folder / name).write_text('{}', encoding='utf-8')
    (folder / 'sign_off.json').write_text(json.dumps({'castable': True}), encoding='utf-8')
    grams = weight.exact(trimesh.load(folder / 'design.stl', force='mesh'), colour='yellow')['18k']['recommended']
    return {'files': files, 'weight': {'cast_g': grams}}


def job_folder(job: Path, kind: str, params: dict) -> Path:
    order = H.order_of(params, C.size_of(params))
    if kind == 'brooch':
        order['kind'] = kind
    attempt = job / 'handover/try_1'
    standard, light = version(attempt / 'standard', 2.0), version(attempt / 'lightweight', 1.5)
    files = standard.pop('files')
    (job / 'order.json').write_text(json.dumps(order), encoding='utf-8')
    (job / 'result.json').write_text(json.dumps({'status': 'delivered', 'folder': 'try_1'}), encoding='utf-8')
    (attempt / 'handover.json').write_text(json.dumps({
        'accepted': True, 'files': files, 'measured': standard, 'lightweight': light,
        'order': order, 'sha256': {f'{v}/{f.name}': H._sha256(f) for v in ('standard', 'lightweight')
                                   for f in (attempt / v).iterdir()},
        'changes': [{'text': WISH, 'applied': True}]}), encoding='utf-8')
    (attempt / 'FACTORY.md').write_text('# For the factory\n', encoding='utf-8')
    square = Image.new('RGBA', (32, 32), (200, 160, 80, 255))
    square.convert('RGB').save(attempt / 'sheet.png')
    (attempt / 'pictures').mkdir()
    square.save(attempt / 'pictures/front.png')
    drawn = attempt / 'catalogue/recommended'
    for which, count in (('with_stones', C.MIN_RENDERS), ('metal_only', 2)):
        (drawn / which).mkdir(parents=True)
        for i in range(1, count + 1):
            square.convert('RGB').save(drawn / which / f'render_{i:02d}.png')
    (drawn / 'render_report.json').write_text(json.dumps({'options': {'with_stones': {}, 'metal_only': {}}}), encoding='utf-8')
    (drawn / 'drawn.sha256').write_text(H._sha256(attempt / 'standard/design.stl'), encoding='utf-8')
    return job


def deliveries(root: Path) -> dict:
    made = {}
    for kind, size in KINDS.items():
        params = {'piece_type': None if kind == 'brooch' else kind, 'karat': '18k', 'gold_colour': 'yellow',
                  'stone_type': 'cz', 'weight_version': 'recommended', 'size': size,
                  'changes': [{'id': 'c1', 'text': WISH, 'latest': True}]}
        out = C.handed_over_build(job_folder(root / kind / 'job', kind, params), params, root / kind / 'work')
        assert out['status'] == 'done', (kind, out)
        assert out['result']['changes'] == [{'text': WISH, 'applied': True}], (kind, out['result']['changes'])
        made[kind] = {'result': out['result'], 'files': sorted(f['name'] for f in out['files'])}
    return made


def main():
    with tempfile.TemporaryDirectory() as d:
        made = deliveries(Path(d))
    if '--write' in sys.argv:
        FIXTURE.write_text(json.dumps(made, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    assert json.loads(FIXTURE.read_text(encoding='utf-8')) == json.loads(json.dumps(made)), 'run with --write'
    print(f'ok {len(made)} kinds')


if __name__ == '__main__':
    main()
