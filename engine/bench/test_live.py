"""bench/live.py: the piece stays open in Blender, one part changes, the picture follows.  python engine/bench/test_live.py

Needs Blender (bash render/setup.sh).
"""
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import live  # noqa: E402
from jeweller import workshop  # noqa: E402

BUILD = '''
import trimesh
import export
from bench import camera
from bench.live import Part

WIDE = 4.0

def box(wide, at):
    with open(LOG, 'a') as f:
        f.write(f'{at}\\n')
    return trimesh.creation.box((wide, 2, 1)).apply_translation((at, 0, 0))

def parts(photo):
    return [Part('left', box, WIDE, -3), Part('right', box, 3.0, 3, material='white'),
            Part('stone', lambda: [export.Stone('round', (1.5,), (0, 0, 1))])]

def camera_of(photo):
    return camera.facing((400, 300), .05, (200, 150))
'''


def job(folder: Path, text: str = BUILD) -> Path:
    """A build.py with two boxes and a stone, and a cut-out photo of the left box alone."""
    (folder / 'build.py').write_text(text.replace('LOG', repr(str(folder / 'calls.txt'))), encoding='utf-8')
    photo = Image.new('RGBA', (400, 300), (255, 255, 255, 0))
    ImageDraw.Draw(photo).rectangle((100, 130, 180, 170), fill=(200, 160, 80, 255))      # 4 x 2 mm, 3 mm left of middle
    photo.save(folder / 'photo.png')
    return folder


def made(folder: Path) -> list[str]:
    log = folder / 'calls.txt'
    out = log.read_text().split() if log.exists() else []
    log.unlink(missing_ok=True)
    return out


