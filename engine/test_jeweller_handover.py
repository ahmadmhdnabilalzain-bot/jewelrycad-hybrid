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
from bench import look

# BUILD's camera line, with the score a stored camera must carry to be handed over
SCORED = 'cam = replace(camera.facing((1200, 1200), .022, (600, 600), (0, 50)), overlap=.97)'
BUILD = '''
from dataclasses import replace

import export, seats
from bench import camera, checklist, trace, wires
from bench.piece import Piece
from final_check import ReadStones

BORE, STONE = 17.35, 1.5

def build(photo, light=False):
    cam = replace(camera.facing((1200, 1200), .022, (600, 600), (0, 50)), overlap=.97)
    camera.photo_mask(photo)                                        # build() measures on a cut-out photo
    band = wires.RingBand(BORE, width=2.4, thickness=1.0 if light else 1.15)
    metal = wires.solid(trace.Finger(BORE / 2 + .5), [], band, step=.04)
    top = seats.frame_at((0, 0, BORE / 2 + .9), (0, 0, 1))
    setting = seats.collet_setting(STONE, top, height=1.4, sink=0.0, host_depth=1.0, base_wall=.4)
    man = seats.apply_settings(seats.trimesh_to_manifold(metal).simplify(.0004), [setting], max_faces=None)
    man = max((man - wires.finger_hole(BORE)).decompose(), key=lambda m: m.volume())
    seat = setting.stones[0][1]
    gem = export.Stone('round', (STONE,), tuple(seat[:3, 3] + seat[:3, 2] * seats.girdle_height(STONE, 'collet')),
                       tuple(seat[:3, 2]), 'bezel', tuple(seat[:3, 0]))
    return Piece(seats.manifold_to_trimesh(man), [gem], checklist.Order('ring', inner_diameter_mm=BORE, design='solitaire'),
                 cam, [ReadStones('round', STONE, 1, 'bezel')], built=(('shank.plain', 1), ('setting.bezel_tube', 1)))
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
    exec(BUILD, build)
    blank = folder / 'blank.png'
    Image.new('RGBA', (1200, 1200), (0, 0, 0, 255)).save(blank)
    piece = build['build'](blank)
    mask = look.silhouette(piece.camera, trimesh.util.concatenate([piece.metal, *look.gems(piece.stones)]), 1200)
    rgb = np.full((*mask.shape, 3), 236, np.uint8)
    rgb[mask] = (188, 148, 62)
    Image.fromarray(rgb).save(folder / 'sent.jpg', quality=95)
    return folder / 'sent.jpg'


def reasons_against(line: str) -> str:
    """Why the hand-over refuses BUILD with its camera line replaced by `line`."""
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        j, _ = at.job(d, [], photo=photo_on_a_cloth(d))
        j.shop.handover.judge = lambda *_: {'same_piece': True}
        assert BUILD.count(SCORED) == 1
        (j.bench / 'build.py').write_text(BUILD.replace(SCORED, line))
        (j.bench / 'reading.yaml').write_text(READING)
        rep = j.shop.handover('set after casting')
        assert not rep['accepted'], rep
        return ' | '.join(rep['reasons'])


def test_a_camera_solved_from_under_six_marks_is_not_handed_over():
    assert 'from 5 marks' in reasons_against(SCORED.replace('overlap=.97', 'overlap=.97, marks=5'))
    assert 'misses its marks' in reasons_against(SCORED.replace('overlap=.97', 'overlap=.97, marks=8, miss=.09'))


def test_a_stored_camera_without_a_score_is_not_handed_over():
    assert 'no recorded score' in reasons_against(SCORED.replace(', overlap=.97', ''))


def test_a_ring_with_a_stone_is_handed_over_in_two_weights():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        j, _ = at.job(d, [], photo=photo_on_a_cloth(d))
        j.shop.handover.judge = lambda *_: {'same_piece': True}
        (j.bench / 'build.py').write_text(BUILD)
        (j.bench / 'reading.yaml').write_text(READING)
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
