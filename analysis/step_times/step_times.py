"""One design, every machine step once, straight through: seconds and peak memory. Run from the repository root:
python step_times.py wires|rg173|r5 OUT.json
The "photo" is a picture of the build itself from its own camera: the photo checks run at their real cost, their
verdicts mean nothing."""
import functools
import importlib.util
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / 'engine'))

from bench import break_through, camera, check_cache, checklist, look, versions  # noqa: E402
from jeweller import likeness  # noqa: E402

NAME, OUT = sys.argv[1], Path(sys.argv[2])
rows, phase, peak = [], ['build'], [0]


def rss_gb():
    """This process and its children (Blender)."""
    import os
    total, todo = 0, [os.getpid()]
    while todo:
        p = todo.pop()
        try:
            total += int(Path(f'/proc/{p}/statm').read_text().split()[1]) * os.sysconf('SC_PAGE_SIZE')
            for t in Path(f'/proc/{p}/task').iterdir():
                todo += map(int, (t / 'children').read_text().split())
        except (OSError, IndexError):
            pass
    return total / 1e9


def watch():
    while True:
        peak[0] = max(peak[0], rss_gb())
        time.sleep(.5)


threading.Thread(target=watch, daemon=True).start()


def timed(step, f, *a, **k):
    peak[0], t = rss_gb(), time.monotonic()
    out = f(*a, **k)
    rows.append({'phase': phase[0], 'step': step, 'seconds': round(time.monotonic() - t, 1), 'peak_gb': round(peak[0], 1)})
    print('TIME', rows[-1], flush=True)
    OUT.write_text(json.dumps({'design': NAME, 'facts': facts, 'steps': rows}, indent=1))
    return out


def wrap(module, name, step=None):
    real = getattr(module, name)
    setattr(module, name, functools.wraps(real)(lambda *a, **k: timed(step or name, real, *a, **k)))


facts = {}
kept = check_cache.Kept.__call__
check_cache.Kept.__call__ = lambda self, step, inputs, compute, wrote=lambda r: (): kept(
    self, step, inputs, lambda: timed('sign-off: ' + step, compute), wrote)
wrap(checklist, 'built_differs', 'sign-off: built against written')
wrap(break_through, 'check', 'sign-off: holes against photo')


def load(path):
    spec = importlib.util.spec_from_file_location('b', ROOT / path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


if NAME == 'wires':
    W = load('agent/examples/wires_ring.py')
    build = W.build
    facts['sculpted'] = False
elif NAME == 'rg173':
    G = load('agent/pieces/rg173/build.py')

    def build(photo=None, light=False):
        cam = G.make_camera()
        metal, gems = G.solid(cam)
        order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=G.BORE, design='rg173')
        return G.Piece(metal, gems, order, cam, G.counted())
    facts['sculpted'] = False
else:
    R = load('agent/pieces/rehearsal_r5/build.py')
    blank = Path(tempfile.mkdtemp()) / 'b.png'
    Image.new('RGBA', (3466, 2380)).save(blank)

    def build(photo=None, light=False):
        return R.build(blank, light)
    facts['sculpted'] = True

piece = timed('build the solid', build)
facts |= {'kind': piece.order.kind, 'stones': len(piece.stones), 'castings': piece.order.bodies,
          'faces': len(piece.metal.faces)}
shown = piece.shown()
cut = look.silhouette(piece.camera, shown.metal, piece.camera.width)
rgb = np.full((*cut.shape, 4), 0, np.uint8)
rgb[cut] = (200, 170, 90, 255)
photo = Path(tempfile.mkdtemp()) / 'photo.png'
Image.fromarray(rgb).save(photo)

out = Path(tempfile.mkdtemp())
phase[0] = 'standard'
timed('outline against photo', likeness.against_photo, photo, piece)
rep = timed('WHOLE sign-off', versions.standard, piece, out, photo)
facts |= {'grams': rep['grams'], 'castable': rep['castable'], 'failing': rep['failing'][:4]}
phase[0] = 'pictures'
timed('sheet beside the photo', look.beside_photo, photo, piece, out / 'pictures')
timed('matt pictures', look.matt, piece, out / 'pictures')
phase[0] = 'light'
own = None
if NAME in ('wires', 'r5'):
    own = timed('build the light solid', build, None, True)
if rep['castable']:
    timed('WHOLE lighter version', versions.lightweight, piece, rep, out, own, photo)
else:                       # a refused standard gets no lighter one; what it would cost is still measured
    timed('WHOLE light sign-off', versions._signed, own or piece, out / 'light', photo)
OUT.write_text(json.dumps({'design': NAME, 'facts': facts, 'steps': rows}, indent=1))
