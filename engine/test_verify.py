"""Run: uv run python engine/test_verify.py (offline: a synthetic US 7 ring as the delivered STL, recorded vision
judgments, a castability report as job.py writes it; shank, stone_policy and judge run for real)."""
import json
import sys
import tempfile
import types
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import judge  # noqa: E402
import verify as V  # noqa: E402

ID7 = 11.63 + 0.8128 * 7  # 17.32


def ring(id_mm=ID7):
    r = id_mm / 2
    band = trimesh.creation.annulus(r_min=r, r_max=r + 1.7, height=2.6, sections=192)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return band


GOOD_CAST = {'verdict': 'pass', 'checks': {k: {'verdict': 'pass'} for k in ('thickness', 'flow', 'print', 'clearance',
                                                                                'weight')}}
STONES = [{'role': 'centre', 'shape': 'round', 'count': 1, 'size_mm': [6.5, 6.5], 'setting': 'prong',
           'cast_in_place': True, 'seat': 'cut at the head apex'}]
MATCH = {'piece_type': 4, 'silhouette': 4, 'motif': 4, 'stone_layout': 4, 'proportions': 3, 'details': 3,
         'verdict': 'match', 'reason': 'same design'}
PARTIAL = {'piece_type': 4, 'silhouette': 3, 'motif': 2, 'stone_layout': 3, 'proportions': 3, 'details': 2,
           'verdict': 'partial', 'reason': 'motif differs'}


def make_job(d: Path, mesh=None, cast=GOOD_CAST, stones=STONES, grams=5.0, stone_type='cz', status='ok'):
    d.mkdir(parents=True, exist_ok=True)
    (d / 'input').mkdir(exist_ok=True)
    Image.new('RGB', (64, 64), 'white').save(d / 'input' / 'photo.png')
    (d / 'renders').mkdir(exist_ok=True)
    Image.new('RGB', (64, 64), 'white').save(d / 'renders' / 'front.png')
    (mesh if mesh is not None else ring()).export(d / 'design_metal.stl')
    rep = {'design': 't', 'photo': 'photo.png', 'status': status,
           'order': {'target_id_mm': ID7, 'karat': '18k', 'weight_version': 'recommended', 'stone_type': stone_type,
                     'gold_colour': 'yellow'},
           'steps': [{'step': 'understand', 'status': 'ok', 'report': {'spec': {'piece': {'category': 'ring'}}}},
                     {'step': 'stone_options', 'status': 'ok', 'report': {'chosen': stone_type}},
                     {'step': 'seats', 'status': 'ok', 'verdict': 'pass', 'report': {'stones': stones}},
                     {'step': 'castability', 'status': 'ok', 'report': cast},
                     {'step': 'render', 'status': 'ok', 'report': {'renderer': 'blender'}}],
           'output': {'files': {'stl': 'design_metal.stl'}, 'renders': ['renders/front.png'],
                      'grams': {'18k': {'recommended': grams, 'lightest': grams * 0.8}}}}
    (d / 'job_report.json').write_text(json.dumps(rep))
    return d


class CatalogueJudge(types.ModuleType):
    """judge, with judge_render_quality accepting everything (renders are tested on their own below)."""

    def __getattr__(self, k):
        return getattr(judge, k)

    @staticmethod
    def judge_render_quality(img):
        return judge.RenderQuality('catalogue', [], {})


def with_catalogue_renders(fn):
    real = V.module

    def wrapped(*a, **kw):
        V.module = lambda n: CatalogueJudge('judge') if n == 'judge' else real(n)
        try:
            return fn(*a, **kw)
        finally:
            V.module = real
    return wrapped


RANGE = {'g': 5.0, 'lo': 4.0, 'hi': 6.0}


def vision(rec):
    return judge.RecordedVisionProvider({'K': rec})


def test_all_pass(tmp):
    d = make_job(tmp / 'ok')
    v = with_catalogue_renders(V.verify)(d, vision=vision(MATCH), vision_key='K', weight_range=RANGE)
    assert v.passed, V.summary(v)
    assert v.failing == []
    assert [c.name for c in v.checks] == list(V.CHECKS)
    assert v.get('ring_id').data['error_mm'] < 0.05
    saved = json.loads((d / 'verify.json').read_text())
    assert saved['passed'] and len(saved['checks']) == len(V.CHECKS)
    print('all checks pass on a good job:\n' + V.summary(v))


