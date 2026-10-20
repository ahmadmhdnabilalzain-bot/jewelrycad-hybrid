"""Run: uv run python engine/test_castability.py  (offline, synthetic shapes, ~1 min)"""
import numpy as np
import trimesh

from castability import analyse, fill_length, prepare, read_triangles  # noqa: F401


def tris(*meshes):
    return np.concatenate([m.triangles for m in meshes])


def dumbbell(neck_d):
    a = trimesh.creation.icosphere(subdivisions=4, radius=2.5)
    b = a.copy()
    a.apply_translation([-5.5, 0, 0])
    b.apply_translation([5.5, 0, 0])
    neck = trimesh.creation.cylinder(radius=neck_d / 2, height=8.0, sections=48)
    neck.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    return tris(a, b, neck)


# 1. thin-neck dumbbell: the second ball is a mass fed only through the neck → flow flags it
rep, _ = analyse(dumbbell(0.8), kind='pendant', scale=1.0, max_points=400_000)
fl = rep['checks']['flow']
assert fl['verdict'] in ('warn', 'fail'), fl
assert fl['n_porosity_risk'] >= 1, fl
m = fl['isolated_masses'][0]
assert abs(abs(m['centre'][0]) - 5.5) < 2.6 and abs(m['mass_volume_mm3'] - 65.4) < 6 and m['modulus_mass_mm'] > 2 * m['modulus_neck_mm'], m
hot = [s for s in fl['suggested_sprues'] if s['reason'] == 'hot spot']
assert len(hot) == 2 and {np.sign(s['point'][0]) for s in hot} == {-1, 1}, hot   # one feeder per ball
print('ok dumbbell 0.8 neck: flow', fl['verdict'], 'mass', m['modulus_mass_mm'], 'neck', m['modulus_neck_mm'])

# 1b. same with a 0.15 neck: below every proven gauge and everything beyond it depends on it → thickness FAIL
rep, _ = analyse(dumbbell(0.15), kind='pendant', scale=1.0, max_points=400_000)
th = rep['checks']['thickness']
assert th['verdict'] == 'fail' and rep['verdict'] == 'fail', th
loc = th['locations'][0]
assert loc['role'] == 'bridge' and loc['thickness_mm'] < 0.18 and abs(loc['centre'][0]) < 3, loc
print('ok dumbbell 0.15 neck: thickness fail at', loc['centre'], loc['thickness_mm'])

# 2. sealed cavity: a 6 mm cube with a closed 2 mm void inside → trapped resin, print FAIL
outer = trimesh.creation.box((6, 6, 6))
void = trimesh.creation.box((2, 2, 2))
void.invert()
rep, _ = analyse(tris(outer, void), kind='pendant', scale=1.0, max_points=300_000)
pr = rep['checks']['print']
assert pr['verdict'] == 'fail' and pr['n_sealed_cavities'] == 1, pr
assert abs(pr['sealed_cavities'][0]['volume_mm3'] - 8.0) < 0.05, pr['sealed_cavities']
assert abs(rep['checks']['weight']['volume_mm3'] - 208.0) < 0.1, rep['checks']['weight']
print('ok sealed cavity:', pr['sealed_cavities'][0])

# 2b. the inner wall exported with outward normals: the union reads it solid, even-odd slicers hollow → warn
rep, _ = analyse(tris(outer, trimesh.creation.box((2, 2, 2))), kind='pendant', scale=1.0, max_points=300_000)
pr = rep['checks']['print']
assert pr['verdict'] == 'warn' and len(pr['nested_shells']) == 1, pr
print('ok nested shell flagged')

# 3. uniform band, ID 17, 1.5 thick, 3 wide → everything passes; ring frame and shank found
band = trimesh.creation.annulus(r_min=8.5, r_max=10.0, height=3.0, sections=256)
rep, _ = analyse(band.triangles, scale=1.0, max_points=400_000)
assert rep['verdict'] == 'pass', {k: v['verdict'] for k, v in rep['checks'].items()}
sh = rep['checks']['thickness']['shank']
assert abs(sh['bore_diameter_mm'] - 17.0) < 0.3 and abs(sh['thickness_mm'] - 1.5) < 0.06, sh
g18 = rep['checks']['weight']['grams']['gold_18k_yellow']
assert abs(g18 - np.pi * (10 ** 2 - 8.5 ** 2) * 3 * 15.5 / 1000) < 0.05, g18
print('ok uniform band: PASS, shank', sh['thickness_mm'], '18k', g18, 'g')

# 3b. the same band at 0.9 thick fails the solid-shank floor (CONVENTIONS §2: ≥ 1.0 warn, < 0.8 fail → warn)
rep, _ = analyse(trimesh.creation.annulus(r_min=8.5, r_max=9.4, height=3.0, sections=256).triangles,
                 scale=1.0, max_points=400_000)
assert rep['checks']['thickness']['shank']['verdict'] == 'warn', rep['checks']['thickness']['shank']
print('ok thin band shank warn')

# 4. two rings 0.1 mm apart → they would fuse (CONVENTIONS §5: ≥ 0.3), clearance FAIL with the location
r1 = trimesh.creation.annulus(r_min=8.5, r_max=10.0, height=2.0, sections=256)
r2 = r1.copy()
r2.apply_translation([0, 0, 2.1])
rep, _ = analyse(tris(r1, r2), kind='ring', scale=1.0, max_points=400_000)
cl = rep['checks']['clearance']
assert cl['verdict'] == 'fail' and cl['n_fusing_pairs'] == 1 and abs(cl['min_gap_mm'] - 0.1) < 0.01, cl
assert abs(cl['fusing_pairs'][0]['location'][2] - 1.05) < 0.1, cl['fusing_pairs']
print('ok rings 0.1 apart: clearance fail, gap', cl['min_gap_mm'], 'at', cl['fusing_pairs'][0]['location'])

# 4b. 0.5 mm apart is fine
r2.apply_translation([0, 0, 0.4])
rep, _ = analyse(tris(r1, r2), kind='ring', scale=1.0, max_points=400_000)
assert rep['checks']['clearance']['verdict'] == 'pass', rep['checks']['clearance']
print('ok rings 0.5 apart: clearance pass')

# 5. units: a 2 cm-scale file (max extent < 8) is read as cm
P = prepare(trimesh.creation.annulus(r_min=0.85, r_max=1.0, height=0.3).triangles)
assert P['units'].startswith('cm') and abs(P['solid'].volume() - np.pi * (100 - 72.25) * 3) < 3, P['units']
assert fill_length(0.27) == 6.0
print('ok units')
