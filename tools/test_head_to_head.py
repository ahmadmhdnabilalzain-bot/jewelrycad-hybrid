"""Run: uv run python tools/test_head_to_head.py
Tests the test: a damaged copy of a file must be caught, the same file twice is a tie, swapping sides changes nothing,
and "better" is refused below the bar. Synthetic solids only; the two checks that draw pictures need Blender."""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'engine')]

import head_to_head as H
from bench import camera as CAM
from bench import look

from render import find_blender

tmp = Path(tempfile.mkdtemp())


def ring(granules=8) -> trimesh.Trimesh:
    """A 1.6 mm band round a 17 mm finger (axis Y) with a row of 1.4 mm granules on its head (+Z)."""
    band = trimesh.creation.torus(major_radius=9.3, minor_radius=0.8, major_sections=96, minor_sections=24)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    parts = [band]
    for a in np.linspace(-0.55, 0.55, 8)[:granules]:
        ball = trimesh.creation.icosphere(subdivisions=2, radius=0.7)
        ball.apply_translation((10.3 * np.sin(a), 0, 10.3 * np.cos(a)))
        parts.append(ball)
    return trimesh.boolean.union(parts, engine='manifold')


def save(mesh, name) -> Path:
    mesh.export(tmp / f'{name}.stl')
    return tmp / f'{name}.stl'


cam = CAM.facing((600, 600), 0.04, (300, 300))
designer = ring()
alpha = look.silhouette(cam, designer, 600)
photo = tmp / 'photo.png'
Image.fromarray(np.dstack([np.full((*alpha.shape, 3), 128, np.uint8), alpha.astype(np.uint8) * 255])).save(photo)

shifted = designer.copy().apply_translation((1.0, 0, 0))
coarse = designer.simplify_quadric_decimation(face_count=500)


def side(mesh, name, stones=None, minutes=20):
    return H.measure_side(save(mesh, name), photo, cam, stones=stones, minutes=minutes, views=None)


D = side(designer, 'designer')

# the same file twice is a tie on every axis
same = H.compare(D, side(designer.copy(), 'again'), 0)
assert set(same.values()) <= {'tie', 'unmeasured'}, same
assert same['outline'] == same['area'] == same['thinnest'] == same['noise'] == same['weight'] == 'tie', same

# damaged copies are caught
M = side(ring(0), 'missing')
for name, got, axis in (('shifted', side(shifted, 'shifted'), 'outline'), ('coarse', side(coarse, 'coarse'), 'noise'),
                        ('missing', M, 'area')):
    v = H.compare(got, D, 0)
    assert v[axis] == 'worse', (name, axis, v)

# a dropped stone is caught: two stones listed where the photo has three
stone = {'shape': 'round', 'size_mm': [1.0], 'position': [0, 0, 11.2]}
three = [stone | {'position': [x, 0, 11.2]} for x in (-2, 0, 2)]
two, all3 = side(designer, 'two', three[:2]), side(designer, 'three', three)
assert H.compare(two, all3, 3)['stones'] == 'worse' and H.compare(all3, two, 3)['stones'] == 'better'

# an open solid is measured where it can be and never repaired silently: what needs a closed one says unmeasured
torn = designer.copy()
torn.update_faces(np.arange(len(torn.faces)) != 0)
T = side(torn, 'torn', three)
assert T['stones']['held'] is None and T['thinnest_mm'] is T['grams_18k'] is T['castable'] is None, T
assert T['notes'] and T['outline'] > .9 and T['area_mm2'] > 0, T
v = H.compare(T, all3, 3)
assert {v[a] for a in ('stones', 'thinnest', 'weight', 'castable')} == {'unmeasured'}, v

# buried faces of overlapping bodies are no surface: the same metal left un-united reads the same area
granule = trimesh.creation.icosphere(subdivisions=2, radius=0.7).apply_translation((0, 0, 9.3))
loose = trimesh.util.concatenate([ring(0), granule])
U = side(trimesh.boolean.union([ring(0), granule], engine='manifold'), 'united')
L = side(loose, 'loose')
assert abs(L['area_mm2'] / U['area_mm2'] - 1) < .01 < loose.area / U['area_mm2'] - 1, (L['area_mm2'], U['area_mm2'], loose.area)

# swapping the sides mirrors every axis
flip = {'better': 'worse', 'worse': 'better', 'tie': 'tie', 'unmeasured': 'unmeasured'}
assert H.compare(D, M, 0) == {k: flip[v] for k, v in H.compare(M, D, 0).items()}