def test_each_check_fails(tmp):
    cases = {
        'design_match': dict(job={}, vis=PARTIAL),
        'castability': dict(job={'cast': {'verdict': 'fail', 'checks': {'print': {'verdict': 'fail'}}}}),
        'ring_id': dict(job={'mesh': ring(ID7 + 0.3)}),
        'weight': dict(job={'grams': 9.0}),
        'stone_seats': dict(job={'stones': [dict(STONES[0], setting='bezel')]}),
        'watertight': dict(job={'mesh': trimesh.Trimesh(ring().vertices, ring().faces[:-40])}),
    }
    for name, c in cases.items():
        d = make_job(tmp / name, **c['job'])
        v = with_catalogue_renders(V.verify)(d, vision=vision(c.get('vis', MATCH)), vision_key='K',
                                             weight_range=RANGE)
        assert name in v.failing, (name, V.summary(v))
        assert not v.passed
        print(f'{name:13s} fails alone? {v.failing}: {v.get(name).reason}')
    # weight: the side is recorded (retry picks conservative walls only when under)
    d = make_job(tmp / 'under', grams=2.0)
    v = with_catalogue_renders(V.verify)(d, vision=vision(MATCH), vision_key='K', weight_range=RANGE)
    assert v.get('weight').data['side'] == 'under'


def test_castability_warn(tmp):
    with_reason = {'verdict': 'warn', 'checks': {
        'thickness': {'verdict': 'pass'},
        'flow': {'verdict': 'warn', 'n_porosity_risk': 2, 'n_suggested_sprues': 3},
        'print': {'verdict': 'warn', 'reasons': ['2 loose islands < 0.3 mm3']}}}
    v = V.verify(make_job(tmp / 'warn', cast=with_reason), checks=('castability',))
    c = v.get('castability')
    assert c.status == 'warn' and c.ok and 'feeder' in c.reason, c
    bare = {'verdict': 'warn', 'checks': {'flow': {'verdict': 'warn'}}}
    v = V.verify(make_job(tmp / 'bare', cast=bare), checks=('castability',))
    assert v.get('castability').status == 'fail' and 'without a reason' in v.get('castability').reason
    print('castability: WARN with reasons passes, WARN without a reason fails')


def test_never_silent(tmp):
    """No vision judge, no weight model, no renders: each of those checks FAILS (could not verify)."""
    d = make_job(tmp / 'nothing')
    (d / 'renders' / 'front.png').unlink()
    v = V.verify(d)  # no vision, no weight range, weight.py may be missing
    for name in ('design_match', 'render_quality'):
        assert name in v.failing and 'could not verify' in v.get(name).reason, V.summary(v)
    if V.module('weight') is None:
        assert 'weight' in v.failing
    # a failed job is never delivered, whatever else passes
    d = make_job(tmp / 'crashed', status='failed')
    v = with_catalogue_renders(V.verify)(d, vision=vision(MATCH), vision_key='K', weight_range=RANGE)
    assert not v.passed and v.failing == ['job']
    # a crashing check is a failure too
    d = make_job(tmp / 'nostl')
    (d / 'design_metal.stl').unlink()
    v = V.verify(d, checks=('watertight', 'ring_id'))
    assert v.failing == ['watertight', 'ring_id'], V.summary(v)
    print('unverifiable checks fail with "could not verify"; failed jobs never pass')


