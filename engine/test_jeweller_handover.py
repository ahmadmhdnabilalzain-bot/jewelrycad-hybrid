"""The whole of one hand-over, nothing in the checker stood in for: the rebuild, the sign-off, the pictures (Blender) and
the factory page, for a ring with a stone, in both weights. Only the model and the judge are scripted.

    PYTHONPATH=engine python engine/test_jeweller_handover.py
"""
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

import test_jeweller as at
from bench import gem_fit, look
from jeweller import handover

BUILD = '''
import export, seats
from bench import camera, checklist, sizes, trace, wires
from bench.piece import Piece
from final_check import ReadStones

BORE, STONE = 17.35, 1.5

def build(photo, light=False):
    for name in ('finger', 'thinnest wall', 'target weight', 'stone', 'bezel wall'):
        sizes.size(name)
    cam = camera.facing((1200, 1200), .022, (600, 600), (0, 50))
    camera.photo_mask(photo)                                        # build() measures on a cut-out photo
    band = wires.RingBand(BORE, width=2.4, thickness=1.0 if light else 1.15)
    metal = wires.solid(trace.Finger(BORE / 2 + .5), [], band, step=.04)
    top = seats.frame_at((0, 0, BORE / 2 + .9), (0, 0, 1))
    setting = seats.collet_setting(STONE, top, height=1.4, sink=0.0, host_depth=1.0, base_wall=.4)
    bare = seats.trimesh_to_manifold(metal).simplify(.0004)
    man = seats.apply_settings(bare, [setting], max_faces=None)
    man = max((man - wires.finger_hole(BORE)).decompose(), key=lambda m: m.volume())
    own = (('shank.plain', seats.manifold_to_trimesh(man ^ bare)),
           ('setting.bezel_tube', seats.manifold_to_trimesh(man - bare)))
    seat = setting.stones[0][1]
    gem = export.Stone('round', (STONE,), tuple(seat[:3, 3] + seat[:3, 2] * seats.girdle_height(STONE, 'collet')),
                       tuple(seat[:3, 2]), 'bezel', tuple(seat[:3, 0]))
    return Piece(seats.manifold_to_trimesh(man), [gem], checklist.Order('ring', inner_diameter_mm=BORE, design='solitaire'),
                 cam, [ReadStones('round', STONE, 1, 'bezel')], built=(('shank.plain', 1), ('setting.bezel_tube', 1)),
                 element_metal=own)
'''
SIZES = '''
- {name: finger, mm: 17.35, source: order}
- {name: thinnest wall, mm: 1.0, source: photo}
- {name: target weight, g: 4.0, source: own, why: a plain band with one bezel}
- {name: stone, mm: 1.5, source: photo}
- {name: bezel wall, mm: 0.4, source: own, why: the thinnest a bezel casts}
'''
READING = '''
kind: ring.band
worn: on a finger
metal: 18k yellow
size: US 7
elements:
  - {name: shank.plain, count: 1, technique: plain, role: main}
  - {name: setting.bezel_tube, count: 1, technique: setting.bezel_tube, role: main, stones: 1}
'''


def photo_on_a_cloth(folder: Path) -> Path:
    """What the customer sends: the piece itself, drawn flat in gold on an off-white cloth, as a JPG."""
    build: dict = {}
    (folder / 'sizes.yaml').write_text(SIZES)                        # build() reads them beside its own file
    exec(compile(BUILD, str(folder / 'build.py'), 'exec'), build)
    blank = folder / 'blank.png'
    Image.new('RGBA', (1200, 1200), (0, 0, 0, 255)).save(blank)
    piece = build['build'](blank)
    mask = look.silhouette(piece.camera, trimesh.util.concatenate([piece.metal, *look.gems(piece.stones)]), 1200)
    rgb = np.full((*mask.shape, 3), 236, np.uint8)
    rgb[mask] = (188, 148, 62)
    Image.fromarray(rgb).save(folder / 'sent.jpg', quality=95)
    return folder / 'sent.jpg'


def test_the_seat_record_crosses_from_the_sandbox_as_data():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'sizes.yaml').write_text(SIZES)
        (d / 'build.py').write_text(BUILD)
        blank = d / 'blank.png'
        Image.new('RGBA', (1200, 1200), (0, 0, 0, 255)).save(blank)
        handover.pack(d / 'build.py', blank, d)
        piece = handover.unpack(d, (1200, 1200))
        assert gem_fit.check(piece.metal, piece.stones) == ([], [])


def test_a_finished_job_that_lost_its_setting_record_is_refused():
    """The planted loss: the same ring, its metal rebuilt as a plain mesh on the way out (fix-03)."""
    lost = BUILD.replace('return Piece(seats.manifold_to_trimesh(man), [gem]',
                         'out = seats.manifold_to_trimesh(man)\n'
                         '    out = trimesh.Trimesh(out.vertices, out.faces, process=False)\n'
                         '    return Piece(out, [gem]').replace('import export, seats', 'import trimesh\nimport export, seats')
    assert lost != BUILD
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        j, _ = at.job(d, [], photo=photo_on_a_cloth(d))
        j.shop.handover.judge = lambda *_: {'same_piece': True}
        (j.bench / 'build.py').write_text(lost)
        (j.bench / 'reading.yaml').write_text(READING)
        (j.bench / 'sizes.yaml').write_text(SIZES)
        rep = j.shop.handover('set after casting')
        assert not rep['accepted'], 'a piece without its setting record left the workshop'
        said = ' '.join(rep['reasons'])
        assert 'setting record lost' in said and 'seats.join' in said, said
        assert not (Path(rep['folder']) / 'standard').exists(), 'it was signed off before it was refused'


def test_a_ring_with_a_stone_is_handed_over_in_two_weights():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        j, _ = at.job(d, [], photo=photo_on_a_cloth(d))
        j.shop.handover.judge = lambda *_: {'same_piece': True}
        (j.bench / 'build.py').write_text(BUILD)
        (j.bench / 'reading.yaml').write_text(READING)
        (j.bench / 'sizes.yaml').write_text(SIZES)
        rep = j.shop.handover('set after casting')
        assert rep['accepted'], rep['reasons']
        assert rep['measured']['castable'] and rep['lightweight'], rep['lightweight_reason']
        assert rep['lightweight']['weight']['cast_g'] < rep['measured']['weight']['cast_g'] - .2
        folder = Path(rep['folder'])
        page = (folder / 'FACTORY.md').read_text()
        assert '## Stones' in page and '| 1 | ' in page and '| lightweight | **' in page, page
        for version in ('standard', 'lightweight'):
            assert list((folder / version).glob('*.stl')) and list((folder / version).glob('*.3dm')), version


if __name__ == '__main__':
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and callable(f)]
    for name, fn in tests:
        fn()
        print('ok', name, flush=True)
    print(f'{len(tests)} tests passed; sandbox {"on" if at.WALLS else "NOT INSTALLED"}')
