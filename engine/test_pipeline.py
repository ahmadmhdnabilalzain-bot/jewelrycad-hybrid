"""Run: uv run python engine/test_pipeline.py (offline; synthetic ring, real seats + export, fake late modules)"""
import json
import sys
import tempfile
import types
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import pipeline
from pipeline import build_ring, canonicalise, module, target_id_mm

# US 7 band (ID 17.32), 2.8 W x 1.7 T, finger axis Y, with a 6 x 4 x 1.6 head block on top (+Z)
r_in = 17.32 / 2
band = trimesh.creation.annulus(r_min=r_in, r_max=r_in + 1.7, height=2.8, sections=256)
band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
block = trimesh.creation.box([6.0, 4.0, 1.6])
block.apply_translation([0, 0, r_in + 1.7 + 0.6])
ring = trimesh.boolean.union([band, block], engine='manifold')
assert ring.is_watertight
top = r_in + 1.7 + 1.4  # block top face

# the same ring, moved and turned arbitrarily: canonicalise must bring it back (axis Y, head +Z, centre 0)
R = trimesh.transformations.rotation_matrix(0.7, [0.3, 0.5, 0.8])
R[:3, 3] = [5.0, -3.0, 12.0]
moved = ring.copy()
moved.apply_transform(R)
canon, rep = canonicalise(moved)
assert np.allclose(canon.extents, ring.extents, atol=0.05), (canon.extents, ring.extents)
assert np.allclose(canon.bounds, ring.bounds, atol=0.1), (canon.bounds, ring.bounds)
assert abs(rep['id_mm'] - 17.32) < 0.05, rep

# sizes
assert abs(target_id_mm(7) - 17.3196) < 1e-3 and abs(target_id_mm({'id_mm': 18.1}) - 18.1) < 1e-9
assert abs(target_id_mm({'eu': 54.4}) - 54.4 / np.pi) < 0.01

# full run on the moved ring with one prong head on the block; target size = the ring's own size
spec = [{'kind': 'prong', 'stone_d': 3.0, 'point': [0, 0, top], 'normal': [0, 0, 1], 'n_prongs': 4}]
with tempfile.TemporaryDirectory() as d:
    out = build_ring(moved, 7, 'gold_18k_yellow', spec, job_dir=d, design='synthetic block ring',
                     cast_points=300_000)
    rep = json.loads(Path(d, 'job_report.json').read_text())
    steps = {s['step']: s for s in rep['steps']}
    assert list(steps) == [s for s in pipeline.STEPS], list(steps)
    for name, mod in (('repair', 'repair'), ('resize', 'shank'), ('castability', 'castability')):
        want = 'ok' if module(mod) else 'skipped'
        assert steps[name]['status'] == want, (name, steps[name])
        if want == 'skipped':
            assert 'not merged' in steps[name]['report']
    assert steps['canonicalise']['status'] == steps['seats']['status'] == steps['export']['status'] == 'ok'
    assert rep['status'] == ('ok' if all(module(m) for m in ('repair', 'shank', 'castability')) else 'partial')

    m = out['mesh']
    assert m.is_watertight and m.volume > ring.volume, (m.volume, ring.volume)  # cup + prongs added
    assert m.bounds[1][2] > top + 1.0  # prongs stand above the block
    assert len(out['stones']) == 1 and abs(out['stones'][0].dims[0] - 3.0) < 1e-9
    s = out['stones'][0]
    assert np.allclose(s.direction, [0, 0, 1], atol=1e-6) and s.position[2] > top, s.position
    for k in ('stl', '3dm', 'pdf', 'manifest'):
        assert Path(out['files'][k]).exists(), k
    assert trimesh.load(out['files']['stl']).is_watertight
    man = json.loads(Path(out['files']['manifest']).read_text())
    assert abs(man['ring_size']['inner_diameter_mm'] - 17.32) < 0.01 and len(man['stones']) == 1

# late modules: fakes injected the way the real ones will be found, so the wiring is exercised now
calls = []
fake_repair = types.ModuleType('repair')
fake_repair.repair = lambda mesh, floor: (calls.append(('repair', floor)) or mesh, {'watertight': True})
fake_repair.load_mesh = lambda p: trimesh.load(p, force='mesh')
fake_cast = types.ModuleType('castability')
fake_cast.analyse = lambda tris, kind, scale, max_points: calls.append('cast') or (
    {'verdict': 'warn', 'checks': {'thickness': {'verdict': 'warn', 'thickness_mm': {'p1': 1.23}},
                                   'print': {'verdict': 'pass'}}}, None)