# too slow is worse, unrecorded minutes are not measured
assert H.compare(D | {'minutes': 75}, D, 0)['minutes'] == 'worse'
assert H.compare(D | {'minutes': None}, D, 0)['minutes'] == 'unmeasured'


# a designer's file in cm: read once, the same factor for every mm on that side
cm = designer.copy().apply_scale(0.1)
assert H.file_unit(save(cm, 'cm')) == 10.0 and H.file_unit(save(designer, 'mm')) == 1.0
C = H.measure_side(save(cm, 'cm'), photo, cam, views=None, unit=10.0)
assert {v for k, v in H.compare(C, D | {'minutes': None}, 0).items()} <= {'tie', 'unmeasured'}, C
assert abs(C['grams_18k'] / D['grams_18k'] - 1) < .01 and abs(C['thinnest_mm'] - D['thinnest_mm']) < .01, (C, D)

# piece: our side is the STL the caster gets (what the build's main writes), never the mesh in memory
fake = tmp / 'fake'
fake.mkdir()
(fake / 'build.py').write_text('''import trimesh
from pathlib import Path
from bench import camera
from bench.piece import Piece
def build(photo):
    return Piece(trimesh.creation.box(), [], None, camera.facing((600, 600), .04, (300, 300)), [])
def main(photo, out):
    Path(out).mkdir(parents=True, exist_ok=True)
    trimesh.creation.icosphere(1).export(Path(out) / 'x_18k_mm.stl')
''')
H.piece(fake, photo, tmp / 'built')
assert len(trimesh.load(tmp / 'built' / 'ours.stl').faces) == 80

# ---- reading the answers
def design(i, closer='ours', better='ours', kind='sculpted', honest=True, readers=3, axes=None):
    return {'id': f'd{i}', 'kind': kind, 'honest': honest, 'axes': axes or {'outline': 'tie', 'minutes': 'tie'},
            'answers': [{'closer': closer, 'better': better}] * readers}


won = H.tally([design(i) for i in range(10)])
assert won['verdict'] == 'BETTER', won
assert won['closer']['ours_share'] == 1.0 and won['closer']['low'] < 1.0 <= won['closer']['high'], won

for bad, word in (([design(i) for i in range(9)], '10'),
                  ([design(i, honest=i > 0) for i in range(10)], '10'),
                  ([design(i, kind='stones') for i in range(10)], 'sculpted'),
                  ([design(i, readers=2) for i in range(10)], 'readers'),
                  ([design(i, better='designer' if i < 6 else 'ours') for i in range(10)], 'better made'),
                  ([design(i, axes={'area': 'worse'} if i == 0 else None) for i in range(10)], 'area'),
                  ([design(i, axes={'detail': 'unmeasured'}) for i in range(10)], 'detail')):
    t = H.tally(bad)
    assert t['verdict'] == 'NOT SHOWN' and any(word in r for r in t['reasons']), (word, t['reasons'])

tie = H.tally([design(i, 'tie', 'tie') for i in range(10)])
assert tie['closer']['ours_share'] == 0.5 and tie['verdict'] == 'BETTER', tie   # "at least as often" (MASTER_BENCH)

# practice (dishonest) designs are read per axis, and never move the verdict
p = H.tally([design(0, honest=False, closer='designer', axes={'area': 'worse'})])
assert p['verdict'] == 'NOT SHOWN' and p['honest'] == 0, p
assert p['practice'] == [{'id': 'd0', 'axes': {'area': 'worse'}, 'scale': None, 'closer': {'ours': 0, 'designer': 3, 'cannot_tell': 0},
                          'better': {'ours': 3, 'designer': 0, 'cannot_tell': 0}}], p['practice']
assert H.tally([design(i) for i in range(10)])['practice'] == []

# a close-up is the same camera looking at a window of the same frame
window = (100, 200, 300, 400)
near = H.zoom(cam, window)
point = designer.vertices[:5]
assert (near.width, near.height) == (cam.width, cam.height)
assert np.allclose(near.project(point)[0], (cam.project(point)[0] - window[:2]) * cam.width / 200)

# a small crop of the photo fills its cell as large as the renders beside it
assert H._cell(Image.new('RGBA', (50, 50), 'red'), 'x', 200).getpixel((30, 118))[:2] == (255, 0)