def test_only_a_part_whose_code_or_inputs_changed_is_computed_again():
    with tempfile.TemporaryDirectory() as tmp:
        d = job(Path(tmp))
        first = live.build(d / 'build.py', d / 'photo.png', d / 'live')
        assert sorted(first['changed']) == ['left', 'right', 'stone'] and sorted(made(d)) == ['-3', '3']
        assert live.build(d / 'build.py', d / 'photo.png', d / 'live')['changed'] == [] and made(d) == []
        job(d, BUILD.replace('WIDE = 4.0', 'WIDE = 4.5'))                     # an input of one part
        assert live.build(d / 'build.py', d / 'photo.png', d / 'live')['changed'] == ['left'] and made(d) == ['-3']
        stamp = (d / 'build.py').stat()                                       # the same size in the same second:
        job(d, BUILD.replace('WIDE = 4.0', 'WIDE = 4.7'))                     # a cached .pyc would run the old number
        os.utime(d / 'build.py', ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        assert live.build(d / 'build.py', d / 'photo.png', d / 'live')['changed'] == ['left'] and made(d) == ['-3']
        job(d, BUILD.replace('(wide, 2, 1)', '(wide, 2, 1.2)'))               # the code both boxes run
        assert sorted(live.build(d / 'build.py', d / 'photo.png', d / 'live')['changed']) == ['left', 'right']


KEPT = '''
import trimesh
from bench import camera
from bench.live import Part, kept

SIDE, TALL = 4.0, 1.0

def rough(side):
    with open(LOG, 'a') as f:
        f.write('rough\\n')
    return trimesh.creation.box((side, 2, 1))

def head():
    return kept(rough, SIDE).apply_scale((1, 1, TALL))

def parts(photo):
    return [Part('head', head)]

def camera_of(photo):
    return camera.facing((400, 300), .05, (200, 150))
'''


def test_a_long_step_inside_a_part_is_kept_until_what_it_uses_changes():
    with tempfile.TemporaryDirectory() as tmp:
        d = job(Path(tmp), KEPT)
        assert live.build(d / 'build.py', d / 'photo.png', d / 'live')['changed'] == ['head'] and made(d) == ['rough']
        job(d, KEPT.replace('TALL = 4.0, 1.0', 'TALL = 4.0, 2.0'))       # what comes after the step
        assert live.build(d / 'build.py', d / 'photo.png', d / 'live')['changed'] == ['head'] and made(d) == []
        job(d, KEPT.replace('(side, 2, 1)', '(side, 2, 1.5)'))           # the step itself
        assert live.build(d / 'build.py', d / 'photo.png', d / 'live')['changed'] == ['head'] and made(d) == ['rough']
        assert live.kept(sorted, (2, 1)) == [1, 2], 'outside a bench build it just runs'
        job(d, KEPT.replace('TALL = 4.0, 1.0', 'TALL = 4.0, 3.0'))       # from the command line, as the agent builds
        env = os.environ | {'PYTHONPATH': str(Path(__file__).resolve().parents[1])}
        subprocess.run([sys.executable, '-m', 'bench.live', 'build', 'build.py', 'photo.png'], cwd=d, env=env,
                       check=True, capture_output=True)
        assert made(d) == []


def test_different_inputs_never_share_a_digest():
    root = Path(__file__).parent
    d = lambda *v: live.digest(*v, root=root)
    a, b = [1], [2]
    assert d((0.1, 12)) != d((0.11, 2)), 'two numbers run together'
    assert d((a, a, b)) != d((a, b, a)), 'an object seen before must still count'
    assert d('ab', 'c') != d('a', 'bc') and d(b'1') != d('1') and d(1) != d('1') and d(1) != d(True)
    assert d({'a': 1, 'b': 2}) != d({'a': 'b', 1: 2}) and d([1, 2]) != d((1, 2))
    assert d([[1], [2]]) != d([[1, 2]]) and d({1: [2]}) != d({1: 2})
    loop = [1]
    loop.append(loop)
    assert d(loop) == d(loop)


def test_the_picture_stands_beside_the_photo_and_says_what_changed():
    with tempfile.TemporaryDirectory() as tmp:
        d = job(Path(tmp))
        live.build(d / 'build.py', d / 'photo.png', d / 'live')
        with live.Bench(d / 'live') as bench:
            shot = bench.look(d / 'photo.png', size=400)
            assert shot['changed'] == ['left', 'right', 'stone'] and shot['seconds'] > 0
            im = Image.open(shot['path'])
            assert im.width >= 800, 'photo and build side by side'
            # the right box and the stone are not in the photo: too much metal there, none missing on the left
            assert shot['regions']['right']['wider_mm'] > 1 and shot['regions']['left']['narrower_mm'] < .3
            assert 'top left' in shot['regions'] and 0 < shot['overlap'] < 1
            assert 0 < shot['covered'] <= 1 and 0 < shot['inside'] < 1 and 'covered' in shot['words'] and 'inside' in shot['words']
            assert 'right: wider' in shot['words'] and 'mm' in shot['words'] and 'changed: left, right, stone' in shot['words']
            again = bench.look(d / 'photo.png', view='over', size=400)
            assert again['changed'] == [] and set(again['outlined']) == {'left', 'right', 'stone'}
            zoom = bench.look(d / 'photo.png', box=(90, 120, 190, 180), size=400)
            assert Image.open(zoom['path']).width >= 800
            for view in ('front', 'side', 'back', 'under'):
                assert Image.open(bench.look(d / 'photo.png', view=view, matt=True, size=200)['path']).width >= 200


def test_the_zoom_shows_the_same_place_as_the_photo():
    with tempfile.TemporaryDirectory() as tmp:
        d = job(Path(tmp))
        live.build(d / 'build.py', d / 'photo.png', d / 'live')
        with live.Bench(d / 'live') as bench:
            zoom = Image.open(bench.look(d / 'photo.png', box=(64, 120, 184, 200), size=600)['path']).convert('RGB')
            half = (zoom.width - 10) // 2
            boxes = []
            for panel in (zoom.crop((0, 30, half, zoom.height)), zoom.crop((half + 10, 30, zoom.width, zoom.height))):
                dark = np.asarray(panel).astype(int).sum(-1) < 700          # metal against white
                y, x = np.nonzero(dark)
                boxes.append(np.array([x.min(), y.min(), x.max(), y.max()]))
            assert np.abs(boxes[0] - boxes[1]).max() <= 25, boxes             # 5 photo px in the 600 px zoom


def test_a_dropped_part_is_gone_and_a_put_part_is_there():
    with tempfile.TemporaryDirectory() as tmp:
        d = job(Path(tmp))
        live.build(d / 'build.py', d / 'photo.png', d / 'live')
        with live.Bench(d / 'live') as bench:
            bench.drop('right')
            shot = bench.look(d / 'photo.png', size=400)
            assert shot['changed'] == ['left', 'stone']
            bench.drop('stone')
            assert bench.look(d / 'photo.png', size=400)['changed'] == ['-stone']
            import trimesh
            bench.put('loop', trimesh.creation.torus(2, .4), 'rose')
            assert bench.look(d / 'photo.png', size=400)['changed'] == ['loop']
            live.build(d / 'build.py', d / 'photo.png', d / 'live')
            assert 'loop' in bench.look(d / 'photo.png', view='over', size=400)['outlined'], 'a build keeps what was put'


def test_a_crash_is_said_and_the_scene_is_built_again_from_disk():
    with tempfile.TemporaryDirectory() as tmp:
        d = job(Path(tmp))
        live.build(d / 'build.py', d / 'photo.png', d / 'live')
        with live.Bench(d / 'live') as bench:
            bench.look(d / 'photo.png', size=300)
            os.kill(bench.pid(), signal.SIGKILL)
            shot = bench.look(d / 'photo.png', size=300)
            assert 'Blender stopped' in shot['words'] and shot['changed'] == ['left', 'right', 'stone']


def test_the_agent_looks_from_inside_its_walls():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / 'bench'
        d.mkdir()
        job(d)
        shop = workshop.Workshop(d, sandbox=bool(shutil.which('bwrap')))
        try:
            picture, words = shop.use('bench_look', {})
            assert picture['type'] == 'image' and 'changed: left, right, stone' in words['text'] and 'mm' in words['text']
            _, words = shop.use('bench_look', {'view': 'over', 'light': 'matt'})
            assert 'changed: nothing' in words['text']
            assert not list(d.rglob('look-*.png')), "Blender's files lie where the job's code cannot write"
            try:
                shop.use('bench_look', {'view': 'front', 'box': [0, 0, 9, 9]})
                raise AssertionError('a box belongs to the photo view')
            except workshop.ToolError as e:
                assert 'box' in str(e)
        finally:
            shop.close()


def test_an_old_build_py_without_parts_works_unchanged():
    old = '''
import trimesh
from bench import camera
from bench.checklist import Order
from bench.piece import Piece

def build(photo):
    return Piece(trimesh.creation.box((4, 2, 1)).apply_translation((-3, 0, 0)), [], Order('pendant'),
                 camera.facing((400, 300), .05, (200, 150)), [])
'''
    with tempfile.TemporaryDirectory() as tmp:
        d = job(Path(tmp), old)
        assert live.build(d / 'build.py', d / 'photo.png', d / 'live')['changed'] == ['metal']
        assert live.build(d / 'build.py', d / 'photo.png', d / 'live')['changed'] == []
        with live.Bench(d / 'live') as bench:
            shot = bench.look(d / 'photo.png', size=300)
            assert shot['regions']['left']['wider_mm'] < .3


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
