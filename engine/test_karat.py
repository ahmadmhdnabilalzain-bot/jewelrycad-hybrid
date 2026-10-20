"""Run: uv run python engine/test_karat.py  (offline; YAML rules + castability SOFT_KARAT on synthetic shapes, ~1 min)"""
import shutil
import tempfile
from pathlib import Path

import numpy as np
import trimesh
import yaml

import karat as K
from castability import analyse

Y = yaml.safe_load(K.DEFAULTS.read_text(encoding='utf-8'))

# 1. the issue's table, as recommend uses it (max(designer default, karat value))
table = {'prong': (0.55, 0.65, 0.70), 'prong_waist': (0.50, 0.60, 0.65), 'shank_fashion': (1.0, 1.25, 1.40),
         'shank_classic': (1.7, 2.15, 2.35), 'bezel_wall': (0.45, 0.60, 0.65), 'pave_bead': (0.43, 0.50, 0.55),
         'ear_post': (0.80, 0.95, 1.0)}
for part, (v18, v21, v22) in table.items():
    assert K.scale_part(part, v18, 18) == v18 and K.scale_part(part, v18, 14) == v18, part
    assert K.scale_part(part, v18, 21) == v21, (part, K.scale_part(part, v18, 21))
    assert K.scale_part(part, v18, 22) == v22, (part, K.scale_part(part, v18, 22))
# bigger designer values scale too; jump-ring wire / hinge pins by multiplier only
assert K.scale_part('prong', 0.8, 22) == 1.0, K.scale_part('prong', 0.8, 22)
assert K.scale_part('shank_fashion', 1.6, 21) == 2.0      # 1.6 x 1.24 = 1.984 → 2.00
assert K.scale_part('jump_ring_wire', 0.8, 22) == 1.0 and K.scale_part('hinge_pin', 0.8, 22) == 1.1
assert K.scale_part('prong', 1.2, 18) == 1.2               # never shrinks a designer value
# never scaled: filigree, lace, pavé plates, decorative wire, engraving
for part in ('filigree', 'lace', 'pave_plate', 'decorative_wire', 'engraving'):
    assert K.scale_part(part, 0.25, 22) == 0.25 and K.multiplier(part, 22) == 1.0, part
print('ok recommend table: 0.55 prong → 22k', K.scale_part('prong', 0.55, 22), '; 1.0 shank →', K.scale_part('shank_fashion', 1.0, 22))

# 2. values are read from the YAML, not copied: a changed YAML changes the answers
for part, (key, kind) in K.PARTS.items():
    if key and kind != 'not_scaled' and 'by_karat' in Y['minimums_mm'][key]:
        assert K.part_minimum(part, 22) == Y['minimums_mm'][key]['by_karat'][22], part
with tempfile.TemporaryDirectory() as d:
    alt = yaml.safe_load(K.DEFAULTS.read_text(encoding='utf-8'))
    alt['minimums_mm']['prong_diameter_small_stones']['by_karat'][22] = 0.9
    alt['karat_multipliers']['round'][22] = 1.5
    p = Path(d) / 'engine_defaults.yaml'
    p.write_text(yaml.safe_dump(alt), encoding='utf-8')
    orig, K.DEFAULTS = K.DEFAULTS, p
    try:
        assert K.scale_part('prong', 0.55, 22) == 0.9 and K.scale_part('prong', 0.8, 22) == 1.2
    finally:
        K.DEFAULTS = orig
assert K.scale_part('prong', 0.55, 22) == 0.70
print('ok values come from engine_defaults.yaml')

# 3. functional rules
assert K.pave_rules(22, 0.9) == {'bead_mm': 0.55, 'beads_per_stone': 4, 'micro_pave_allowed': False}
assert K.pave_rules(22, 1.2)['micro_pave_allowed'] and K.pave_rules(18, 0.8)['beads_per_stone'] is None
assert not K.setting_allowed('tension', 22)[0] and not K.setting_allowed('tension', 21)[0]
assert K.setting_allowed('tension', 18)[0] and 'bezel' in K.setting_allowed('tension', 22)[1]
assert 'bought' in K.functional_part_spec('lever_back', 22) and K.functional_part_spec('prong', 22) is None
w = K.soft_karat_warnings([{'part': 'prong', 'measured_mm': 0.7, 'setting': 'claw', 'stone': 'diamond'},
                           {'part': 'lever_back'}, {'part': 'ear_post', 'measured_mm': 0.8, 'karat': 18},
                           {'setting': 'tension'}], 22)
