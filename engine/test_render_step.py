"""Run: uv run python engine/test_render_step.py (offline, no Blender, 0 credits).

#346: since #302 `render.render_job` writes a two-option report (renders/with_stones/, renders/metal_only/, ledger #53)
and `job.step_render` still read the old single-set keys, so every Blender-rendered job failed its render step with
KeyError 'metal'. CI has no bpy, so the job always took the judge.render_mesh stub and never saw it. Here the REAL
render_job runs with only Blender's `render()` and the seat detector stubbed, so the report shape it writes is the
one step_render, verify, the web contract and launch_gate_c read."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent / 'tools'))
import contract as C  # noqa: E402
import job as JOB  # noqa: E402
import render as R  # noqa: E402
import seat_stones as SS  # noqa: E402
import verify as V  # noqa: E402

VIEWS = ['hero', 'front', 'side', 'top', 'three_quarter_left', 'back']


def fake_render(job, out_dir, keep_work=False, judge=True, vision=None):
    """Blender's render(): one gold PNG per view and the per-option report keys render_job reads."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    views = []
    for v in job.views or VIEWS:
        png = f'{v}.png'
        Image.new('RGB', (96, 96), (214, 170, 80) if job.show_stones else (200, 160, 70)).save(out_dir / png)
        views.append({'view': v, 'png': png, 'verdict': 'catalogue', 'seconds': 1.5, 'failures': []})
    rep = {'name': job.name, 'kind': 'ring', 'metal': job.metal, 'preset': job.preset, 'studio': 'matrix',
           'views': views, 'render_s': round(1.5 * len(views), 1), 'catalogue': len(views)}
    (out_dir / 'render_report.json').write_text(json.dumps(rep))
    return rep


def stubbed(fn):
    saved = (R.render, R.find_blender, SS.fill)
    R.render, R.find_blender = fake_render, (lambda: ['blender'])
    SS.fill = lambda mesh, stones=None, material='diamond', detect=True, seats=None, invent=True: (
        list(stones or []), {'seats_found': 0, 'stones_placed': 0, 'empty_seats': 0})
    try:
        return fn()
    finally:
        R.render, R.find_blender, SS.fill = saved


def band():
    b = trimesh.creation.annulus(r_min=8.66, r_max=10.4, height=2.6, sections=96)
    b.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return b


tmp = Path(tempfile.mkdtemp())
job_dir = tmp / 'job'
job_dir.mkdir()

# --- job.step_render reads render_job's two-option summary --------------------------------------------------------
files, rep = stubbed(lambda: JOB.step_render(band(), [], job_dir, 'yellow', '18k', {'preset': 'preview'}))
summary = json.loads((job_dir / 'renders' / 'render_report.json').read_text())
assert set(summary['options']) == set(R.OPTIONS) and summary['metal'] == 'gold_18k_yellow', summary
assert summary['preset'] == 'preview' and summary['render_s'] == 18.0, summary
assert rep['renderer'] == 'blender' and rep['metal'] == 'gold_18k_yellow' and rep['preset'] == 'preview', rep
assert rep['verdict'] == 'pass' and rep['verdict_renders'] == 'catalogue', rep
assert rep['gate'] == {o: {'gate': 'catalogue', 'catalogue_views': 6} for o in R.OPTIONS}, rep['gate']
assert rep['files'][0] == 'renders/with_stones/render_01.png', rep['files']
assert sum('metal_only' in f for f in rep['files']) == 6 and len(rep['files']) == 12, rep['files']
assert all((job_dir / f).exists() for f in rep['files'])
# a rejected option fails the step (the customer never sees a rejected image)
summary['options']['metal_only']['gate'], summary['verdict'] = 'reject', 'reject'
saved_rj = R.render_job
R.render_job = lambda *a, **k: (job_dir / 'renders' / 'render_report.json').write_text(json.dumps(summary)) and files
try:
    assert stubbed(lambda: JOB.step_render(band(), [], job_dir, 'yellow', '18k'))[1]['verdict'] == 'fail'
finally:
    R.render_job = saved_rj
print('step_render: two options,', len(files), 'renders,', rep['gate'])

# --- verify judges both options, by the karat metal's ranges, with unique names ---------------------------------------
report = {'design': 't', 'steps': [{'step': 'render', 'status': 'ok', 'report': rep}],
          'output': {'renders': [str(Path(f).relative_to(job_dir)) for f in files]}}