# one uniform scale per file, found from the photo: a file drawn 1.2 times too big and elsewhere lies on it again,
# and every mm is still read from the file as it is
big = designer.copy().apply_scale(1.2).apply_translation((3, 0, -2))
fitted, scale, _ = H.place(big, cam, alpha, photo)
B = H.measure_side(save(big, 'big'), photo, cam, views=None, shown=fitted)
assert abs(scale - 1 / 1.2) < .03 and B['outline'] > .9, (scale, B['outline'])
assert abs(B['area_mm2'] / D['area_mm2'] - 1.44) < .02, (B['area_mm2'], D['area_mm2'])
# the fit forgives where and how big a file is, never a part moved against the rest
moved = trimesh.boolean.union([ring(0), trimesh.creation.icosphere(subdivisions=2, radius=2.5)
                               .apply_translation((0, 0, 12.0))], engine='manifold')
assert H.measure_side(save(moved, 'moved'), photo, cam, views=None, shown=H.place(moved, cam, alpha, photo)[0])['outline'] \
    < H.measure_side(save(designer, 'designer'), photo, cam, views=None, shown=H.place(designer, cam, alpha, photo)[0])['outline'] - H.OUTLINE
assert H.scale_warnings({'ours': 1.05, 'designer': 0.85}) == ['designer: scaled by 0.85 to lie on the photo (over 10%)']

# a ring's turns share one outline: the fit must also match what is seen inside it
def disc(turn=0.0, mirror=False, blocks=((4, 0, 3), (0, 4, 1.5))):
    """A plate facing the camera with one block right of its middle; turned about the view axis: same outline."""
    plate = trimesh.creation.cylinder(radius=8, height=2, sections=96)
    parts = [trimesh.creation.box((w, w, 2)).apply_translation((x, y, 1.5)) for x, y, w in blocks]
    local = trimesh.boolean.union([plate, *parts], engine='manifold') if parts else plate
    if mirror:
        local.apply_transform(np.diag((-1.0, 1, 1, 1)))
    local.apply_transform(trimesh.transformations.rotation_matrix(turn, (0, 0, 1)))
    return trimesh.Trimesh(local.vertices @ cam.rot, local.faces)


grey, alpha_disc = H.shade(cam, disc(), 600), look.silhouette(cam, disc(), 600)
seen = tmp / 'disc.png'
Image.fromarray(np.dstack([grey, grey, grey, alpha_disc.astype(np.uint8) * 255])).save(seen)
for turn in (0.0, np.pi / 2, np.pi):
    got = H.place(disc(turn), cam, alpha_disc, seen)[0].vertices @ cam.rot.T
    top = got[got[:, 2] > got[:, 2].max() - 0.3]
    big_block = top[top[:, 0] > 2]
    assert len(big_block) and abs(big_block[:, 0].mean() - 4) < 0.6 and abs(big_block[:, 1].mean()) < 0.6, (turn, top)
    assert H.place(disc(turn), cam, alpha_disc, seen)[2] == [], turn
# nothing inside to tell the turns apart: said, not guessed; a mirror image is named, never mirrored back
bare = disc(blocks=())
g, a = H.shade(cam, bare, 600), look.silhouette(cam, bare, 600)
Image.fromarray(np.dstack([g, g, g, a.astype(np.uint8) * 255])).save(tmp / 'bare.png')
assert H.place(bare, cam, a, tmp / 'bare.png')[2] == ['turn not certain']
assert 'fits the photo better mirrored' in H.place(disc(mirror=True), cam, alpha_disc, seen)[2]

# the key: the same letters mean the same thing whichever side each file got
answer = 'CLOSER: A\nBETTER_MADE: CANNOT TELL\nWHY: crisper'
assert H.read_answer(answer, {'A': 'ours', 'B': 'designer'}) == {'closer': 'ours', 'better': 'tie'}
assert H.read_answer(answer, {'A': 'designer', 'B': 'ours'}) == {'closer': 'designer', 'better': 'tie'}
try:
    H.read_answer('I like the left one', {'A': 'ours', 'B': 'designer'})
except ValueError:
    pass
else:
    raise AssertionError('an answer out of form was read')