codes = [x['code'] for x in w]
assert codes == ['SOFT_KARAT', 'CLAW_DIAMOND_22K', 'TENSION_NOT_ALLOWED', 'CAST_SPRING', 'MIXED_KARAT'], codes
assert w[0]['part'] == 'ear_post' and w[0]['karat_minimum_mm'] == 1.0          # 0.70 prong is fine in 22k
assert w[-1]['stamp_karat'] == 18 and 'lower karat' in w[-1]['text']
assert K.soft_karat_warnings([{'part': 'prong', 'measured_mm': 0.55}, {'part': 'filigree', 'measured_mm': 0.25}], 18) == []
assert K.soft_karat_warnings([{'part': 'filigree', 'measured_mm': 0.25}, {'part': 'pave_plate', 'measured_mm': 0.4}], 22) == []
print('ok functional parts:', codes)


# 4. castability: a ring with 0.55 prongs and a 1.0 shank, ordered in 22k → SOFT_KARAT for both, same verdict
def ring(prong_d=0.55, shank_t=1.0):
    band = trimesh.creation.annulus(r_min=8.5, r_max=8.5 + shank_t, height=3.0, sections=256)
    head = trimesh.creation.box((4.0, 2.6, 4.0))
    head.apply_translation([0, 8.5 + shank_t + 0.9, 0])
    ms = [band, head]
    for dx, dz in [(-1.5, -1.5), (1.5, -1.5), (-1.5, 1.5), (1.5, 1.5)]:
        c = trimesh.creation.cylinder(radius=prong_d / 2, height=2.0, sections=24)
        c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        c.apply_translation([dx, 8.5 + shank_t + 3.0, dz])
        ms.append(c)
    return np.concatenate([m.triangles for m in ms])


R = ring()
base, _ = analyse(R, scale=1.0, max_points=400_000)
r22, _ = analyse(R, scale=1.0, max_points=400_000, karat=22)
r18, _ = analyse(R, scale=1.0, max_points=400_000, karat=18)
assert 'karat_warnings' not in base
assert base['verdict'] == r22['verdict'] == r18['verdict'] != 'fail', (base['verdict'], r22['verdict'])
assert {k: v['verdict'] for k, v in base['checks'].items()} == {k: v['verdict'] for k, v in r22['checks'].items()}
sk = {x['part']: x for x in r22['karat_warnings'] if x['code'] == 'SOFT_KARAT'}
assert set(sk) == {'prong', 'shank_fashion'}, r22['karat_warnings']
assert abs(sk['prong']['measured_mm'] - 0.55) < 0.03 and sk['prong']['karat_minimum_mm'] == 0.70, sk['prong']
assert abs(sk['shank_fashion']['measured_mm'] - 1.0) < 0.05 and sk['shank_fashion']['karat_minimum_mm'] == 1.40
assert r18['karat_warnings'] == []
# extra caller parts (bezel, claw diamonds) reach the warnings too; still never a failure
rb, _ = analyse(R, scale=1.0, max_points=400_000, karat=22,
                parts=[{'part': 'bezel_wall', 'measured_mm': 0.45}, {'setting': 'claw', 'stone': 'diamond'}])
assert rb['verdict'] == base['verdict']
assert {'SOFT_KARAT', 'CLAW_DIAMOND_22K'} <= {x['code'] for x in rb['karat_warnings']}
assert 'bezel_wall' in {x.get('part') for x in rb['karat_warnings']}
print('ok ring 22k:', r22['verdict'].upper(), {p: (x['measured_mm'], x['karat_minimum_mm']) for p, x in sk.items()})


# 5. filigree at 0.25 in 22k → no SOFT_KARAT on the filigree (never scaled), verdict unchanged
def filigree(w=0.25):
    ms = []
    for i in range(9):
        a = trimesh.creation.box((10.0, w, w))
        a.apply_translation([0, -4 + i, 0])
        b = trimesh.creation.box((w, 10.0, w))
        b.apply_translation([-4 + i, 0, 0])
        ms += [a, b]
    ms.append(trimesh.creation.box((10.5, 10.5, w)).difference(trimesh.creation.box((9.5, 9.5, 1))))
    return np.concatenate([m.triangles for m in ms])


Fg = filigree()
f0, _ = analyse(Fg, kind='pendant', scale=1.0, max_points=400_000)
f22, _ = analyse(Fg, kind='pendant', scale=1.0, max_points=400_000, karat=22)
assert f0['verdict'] == f22['verdict'] != 'fail' and f22['karat_warnings'] == [], (f22['verdict'], f22['karat_warnings'])
print('ok filigree 0.25 in 22k:', f22['verdict'].upper(), 'no SOFT_KARAT')