real = {k: sys.modules.get(k) for k in ('repair', 'castability')}
sys.modules.update(repair=fake_repair, castability=fake_cast)
try:
    with tempfile.TemporaryDirectory() as d:
        out = build_ring(ring, None, 'silver_925', spec, job_dir=d, floor=True)
        st = {s['step']: s['status'] for s in out['report']['steps']}
        assert calls == [('repair', True), ('repair', False), 'cast'], calls  # repair, repair on the union, cast
        assert st['repair'] == st['repair_union'] == st['castability'] == 'ok' and 'resize' not in st, st
        cast = next(s for s in out['report']['steps'] if s['step'] == 'castability')['report']
        assert cast['verdict'] == 'WARN' and cast['reason'] == 'thickness: warn', cast
        man = json.loads(Path(out['files']['manifest']).read_text())
        assert man['metal']['min_wall_mm'] == 1.23  # castability's wall reaches the spec sheet

    # a failing step is recorded in job_report.json and re-raised
    fake_cast.analyse = lambda *a, **k: 1 / 0
    with tempfile.TemporaryDirectory() as d:
        try:
            build_ring(ring, None, settings_spec=None, job_dir=d)
            raise AssertionError('expected ZeroDivisionError')
        except ZeroDivisionError:
            pass
        rep = json.loads(Path(d, 'job_report.json').read_text())
        assert rep['status'] == 'failed' and rep['steps'][-1]['step'] == 'castability'
        assert rep['steps'][-1]['status'] == 'failed' and 'ZeroDivisionError' in rep['steps'][-1]['report']
finally:
    for k, v in real.items():
        sys.modules.pop(k, None) if v is None else sys.modules.__setitem__(k, v)


# a Tripo mesh at the nominal 22 mm (job.NOMINAL_MM) whose head dwarfs its band (#209, the gate's CB09 lotus): the
# bore is 9.6 there, under RING_ID_RANGE; canonicalise retries the hole window relative to the extent
small = trimesh.creation.annulus(r_min=4.8, r_max=6.0, height=2.8, sections=256)
small.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
flower = trimesh.creation.box([22.0, 9.0, 3.0])
flower.apply_translation([0, 0, 6.0 + 1.3])
big_head = trimesh.boolean.union([small, flower], engine='manifold')
big_head.apply_transform(R)
canon2, rep2 = canonicalise(big_head)
assert rep2['source'] == 'shank (nominal window)' and abs(rep2['id_mm'] - 9.6) < 0.05, rep2
assert abs(abs(np.dot(rep2['axis_in'], R[:3, 1])) - 1) < 0.01, rep2  # the finger axis found
lo, hi = pipeline.nominal_id_range(big_head)
assert abs(hi / lo - 0.95 / 0.3) < 1e-9 and abs(hi - 0.95 * big_head.extents.max()) < 1e-9

# a bore under 8 mm at the nominal size (#209, the gate's CB04 double lion: 8.13 there): every seed of the empty
# circle search sat under its old fixed 4 mm floor, so the nominal window found nothing
tiny = trimesh.creation.annulus(r_min=3.9, r_max=5.0, height=2.8, sections=256)
tiny.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
lions = trimesh.creation.box([22.0, 9.0, 3.0])
lions.apply_translation([0, 0, 5.0 + 1.3])
two_heads = trimesh.boolean.union([tiny, lions], engine='manifold')
two_heads.apply_transform(R)
canon3, rep3 = canonicalise(two_heads)
assert rep3['source'] == 'shank (nominal window)' and abs(rep3['id_mm'] - 7.8) < 0.05, rep3


# the same ring with a Ø0.6 rod across its bore (#209, the gate's CB05 tiger: its tail curls inside the finger hole):
# the projected hole is split, so canonicalise clears the band's inner cylinder and finds the bore behind it
rod = trimesh.creation.cylinder(radius=0.3, height=12.0, sections=32)
rod.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
rod.apply_translation([0, 0, 2.5])
tailed = trimesh.boolean.union([small, flower, rod], engine='manifold')
tailed.apply_transform(R)
canon3, rep3 = canonicalise(tailed)
assert rep3['source'] == 'shank (bore cleared)' and abs(rep3['id_mm'] - 9.6) < 0.1, rep3
assert 0.5 < rep3['bore_cleared']['removed_mm3'] < 3.5, rep3  # the rod's span inside the bore, not the band
assert pipeline.clear_bore(trimesh.creation.box([10.0, 10.0, 10.0])) is None  # no band, nothing cleared

# a coiled wrap longer along the finger than across it (W1, demo-web-inputs: 22 mm along the finger, 17 across): the
# smallest bounding-box extent is not the finger axis; rough_frame takes the axis whose projection encloses the bore
from pipeline import rough_frame  # noqa: E402
balls = []
for t in np.linspace(0, 3 * 2 * np.pi, 360):
    b = trimesh.creation.icosphere(subdivisions=1, radius=0.9)
    b.apply_translation([(r_in + 0.9) * np.sin(t), 22.0 * t / (6 * np.pi) - 11.0, (r_in + 0.9) * np.cos(t)])
    balls.append(b)
coil = trimesh.util.concatenate(balls)
coil.apply_transform(R)
want = R[:3, :3] @ [0, 1, 0]
to_box, ext = trimesh.bounds.oriented_bounds(coil)
assert abs(np.linalg.inv(to_box)[:3, np.argmin(ext)] @ want) < 0.5  # the smallest extent is NOT the finger axis here
centre, axis, head, id_rough = rough_frame(coil)
assert abs(abs(axis @ want) - 1) < 1e-3, (axis, want)
assert abs(id_rough - 17.32) < 0.6, id_rough

print('pipeline self-check OK')
