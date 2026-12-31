"""bench.twin_form: heights read off one photo's twins go into the start solids and a cage, or are left out by name.

    PYTHONPATH=. uv run --no-sync python bench/test_twin_form.py       # no Blender
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import cage, start, twin_form  # noqa: E402

# a flat piece 24 mm across turned 30 deg: the camera comes from a 12 mm length and the outline of a round in the face
TURN = Rotation.from_euler('y', 30, degrees=True)
RING = [(np.array([6 * np.cos(a), 6 * np.sin(a), 0]) ) for a in np.linspace(0, 2 * np.pi, 40, endpoint=False)]


def pinhole(p):
    q = TURN.apply(p)
    return (np.array([600, 500]) + 4000 * q[..., :2] * (1, -1) / (160 - q[..., 2:])).round(2).tolist()


MARKS = {'length': {'ends': pinhole(np.array([[0, -6.0, 0], [0, 6.0, 0]])), 'mm': 12.0}, 'focal_px': 4000,
         'round': pinhole(np.array(RING)), 'nearer': pinhole(np.array([[-6.0, 0, 0]]))[0]}
# places (one side) and their twins across x = 0; 'base' lies on the face, the others stand off it
PLACES = {'base': (8, -7, 0), 'tip': (5, 6, 3.0), 'knob': (4, -2, 2.0), 'a': (9, 5, 1.0), 'b': (7, 1, 0.5),
          'c': (3, 8, 1.5), 'd': (10, -2, 0.0), 'e': (6, -9, 1.0), 'f': (2, 3, 2.5), 'g': (11, 2, 0.0)}


def twins(rng=None, noise=0.0):
    out = {}
    for name, p in PLACES.items():
        px = np.array(pinhole(np.array([p, (-p[0], p[1], p[2])], float)))
        out[name] = (px + (rng.normal(0, noise, px.shape) if rng else 0)).round(2).tolist()
    return out


size = (1200, 1000)
cam, _ = start.camera_of_marks({}, MARKS, np.zeros((size[1], size[0]), bool))
depth = {'mirror': True, 'zero': 'base', 'places': twins(np.random.default_rng(1), 0.7), 'click_px': 0.7}

kept, left = twin_form.heights(cam, depth | {'need_mm': 1.0})
assert set(kept) | set(left) == set(PLACES) and 'tip' in kept, (kept, left)
for name, (z, err) in kept.items():
    print(f'{name}: {z:.2f} mm +- {err:.2f} (true {PLACES[name][2]})')
    assert err <= 1.0 and abs(z - PLACES[name][2]) < max(3 * err, 0.3), (name, z, err)
# a tighter need leaves places out by name, never silently
errs = sorted(e for n, (z, e) in kept.items() if n != 'base')
tight = (errs[0] + errs[-1]) / 2
some, out = twin_form.heights(cam, depth | {'need_mm': tight})
assert out and some and all(e > tight for e in out.values()) and not set(some) & set(out), (some, out)

# the finished start solid stands as high as the place says
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    im = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((300, 200, 900, 800), fill=(210, 170, 80, 255))
    im.save(folder / 'photo.png')
    (folder / 'order.json').write_text(json.dumps({'kind': 'pendant', 'karat': '18k'}))
    boss = [[600 + 80 * np.cos(a), 500 + 80 * np.sin(a)] for a in np.linspace(0, 2 * np.pi, 24)]
    spec = {'camera': MARKS, 'depth': depth | {'need_mm': 1.0},
            'elements': [{'name': 'boss', 'shape': 'dome', 'points': np.round(boss, 1).tolist(), 'top': 'tip'}]}
    (folder / 'elements.yaml').write_text(yaml.safe_dump(spec))
    start.start(folder)
    space = {'__file__': str(folder / 'build.py'), '__name__': 'piece_build'}
    exec(compile((folder / 'build.py').read_text(), 'build.py', 'exec'), space)
    top = float(space['build'](folder / 'photo.png').metal.bounds[1][2])
    said = (folder / 'start.md').read_text()
    print('solid top', round(top, 2), 'mm; place', round(kept['tip'][0], 2))
    assert abs(top - kept['tip'][0]) < 0.05, top
    assert 'tip' in said and '+-' in said, said

    # a part that asks for a place that was left out keeps its own size and is told so
    worst = max(out, key=out.get)
    spec['depth']['need_mm'] = tight
    spec['elements'][0]['top'] = worst
    (folder / 'elements.yaml').write_text(yaml.safe_dump(spec))
    start.start(folder)
    said = (folder / 'start.md').read_text()
    assert f'{worst}: left out' in said and 'boss' in said, said

# a cage ring goes to the height of the place named for it
c = cage.loft([('tip', (-6, 0, 0), 2, 2, 2), ('end', (6, 0, 0), 2, 2, 2)], up=(0, 0, 1), mirror=None)
was = c.V[c.loop('end')].copy()
moved = twin_form.raise_rings(c, {'tip': (3.0, 0.2)})
assert abs(c.V[c.loop('tip')[0], 2] - 3.0) < 1e-9 and moved == ['tip'] and np.allclose(c.V[c.loop('end')], was)

for bad, word in (({'mirror': True, 'places': twins()}, 'zero'), (depth | {'zero': 'nope'}, 'nope')):
    try:
        twin_form.heights(cam, bad)
    except ValueError as e:
        assert word in str(e), e
    else:
        raise AssertionError(word)
# without the real lens the start refuses the block: a long default lens tells no depth
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    im.save(folder / 'photo.png')
    (folder / 'order.json').write_text(json.dumps({'kind': 'pendant', 'karat': '18k'}))
    spec['camera'] = {k: v for k, v in MARKS.items() if k != 'focal_px'}
    (folder / 'elements.yaml').write_text(yaml.safe_dump(spec))
    try:
        start.start(folder)
    except ValueError as e:
        assert 'focal_px' in str(e), e
    else:
        raise AssertionError('no lens accepted')
print('ok')
