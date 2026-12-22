"""Run: uv run python engine/test_units.py  (offline, synthetic shapes, seconds)"""
import os
import tempfile

import numpy as np
import trimesh

import units
from castability import analyse, prepare
from repair import load_mesh


def tris(*meshes):
    return np.concatenate([m.triangles for m in meshes])


def moved(m, xyz):
    m = m.copy()
    m.apply_translation(xyz)
    return m


# a 6 mm bezel stud (cup on a back plate) in mm: extent 6, mean wall ≈ 1 → mm, not 60 mm of gold (issue #89)
cup = trimesh.creation.annulus(r_min=2.6, r_max=3.0, height=2.0, sections=128)
plate = moved(trimesh.creation.cylinder(radius=3.0, height=0.6, sections=128), [0, 0, -1.3])
stud = tris(cup, plate)
s, why = units.detect(stud)
assert s == 1.0, why
P = prepare(stud)
assert P['units'].startswith('mm'), P['units']
v = P['solid'].volume()
assert 20 < v < 60, v                                    # ≈ 39 mm³ (≈ 0.6 g of 18k), never ×1000
print('ok mm bezel stud stays mm:', why, f'{v:.1f} mm3')

# a 5 mm four-prong stud head of 0.8 mm wire (thin parts only): still mm
ring = trimesh.creation.torus(major_radius=2.0, minor_radius=0.4, major_sections=64, minor_sections=16)
prongs = [moved(trimesh.creation.cylinder(radius=0.4, height=4.0, sections=24),
                [2.0 * np.cos(a), 2.0 * np.sin(a), 1.6]) for a in np.arange(4) * np.pi / 2]
head = tris(ring, *prongs)
s, why = units.detect(head)
assert s == 1.0, why
print('ok mm prong head stays mm:', why)

# a 7 mm open hoop charm of 0.5 mm wire (filigree-light, mean wall ≈ 0.25): still mm
hoop = trimesh.creation.torus(major_radius=3.25, minor_radius=0.25, major_sections=96, minor_sections=16)
s, why = units.detect(hoop.triangles)
assert s == 1.0, why
print('ok mm wire hoop stays mm:', why)

# a 7 mm charm (a solid star-ish lump) in mm
charm = trimesh.creation.icosphere(subdivisions=3, radius=3.5)
charm.apply_scale([1.0, 1.0, 0.35])
s, why = units.detect(charm.triangles)
assert s == 1.0, why
print('ok mm charm stays mm:', why)

# a ring in cm (Ø2 cm, 1.5 mm wall): extent < 2.5 → cm
cm_ring = trimesh.creation.annulus(r_min=0.85, r_max=1.0, height=0.3, sections=128).triangles
s, why = units.detect(cm_ring)
assert s == 10.0, why
P = prepare(cm_ring)
assert P['units'].startswith('cm') and abs(P['solid'].volume() - np.pi * (100 - 72.25) * 3) < 3, P['units']
print('ok cm ring read as cm:', why)

# a pendant in cm (35 × 25 mm, 1.2 mm thick plate with a bail): extent 3.5, mean wall ≈ 0.11 → cm
pend = trimesh.creation.box((3.5, 2.5, 0.12))
bail = moved(trimesh.creation.torus(major_radius=0.25, minor_radius=0.06), [0, 1.45, 0])
s, why = units.detect(tris(pend, bail))
assert s == 10.0, why
print('ok cm pendant read as cm:', why)

# a large cm piece (a 75 mm bangle-size cuff, 1.2 mm wall) stays cm; anything ≥ 8 file units is mm
cuff = trimesh.creation.annulus(r_min=3.6, r_max=3.72, height=0.8, sections=256).triangles
assert units.detect(cuff)[0] == 10.0
big = trimesh.creation.annulus(r_min=8.5, r_max=10.0, height=3.0, sections=128).triangles
assert units.detect(big)[0] == 1.0
print('ok cm cuff / mm ring')

# features: closed box → exact volume/area; wall of a 1 mm plate ≈ 1
f = units.features(trimesh.creation.box((5.0, 5.0, 1.0)).triangles)
assert abs(f['volume'] - 25.0) < 1e-6 and abs(f['area'] - 70.0) < 1e-6 and abs(f['wall'] - 50 / 70) < 1e-6, f
assert units.features(np.zeros((0, 3, 3)))['wall'] == 0.0
print('ok features')

# repair.load_mesh(units='auto') uses the same rule; castability with scale=1 never rescales
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, 'stud.stl')
    trimesh.Trimesh(*trimesh.util.append_faces([c.vertices for c in (cup, plate)], [c.faces for c in (cup, plate)])
                    ).export(p)
    m = load_mesh(p)
    assert m.metadata['unit_scale'] == 1.0 and m.extents.max() < 8, m.extents
    p2 = os.path.join(d, 'ring_cm.stl')
    trimesh.creation.annulus(r_min=0.85, r_max=1.0, height=0.3).export(p2)
    assert load_mesh(p2).metadata['unit_scale'] == 10.0
rep, _ = analyse(cm_ring, kind='ring', scale=1.0, max_points=200_000)
assert rep['units'] == 'scaled ×1', rep['units']
print('ok load_mesh auto + castability scale=1')

# every caller that measures geometry in memory says that it is mm: left to guess, a small thin piece reads as cm, is
# measured ten times too thick and passes
import ast  # noqa: E402
from pathlib import Path  # noqa: E402

guessing = []
for f in [*(ROOT := Path(__file__).resolve().parents[1]).glob('engine/**/*.py'), *ROOT.glob('tools/*.py')]:
    if f.name.startswith('test_') or f.name == 'castability.py':
        continue
    for n in ast.walk(ast.parse(f.read_text(encoding='utf-8'))):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'analyse'
                and 'scale=' not in (src := ast.unparse(n)) and 'path' not in src):
            guessing.append(f'{f.relative_to(ROOT)}:{n.lineno}')
assert not guessing, f'castability.analyse without scale=1.0: {guessing}'
print('ok nobody lets castability guess the unit of an engine mesh')

print('units self-check OK')