v = V.JobView(job_dir, report=report)
assert len(v.renders()) == 12 and len(v.renders(with_stones_only=True)) == 6
assert all('with_stones' in f.parts for f in v.renders(with_stones_only=True))
status, reason, data = V.check_render_quality(v)
assert data['renderer'] == 'blender' and len(data['renders']) == 12, data
# the matrix studio's opaque sweep is judged by its own per-view bar (render.matrix_verdict), not judge's high-key
# ranges, which read every plain gold card here (and pavedome's real renders) as below catalogue
assert data['bar'] == 'matrix' and status == V.PASS, (status, reason)
# a picture replaced or cut short after it was judged, or one nobody hashed, does not pass on the old verdict
hero = job_dir / 'renders' / 'with_stones' / 'render_01.png'
judged = hero.read_bytes()
for damaged in (judged[:len(judged) // 2], b''):
    hero.write_bytes(damaged)
    status, reason, _ = V.check_render_quality(v)
    assert status == V.FAIL and 'not the picture that was judged' in reason, (status, reason)
hero.write_bytes(judged)
recorded = rep.pop('sha256')
status, reason, _ = V.check_render_quality(v)
assert status == V.FAIL and 'not measured' in reason, (status, reason)
rep['sha256'] = recorded
assert V.check_render_quality(v)[0] == V.PASS
for opt in R.OPTIONS:  # a view the matrix bar rejected fails verify too, named by its option
    p = job_dir / 'renders' / opt / 'render_report.json'
    orep = json.loads(p.read_text())
    orep['views'][0].update(verdict='reject', failures=['resolution 1024 px < 3000'])
    p.write_text(json.dumps(orep))
status, reason, data = V.check_render_quality(v)
assert status == V.FAIL and data['renders']['metal_only/render_01.png']['failures'] == ['resolution 1024 px < 3000']
assert 'with_stones/render_01.png' in data['renders'] and 'metal_only/render_01.png' in data['renders'], data
# pictures the job does not list are leftovers of a crashed render, not its result (ORCH-06)
assert V.JobView(job_dir, report={'steps': report['steps']}).renders() == []
print('verify.check_render_quality:', status, reason[:80])

# --- the web contract publishes both sets without a name clash ---------------------------------------------------------
delivery = tmp / 'delivery'
shutil.copytree(job_dir / 'renders', delivery / 'renders')
(delivery / 'job_report.json').write_text(json.dumps(report))
res, published = C.build_result({'attempts': []}, delivery, '18k')
# the preview draft is graded but never a customer deliverable (#348): stage_build answers `finalizing`
assert C.LOOK_DEV_PRESETS == R.LOOK_DEV_PRESETS and res['checks']['renders_deliverable'] is False, res['checks']
report['steps'][0]['report'] = rep | {'preset': 'final'}
(delivery / 'job_report.json').write_text(json.dumps(report))
res, published = C.build_result({'attempts': []}, delivery, '18k')
assert res['checks']['renders_deliverable'] is True, res['checks']
names = [f['name'] for f in published]
assert len(names) == len(set(names)), names
assert res['renders'][0] == 'with_stones_render_01.png' and len(res['renders']) == 6, res['renders']
assert res['renders_metal_only'] == [f'metal_only_render_{i:02d}.png' for i in range(1, 7)], res['renders_metal_only']
assert set(res['renders']) | set(res['renders_metal_only']) <= set(names)
assert {Path(f['path']).parent.name for f in published if f['name'].startswith('metal_only')} == {'metal_only'}
print('contract.build_result:', res['renders'][:2], res['renders_metal_only'][:2])

# --- launch gate part C reads the same layout --------------------------------------------------------------------------
import launch_gate_c as LGC  # noqa: E402
out = stubbed(lambda: LGC.render_piece(band(), [], tmp / 'gate_c', 'pair-engine'))
assert out['renderer'] == 'blender' and out['files'][0] == 'with_stones/render_01.png', out['files']
assert len(out['views']) == 12 and out['gate'] == {o: 'catalogue' for o in R.OPTIONS}, out
assert all((tmp / 'gate_c' / f).exists() for f in out['files'])
print('launch_gate_c.render_piece:', len(out['files']), 'files')

# --- the Matrix bar's pixel floors: catalogue sizes for deliverables, scaled for the preview look-dev preset ------------
assert R.pixel_floors('final') == R.pixel_floors('final_2k') == R.pixel_floors(None) == (3000, 2500)
assert R.pixel_floors('preview') == (768, 640), R.pixel_floors('preview')
print('pixel floors: final', R.pixel_floors('final'), 'preview', R.pixel_floors('preview'))

print('test_render_step: OK')