def test_partial_job(tmp):
    """#285 (W2 demo): the reading failed, so the job built no seats and no stones and delivered raw Tripo metal as
    `partial`. Whatever the measured checks say, such a job is never delivered: a failed or skipped reading or
    recommendation, a stub step or a missing module fails 'job'. An honest n/a skip (a plain band: no stones) and a
    best-effort step that failed and kept its input (an escalation region with nothing to rebuild) still deliver."""
    def job(name, *steps, status='partial'):
        d = make_job(tmp / name, status=status)
        rep = json.loads((d / 'job_report.json').read_text())
        for s in steps:
            rep['steps'] = [x for x in rep['steps'] if x['step'] != s['step']] + [s]
        (d / 'job_report.json').write_text(json.dumps(rep))
        return with_catalogue_renders(V.verify)(d, vision=vision(MATCH), vision_key='K', weight_range=RANGE)

    w2 = {'step': 'understand', 'status': 'failed', 'verdict': 'fail',
          'report': "ValueError: invalid DesignSpec: stones[0].role: 'cluster' not in vocabulary"}
    v = job('w2', w2, {'step': 'seats', 'status': 'skipped', 'report': 'skipped: no stones chosen'})
    assert not v.passed and v.failing[0] == 'job' and 'understand failed' in v.get('job').reason, V.summary(v)
    for name, s in (('no-recommend', {'step': 'recommend', 'status': 'failed', 'report': 'KeyError: id_mm'}),
                    ('stub', {'step': 'render', 'status': 'stub', 'report': {'renderer': 'judge.render_mesh'}}),
                    ('missing', {'step': 'lighten', 'status': 'skipped',
                                 'report': 'skipped: module not merged (engine/lighten.py, #41)'})):
        v = job(name, s)
        assert v.failing == ['job'], (name, V.summary(v))
    # the CAD quality gate (engine/cad/quality.step_quality, #294) rejected the piece: never delivered (bar G5)
    q = {'step': 'quality', 'status': 'ok', 'verdict': 'fail', 'module': 'cad.quality',
         'report': {'verdict': 'fail', 'failing': ['stones'], 'summary': 'quality gate: escalate (stones: stone 0 '
                    '(round 5 pave) floating, nearest metal 8.0 mm vs bar 0.06 mm at (0, 0, 9) mm)'}}
    v = job('quality', q, status='ok')
    assert v.failing == ['job'] and 'quality gate rejected' in v.get('job').reason, V.summary(v)
    v = job('quality-pass', {**q, 'verdict': 'pass', 'report': {'verdict': 'pass', 'failing': []}}, status='ok')
    assert v.passed, V.summary(v)
    v = job('band', {'step': 'gallery', 'status': 'skipped', 'report': 'skipped: no centre seat cut'},
            {'step': 'regions', 'status': 'failed', 'report': 'NoRegion: no pavé region could be packed'})
    assert v.passed, V.summary(v)
    print('partial jobs: a failed reading, a stub, a missing module or a quality reject never delivers; an n/a skip does')


def test_render_quality_real(tmp):
    """judge.judge_render_quality for real: a blank frame is rejected."""
    d = make_job(tmp / 'blank')
    v = V.verify(d, checks=('render_quality',))
    assert v.failing == ['render_quality'] and 'below catalogue' in v.get('render_quality').reason


def test_no_stones(tmp):
    d = make_job(tmp / 'plain', stones=[])
    v = V.verify(d, checks=('stone_seats',))
    assert v.passed and 'no stones' in v.get('stone_seats').reason


def test_fancy_seat_cut(tmp):
    """A seat cut for a fancy centre (#81: job.step_seats cuts the AI's metal stone body for every cut) passes when the
    holder and cast-in-place mode follow the policy, setter-set included; a mode that disagrees still fails.
    Gate run 5 escalated H6 (cz princess, every other check green) on the old "setter-only" rule."""
    row = {'role': 'centre', 'shape': 'princess', 'count': 1, 'size_mm': [5.5, 5.5], 'setting': 'prong',
           'seat': 'cut at the head centre'}
    for st, cip in (('cz', True), ('diamond_natural', False)):
        v = V.verify(make_job(tmp / f'princess-{st}', stones=[dict(row, cast_in_place=cip)], stone_type=st),
                     checks=('stone_seats',))
        assert v.passed, (st, V.summary(v))
        v = V.verify(make_job(tmp / f'princess-{st}-bad', stones=[dict(row, cast_in_place=not cip)], stone_type=st),
                     checks=('stone_seats',))
        assert v.failing == ['stone_seats'] and 'cast-in-place' in v.get('stone_seats').reason, (st, V.summary(v))
    print('fancy centre seats: a policy-consistent cut seat passes (cz cast in place, natural diamond setter-set)')