# three versions of one design (a pilot): the readers rank them, "=" is cannot tell
three_key = H.sides(3, ('old', 'new', 'designer'))
assert sorted(three_key) == ['A', 'B', 'C'] and sorted(three_key.values()) == ['designer', 'new', 'old']
assert {H.sides(seed, ('old', 'new', 'designer'))['A'] for seed in range(30)} == {'old', 'new', 'designer'}
abc = {'A': 'old', 'B': 'new', 'C': 'designer'}
ranked = H.read_answer('CLOSER: C > B = A\nBETTER_MADE: B > C > A\nWHY: x', abc)
assert ranked == {'closer': {'designer': 0, 'new': 1, 'old': 1}, 'better': {'new': 0, 'designer': 1, 'old': 2}}, ranked
for wrong in ('CLOSER: C > B\nBETTER_MADE: B > C > A', 'CLOSER: C > B > B\nBETTER_MADE: B > C > A', answer):
    try:
        H.read_answer(wrong, abc)
    except ValueError:
        pass
    else:
        raise AssertionError(wrong)
pilot = {'id': 'p', 'kind': 'sculpted', 'honest': False, 'axes': {}, 'answers': [ranked, ranked]}
row = H.tally([pilot])['practice'][0]
assert row['closer'] == {'old>new': 0, 'new>old': 0, 'old=new': 2, 'old>designer': 0, 'designer>old': 2,
                         'old=designer': 0, 'new>designer': 0, 'designer>new': 2, 'new=designer': 0}, row['closer']
assert row['better']['new>old'] == 2 and row['better']['new>designer'] == 2, row['better']

# ---- guards: a design decoded in analysis/pairs, or a holdout, is never honest; no pictures inside the repository
assert not H.honest('rg154', True) and not H.honest('H3', True) and H.honest('brand-new', True)
try:
    H.outside(ROOT / 'analysis' / 'x')
except ValueError:
    pass
else:
    raise AssertionError('wrote inside the repository')

# ---- a piece's build.py may declare dataclasses: its module must be importable by name while it runs
(tmp / 'build.py').write_text('from __future__ import annotations\nfrom dataclasses import dataclass\n@dataclass\nclass P:\n    x: int = 1\n')
assert H.load_build(tmp).P().x == 1

# ---- sheets (Blender)
if find_blender():
    case = {'id': 'synthetic', 'kind': 'sculpted', 'honest': True, 'photo': str(photo), 'camera': cam.to_dict(),
            'photo_stones': 0, 'ours': {'stl': str(save(ring(0), 'o')), 'minutes': 20},
            'designer': {'stl': str(save(big, 'd'))}}
    (tmp / 'case.json').write_text(json.dumps(case))
    H.run(tmp / 'case.json', tmp / 'out0', tmp / 'keys', seed=0, size=300, samples=4)
    out = tmp / 'out0'
    text = (out / 'reader.txt').read_text().lower()
    assert 'ours' not in text and 'designer' not in text, text
    assert not [p for p in out.iterdir() if 'ours' in p.name or 'designer' in p.name or p.suffix == '.stl']
    measured = json.loads((tmp / 'keys' / 'synthetic.measure.json').read_text())
    assert Image.open(out / 'sheet.jpg').size == (4 * 700, 5 * 700)     # with a close-up row
    assert sorted(measured['scale']) == ['designer', 'ours'], measured['scale']     # both, by the same rule
    assert abs(measured['scale']['designer'] - 1 / 1.2) < .03 and measured['warnings'], measured
    assert measured['axes']['area'] == 'worse' and measured['axes']['detail'] != 'unmeasured', measured['axes']
    assert {H.sides(seed)['A'] for seed in range(20)} == {'ours', 'designer'}
    pilot_case = {k: v for k, v in case.items() if k != 'ours'} | {
        'id': 'pilot', 'versions': ['old', 'new', 'designer'], 'old': {'stl': str(tmp / 'o.stl')},
        'new': {'stl': str(save(ring(4), 'n'))}}
    (tmp / 'pilot.json').write_text(json.dumps(pilot_case))
    record = H.run(tmp / 'pilot.json', tmp / 'out1', tmp / 'keys', seed=1, size=300, samples=4)
    text = (tmp / 'out1' / 'reader.txt').read_text()
    assert not {'old', 'new', 'designer', 'ours'} & set(text.lower().replace(':', ' ').split()), text
    assert 'A, B and C' in text and record['honest'] is False and sorted(record['scale']) == ['designer', 'new', 'old']
    assert sorted(record['axes']) == ['new against designer', 'new against old', 'old against designer'], record['axes']
    assert Image.open(tmp / 'out1' / 'sheet.jpg').size == (4 * 700, 6 * 700)
    assert sorted(json.loads((tmp / 'keys' / 'pilot.json').read_text()).values()) == ['designer', 'new', 'old']
else:
    print('no Blender: the sheet is not checked')

print('ok')
