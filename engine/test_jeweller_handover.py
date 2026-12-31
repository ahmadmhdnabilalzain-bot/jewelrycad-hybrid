"""The whole of one hand-over, nothing in the checker stood in for: the rebuild, the sign-off, the pictures (Blender) and
the factory page, for a ring with a stone, in both weights. Only the model and the judge are scripted.

    PYTHONPATH=engine python engine/test_jeweller_handover.py
"""
import hashlib
import json
import re
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

import test_jeweller as at
from bench import camera, checklist, gem_fit, look
from bench.piece import Piece
from jeweller import handover, likeness, loop

# BUILD's camera line, with the score a stored camera must carry to be handed over
SCORED = 'cam = replace(camera.facing((1200, 1200), .022, (600, 600), (0, 50)), overlap=.97)'
BUILD = '''
from dataclasses import replace

import numpy as np, trimesh
import export, seats
from bench import camera, checklist, sizes, trace, wires
from bench.piece import Piece
from final_check import ReadStones

BORE, STONE = 17.35, 1.5

def build(photo, light=False):
    for name in ('finger', 'thinnest wall', 'target weight', 'stone', 'bezel wall'):
        sizes.size(name)
    cam = replace(camera.facing((1200, 1200), .022, (600, 600), (0, 50)), overlap=.97)
    camera.photo_mask(photo)                                        # build() measures on a cut-out photo
    band = wires.RingBand(BORE, width=2.4, thickness=1.15)
    metal = wires.solid(trace.Finger(BORE / 2 + .5), [], band, step=.04)
    top = seats.frame_at((0, 0, BORE / 2 + .9), (0, 0, 1))
    setting = seats.collet_setting(STONE, top, height=1.4, sink=0.0, host_depth=1.0, base_wall=.4)
    bare = seats.trimesh_to_manifold(metal).simplify(.0004)
    man = seats.apply_settings(bare, [setting], max_faces=None)
    man = max((man - wires.finger_hole(BORE)).decompose(), key=lambda m: m.volume())
    if light:       # a channel inside the band, open to the finger: gold comes out and the outside stays as it is
        channel = trimesh.creation.annulus(BORE / 2 - .5, BORE / 2 + .145, 1.75, sections=256)
        channel.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
        man = man - seats.trimesh_to_manifold(channel)
    own = (('shank.plain', seats.manifold_to_trimesh(man ^ bare)),
           ('setting.bezel_tube', seats.manifold_to_trimesh(man - bare)))
    seat = setting.stones[0][1]
    gem = export.Stone('round', (STONE,), tuple(seat[:3, 3] + seat[:3, 2] * seats.girdle_height(STONE, 'collet')),
                       tuple(seat[:3, 2]), 'bezel', tuple(seat[:3, 0]))
    return Piece(seats.manifold_to_trimesh(man), [gem], checklist.Order('ring', inner_diameter_mm=BORE, design='solitaire',
                 **wires.plain_band(band, [], around=[(tuple(top[:3, 3]), STONE)])),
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


def reasons_against(line: str) -> str:
    """Why the hand-over refuses BUILD with its camera line replaced by `line`."""
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        j, _ = at.job(d, [], photo=photo_on_a_cloth(d))
        j.shop.handover.judge = lambda *_: {'same_piece': True}
        assert BUILD.count(SCORED) == 1
        (j.bench / 'build.py').write_text(BUILD.replace(SCORED, line))
        (j.bench / 'reading.yaml').write_text(READING)
        (j.bench / 'sizes.yaml').write_text(SIZES)
        rep = j.shop.handover('set after casting')
        assert not rep['accepted'], rep
        return ' | '.join(rep['reasons'])


def test_a_camera_solved_from_under_six_marks_is_not_handed_over():
    assert 'from 5 marks' in reasons_against(SCORED.replace('overlap=.97', 'overlap=.97, marks=5'))
    assert 'misses its marks' in reasons_against(SCORED.replace('overlap=.97', 'overlap=.97, marks=8, miss=.09'))


def test_a_stored_camera_without_a_score_is_not_handed_over():
    assert 'no recorded score' in reasons_against(SCORED.replace(', overlap=.97', ''))


def test_the_hand_over_measures_the_miss_on_marks_itself():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        build: dict = {}
        exec(compile(BUILD, str(d / 'build.py'), 'exec'), build)  # noqa: S102 - its sizes.yaml is read beside it
        piece = build['build'](loop.new_job(d / 'job', photo_on_a_cloth(d), at.RING) / 'photo.png')
        photo, cam = d / 'job' / 'photo.png', piece.camera
        def why(**changed):
            return likeness.camera_unproven(photo, replace(piece, camera=replace(cam, **changed)))
        assert why() is None
        places = piece.metal.vertices[:: len(piece.metal.vertices) // 8][:8]
        right = tuple((*map(float, p), *map(float, px)) for p, px in zip(places, cam.project(places)[0]))
        marked = {'marks': 8, 'miss': 0.0, 'points': right}
        assert why(**marked) is None, why(**marked)
        astray = tuple((*row[:3], row[3] + 300, row[4]) for row in right)
        assert 'misses its marks' in why(**marked | {'points': astray})          # typed miss 0, measured far over
        assert 'no marks to measure' in why(**marked | {'points': ()})
        aloft = tuple((row[0], row[1], row[2] + 40, *map(float, cam.project(np.array([row[:3]]) + (0, 0, 40))[0][0]))
                      for row in right)
        assert 'not on the model' in why(**marked | {'points': aloft})


def test_an_angle_the_outline_cannot_judge_is_said_unless_inner_marks_hold_it():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        build: dict = {}
        exec(compile(BUILD, str(d / 'build.py'), 'exec'), build)  # noqa: S102 - its sizes.yaml is read beside it
        piece = build['build'](loop.new_job(d / 'job', photo_on_a_cloth(d), at.RING) / 'photo.png')
        photo, cam = d / 'job' / 'photo.png', piece.camera
        said = likeness.unproven_angles(photo, piece)
        assert len(said) == 1, said                                            # the finger's axis: a band turns unseen
        assert said[0].startswith("OPEN: angle about the piece's y axis not proven: a turn of 5 degrees"), said
        assert 'could be off by' in said[0] and 'second known length' in said[0], said
        assert re.search(r'a turn of 12 degrees would move such a length by \d+\.\d mm', said[0]), said
        v = piece.metal.vertices
        places = np.array([v[np.argmax(v @ way)] for way in np.array([(1, 0, 1), (-1, 0, 1), (0, 0, 1), (1, 0, -1)])])
        rows = [(*map(float, p), *map(float, px)) for p, px in zip(places, cam.project(places)[0])]

        def with_marks(marks):
            return likeness.unproven_angles(photo, replace(piece, camera=replace(cam, marks=len(marks), points=tuple(marks))))
        assert with_marks(rows) == [], with_marks(rows)
        assert with_marks(rows[:2]) == said                                    # two marks are not three
        astray = [(*row[:3], row[3] + 40, row[4]) for row in rows]
        assert with_marks(astray) == said                                      # nor are marks that disagree


def test_a_camera_two_degrees_off_is_left_open_whatever_score_the_build_claims():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        build: dict = {}
        exec(compile(BUILD, str(d / 'build.py'), 'exec'), build)  # noqa: S102 - its sizes.yaml is read beside it
        piece = build['build'](loop.new_job(d / 'job', photo_on_a_cloth(d), at.RING) / 'photo.png')
        photo = d / 'job' / 'photo.png'
        said = likeness.camera_open(photo, piece)
        assert said == ['camera fits; does not prove the size of single parts'], said
        told = likeness.measured_with(photo, piece)                           # so that a judge can redo the view
        assert told[0] == 'camera floor 1.3%, from 2 full-size photos', told
        assert told[1] == f'photo as measured, sha256 {hashlib.sha256(photo.read_bytes()).hexdigest()}', told
        assert json.loads(told[2].removeprefix('camera as measured: '))['focal'] == piece.camera.focal, told
        off = camera.facing((1200, 1200), .022, (600, 600), (2, 50))          # the shape check lets this one by
        said = likeness.camera_open(photo, replace(piece, camera=replace(off, overlap=.97)))
        assert len(said) == 1 and said[0].startswith('OPEN: camera not proven'), said
        assert 'closes it: the camera is off' in said[0], said                 # a re-fit closes it: the camera
        lump = trimesh.creation.box((3, 3, 3))
        lump.apply_translation(piece.metal.bounds.mean(0) + (0, 0, np.ptp(piece.metal.bounds, 0)[2] / 2 + 1))
        said = likeness.camera_open(photo, replace(piece, metal=trimesh.util.concatenate([piece.metal, lump])))
        assert len(said) == 1 and said[0].startswith('OPEN: the build differs from the photo'), said   # no turn does
        x, y = np.subtract(*piece.camera.project(np.array([lump.centroid, piece.metal.bounds.mean(0)]))[0])
        side = ('left' if x < 0 else 'right') if abs(x) > abs(y) else ('top' if y < 0 else 'bottom')   # where the lump is
        assert re.search(rf'most at the {side} of the photo, up to \d+\.\d mm', said[0]), said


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
        for version in ('standard', 'lightweight'):
            told = json.loads((folder / version / 'sign_off.json').read_text())['remarks']
            assert any("angle about the piece's y axis not proven" in line for line in told), (version, told)
            assert any(line.startswith('photo as measured, sha256 ') for line in told), (version, told)
        page = (folder / 'FACTORY.md').read_text()
        assert '## Stones' in page and '| 1 | ' in page and '| lightweight | **' in page, page
        for version in ('standard', 'lightweight'):
            assert list((folder / version).glob('*.stl')) and list((folder / version).glob('*.3dm')), version


def test_each_weight_scores_its_own_camera_and_the_view_stays_one():
    """rg230: the lighter band's outline scored .991 where the standard's scored .990, and was taken for another camera."""
    cam = replace(camera.facing((1200, 1200), .022, (600, 600), (0, 50)), overlap=.990)
    order = checklist.Order('ring', inner_diameter_mm=17.35, design='two')
    made = Piece(trimesh.creation.box(), [], order, cam, [], built=(('shank.plain', 1),))
    assert handover._differs(made, replace(made, camera=replace(cam, overlap=.991))) is None
    assert handover._differs(made, replace(made, camera=replace(cam, focal=cam.focal * 1.001))) == 'another camera'
    assert handover._differs(made, replace(made, camera=replace(cam, rot=cam.rot @ camera._rotation(.01, 0, 0)))) == 'another camera'


if __name__ == '__main__':
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and callable(f)]
    for name, fn in tests:
        fn()
        print('ok', name, flush=True)
    print(f'{len(tests)} tests passed; sandbox {"on" if at.WALLS else "NOT INSTALLED"}')