def test_region_judgment_key(tmp):
    """#146: an attempt that rebuilt a region replays the judgment recorded for that form ('<key>+<region>'); the
    base key stands for an attempt without the rebuild, or when no such judgment is recorded."""
    d = make_job(tmp / 'regions')
    rep = json.loads((d / 'job_report.json').read_text())
    rep['steps'].append({'step': 'regions', 'status': 'ok', 'report': {'rebuilt': [{'region': 'envelope'}]}})
    (d / 'job_report.json').write_text(json.dumps(rep))
    both = judge.RecordedVisionProvider({'K': PARTIAL, 'K+envelope': MATCH})
    v = V.verify(d, checks=('design_match',), vision=both, vision_key='K')
    assert v.passed and v.get('design_match').data['judgment_key'] == 'K+envelope', V.summary(v)
    v = V.verify(d, checks=('design_match',), vision=vision(PARTIAL), vision_key='K')
    assert v.failing == ['design_match'] and v.get('design_match').data['judgment_key'] == 'K', V.summary(v)
    v = V.verify(make_job(tmp / 'plain-key'), checks=('design_match',), vision=both, vision_key='K')
    assert v.failing == ['design_match'], V.summary(v)
    print("region judgment key: 'K+envelope' replays only on the attempt that rebuilt the envelope")


def test_cad_stone_seats(tmp):
    """A full-CAD ring has no mesh-path seats step: stone_seats reads the CAD quality gate's grading of every placed
    stone (engine/cad/quality.py stone_checks). A real CAD ring (H3's recorded intent, cad.plan.build) passes; the
    same ring with one stone lifted off its seat fails; a CAD job whose quality gate never graded the stones is
    unverifiable, never a pass (scoreboard v1: before this, every CAD ring with stones failed 'seats step did not
    run')."""
    import copy
    from cad import plan as P, quality as Q
    d = json.loads((Path(__file__).resolve().parents[1] / 'analysis' / 'design_intent' / 'H3.intent.json').read_text())
    asm, rep = P.build(d, karat=18)
    mesh = P.to_mesh(asm)
    gems = [st.to_export() for st in asm.stones()]

    def cad_job(name, stones, quality=True):
        _, rec = Q.step_quality(mesh, stones, 'ring', 18, None, None, None, None, len(d['stones']),
                                checks=('stones',))
        j = make_job(tmp / name)
        r = json.loads((j / 'job_report.json').read_text())
        r['construction'] = 'full_cad'
        r['steps'] = [s for s in r['steps'] if s['step'] != 'seats'] + \
            [{'step': 'cad_build', 'status': 'ok', 'report': rep}] + \
            ([{'step': 'quality', 'status': 'ok', 'verdict': rec['verdict'], 'report': rec}] if quality else [])
        (j / 'job_report.json').write_text(json.dumps(r, default=str))
        return V.verify(j, checks=('stone_seats',))
    v = cad_job('cad-ok', gems)
    assert v.passed and 'seated' in v.get('stone_seats').reason, V.summary(v)
    assert v.get('stone_seats').data['placed'] == len(gems) == len(d['stones']), v.get('stone_seats').data
    lifted = copy.deepcopy(gems)
    lifted[0].position = tuple(float(x) for x in (np.asarray(lifted[0].position, float) + [0, 0, 3.0]))
    v = cad_job('cad-lifted', lifted)
    assert 'stone_seats' in v.failing and 'stone 0' in v.get('stone_seats').reason, V.summary(v)  # 'job' too: the gate rejects it
    v = cad_job('cad-no-gate', gems, quality=False)
    assert v.failing == ['stone_seats'] and 'could not verify' in v.get('stone_seats').reason, V.summary(v)
    print(f'CAD stone seats: {len(gems)} placed and graded by the quality gate pass; a lifted stone fails; '
          'no quality gate is unverifiable')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for f in (test_all_pass, test_each_check_fails, test_castability_warn, test_never_silent,
                  test_partial_job, test_render_quality_real, test_no_stones, test_fancy_seat_cut, test_region_judgment_key,
                  test_cad_stone_seats):
            f(t)
    print('test_verify: OK')
